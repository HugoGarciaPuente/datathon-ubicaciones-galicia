"""Caso de uso: «¿es viable abrir el negocio X en el punto Y?».

Combina el contexto espacial/ML del punto (Huff, Empirical Bayes, contrafactual local, efecto etapa, TreeSHAP y
tramos gemelos), las fuentes oficiales (INE CODEM, VTE, EEE, ETCL, EOA, MIVAU SERPAVI), el motor determinista de
escenarios, la simulación Monte Carlo correlacionada (2.500 trayectorias) y el optimizador estacional prescriptivo.
"""
from __future__ import annotations

import math
from dataclasses import asdict
from typing import Any

from psycopg import Connection
from psycopg_pool import ConnectionPool

from app.dominio import supuestos as sup
from app.dominio.montecarlo import Incertidumbre, generar_muestras, semilla_estable, sigma_desde_iqr, simular_montecarlo
from app.dominio.optimizador import optimizar_operacion
from app.dominio.viabilidad import (
    ESCENARIOS_POR_DEFECTO,
    AjusteEscenario,
    Resultado,
    Sector,
    redondeo_significativo,
    sensibilidad,
    simular,
)
from app.i18n import cifra, eur, localizar, pct, t
from app.repositorios import camino as repo
from app.servicios import cache


class NoEncontrado(LookupError):
    pass


class SerieFaltante(LookupError):
    pass


def _r(x: float | None, cifras: int = 2) -> float | None:
    return None if x is None else redondeo_significativo(x, cifras)


def _inmueble(tr: dict[str, Any]) -> tuple[sup.Inmueble | None, int | None]:
    p = tr.get("precio_inmueble")
    if not p:
        return None, None
    contratos = p.get("contratos")
    campos = {k: (bool(v) if k == "sustituto" else float(v)) for k, v in p.items() if k != "contratos"}
    return sup.Inmueble(municipio=tr["municipio"], **campos), (int(contratos) if contratos is not None else None)


def _gastos(series: dict[str, list[dict[str, Any]]], cnae: str) -> dict[str, float]:
    claves = ("consumos_pct", "arrendamientos_pct", "serv_ext_sin_alquiler_pct")
    return {k: series[f"{k}_{cnae}"][0]["valor"] for k in claves if series.get(f"{k}_{cnae}")}


def _variacion_ruta(series: dict[str, list[dict[str, Any]]], ruta_id: str | None) -> float | None:
    if not ruta_id:
        return None
    s = {f["periodo"]: f["valor"] for f in series.get(f"compostelas_ruta_{ruta_id}", [])}
    if s.get("2023") and s.get("2025"):
        return s["2025"] / s["2023"] - 1.0
    return None


def construir_contexto(
    tr: dict[str, Any],
    comp: dict[str, dict[str, Any]],
    series: dict[str, list[dict[str, Any]]],
    sector: Sector,
    *,
    reparto: tuple[float, ...] | None = None,
    ocup: tuple[float, ...] | None = None,
) -> sup.Contexto:
    """Contexto del simulador a partir de lo ya leído: tramo, competencia, salidas del ML y series oficiales."""
    reparto_ = reparto if reparto is not None else sup.reparto_desde_conteos([f["valor"] for f in series["compostelas_mes_2025"]])
    ocup_ = ocup if ocup is not None else sup.ocupacion_media_por_mes(
        [(f["periodo"], f["valor"]) for f in series["ocupacion_albergues_galicia"]]
    )
    etcl = series[sup.SERIE_ETCL[sector]][-4:]
    if not etcl:
        raise SerieFaltante(t("err.serie", serie=sup.SERIE_ETCL[sector]))
    coste_laboral = sum(f["valor"] for f in etcl) / len(etcl)
    clave = "alojamiento:albergue" if sector is Sector.ALBERGUE else sector.value
    c = comp.get(clave, {})
    albergues = comp.get("alojamiento:albergue", {})
    inm, contratos = _inmueble(tr)
    mod_all = tr.get("modelo_tramo") or {}
    mod = mod_all.get(repo.SECTOR_MODELO[sector.value]) or {}
    return sup.Contexto(
        sector=sector,
        peregrinos_anuales=float(tr["peregrinos_anuales"]),
        reparto_mensual=reparto_,
        ocupacion_albergues=ocup_,
        coste_laboral_mes=coste_laboral,
        competidores=int(c.get("a_1km", 0)),
        plazas_albergue_1km=int(albergues.get("plazas_1km", 0)),
        plazas_albergue_5km=int(albergues.get("plazas_5km", 0)),
        peregrinos_por_plaza_galicia=(series.get("peregrinos_por_plaza_albergue") or [{"valor": None}])[0]["valor"],
        inmueble=inm,
        gastos_sector=_gastos(series, sup.CNAE_GASTOS[sector]),
        cuota_huff=float(mod["cuota_huff"]) if mod.get("cuota_huff") is not None else None,
        comp_efectiva_eb=float(mod["comp_efectiva_eb"]) if mod.get("comp_efectiva_eb") is not None else None,
        demanda_local_est=float(mod["demanda_local_est"]) if mod.get("demanda_local_est") is not None else None,
        factor_etapa=float(mod["factor_etapa"]) if mod.get("factor_etapa") is not None else None,
        completitud_osm=float(tr["completitud_osm"]) if tr.get("completitud_osm") is not None else None,
        es_fin_etapa=bool(tr.get("es_fin_etapa")),
        dist_fin_etapa_km=float(tr["dist_fin_etapa_km"]) if tr.get("dist_fin_etapa_km") is not None else None,
        contratos_inmueble=contratos,
        variacion_ruta_3a=_variacion_ruta(series, tr.get("ruta_principal")),
    )


