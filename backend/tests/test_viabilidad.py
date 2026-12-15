"""Motor de viabilidad: cuentas hechas a mano con un caso de demanda uniforme (100 peregrinos al día)."""
import math
from dataclasses import replace

import pytest

from app.dominio.viabilidad import (
    DIAS_MES,
    ESCENARIOS_POR_DEFECTO,
    Sector,
    Supuestos,
    meses_hasta_recuperar,
    redondeo_significativo,
    sensibilidad,
    simular,
)

UNIFORME = tuple(d / 365 for d in DIAS_MES)  # 36.500 peregrinos/año → 100 cada día
TODO_EL_AÑO = (True,) * 12


def bar(**cambios) -> Supuestos:
    base = Supuestos(
        sector=Sector.BAR, peregrinos_anuales=36_500, reparto_mensual=UNIFORME, ticket_medio=5,
        meses_abiertos=TODO_EL_AÑO, coste_variable_pct=0.3, empleados=1, coste_empleado_mes=1000,
        alquiler_mes=500, otros_fijos_mes=250, inversion_inicial=17_325, captura_pct=0.1, clientes_locales_dia=20,
    )
    return replace(base, **cambios)


def albergue(**cambios) -> Supuestos:
    base = Supuestos(
        sector=Sector.ALBERGUE, peregrinos_anuales=36_500, reparto_mensual=UNIFORME, ticket_medio=15,
        meses_abiertos=TODO_EL_AÑO, coste_variable_pct=0.1, empleados=1, coste_empleado_mes=2000,
        alquiler_mes=1000, otros_fijos_mes=500, inversion_inicial=50_000, plazas=40,
        ocupacion_mensual=(0.5,) * 12,
    )
    return replace(base, **cambios)


def test_bar_cuenta_de_resultados_coincide_con_el_calculo_a_mano():
    r = simular(bar())
    # 100 pasan × 10 % + 20 locales = 30 clientes/día × 5 € × 365 días
    assert r.ventas == pytest.approx(54_750)
    assert r.costes_variables == pytest.approx(16_425)
    assert r.costes_personal == pytest.approx(12_000)
    assert r.costes_fijos == pytest.approx(9_000)
    assert r.resultado == pytest.approx(17_325)
    assert r.unidades_dia_abierto == pytest.approx(30)
    assert r.margen == pytest.approx(17_325 / 54_750)


def test_bar_punto_de_equilibrio_en_clientes_por_dia():
    r = simular(bar())
    # (personal 12.000 + fijos 9.000) / (5 € × 70 % × 365 días)
    assert r.equilibrio_unidades_dia == pytest.approx(21_000 / 1277.5)
    assert r.equilibrio_ocupacion is None
    # en el equilibrio el resultado es cero: lo comprobamos con el propio motor
    clientes_eq = r.equilibrio_unidades_dia
    en_equilibrio = simular(bar(captura_pct=0, clientes_locales_dia=clientes_eq))
    assert en_equilibrio.resultado == pytest.approx(0, abs=1e-6)


def test_recuperacion_justo_al_cerrar_el_primer_año():
    assert simular(bar(inversion_inicial=17_325)).meses_recuperacion == 12
    assert simular(bar(inversion_inicial=17_326)).meses_recuperacion == 13


def test_sin_beneficio_no_se_recupera_nunca():
    r = simular(bar(captura_pct=0.01, clientes_locales_dia=0))
    assert r.resultado < 0
    assert r.meses_recuperacion is None


def test_meses_cerrados_no_venden_ni_pagan_personal_pero_si_alquiler():
    abierto, cerrado_enero = simular(bar()), simular(bar(meses_abiertos=(False,) + (True,) * 11))
    assert cerrado_enero.ventas_mes[0] == 0
    assert cerrado_enero.costes_personal == pytest.approx(11_000)
    assert cerrado_enero.costes_fijos == abierto.costes_fijos
    # enero aportaba 31 días × 30 clientes × 5 € × 70 % − 1.000 € de personal
    assert abierto.resultado - cerrado_enero.resultado == pytest.approx(31 * 30 * 5 * 0.7 - 1000)


