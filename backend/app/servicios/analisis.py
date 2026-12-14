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
from app.repositorios import camino as repo


class NoEncontrado(LookupError):
    pass


def _r(x: float | None, cifras: int = 2) -> float | None:
    return None if x is None else redondeo_significativo(x, cifras)


def contexto(con: Connection, tramo_id: int, sector: Sector) -> tuple[sup.Contexto, dict[str, Any]]:
    t = repo.tramo(con, tramo_id)
    if t is None:
        raise NoEncontrado(f"no existe el tramo {tramo_id}")
    series = repo.series(con)
    reparto = sup.reparto_desde_conteos([f["valor"] for f in series["compostelas_mes_2025"]])
    ocup = sup.ocupacion_media_por_mes([(f["periodo"], f["valor"]) for f in series["ocupacion_albergues_galicia"]])
    etcl = series[sup.SERIE_ETCL[sector]][-4:]          # media de los cuatro últimos trimestres publicados
    if not etcl:
        raise LookupError(f"falta la serie de coste laboral {sup.SERIE_ETCL[sector]}: recarga los datos")
    coste_laboral = sum(f["valor"] for f in etcl) / len(etcl)
    comp = {f["clave"]: f for f in repo.competencia(con, tramo_id)}
    clave = "alojamiento:albergue" if sector is Sector.ALBERGUE else sector.value
    c = comp.get(clave, {})
    ctx = sup.Contexto(
        sector=sector,
        peregrinos_anuales=float(t["peregrinos_anuales"]),
        reparto_mensual=reparto,
        ocupacion_albergues=ocup,
        coste_laboral_mes=coste_laboral,
        competidores_300m=int(c.get("a_300m", 0)),
        plazas_albergue_1km=int(comp.get("alojamiento:albergue", {}).get("plazas_1km", 0)),
    )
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
    return ctx, {"tramo": t, "competencia": comp, "referencia_sector": referencia, "periodo_etcl":
                 f"{etcl[0]['periodo']} a {etcl[-1]['periodo']}"}


def _resultado(r: Resultado) -> dict[str, Any]:
    return {
        "ventas": _r(r.ventas), "costes_variables": _r(r.costes_variables), "costes_personal": _r(r.costes_personal),
        "costes_fijos": _r(r.costes_fijos), "resultado": _r(r.resultado), "margen": _r(r.margen),
        "unidades_dia_abierto": _r(r.unidades_dia_abierto), "equilibrio_unidades_dia": _r(r.equilibrio_unidades_dia),
        "equilibrio_ocupacion": _r(r.equilibrio_ocupacion), "meses_recuperacion": r.meses_recuperacion,
        "pernoctan_pct_de_los_que_pasan": _r(r.pernoctan_pct_de_los_que_pasan),
        "limitado_por_demanda": r.limitado_por_demanda,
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
        out.append("Este tramo es una variante sin flujo de peregrinos asignado: la demanda peregrina es cero en el modelo, "
                   "no necesariamente en la realidad.")
    if base.limitado_por_demanda:
        out.append("En algún mes la ocupación supuesta necesitaría más peregrinos de los que pasan: se ha limitado.")
    if base.equilibrio_ocupacion is not None and base.equilibrio_ocupacion > 1:
        out.append("Ni con el albergue lleno todos los meses abiertos se cubrirían los costes: revisa precio, plazas o costes.")
    if base.pernoctan_pct_de_los_que_pasan and base.pernoctan_pct_de_los_que_pasan > 0.15:
        out.append(f"El albergue alojaría al {base.pernoctan_pct_de_los_que_pasan:.0%} de los peregrinos que pasan. "
                   "Fuera de un final de etapa es mucho.")
    sin_tocar = [x.etiqueta for x in finales if x.origen == "supuesto"]
    if sin_tocar:
        out.append("Siguen con el valor por defecto: " + ", ".join(sin_tocar).lower() + ". Sustitúyelos por los de tu proyecto.")
    if origen.get("coste_empleado_mes") == "oficial":
        out.append("El coste por persona es la media nacional del sector e incluye tiempo parcial: a jornada completa "
                   "suele ser mayor.")
    return out


def analizar(con: Connection, tramo_id: int, sector: Sector, cambios: dict[str, Any],
             escenarios: dict[str, AjusteEscenario] | None = None, variacion: float = 0.2) -> dict[str, Any]:
    ctx, extra = contexto(con, tramo_id, sector)
    supuestos, finales = sup.resolver(ctx, cambios)
    esc = escenarios or ESCENARIOS_POR_DEFECTO
    if set(esc) != {"pesimista", "base", "optimista"}:
        raise ValueError("los escenarios deben ser pesimista, base y optimista")
    resultados = {k: simular(supuestos, a) for k, a in esc.items()}
    base = resultados["base"]
    sens = sensibilidad(supuestos, variacion)
    rutas = repo.tramo_rutas(con, tramo_id)
    t = extra["tramo"]
    return {
        "tramo": {"tramo_id": tramo_id, "lugar": t["lugar"], "municipio": t["municipio"], "municipio_ine": t["municipio_ine"],
                  "provincia": t["provincia"], "lon": t["lon"], "lat": t["lat"], "flujo_asignado": t["flujo_asignado"],
                  "rutas": rutas,
                  "peregrinos_dia_pico": _r(sup.pico_diario(t["peregrinos_anuales"], ctx.reparto_mensual))},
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
        "competencia": {"a_300m": ctx.competidores_300m, "plazas_albergue_1km": ctx.plazas_albergue_1km},
        "referencia_sector": extra["referencia_sector"],
        "avisos": avisos(ctx, base, finales),
        "aviso_legal": "Simulación orientativa con datos públicos y supuestos editables. No es asesoramiento financiero "
                       "ni sustituye un plan de negocio.",
    }