def construir_incertidumbre(ctx: sup.Contexto, finales: list[sup.Supuesto]) -> Incertidumbre:
    """Deriva la dispersión real de cada variable a partir de las fuentes del punto y las ediciones del usuario."""
    fijas = frozenset(x.clave for x in finales if x.origen == "usuario")
    valores = {x.clave: x.valor for x in finales}
    inm = ctx.inmueble
    sig_alq = sigma_desde_iqr(inm.alquiler_p25, inm.alquiler_p75, inm.sustituto, ctx.contratos_inmueble) if inm else 0.24
    sig_comp = sigma_desde_iqr(inm.compra_p25, inm.compra_p75, inm.sustituto, ctx.contratos_inmueble) if inm else 0.22

    # Tendencia conservadora por ruta (mitad del CAGR 2023–2025, acotada a ±4 % para no extrapolar de más)
    deriva = 0.0
    sig_dem = 0.15
    if ctx.variacion_ruta_3a is not None and ctx.variacion_ruta_3a > -0.9:
        cagr = math.sqrt(1.0 + ctx.variacion_ruta_3a) - 1.0
        deriva = max(-0.04, min(0.04, 0.5 * cagr))
        sig_dem = min(0.24, 0.14 + 0.15 * abs(cagr))

    comp_osm = ctx.completitud_osm if ctx.completitud_osm is not None else 0.75
    sig_cap = 0.16 if ctx.sector is Sector.ALBERGUE else min(0.32, 0.14 + 0.16 * (1.0 - comp_osm))

    return Incertidumbre(
        sigma_demanda=sig_dem,
        deriva_demanda=deriva,
        sigma_captura=sig_cap,
        sigma_locales=0.22,
        sigma_ticket=0.08,
        sigma_coste_var=0.08,
        sigma_alquiler=sig_alq,
        sigma_compra=sig_comp,
        sigma_personal=0.06,
        sigma_otros_fijos=0.12,
        local_en_propiedad=int(valores.get("local_en_propiedad", 0)) == sup.COMPRA,
        compra_local_eur=float(valores.get("compra_local", 0.0)),
        claves_usuario=fijas,
    )


def contexto(con: Connection, tramo_id: int, sector: Sector) -> tuple[sup.Contexto, dict[str, Any]]:
    tr = repo.tramo(con, tramo_id)
    if tr is None:
        raise NoEncontrado(t("err.tramo", id=tramo_id))
    series = cache.obtener("series", con, repo.series)
    comp = {f["clave"]: f for f in repo.competencia(con, tramo_id)}
    ctx = construir_contexto(tr, comp, series, sector)
    referencia = {}
    cnae = sup.CNAE_REFERENCIA[sector]
    if cnae:
        referencia = {
            "cnae": cnae,
            "margen_ebe": series[f"margen_ebe_{cnae}"][0]["valor"],
            "personal_pct": series[f"personal_pct_{cnae}"][0]["valor"],
            "compras_pct": series[f"compras_pct_{cnae}"][0]["valor"],
            "fuente_id": "ine-eee", "periodo": "2024",
        }
    surv = []
    mun_ine = tr.get("municipio_ine")
    if mun_ine and len(mun_ine) >= 2:
        prov_cod, cnae_g = mun_ine[:2], sup.CNAE_GASTOS[sector]
        surv = cache.obtener(f"supervivencia:{prov_cod}:{cnae_g}", con, lambda c: repo.supervivencia(c, prov_cod, cnae_g))
    return ctx, {"tramo": tr, "competencia": comp, "referencia_sector": referencia, "supervivencia": surv}


