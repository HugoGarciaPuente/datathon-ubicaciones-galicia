"""Optimizador prescriptivo favorable a la inversión, personalizado para cada punto del Camino.

Analiza los cuellos de botella concretos del punto y evalúa palancas realistas y acotadas:
- Calendario estacional óptimo (todo el año, mar–oct, abr–oct, may–sep).
- Ajuste de plantilla (equipo óptimo para los meses abiertos, refuerzo en may–oct o formato familiar).
- Formato del local / plazas (local más compacto con menor alquiler e inversión inicial; en albergues,
  escala en finales de etapa o formato familiar).
- Posicionamiento de valor realista (p. ej. albergue con servicios a 19 € respaldado por el estudio de CyL
  19,75–22,02 €, o ticket moderadamente superior con desayuno/menú/producto local en hostelería/tienda).
- Alquiler frente a compra cuando la compra lastra la recuperación de la inversión.

Devuelve un escenario concreto más favorable a la inversión y los cambios exactos aplicables en 1 clic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

from app.dominio.montecarlo import Incertidumbre, ResultadoProbabilistico, generar_muestras, simular_montecarlo
from app.dominio.supuestos import (
    COMPRA,
    DEFECTOS,
    EMPLEADOS_MAX,
    M2_POR_PLAZA,
    Contexto,
    Supuesto,
    demanda_media_dia,
    equipo_para,
    resolver,
)
from app.dominio.viabilidad import DIAS_MES, Sector, Supuestos

CALENDARIOS: tuple[tuple[str, tuple[bool, ...]], ...] = (
    ("todo_el_anio", (True,) * 12),
    ("marzo_octubre", (False, False, True, True, True, True, True, True, True, True, False, False)),
    ("abril_octubre", (False, False, False, True, True, True, True, True, True, True, False, False)),
    ("mayo_septiembre", (False, False, False, False, True, True, True, True, True, False, False, False)),
)
TEMPORADA_ALTA = (False, False, False, False, True, True, True, True, True, True, False, False)  # may–oct

# Posicionamiento de valor realista por sector (anclado en referencias publicadas del proyecto)
TICKET_VALOR: dict[Sector, float] = {
    Sector.ALBERGUE: 19.0,       # ref-albergues-cyl: 19,75–22,02 € con servicios (desayuno/lavandería/privadas)
    Sector.BAR: 7.0,             # desayunos/bocadillos para peregrinos (+1 € sobre 6 €)
    Sector.RESTAURANTE: 18.0,    # menú del peregrino completo / cena (+3 € sobre 15 €)
    Sector.TIENDA: 10.5,         # avituallamiento + producto local (+1,5 € sobre 9 €)
}


@dataclass(frozen=True)
class RecomendacionOperativa:
    hay_mejora: bool
    calendario_id: str
    meses_abiertos: tuple[bool, ...]
    empleados_base: float
    empleados_temporada_alta: float | None
    usa_refuerzo: bool
    palancas: tuple[str, ...]
    resultado_p50_actual: float
    resultado_p50_recomendado: float
    mejora_eur: float
    probabilidad_actual: float
    probabilidad_recomendada: float
    meses_recuperacion_actual: int | None
    meses_recuperacion_recomendado: int | None
    inversion_actual: float
    inversion_recomendada: float
    colchon_actual: float
    colchon_recomendado: float
    ahorro_colchon_eur: float
    cambios_aplicables: dict[str, Any]


def _utilidad_inversion(r: ResultadoProbabilistico, inversion: float) -> float:
    """Objetivo favorable a la inversión: EBITDA mediano, probabilidad de ganar, payback rápido y menor capital en riesgo."""
    riesgo_cola = max(0.0, -r.percentiles_resultado["p10"])
    return (
        r.percentiles_resultado["p50"]
        - 0.25 * riesgo_cola
        + 14_000.0 * r.probabilidad_rentable
        + 10_000.0 * r.probabilidad_recuperacion_5a
        - 0.08 * inversion
        - 0.12 * r.colchon_caja_p95
    )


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


def _id_calendario(meses: tuple[bool, ...]) -> str:
    for cid, m in CALENDARIOS:
        if m == meses:
            return cid
    return "personalizado"


def _evaluar_con_cambios(
    ctx: Contexto | None,
    s_base: Supuestos,
    cambios_usuario: dict[str, Any],
    cambios_extra: dict[str, Any],
    inc: Incertidumbre,
    n: int,
    semilla: int,
    emp_mes: tuple[float, ...] | None = None,
    muestras: tuple | None = None,
) -> tuple[Supuestos, ResultadoProbabilistico]:
    if ctx is not None:
        combinados = {**cambios_usuario, **cambios_extra}
        s_cand, _ = resolver(ctx, combinados)
        inc_cand = replace(
            inc,
            local_en_propiedad=int(combinados.get("local_en_propiedad", 1 if inc.local_en_propiedad else 0)) == COMPRA,
        )
    else:
        kw = {}
        for k in ("meses_abiertos", "empleados", "ticket_medio", "inversion_inicial", "alquiler_mes", "plazas"):
            if k in cambios_extra:
                v = cambios_extra[k]
                kw[k] = tuple(bool(b) for b in v) if k == "meses_abiertos" else v
        s_cand = replace(s_base, **kw)
        inc_cand = inc
    return s_cand, simular_montecarlo(
        s_cand, inc_cand, n=n, semilla=semilla, empleados_mes=emp_mes,
        solo_metricas=True, muestras=muestras,
    )


def optimizar_operacion(
    s: Supuestos,
    inc: Incertidumbre,
    actual: ResultadoProbabilistico,
    semilla: int = 42,
    ctx: Contexto | None = None,
    finales: list[Supuesto] | None = None,
    cambios_usuario: dict[str, Any] | None = None,
    muestras_final: tuple | None = None,
) -> RecomendacionOperativa:
    """Genera un supuesto más favorable a la inversión personalizado para este punto y sector."""
    cambios_u = dict(cambios_usuario or {})
    valores = {x.clave: x.valor for x in (finales or [])}
    tiene_inmueble = ctx is not None and ctx.inmueble is not None
    en_propiedad = int(valores.get("local_en_propiedad", 0)) == COMPRA
    sup_actual = float(valores.get("superficie_m2", DEFECTOS[s.sector].superficie))
    inv_obra_actual = float(valores.get("inversion_inicial", s.inversion_inicial))
    d = DEFECTOS[s.sector]

    u_actual = _utilidad_inversion(actual, s.inversion_inicial)
    candidatos: list[tuple[str, dict[str, Any], tuple[str, ...], float | None, tuple[float, ...] | None]] = []

    # 1. Palancas operativas (calendario + equipo óptimo o refuerzo en temporada alta)
    for cal_id, meses in CALENDARIOS:
        if s.sector is Sector.ALBERGUE:
            if meses != s.meses_abiertos:
                candidatos.append((cal_id, {"meses_abiertos": list(meses)}, ("calendario",), None, None))
        else:
            dem = demanda_media_dia(s.peregrinos_anuales, s.reparto_mensual, meses, s.captura_pct, s.clientes_locales_dia)
            emp_opt = equipo_para(dem, s.capacidad_persona_dia, d.empleados)
            c_op: dict[str, Any] = {}
            pals: list[str] = []
            if meses != s.meses_abiertos:
                c_op["meses_abiertos"] = list(meses)
                pals.append("calendario")
            if not math.isclose(emp_opt, s.empleados, abs_tol=0.1):
                c_op["empleados"] = emp_opt
                pals.append("equipo")
            if c_op:
                candidatos.append((cal_id, c_op, tuple(pals), None, None))
            emp_baja, emp_alta, emp_mes = _plantilla_temporada(s, meses)
            if emp_alta > emp_baja + 0.25 and emp_alta <= EMPLEADOS_MAX:
                ab = [e for e, a in zip(emp_mes, meses, strict=True) if a]
                emp_eq = round(2 * (sum(ab) / len(ab))) / 2
                c_ref: dict[str, Any] = {"empleados": emp_eq}
                p_ref = ["refuerzo"]
                if meses != s.meses_abiertos:
                    c_ref["meses_abiertos"] = list(meses)
                    p_ref.insert(0, "calendario")
                candidatos.append((cal_id, c_ref, tuple(p_ref), emp_alta, emp_mes))

    # 2. Palancas personalizadas de inversión y posicionamiento (ancladas en los defectos del sector para ser idempotentes)
    ticket_val = TICKET_VALOR[s.sector]
    if s.sector is Sector.ALBERGUE:
        # Paquete A: Temporada fuerte + servicios (19 €/plaza, ref. CyL) + formato adaptado al punto
        es_alto = (ctx is not None and (ctx.es_fin_etapa or ctx.peregrinos_anuales >= 40_000)) or s.peregrinos_anuales >= 40_000
        inv_obj_fam = min(inv_obra_actual, round(d.inversion * 0.80, -3))
        inv_obj_peq = min(inv_obra_actual, round(d.inversion * 0.70, -3))
        for cal_id, meses in (("abril_octubre", CALENDARIOS[2][1]), ("mayo_septiembre", CALENDARIOS[3][1])):
            # A1: Gestión familiar (1,5 personas hasta 30 plazas; 2,0 si >30) + servicios (19 €) + inversión ajustada
            emp_fam = 2.0 if s.plazas > 30 else 1.5
            c_fam: dict[str, Any] = {
                "meses_abiertos": list(meses),
                "empleados": emp_fam,
                "ticket_medio": max(s.ticket_medio, ticket_val),
                "inversion_inicial": inv_obj_fam,
            }
            p_fam = ["calendario", "equipo", "ticket_servicios", "inversion_ajustada"]
            if es_alto:
                # En final de etapa o alto flujo: aprovechar escala (40 plazas)
                c_esc = {**c_fam, "plazas": max(s.plazas, 40), "empleados": 2.0}
                candidatos.append((cal_id, c_esc, ("calendario", "mas_plazas", "ticket_servicios", "inversion_ajustada"), None, None))
            else:
                # En tramos de menor paso: formato compacto (24 plazas) con 1 persona
                c_comp = {**c_fam, "plazas": min(s.plazas, 24), "empleados": 1.0,
                          "inversion_inicial": inv_obj_peq}
                candidatos.append((cal_id, c_comp, ("calendario", "local_compacto", "equipo", "ticket_servicios"), None, None))
            candidatos.append((cal_id, c_fam, tuple(p_fam), None, None))
    else:
        # Para bar / restaurante / tienda: combinar mejor calendario + local compacto (75 % estándar) + ticket de valor
        sup_comp = min(sup_actual, max(35.0, round(d.superficie * 0.75 / 5.0) * 5.0))
        inv_comp = min(inv_obra_actual, round(d.inversion * 0.75, -3))
        cals_eval = [
            (_id_calendario(s.meses_abiertos), s.meses_abiertos),
            ("marzo_octubre", CALENDARIOS[1][1]),
            ("abril_octubre", CALENDARIOS[2][1]),
        ]
        vistos_cal: set[tuple[bool, ...]] = set()
        for cal_id, meses in cals_eval:
            if meses in vistos_cal:
                continue
            vistos_cal.add(meses)
            dem = demanda_media_dia(s.peregrinos_anuales, s.reparto_mensual, meses, s.captura_pct, s.clientes_locales_dia)
            emp_opt = equipo_para(dem, s.capacidad_persona_dia, max(1.0, d.empleados - 0.5))
            # Paquete 1: Local más compacto (menos alquiler e inversión inicial) + calendario/equipo óptimo
            c_pack1: dict[str, Any] = {"inversion_inicial": inv_comp}
            p_pack1 = ["inversion_ajustada"]
            if tiene_inmueble and sup_comp < sup_actual:
                c_pack1["superficie_m2"] = sup_comp
                p_pack1.insert(0, "local_compacto")
            if meses != s.meses_abiertos:
                c_pack1["meses_abiertos"] = list(meses)
                p_pack1.insert(0, "calendario")
            if not math.isclose(emp_opt, s.empleados, abs_tol=0.1):
                c_pack1["empleados"] = emp_opt
                p_pack1.append("equipo")
            candidatos.append((cal_id, c_pack1, tuple(p_pack1), None, None))

            # Paquete 2: Local compacto + posicionamiento de valor orientado al peregrino (ticket realista +15 %)
            if s.ticket_medio < ticket_val:
                c_pack2 = {**c_pack1, "ticket_medio": ticket_val}
                candidatos.append((cal_id, c_pack2, (*p_pack1, "ticket_servicios"), None, None))

    # 3. Si el usuario tiene el local en propiedad, comprobar si alquilar mejora fuertemente el retorno de inversión
    if tiene_inmueble and en_propiedad:
        candidatos.append((_id_calendario(s.meses_abiertos), {"local_en_propiedad": 0}, ("alquiler_vs_compra",), None, None))

    mejor_u = u_actual
    mejor: dict[str, Any] | None = None
    muestras_450 = generar_muestras(450, semilla)
    for cal_id, c_extra, pals, emp_alta, emp_mes in candidatos:
        # Eliminar cambios redundantes que ya coinciden con el valor actual
        limpios: dict[str, Any] = {}
        for k, val in c_extra.items():
            if k == "meses_abiertos":
                if tuple(bool(b) for b in val) != s.meses_abiertos:
                    limpios[k] = val
            elif k == "empleados":
                if not math.isclose(float(val), s.empleados, abs_tol=0.1):
                    limpios[k] = val
            elif k == "ticket_medio":
                if not math.isclose(float(val), s.ticket_medio, abs_tol=0.1):
                    limpios[k] = val
            elif k == "inversion_inicial":
                if not math.isclose(float(val), inv_obra_actual, abs_tol=500):
                    limpios[k] = val
            elif k == "superficie_m2":
                if not math.isclose(float(val), sup_actual, abs_tol=2):
                    limpios[k] = val
            elif k == "plazas":
                if int(val) != s.plazas:
                    limpios[k] = int(val)
            else:
                limpios[k] = val
        if not limpios and emp_mes is None:
            continue
        try:
            s_cand, r_cand = _evaluar_con_cambios(
                ctx, s, cambios_u, limpios, inc, n=450, semilla=semilla, emp_mes=emp_mes, muestras=muestras_450,
            )
        except ValueError:
            continue
        u_cand = _utilidad_inversion(r_cand, s_cand.inversion_inicial)
        if u_cand > mejor_u:
            mejor_u = u_cand
            mejor = {
                "cal_id": cal_id, "cambios": limpios, "pals": pals,
                "emp_alta": emp_alta, "emp_mes": emp_mes, "s_cand": s_cand,
            }

    if mejor is not None:
        s_best, r_best = _evaluar_con_cambios(
            ctx, s, cambios_u, mejor["cambios"], inc,
            n=actual.n_simulaciones, semilla=semilla, emp_mes=mejor["emp_mes"],
            muestras=muestras_final,
        )
        mejora_eur = r_best.percentiles_resultado["p50"] - actual.percentiles_resultado["p50"]
        mejora_prob = r_best.probabilidad_rentable - actual.probabilidad_rentable
        ahorro_colchon = max(0.0, actual.colchon_caja_p95 - r_best.colchon_caja_p95)
        ahorro_inv = max(0.0, s.inversion_inicial - s_best.inversion_inicial)
        rec_act = actual.meses_recuperacion_p50
        rec_new = r_best.meses_recuperacion_p50
        acorta_payback = (
            (rec_act is None and rec_new is not None)
            or (rec_act is not None and rec_new is not None and rec_new <= rec_act - 2)
        )
        if mejora_eur >= 1000.0 or mejora_prob >= 0.04 or acorta_payback or (ahorro_inv >= 10_000.0 and mejora_eur >= 0.0):
            # Limpiar etiquetas de palancas para que reflejen solo lo que realmente cambió
            cambios_fin = mejor["cambios"]
            pals_real = []
            if "meses_abiertos" in cambios_fin:
                pals_real.append("calendario")
            if mejor["emp_alta"] is not None:
                pals_real.append("refuerzo")
            elif "empleados" in cambios_fin:
                pals_real.append("equipo")
            if "plazas" in cambios_fin:
                pals_real.append("mas_plazas" if int(cambios_fin["plazas"]) > s.plazas else "local_compacto")
            if "superficie_m2" in cambios_fin:
                pals_real.append("local_compacto")
            if "inversion_inicial" in cambios_fin:
                pals_real.append("inversion_ajustada")
            if "ticket_medio" in cambios_fin:
                pals_real.append("ticket_servicios")
            if "local_en_propiedad" in cambios_fin:
                pals_real.append("alquiler_vs_compra")
            # Evitar duplicados manteniendo orden
            pals_unicas = tuple(dict.fromkeys(pals_real or list(mejor["pals"])))
            # Albergue: si cambian plazas, actualizar superficie coherente si no se fijó
            if s.sector is Sector.ALBERGUE and "plazas" in cambios_fin and "superficie_m2" not in cambios_fin and tiene_inmueble:
                _ = M2_POR_PLAZA  # la superficie ya se deriva automáticamente en supuestos._local_derivado
            return RecomendacionOperativa(
                hay_mejora=True,
                calendario_id=_id_calendario(s_best.meses_abiertos),
                meses_abiertos=s_best.meses_abiertos,
                empleados_base=s_best.empleados,
                empleados_temporada_alta=mejor["emp_alta"],
                usa_refuerzo=mejor["emp_alta"] is not None,
                palancas=pals_unicas,
                resultado_p50_actual=actual.percentiles_resultado["p50"],
                resultado_p50_recomendado=r_best.percentiles_resultado["p50"],
                mejora_eur=mejora_eur,
                probabilidad_actual=actual.probabilidad_rentable,
                probabilidad_recomendada=r_best.probabilidad_rentable,
                meses_recuperacion_actual=rec_act,
                meses_recuperacion_recomendado=rec_new,
                inversion_actual=s.inversion_inicial,
                inversion_recomendada=s_best.inversion_inicial,
                colchon_actual=actual.colchon_caja_p95,
                colchon_recomendado=r_best.colchon_caja_p95,
                ahorro_colchon_eur=ahorro_colchon,
                cambios_aplicables=cambios_fin,
            )

    return RecomendacionOperativa(
        hay_mejora=False,
        calendario_id=_id_calendario(s.meses_abiertos),
        meses_abiertos=s.meses_abiertos,
        empleados_base=s.empleados,
        empleados_temporada_alta=None,
        usa_refuerzo=False,
        palancas=(),
        resultado_p50_actual=actual.percentiles_resultado["p50"],
        resultado_p50_recomendado=actual.percentiles_resultado["p50"],
        mejora_eur=0.0,
        probabilidad_actual=actual.probabilidad_rentable,
        probabilidad_recomendada=actual.probabilidad_rentable,
        meses_recuperacion_actual=actual.meses_recuperacion_p50,
        meses_recuperacion_recomendado=actual.meses_recuperacion_p50,
        inversion_actual=s.inversion_inicial,
        inversion_recomendada=s.inversion_inicial,
        colchon_actual=actual.colchon_caja_p95,
        colchon_recomendado=actual.colchon_caja_p95,
        ahorro_colchon_eur=0.0,
        cambios_aplicables={},
    )