def test_la_recuperacion_empieza_a_contar_en_el_primer_mes_abierto():
    resultado_mes = [-100.0] * 12
    resultado_mes[5] = 1000.0  # solo junio gana dinero
    abierto_desde_junio = (False,) * 5 + (True,) * 7
    assert meses_hasta_recuperar(500, resultado_mes, abierto_desde_junio) == 1
    assert meses_hasta_recuperar(0, resultado_mes, abierto_desde_junio) == 0


def test_albergue_ocupacion_y_equilibrio():
    r = simular(albergue())
    # 40 plazas × 50 % = 20 plazas ocupadas por noche, por debajo de los 100 que pasan
    assert not r.limitado_por_demanda
    assert r.unidades_dia_abierto == pytest.approx(20)
    assert r.ventas == pytest.approx(20 * 365 * 15)
    assert r.pernoctan_pct_de_los_que_pasan == pytest.approx(0.2)
    estructura = 2000 * 12 + 1500 * 12
    assert r.equilibrio_ocupacion == pytest.approx(estructura / (15 * 0.9 * 40 * 365))


def test_albergue_no_puede_alojar_mas_peregrinos_de_los_que_pasan():
    r = simular(albergue(peregrinos_anuales=3650))  # 10 al día, ocupación supuesta 20 plazas
    assert r.limitado_por_demanda
    assert r.unidades_dia_abierto == pytest.approx(10)
    assert r.pernoctan_pct_de_los_que_pasan == pytest.approx(1.0)


def test_escenarios_ordenados_de_peor_a_mejor():
    res = {k: simular(bar(), a).resultado for k, a in ESCENARIOS_POR_DEFECTO.items()}
    assert res["pesimista"] < res["base"] < res["optimista"]
    assert res["base"] == pytest.approx(simular(bar()).resultado)


def test_sensibilidad_ordenada_y_con_amplitudes_correctas():
    filas = sensibilidad(bar(), variacion=0.2)
    amplitudes = [f.amplitud for f in filas]
    assert amplitudes == sorted(amplitudes, reverse=True)
    por_nombre = {f.variable: f for f in filas}
    # ticket ±20 %: cambia el margen de contribución de todas las ventas
    assert por_nombre["ticket_medio"].amplitud == pytest.approx(0.4 * 54_750 * 0.7)
    # alquiler ±20 % de 6.000 €/año
    assert por_nombre["alquiler_mes"].amplitud == pytest.approx(0.4 * 6_000)
    assert por_nombre["alquiler_mes"].resultado_alto < por_nombre["alquiler_mes"].resultado_bajo
    assert filas[0].variable == "ticket_medio"


@pytest.mark.parametrize("cambio, mensaje", [
    ({"reparto_mensual": (0.1,) * 12}, "sumar 1"),
    ({"meses_abiertos": (False,) * 12}, "al menos un mes"),
    ({"captura_pct": 1.5}, "entre 0 y 1"),
    ({"alquiler_mes": -1}, "negativo"),
])
def test_supuestos_imposibles_se_rechazan(cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        bar(**cambio)


def test_albergue_sin_plazas_se_rechaza():
    with pytest.raises(ValueError, match="plazas"):
        albergue(plazas=0)


@pytest.mark.parametrize("x, esperado", [(17_325, 17_000), (-17_325, -17_000), (0.04567, 0.046), (0, 0)])
def test_redondeo_a_dos_cifras_significativas(x, esperado):
    assert math.isclose(redondeo_significativo(x), esperado)


def test_la_capacidad_del_equipo_pone_tope_a_los_clientes():
    # 100 pasan al día × 10 % + 20 locales = 30 clientes; con 1 persona a 25 al día se atienden 25
    sin_tope = simular(bar())
    con_tope = simular(bar(capacidad_persona_dia=25))
    assert con_tope.ventas == pytest.approx(sin_tope.ventas * 25 / 30)
    assert con_tope.meses_limitados_capacidad == 12 and sin_tope.meses_limitados_capacidad == 0


def test_capacidad_holgada_no_cambia_nada():
    assert simular(bar(capacidad_persona_dia=100)).ventas == pytest.approx(simular(bar()).ventas)