def _resultado(r: Resultado) -> dict[str, Any]:
    return {
        "ventas": _r(r.ventas), "costes_variables": _r(r.costes_variables), "costes_personal": _r(r.costes_personal),
        "costes_fijos": _r(r.costes_fijos), "resultado": _r(r.resultado), "margen": _r(r.margen),
        "unidades_dia_abierto": _r(r.unidades_dia_abierto), "equilibrio_unidades_dia": _r(r.equilibrio_unidades_dia),
        "equilibrio_ocupacion": _r(r.equilibrio_ocupacion), "meses_recuperacion": r.meses_recuperacion,
        "pernoctan_pct_de_los_que_pasan": _r(r.pernoctan_pct_de_los_que_pasan),
        "limitado_por_demanda": r.limitado_por_demanda,
        "meses_limitados_capacidad": r.meses_limitados_capacidad,
        "ventas_mes": [round(x, -1) for x in r.ventas_mes],
        "resultado_mes": [round(x, -1) for x in r.resultado_mes],
        "unidades_mes": [round(x) for x in r.unidades_mes],
    }


def _rango_meses(valores: list[int | None]) -> list[int | None]:
    orden = sorted(valores, key=lambda m: float("inf") if m is None else m)
    return [orden[0], orden[-1]]


def avisos(ctx: sup.Contexto, base: Resultado, finales: list[sup.Supuesto]) -> list[str]:
    out = []
    origen = {x.clave: x.origen for x in finales}
    if ctx.peregrinos_anuales <= 0:
        out.append(t("aviso.sin_flujo"))
    if base.limitado_por_demanda:
        out.append(t("aviso.limitado"))
    if base.equilibrio_ocupacion is not None and base.equilibrio_ocupacion > 1:
        out.append(t("aviso.ni_lleno"))
    if base.pernoctan_pct_de_los_que_pasan and base.pernoctan_pct_de_los_que_pasan > 0.15:
        out.append(t("aviso.pernoctan", pct=pct(base.pernoctan_pct_de_los_que_pasan)))
    sin_tocar = [x.etiqueta for x in finales if x.origen == "supuesto"]
    if sin_tocar:
        out.append(t("aviso.por_defecto", lista=", ".join(sin_tocar).lower()))
    if origen.get("coste_empleado_mes") == "oficial":
        out.append(t("aviso.coste_parcial"))
    if (ctx.sector is not Sector.ALBERGUE and ctx.completitud_osm is not None
            and ctx.completitud_osm < 0.65 and ctx.competidores == 0):
        out.append(t("aviso.osm_parcial"))
    if base.meses_limitados_capacidad:
        valor_ = {x.clave: x.valor for x in finales}
        tope = float(valor_.get("empleados", 0)) * float(valor_.get("capacidad_persona_dia", 0))
        out.append(t("aviso.capacidad", meses=base.meses_limitados_capacidad, tope=cifra(round(tope))))
    valor = {x.clave: x.valor for x in finales}
    media = ctx.gastos_sector.get("arrendamientos_pct")
    alquiler = float(valor.get("alquiler_mes", 0))
    if media and alquiler > 0 and origen.get("alquiler_mes") == "modelo" and base.ventas > 0:
        peso = alquiler * 12 / base.ventas
        if peso < media / 2:
            out.append(t("aviso.alquiler_bajo", peso=pct(peso, 1), media=pct(media, 1),
                         ambito=t(f"gasto.ambito.{sup.CNAE_GASTOS[ctx.sector]}"),
                         referencia=eur(round(base.ventas * media / 12, -1))))
    return out


