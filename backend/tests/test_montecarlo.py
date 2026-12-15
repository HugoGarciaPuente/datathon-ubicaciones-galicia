"""Tests unitarios del motor probabilístico Monte Carlo, optimizador estacional y acoplamiento ML."""
import pytest

from app.dominio import supuestos as sup
from app.dominio.montecarlo import (
    Incertidumbre,
    semilla_estable,
    sigma_desde_iqr,
    simular_montecarlo,
)
from app.dominio.optimizador import optimizar_operacion
from app.dominio.viabilidad import DIAS_MES, Sector, Supuestos

ESTACIONAL = (0.01, 0.01, 0.03, 0.10, 0.15, 0.14, 0.13, 0.15, 0.15, 0.10, 0.02, 0.01)
TODO_EL_ANIO = (True,) * 12


def _bar(peregrinos: float = 120_000.0, alquiler: float = 900.0) -> Supuestos:
    return Supuestos(
        sector=Sector.BAR,
        peregrinos_anuales=peregrinos,
        reparto_mensual=ESTACIONAL,
        ticket_medio=6.0,
        meses_abiertos=TODO_EL_ANIO,
        coste_variable_pct=0.35,
        empleados=2.0,
        coste_empleado_mes=2000.0,
        alquiler_mes=alquiler,
        otros_fijos_mes=500.0,
        inversion_inicial=60_000.0,
        captura_pct=0.08,
        clientes_locales_dia=15.0,
        capacidad_persona_dia=60.0,
    )


def test_montecarlo_es_determinista_con_la_misma_semilla():
    s = _bar()
    inc = Incertidumbre()
    a = simular_montecarlo(s, inc, n=1000, semilla=semilla_estable(123, "bar"))
    b = simular_montecarlo(s, inc, n=1000, semilla=semilla_estable(123, "bar"))
    assert a.probabilidad_rentable == b.probabilidad_rentable
    assert a.percentiles_resultado == b.percentiles_resultado
    assert a.colchon_caja_p95 == b.colchon_caja_p95


