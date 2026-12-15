"""Caso de uso: «¿es viable abrir el negocio X en el punto Y?».

Lee el contexto del punto (repositorio), resuelve los supuestos con su origen (dominio) y ejecuta el motor de
viabilidad en tres escenarios con su sensibilidad. Las cifras de salida se redondean a dos cifras significativas:
son estimaciones y no merecen más precisión.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from psycopg import Connection

from app.dominio import supuestos as sup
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


class NoEncontrado(LookupError):
    pass


def _r(x: float | None, cifras: int = 2) -> float | None:
    return None if x is None else redondeo_significativo(x, cifras)


def _inmueble(tr: dict[str, Any]) -> sup.Inmueble | None:
    p = tr.get("precio_inmueble")
    if not p:
        return None
    return sup.Inmueble(municipio=tr["municipio"], **{k: (bool(v) if k == "sustituto" else float(v)) for k, v in p.items()})


def _gastos(series: dict[str, list[dict[str, Any]]], cnae: str) -> dict[str, float]:
    claves = ("consumos_pct", "arrendamientos_pct", "serv_ext_sin_alquiler_pct")
    return {k: series[f"{k}_{cnae}"][0]["valor"] for k in claves if series.get(f"{k}_{cnae}")}


def construir_contexto(tr: dict[str, Any], comp: dict[str, dict[str, Any]], series: dict[str, list[dict[str, Any]]],
                       sector: Sector) -> sup.Contexto:
    """Contexto del simulador a partir de lo ya leído: un punto (`tr`), su competencia por clave y las series."""
    reparto = sup.reparto_desde_conteos([f["valor"] for f in series["compostelas_mes_2025"]])
    ocup = sup.ocupacion_media_por_mes([(f["periodo"], f["valor"]) for f in series["ocupacion_albergues_galicia"]])
    etcl = series[sup.SERIE_ETCL[sector]][-4:]          # media de los cuatro últimos trimestres publicados
    if not etcl:
        raise LookupError(t("err.serie", serie=sup.SERIE_ETCL[sector]))
    coste_laboral = sum(f["valor"] for f in etcl) / len(etcl)
    clave = "alojamiento:albergue" if sector is Sector.ALBERGUE else sector.value
    c = comp.get(clave, {})
    albergues = comp.get("alojamiento:albergue", {})
    return sup.Contexto(
        sector=sector,
        peregrinos_anuales=float(tr["peregrinos_anuales"]),
        reparto_mensual=reparto,
        ocupacion_albergues=ocup,
        coste_laboral_mes=coste_laboral,
        competidores=int(c.get("a_1km", 0)),
        plazas_albergue_1km=int(albergues.get("plazas_1km", 0)),
        plazas_albergue_5km=int(albergues.get("plazas_5km", 0)),
        peregrinos_por_plaza_galicia=(series.get("peregrinos_por_plaza_albergue") or [{"valor": None}])[0]["valor"],
        inmueble=_inmueble(tr),
        gastos_sector=_gastos(series, sup.CNAE_GASTOS[sector]),
    )


def contexto(con: Connection, tramo_id: int, sector: Sector) -> tuple[sup.Contexto, dict[str, Any]]:
    tr = repo.tramo(con, tramo_id)
    if tr is None:
        raise NoEncontrado(t("err.tramo", id=tramo_id))
    series = repo.series(con)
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
    return ctx, {"tramo": tr, "competencia": comp, "referencia_sector": referencia}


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
    """Del plazo más corto al más largo; None (no se recupera en 10 años) es el más largo."""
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
    if base.meses_limitados_capacidad:
        valor_ = {x.clave: x.valor for x in finales}
        tope = float(valor_.get("empleados", 0)) * float(valor_.get("capacidad_persona_dia", 0))
        out.append(t("aviso.capacidad", meses=base.meses_limitados_capacidad, tope=cifra(round(tope))))
        # El alquiler estimado sale de la vivienda: si pesa mucho menos sobre las ventas que la media del sector, avisa
    valor = {x.clave: x.valor for x in finales}
    media = ctx.gastos_sector.get("arrendamientos_pct")
    alquiler = float(valor.get("alquiler_mes", 0))
    if media and alquiler > 0 and origen.get("alquiler_mes") == "modelo" and base.ventas > 0:
        peso = alquiler * 12 / base.ventas        # el alquiler se paga los doce meses
        if peso < media / 2:
            out.append(t("aviso.alquiler_bajo", peso=pct(peso, 1), media=pct(media, 1),
                         ambito=t(f"gasto.ambito.{sup.CNAE_GASTOS[ctx.sector]}"),
                         referencia=eur(round(base.ventas * media / 12, -1))))
    return out


def analizar(con: Connection, tramo_id: int, sector: Sector, cambios: dict[str, Any],
             escenarios: dict[str, AjusteEscenario] | None = None, variacion: float = 0.2) -> dict[str, Any]:
    ctx, extra = contexto(con, tramo_id, sector)
    supuestos, finales = sup.resolver(ctx, cambios)
    esc = escenarios or ESCENARIOS_POR_DEFECTO
    if set(esc) != {"pesimista", "base", "optimista"}:
        raise ValueError(t("err.escenarios"))
    resultados = {k: simular(supuestos, a) for k, a in esc.items()}
    base = resultados["base"]
    sens = sensibilidad(supuestos, variacion)
    rutas = repo.tramo_rutas(con, tramo_id)
    tr = extra["tramo"]
    return {
        "tramo": {"tramo_id": tramo_id, "lugar": tr["lugar"], "municipio": tr["municipio"],
                  "municipio_ine": tr["municipio_ine"], "provincia": tr["provincia"], "lon": tr["lon"], "lat": tr["lat"],
                  "flujo_asignado": tr["flujo_asignado"], "rutas": localizar(rutas),
                  "peregrinos_dia_pico": _r(sup.pico_diario(tr["peregrinos_anuales"], ctx.reparto_mensual))},
        "sector": sector.value,
        "supuestos": [asdict(x) for x in finales],
        "escenarios": {k: asdict(a) for k, a in esc.items()},
        "resultados": {k: _resultado(r) for k, r in resultados.items()},
        # los escenarios son editables: el rango va siempre del peor al mejor, se llame como se llame cada uno
        "rango_resultado": [_r(min(r.resultado for r in resultados.values())), _r(max(r.resultado for r in resultados.values()))],
        "rango_recuperacion_meses": _rango_meses([r.meses_recuperacion for r in resultados.values()]),
        "sensibilidad": {"variacion": variacion, "variables": [
            {"variable": s.variable, "etiqueta": s.etiqueta, "resultado_bajo": _r(s.resultado_bajo),
             "resultado_alto": _r(s.resultado_alto), "amplitud": _r(s.amplitud)} for s in sens]},
        "competencia": {"a_1km": ctx.competidores, "plazas_albergue_1km": ctx.plazas_albergue_1km},
        "referencia_sector": extra["referencia_sector"],
        "avisos": avisos(ctx, base, finales),
        "aviso_legal": t("aviso.legal"),
    }
