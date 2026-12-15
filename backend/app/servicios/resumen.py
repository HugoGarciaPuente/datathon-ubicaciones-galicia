"""Resumen para la portada: los mejores lugares de cada sector y la evolución y estacionalidad de la afluencia.

El ranking simula, con los supuestos de partida y el escenario base, cada punto del Camino con peregrinos asignados
y se queda con el mejor punto de cada concello y camino (un concello no aparece diez veces por tener diez puntos de
500 m; sin filtro de camino, solo con el mejor de los suyos). A igual
resultado, gana el punto con mayor índice de oportunidad del modelo (donde suelen abrirse negocios así).
Se calcula una vez por carga de datos y se guarda en memoria: las cifras solo cambian al recargar la base de datos.
"""
from __future__ import annotations

import threading
from typing import Any

from psycopg import Connection

from app.dominio import supuestos as sup
from app.dominio.montecarlo import semilla_estable, simular_montecarlo
from app.dominio.viabilidad import Sector, simular
from app.repositorios import camino as repo
from app.servicios.analisis import _r, construir_contexto, construir_incertidumbre

ANIOS = ("2023", "2024", "2025")
MESES_TEMPORADA = 4      # los meses de más paso que forman la «temporada alta»

_cache: dict[tuple[str, str], list[dict[str, Any]]] = {}
_cerrojo = threading.Lock()


def _variacion(series: dict[str, list[dict[str, Any]]], ruta_id: str) -> float | None:
    s = {f["periodo"]: f["valor"] for f in series.get(f"compostelas_ruta_{ruta_id}", [])}
    if s.get(ANIOS[0]) and s.get(ANIOS[-1]):
        return s[ANIOS[-1]] / s[ANIOS[0]] - 1
    return None


def _calcular(con: Connection, sector: Sector) -> list[dict[str, Any]]:
    series = repo.series(con)
    comp: dict[int, dict[str, dict[str, Any]]] = {}
    for f in repo.competencia_todos(con):
        comp.setdefault(f["tramo_id"], {})[f["clave"]] = f
    mejores: dict[tuple[str, str], dict[str, Any]] = {}
    for tr in repo.tramos_con_flujo(con):
        ctx = construir_contexto(tr, comp.get(tr["tramo_id"], {}), series, sector)
        s, finales = sup.resolver(ctx, {})
        r = simular(s)
        inc = construir_incertidumbre(ctx, finales)
        mc = simular_montecarlo(s, inc, n=400, semilla=semilla_estable(tr["tramo_id"], sector.value))
        lugar = tr["lugar"] or tr["municipio"] or ""
        clave = (tr["municipio"] or lugar, tr["ruta_principal"])
        indice = float((tr["indice"] or {}).get(repo.SECTOR_MODELO[sector.value], 0) or 0)
        # Orden por resultado base (Huff + Empirical Bayes + demanda local ML); a igualdad, prob. Monte Carlo e índice ML
        res_base = _r(r.resultado) or 0.0
        p50_red = _r(mc.percentiles_resultado["p50"]) or 0.0
        orden = (res_base, round(mc.probabilidad_rentable * 100), indice)
        actual = mejores.get(clave)
        if actual is not None and actual["orden"] >= orden:
            continue
        v = {x.clave: x.valor for x in finales}
        mejores[clave] = {
            "tramo_id": tr["tramo_id"], "lugar": lugar, "municipio": tr["municipio"], "provincia": tr["provincia"],
            "ruta_id": tr["ruta_principal"], "ruta": tr["ruta_nombre"], "km_santiago": tr["km_santiago"],
            "lon": tr["lon"], "lat": tr["lat"],
            "peregrinos": _r(tr["peregrinos_anuales"]), "variacion_ruta": _variacion(series, tr["ruta_principal"]),
            "competidores_1km": ctx.competidores, "plazas_albergue_5km": ctx.plazas_albergue_5km,
            "orden": orden, "indice": round(indice), "resultado": res_base, "ventas": _r(r.ventas),
            "resultado_p50": p50_red,
            "resultado_p10": _r(mc.percentiles_resultado["p10"]),
            "resultado_p90": _r(mc.percentiles_resultado["p90"]),
            "probabilidad_rentable": mc.probabilidad_rentable,
            "colchon_caja_p95": _r(mc.colchon_caja_p95),
            "es_fin_etapa": bool(tr.get("es_fin_etapa")),
            "meses_recuperacion": r.meses_recuperacion,
            "resultado_mes": [round(x, -1) for x in r.resultado_mes],
            "meses_cubren": sum(1 for x, a in zip(r.resultado_mes, s.meses_abiertos, strict=True) if a and x > 0),
            "ventas_mes": [round(x, -1) for x in r.ventas_mes],
            "meses_abiertos": list(s.meses_abiertos),
            "factor_ocupacion": v.get("factor_ocupacion"),
            "limitado_capacidad": r.meses_limitados_capacidad > 0,
        }
    filas = sorted(mejores.values(), key=lambda f: f["orden"], reverse=True)
    for f in filas:
        del f["orden"]
    return filas


def ranking(con: Connection, sector: Sector) -> list[dict[str, Any]]:
    clave = (sector.value, repo.fecha_carga(con))
    with _cerrojo:
        if clave not in _cache:
            _cache[clave] = _calcular(con, sector)
        return _cache[clave]


def afluencia(con: Connection) -> dict[str, Any]:
    """Compostelas por camino y año, total por mes de cada año y lo que eso dice de la temporada."""
    series = repo.series(con)
    rutas = []
    for r in repo.rutas(con):
        s = {f["periodo"]: f["valor"] for f in series.get(f"compostelas_ruta_{r['ruta_id']}", [])}
        if not s:
            continue
        rutas.append({"ruta_id": r["ruta_id"], "nombre": r["nombre"], "color": r["color"],
                      "anios": {a: s.get(a) for a in ANIOS}, "variacion": _variacion(series, r["ruta_id"])})
    meses = {a: [f["valor"] for f in series.get(f"compostelas_mes_{a}", [])] for a in ANIOS}
    # el total oficial es la suma de los meses (todos los caminos); la de los caminos del mapa es algo menor
    total = {a: sum(meses[a]) for a in ANIOS}
    total_rutas = {a: sum(r["anios"][a] or 0 for r in rutas) for a in ANIOS}
    ult = meses[ANIOS[-1]]
    suma = sum(ult)
    orden = sorted(range(12), key=lambda m: -ult[m])
    return {
        "anios": list(ANIOS), "total": total, "variacion_total": total[ANIOS[-1]] / total[ANIOS[0]] - 1,
        "total_rutas": total_rutas, "variacion_rutas": total_rutas[ANIOS[-1]] / total_rutas[ANIOS[0]] - 1,
        "rutas": sorted(rutas, key=lambda r: -(r["anios"][ANIOS[-1]] or 0)),
        "meses": meses,
        "estacionalidad": {
            "mes_pico": orden[0] + 1, "mes_valle": orden[-1] + 1,
            "pico_sobre_valle": ult[orden[0]] / ult[orden[-1]] if ult[orden[-1]] else None,
            "cuota_temporada": sum(ult[m] for m in orden[:MESES_TEMPORADA]) / suma,
            "meses_temporada": sorted(m + 1 for m in orden[:MESES_TEMPORADA]),
            "cuota_nov_feb": sum(ult[m] for m in (10, 11, 0, 1)) / suma,
        },
        "fuente_id": "oficina-peregrino",
    }