def test_percentiles_ordenados_y_colchon_de_invierno_positivo():
    r = simular_montecarlo(_bar(peregrinos=60_000), Incertidumbre(), n=1200, semilla=7)
    p = r.percentiles_resultado
    assert r.cvar_5_resultado <= p["p10"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p90"]
    assert 0.0 <= r.probabilidad_rentable <= 1.0
    assert r.colchon_caja_p95 >= r.colchon_caja_p50 >= 0.0
    assert len(r.percentiles_mes_p50) == 12
    assert len(r.sensibilidad_global) >= 3
    assert all(-1.0 <= g.prcc <= 1.0 for g in r.sensibilidad_global)


def test_mas_demanda_sube_la_probabilidad_de_ser_rentable():
    bajo = simular_montecarlo(_bar(peregrinos=10_000), Incertidumbre(), n=1000, semilla=11)
    alto = simular_montecarlo(_bar(peregrinos=250_000), Incertidumbre(), n=1000, semilla=11)
    assert alto.probabilidad_rentable > bajo.probabilidad_rentable
    assert alto.percentiles_resultado["p50"] > bajo.percentiles_resultado["p50"]


def test_editar_variables_colapsa_su_incertidumbre_a_cero():
    s = _bar()
    todas = frozenset({
        "peregrinos_anuales", "captura_pct", "clientes_locales_dia", "ticket_medio",
        "coste_variable_pct", "alquiler_mes", "otros_fijos_mes", "coste_empleado_mes",
    })
    r = simular_montecarlo(s, Incertidumbre(claves_usuario=todas), n=500, semilla=9)
    assert r.desviacion_resultado == pytest.approx(0.0, abs=1e-6)
    assert r.percentiles_resultado["p10"] == pytest.approx(r.percentiles_resultado["p90"], abs=1e-6)
    assert r.sensibilidad_global == ()


def test_sigma_desde_iqr_crece_con_sustituto_y_pocos_contratos():
    normal = sigma_desde_iqr(5.0, 7.0, sustituto=False, contratos=50)
    pocos = sigma_desde_iqr(5.0, 7.0, sustituto=False, contratos=5)
    sust = sigma_desde_iqr(5.0, 7.0, sustituto=True, contratos=2)
    assert normal < pocos < sust


def test_optimizador_propone_cerrar_en_invierno_cuando_hay_estacionalidad_fuerte():
    # Poco cliente local (5/día) y mucho peregrino estacional: abrir todo el año pierde en invierno
    s = Supuestos(
        sector=Sector.BAR,
        peregrinos_anuales=140_000.0,
        reparto_mensual=ESTACIONAL,
        ticket_medio=6.0,
        meses_abiertos=TODO_EL_ANIO,
        coste_variable_pct=0.35,
        empleados=2.0,
        coste_empleado_mes=2000.0,
        alquiler_mes=600.0,
        otros_fijos_mes=400.0,
        inversion_inicial=50_000.0,
        captura_pct=0.08,
        clientes_locales_dia=5.0,
        capacidad_persona_dia=60.0,
    )
    inc = Incertidumbre()
    actual = simular_montecarlo(s, inc, n=1000, semilla=42)
    rec = optimizar_operacion(s, inc, actual, semilla=42)
    assert rec.hay_mejora
    assert rec.mejora_eur >= 1500.0
    assert rec.meses_abiertos != TODO_EL_ANIO or rec.usa_refuerzo


def test_contexto_con_huff_y_demanda_local_ml_sustituye_constantes():
    reparto = tuple(d / 365 for d in DIAS_MES)
    ctx_ml = sup.Contexto(
        sector=Sector.BAR,
        peregrinos_anuales=50_000.0,
        reparto_mensual=reparto,
        ocupacion_albergues=(0.3,) * 12,
        coste_laboral_mes=1800.0,
        competidores=0,
        cuota_huff=0.45,
        demanda_local_est=12.5,
        completitud_osm=0.4,
    )
    v = {x.clave: x for x in sup.por_defecto(ctx_ml)}
    assert v["captura_pct"].valor == pytest.approx(0.25 * 0.45, rel=1e-3)
    assert v["captura_pct"].origen == "modelo" and v["captura_pct"].fuente_id == "modelo-oportunidad"
    assert v["clientes_locales_dia"].valor == 12.5
    assert v["clientes_locales_dia"].origen == "modelo"


def test_optimizador_personalizado_devuelve_palancas_y_mejora_inversion():
    reparto = ESTACIONAL
    ctx = sup.Contexto(
        sector=Sector.ALBERGUE,
        peregrinos_anuales=120_000.0,
        reparto_mensual=reparto,
        ocupacion_albergues=(0.05, 0.06, 0.14, 0.34, 0.50, 0.56, 0.62, 0.66, 0.60, 0.40, 0.09, 0.04),
        coste_laboral_mes=1950.0,
        competidores=2,
        plazas_albergue_5km=120,
        peregrinos_por_plaza_galicia=500.0,
        es_fin_etapa=True,
        factor_etapa=1.18,
    )
    s, finales = sup.resolver(ctx, {})
    inc = Incertidumbre()
    actual = simular_montecarlo(s, inc, n=1000, semilla=77)
    rec = optimizar_operacion(s, inc, actual, semilla=77, ctx=ctx, finales=finales, cambios_usuario={})
    assert rec.hay_mejora
    assert len(rec.palancas) >= 1
    assert rec.resultado_p50_recomendado >= rec.resultado_p50_actual
    assert rec.cambios_aplicables
    # Aplicar los cambios recomendados en sup.resolver no debe lanzar error y debe ser idempotente
    s_rec, fin_rec = sup.resolver(ctx, rec.cambios_aplicables)
    assert s_rec.inversion_inicial == pytest.approx(rec.inversion_recomendada, abs=1.0)
    actual_rec = simular_montecarlo(s_rec, inc, n=1000, semilla=77)
    rec2 = optimizar_operacion(s_rec, inc, actual_rec, semilla=77, ctx=ctx, finales=fin_rec, cambios_usuario=rec.cambios_aplicables)
    assert not rec2.hay_mejora


def test_xlsx_neutraliza_prefijos_de_formula():
    from app.informes.xlsx import _sanear_celda

    assert _sanear_celda("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert _sanear_celda("+1+1") == "'+1+1"
    assert _sanear_celda("@SUM(A1)") == "'@SUM(A1)"
    assert _sanear_celda("Bar O Camiño") == "Bar O Camiño"
    assert _sanear_celda(42.5) == 42.5
