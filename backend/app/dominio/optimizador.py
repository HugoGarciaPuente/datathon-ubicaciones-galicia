"""Optimizador estacional prescriptivo para un punto del Camino.

Evalúa calendarios de apertura realistas (todo el año, mar–oct, abr–oct, may–sep) y dimensionamiento de plantilla
(media optimizada o equipo base con refuerzo en temporada alta may–oct) mediante el motor probabilístico, eligiendo
la opción que maximiza el resultado ajustado a riesgo sin recomendar mejoras triviales.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

from app.dominio.montecarlo import Incertidumbre, ResultadoProbabilistico, simular_montecarlo
from app.dominio.supuestos import DEFECTOS, EMPLEADOS_MAX, demanda_media_dia, equipo_para
from app.dominio.viabilidad import DIAS_MES, Sector, Supuestos

CALENDARIOS: tuple[tuple[str, tuple[bool, ...]], ...] = (
    ("todo_el_anio", (True,) * 12),
    ("marzo_octubre", (False, False, True, True, True, True, True, True, True, True, False, False)),
    ("abril_octubre", (False, False, False, True, True, True, True, True, True, True, False, False)),
    ("mayo_septiembre", (False, False, False, False, True, True, True, True, True, False, False, False)),
)
TEMPORADA_ALTA = (False, False, False, False, True, True, True, True, True, True, False, False)  # may–oct


@dataclass(frozen=True)
class RecomendacionOperativa:
    hay_mejora: bool
    calendario_id: str
    meses_abiertos: tuple[bool, ...]
    empleados_base: float
    empleados_temporada_alta: float | None
    usa_refuerzo: bool
    resultado_p50_actual: float
    resultado_p50_recomendado: float
    mejora_eur: float
    probabilidad_actual: float
    probabilidad_recomendada: float
    ahorro_colchon_eur: float
    cambios_aplicables: dict[str, Any]


def _utilidad(r: ResultadoProbabilistico) -> float:
    """Objetivo ajustado a riesgo: mediana del EBITDA penalizando pérdidas en cola (P10 negativo)."""
    riesgo_cola = max(0.0, -r.percentiles_resultado["p10"])
    return r.percentiles_resultado["p50"] - 0.25 * riesgo_cola


def _plantilla_temporada(s: Supuestos, abiertos: tuple[bool, ...]) -> tuple[float, float, tuple[float, ...]]:
    """Equipo mínimo en temporada baja y dimensionado al día medio de temporada alta (may–oct)."""
    d = DEFECTOS[s.sector]
    min_emp = d.empleados
    dias_baja = sum(DIAS_MES[m] for m in range(12) if abiertos[m] and not TEMPORADA_ALTA[m])
    dias_alta = sum(DIAS_MES[m] for m in range(12) if abiertos[m] and TEMPORADA_ALTA[m])
    if dias_alta <= 0:
        return s.empleados, s.empleados, (s.empleados,) * 12
    pasan_alta = s.peregrinos_anuales * sum(s.reparto_mensual[m] for m in range(12) if abiertos[m] and TEMPORADA_ALTA[m])
    dem_alta = pasan_alta / dias_alta * s.captura_pct + s.clientes_locales_dia
    emp_alta = equipo_para(dem_alta, s.capacidad_persona_dia, min_emp)
    if dias_baja > 0:
        pasan_baja = s.peregrinos_anuales * sum(s.reparto_mensual[m] for m in range(12) if abiertos[m] and not TEMPORADA_ALTA[m])
        dem_baja = pasan_baja / dias_baja * s.captura_pct + s.clientes_locales_dia
        emp_baja = equipo_para(dem_baja, s.capacidad_persona_dia, min_emp)
    else:
        emp_baja = emp_alta
    emp_mes = tuple(emp_alta if TEMPORADA_ALTA[m] else emp_baja for m in range(12))
    return emp_baja, emp_alta, emp_mes


def optimizar_operacion(
    s: Supuestos,
    inc: Incertidumbre,
    actual: ResultadoProbabilistico,
    semilla: int = 42,
) -> RecomendacionOperativa:
    """Busca si otro calendario de apertura o ajuste de plantilla mejora claramente la viabilidad del punto."""
    u_actual = _utilidad(actual)
    mejor_u = u_actual
    mejor: dict[str, Any] | None = None
    d = DEFECTOS[s.sector]

    candidatos: list[tuple[str, tuple[bool, ...], float, float | None, tuple[float, ...] | None]] = []
    for cal_id, meses in CALENDARIOS:
        if s.sector is Sector.ALBERGUE:
            candidatos.append((cal_id, meses, s.empleados, None, None))
        else:
            # 1) Plantilla uniforme ajustada al día medio de esos meses abiertos
            dem = demanda_media_dia(s.peregrinos_anuales, s.reparto_mensual, meses, s.captura_pct, s.clientes_locales_dia)
            emp_opt = equipo_para(dem, s.capacidad_persona_dia, d.empleados)
            candidatos.append((cal_id, meses, emp_opt, None, None))
            # 2) Plantilla con refuerzo en may–oct (si hay meses fuera de temporada alta y difieren)
            emp_baja, emp_alta, emp_mes = _plantilla_temporada(s, meses)
            if emp_alta > emp_baja + 0.25 and emp_alta <= EMPLEADOS_MAX:
                candidatos.append((cal_id, meses, emp_baja, emp_alta, emp_mes))

    for cal_id, meses, emp_base, emp_alta, emp_mes in candidatos:
        # Omitir la configuración idéntica a la actual
        if meses == s.meses_abiertos and emp_mes is None and math.isclose(emp_base, s.empleados, abs_tol=0.1):
            continue
        s_cand = replace(s, meses_abiertos=meses, empleados=emp_base)
        r_cand = simular_montecarlo(s_cand, inc, n=600, semilla=semilla, empleados_mes=emp_mes)
        u_cand = _utilidad(r_cand)
        if u_cand > mejor_u:
            mejor_u = u_cand
            mejor = {"cal_id": cal_id, "meses": meses, "emp_base": emp_base, "emp_alta": emp_alta,
                     "emp_mes": emp_mes, "res": r_cand}

    # Reevaluar con la misma precisión (n=actual.n_simulaciones) y exigir mejora material (≥ 1.500 € o ≥ 5 pp)
    if mejor is not None:
        s_best = replace(s, meses_abiertos=mejor["meses"], empleados=mejor["emp_base"])
        r_best = simular_montecarlo(s_best, inc, n=actual.n_simulaciones, semilla=semilla, empleados_mes=mejor["emp_mes"])
        mejora_eur = r_best.percentiles_resultado["p50"] - actual.percentiles_resultado["p50"]
        mejora_prob = r_best.probabilidad_rentable - actual.probabilidad_rentable
        ahorro_colchon = max(0.0, actual.colchon_caja_p95 - r_best.colchon_caja_p95)
        if mejora_eur >= 1500.0 or (mejora_eur >= 500.0 and mejora_prob >= 0.05):
            # Cambios aplicables directamente al simulador (si hay refuerzo, media ponderada en meses abiertos)
            cambios: dict[str, Any] = {}
            if mejor["meses"] != s.meses_abiertos:
                cambios["meses_abiertos"] = list(mejor["meses"])
            if mejor["emp_mes"] is not None:
                ab = [e for e, a in zip(mejor["emp_mes"], mejor["meses"], strict=True) if a]
                emp_eq = round(2 * (sum(ab) / len(ab))) / 2
                if not math.isclose(emp_eq, s.empleados, abs_tol=0.1):
                    cambios["empleados"] = emp_eq
            elif not math.isclose(mejor["emp_base"], s.empleados, abs_tol=0.1):
                cambios["empleados"] = mejor["emp_base"]
            return RecomendacionOperativa(
                hay_mejora=True,
                calendario_id=mejor["cal_id"],
                meses_abiertos=mejor["meses"],
                empleados_base=mejor["emp_base"],
                empleados_temporada_alta=mejor["emp_alta"],
                usa_refuerzo=mejor["emp_alta"] is not None,
                resultado_p50_actual=actual.percentiles_resultado["p50"],
                resultado_p50_recomendado=r_best.percentiles_resultado["p50"],
                mejora_eur=mejora_eur,
                probabilidad_actual=actual.probabilidad_rentable,
                probabilidad_recomendada=r_best.probabilidad_rentable,
                ahorro_colchon_eur=ahorro_colchon,
                cambios_aplicables=cambios,
            )

    return RecomendacionOperativa(
        hay_mejora=False,
        calendario_id="actual",
        meses_abiertos=s.meses_abiertos,
        empleados_base=s.empleados,
        empleados_temporada_alta=None,
        usa_refuerzo=False,
        resultado_p50_actual=actual.percentiles_resultado["p50"],
        resultado_p50_recomendado=actual.percentiles_resultado["p50"],
        mejora_eur=0.0,
        probabilidad_actual=actual.probabilidad_rentable,
        probabilidad_recomendada=actual.probabilidad_rentable,
        ahorro_colchon_eur=0.0,
        cambios_aplicables={},
    )