def _serializar_supervivencia(filas: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not filas:
        return None
    joven = next((f for f in filas if f["antiguedad"] == "jovenes_5_o_menos"), None)
    todas = next((f for f in filas if f["antiguedad"] == "todas"), None)
    ref = joven or todas
    if not ref:
        return None
    return {
        "provincia": ref["provincia"],
        "cnae": ref["cnae"],
        "cohorte": ref["cohorte"],
        "periodo": ref["periodo"],
        "jovenes_3t": joven["tasa_3t"] if joven else None,
        "todas_3t": todas["tasa_3t"] if todas else None,
        "fuente_id": ref["fuente_id"],
    }


def _leer_insumos(con: Connection, tramo_id: int, sector: Sector) -> tuple[sup.Contexto, dict[str, Any], list[dict[str, Any]], set[int]]:
    ctx, extra = contexto(con, tramo_id, sector)
    rutas = repo.tramo_rutas(con, tramo_id)
    tr = extra["tramo"]
    mod_all = tr.get("modelo_tramo") or {}
    mod = mod_all.get(repo.SECTOR_MODELO[sector.value]) or {}
    gemelos_ids = [int(g["tramo_id"]) for g in (mod.get("gemelos") or []) if "tramo_id" in g]
    fin_ids = repo.tramos_fin_etapa(con, gemelos_ids)
    return ctx, extra, rutas, fin_ids


def _calcular_respuesta(
    ctx: sup.Contexto,
    extra: dict[str, Any],
    rutas: list[dict[str, Any]],
    fin_ids: set[int],
    tramo_id: int,
    sector: Sector,
    cambios: dict[str, Any],
    escenarios: dict[str, AjusteEscenario] | None,
    variacion: float,
    incluir_recomendacion: bool,
) -> dict[str, Any]:
    supuestos, finales = sup.resolver(ctx, cambios)
    esc = escenarios or ESCENARIOS_POR_DEFECTO
    if set(esc) != {"pesimista", "base", "optimista"}:
        raise ValueError(t("err.escenarios"))
    resultados = {k: simular(supuestos, a) for k, a in esc.items()}
    base = resultados["base"]
    sens = sensibilidad(supuestos, variacion)

    # Motor probabilístico (Monte Carlo correlacionado) + optimizador favorable a la inversión personalizado
    inc = construir_incertidumbre(ctx, finales)
    sem = semilla_estable(tramo_id, sector.value, sorted((k, str(v)) for k, v in cambios.items()))
    muestras_2500 = generar_muestras(2500, sem)
    mc = simular_montecarlo(supuestos, inc, n=2500, semilla=sem, muestras=muestras_2500)
    rec = (
        optimizar_operacion(
            supuestos, inc, mc, semilla=sem, ctx=ctx, finales=finales,
            cambios_usuario=cambios, muestras_final=muestras_2500,
        )
        if incluir_recomendacion else None
    )

    tr = extra["tramo"]
    mod_all = tr.get("modelo_tramo") or {}
    mod = mod_all.get(repo.SECTOR_MODELO[sector.value]) or {}
    gemelos_raw = localizar(mod.get("gemelos") or [])
    gemelos = [{**g, "es_fin_etapa": int(g["tramo_id"]) in fin_ids} for g in gemelos_raw]

    return {
        "tramo": {"tramo_id": tramo_id, "lugar": tr["lugar"], "municipio": tr["municipio"],
                  "municipio_ine": tr["municipio_ine"], "provincia": tr["provincia"], "lon": tr["lon"], "lat": tr["lat"],
                  "flujo_asignado": tr["flujo_asignado"], "rutas": localizar(rutas),
                  "es_fin_etapa": bool(tr.get("es_fin_etapa")),
                  "dist_fin_etapa_km": tr.get("dist_fin_etapa_km"),
                  "completitud_osm": tr.get("completitud_osm"),
                  "peregrinos_dia_pico": _r(sup.pico_diario(tr["peregrinos_anuales"], ctx.reparto_mensual))},
        "sector": sector.value,
        "supuestos": [asdict(x) for x in finales],
        "escenarios": {k: asdict(a) for k, a in esc.items()},
        "resultados": {k: _resultado(r) for k, r in resultados.items()},
        "rango_resultado": [_r(min(r.resultado for r in resultados.values())), _r(max(r.resultado for r in resultados.values()))],
        "rango_recuperacion_meses": _rango_meses([r.meses_recuperacion for r in resultados.values()]),
        "sensibilidad": {"variacion": variacion, "variables": [
            {"variable": s.variable, "etiqueta": s.etiqueta, "resultado_bajo": _r(s.resultado_bajo),
             "resultado_alto": _r(s.resultado_alto), "amplitud": _r(s.amplitud)} for s in sens]},
        "probabilistico": {
            "n_simulaciones": mc.n_simulaciones,
            "probabilidad_rentable": mc.probabilidad_rentable,
            "probabilidad_recuperacion_5a": mc.probabilidad_recuperacion_5a,
            "percentiles_resultado": {k: _r(v) for k, v in mc.percentiles_resultado.items()},
            "percentiles_ventas": {k: _r(v) for k, v in mc.percentiles_ventas.items()},
            "cvar_5_resultado": _r(mc.cvar_5_resultado),
            "colchon_caja_p50": _r(mc.colchon_caja_p50),
            "colchon_caja_p95": _r(mc.colchon_caja_p95),
            "meses_recuperacion": {
                "p10": mc.meses_recuperacion_p10, "p50": mc.meses_recuperacion_p50, "p90": mc.meses_recuperacion_p90,
            },
            "resultado_mes_p10": [round(x, -1) for x in mc.percentiles_mes_p10],
            "resultado_mes_p50": [round(x, -1) for x in mc.percentiles_mes_p50],
            "resultado_mes_p90": [round(x, -1) for x in mc.percentiles_mes_p90],
            "sensibilidad_global": [asdict(g) for g in mc.sensibilidad_global],
            "variables_fijadas": list(mc.variables_fijadas),
        },
        "recomendacion": None if rec is None else {
            "hay_mejora": rec.hay_mejora,
            "calendario_id": rec.calendario_id,
            "meses_abiertos": list(rec.meses_abiertos),
            "empleados_base": rec.empleados_base,
            "empleados_temporada_alta": rec.empleados_temporada_alta,
            "usa_refuerzo": rec.usa_refuerzo,
            "palancas": list(rec.palancas),
            "resultado_p50_actual": _r(rec.resultado_p50_actual),
            "resultado_p50_recomendado": _r(rec.resultado_p50_recomendado),
            "mejora_eur": _r(rec.mejora_eur),
            "probabilidad_actual": rec.probabilidad_actual,
            "probabilidad_recomendada": rec.probabilidad_recomendada,
            "meses_recuperacion_actual": rec.meses_recuperacion_actual,
            "meses_recuperacion_recomendado": rec.meses_recuperacion_recomendado,
            "inversion_actual": _r(rec.inversion_actual),
            "inversion_recomendada": _r(rec.inversion_recomendada),
            "colchon_actual": _r(rec.colchon_actual),
            "colchon_recomendado": _r(rec.colchon_recomendado),
            "ahorro_colchon_eur": _r(rec.ahorro_colchon_eur),
            "cambios_aplicables": rec.cambios_aplicables,
        },
        "modelo_punto": {
            "indice": mod.get("indice"),
            "prob_apertura": mod.get("prob_apertura"),
            "cuota_huff": mod.get("cuota_huff"),
            "comp_efectiva_eb": mod.get("comp_efectiva_eb"),
            "demanda_local_est": mod.get("demanda_local_est"),
            "factor_etapa": mod.get("factor_etapa"),
            "factores": mod.get("factores") or [],
            "gemelos": gemelos,
        },
        "supervivencia_sector": _serializar_supervivencia(extra["supervivencia"]),
        "competencia": {"a_1km": ctx.competidores, "plazas_albergue_1km": ctx.plazas_albergue_1km},
        "referencia_sector": extra["referencia_sector"],
        "avisos": avisos(ctx, base, finales),
        "aviso_legal": t("aviso.legal"),
    }


def analizar(con: Connection, tramo_id: int, sector: Sector, cambios: dict[str, Any],
             escenarios: dict[str, AjusteEscenario] | None = None, variacion: float = 0.2,
             *, incluir_recomendacion: bool = True) -> dict[str, Any]:
    ctx, extra, rutas, fin_ids = _leer_insumos(con, tramo_id, sector)
    return _calcular_respuesta(ctx, extra, rutas, fin_ids, tramo_id, sector, cambios, escenarios, variacion, incluir_recomendacion)


def analizar_desde_pool(pool: ConnectionPool, tramo_id: int, sector: Sector, cambios: dict[str, Any],
                        escenarios: dict[str, AjusteEscenario] | None = None, variacion: float = 0.2,
                        *, incluir_recomendacion: bool = True) -> dict[str, Any]:
    """Lee de PostGIS y devuelve la conexión al pool antes de ejecutar Monte Carlo y el optimizador."""
    with pool.connection() as con:
        ctx, extra, rutas, fin_ids = _leer_insumos(con, tramo_id, sector)
    return _calcular_respuesta(ctx, extra, rutas, fin_ids, tramo_id, sector, cambios, escenarios, variacion, incluir_recomendacion)
