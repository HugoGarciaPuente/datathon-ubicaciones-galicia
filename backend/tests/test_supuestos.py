"""Supuestos por defecto y su procedencia: lo que se puede tocar, lo que no y cómo se marca."""
import pytest

from app.dominio import supuestos as sup
from app.dominio.viabilidad import DIAS_MES, Sector, simular

REPARTO = tuple([1 / 12] * 12)
OCUPACION = tuple([0.3] * 12)


def ctx(sector=Sector.BAR, competidores=0, peregrinos=36_500.0):
    return sup.Contexto(sector=sector, peregrinos_anuales=peregrinos, reparto_mensual=REPARTO,
                        ocupacion_albergues=OCUPACION, coste_laboral_mes=1800.0, competidores=competidores)


def test_la_captura_se_reparte_entre_los_competidores_y_el_nuevo():
    assert sup.captura_repartida(0.25, 0) == 0.25
    assert sup.captura_repartida(0.25, 4) == pytest.approx(0.05)


def test_mas_competidores_bajan_la_captura_por_defecto():
    solo = {x.clave: x for x in sup.por_defecto(ctx(competidores=0))}
    con_tres = {x.clave: x for x in sup.por_defecto(ctx(competidores=3))}
    assert con_tres["captura_pct"].valor == pytest.approx(solo["captura_pct"].valor / 4, rel=1e-3)
    assert "3 que ya hay" in con_tres["captura_pct"].nota


def test_cada_valor_lleva_origen_y_los_oficiales_su_fuente():
    for s in Sector:
        for x in sup.por_defecto(ctx(sector=s)):
            assert x.origen in ("oficial", "modelo", "supuesto")
            if x.origen == "oficial":
                assert x.fuente_id and x.fuente_id != "supuesto"


def test_un_cambio_del_usuario_queda_marcado_y_entra_en_el_calculo():
    base, _ = sup.resolver(ctx(), {})
    cambiado, finales = sup.resolver(ctx(), {"ticket_medio": 12})
    origen = {x.clave: x.origen for x in finales}
    assert origen["ticket_medio"] == "usuario"
    assert origen["alquiler_mes"] == "supuesto"
    assert simular(cambiado).ventas == pytest.approx(2 * simular(base).ventas)   # ticket por defecto del bar: 6 €


def test_un_dato_oficial_no_se_puede_cambiar():
    with pytest.raises(ValueError, match="dato oficial"):
        sup.resolver(ctx(), {"reparto_mensual": [1 / 12] * 12})


@pytest.mark.parametrize("cambios, mensaje", [
    ({"precio_magico": 3}, "desconocido"),
    ({"ticket_medio": -1}, "entre"),
    ({"coste_variable_pct": 1.5}, "entre"),
    ({"meses_abiertos": [True] * 11}, "12 valores"),
    ({"plazas": 10}, "desconocido"),          # un bar no tiene plazas
    ({"ticket_medio": "1e9"}, "número"),      # un texto no se cuela saltándose el rango
    ({"alquiler_mes": True}, "número"),
    ({"peregrinos_anuales": -5}, "entre 0 y 2.000.000"),
])
def test_cambios_invalidos_se_rechazan(cambios, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        sup.resolver(ctx(), cambios)


def test_el_albergue_usa_la_ocupacion_oficial_y_el_factor_del_usuario():
    s, _ = sup.resolver(ctx(sector=Sector.ALBERGUE), {"factor_ocupacion": 2.0, "plazas": 10})
    assert s.ocupacion_mensual == OCUPACION
    # 10 plazas × 0,3 × 2 = 6 plazas ocupadas por noche, por debajo de los 100 peregrinos que pasan al día
    assert simular(s).unidades_dia_abierto == pytest.approx(6.0)


def test_ocupacion_media_por_mes_promedia_cada_mes_de_varios_anios():
    serie = [(f"{a}-M{m:02d}", v) for a, v in ((2024, 0.2), (2025, 0.4)) for m in range(1, 13)]
    assert sup.ocupacion_media_por_mes(serie) == pytest.approx((0.3,) * 12)
    with pytest.raises(ValueError):
        sup.ocupacion_media_por_mes(serie[:11])


def test_reparto_y_pico_diario():
    conteos = [0, 0, 0, 0, 0, 0, 0, 31, 0, 0, 0, 0]
    reparto = sup.reparto_desde_conteos(conteos)
    assert sum(reparto) == pytest.approx(1)
    assert sup.pico_diario(3100, reparto) == pytest.approx(100)   # todo en agosto: 3.100 / 31 días


def test_las_plazas_de_un_albergue_tienen_que_ser_enteras():
    with pytest.raises(ValueError, match="entero"):
        sup.resolver(ctx(sector=Sector.ALBERGUE), {"plazas": 12.9})
    s, _ = sup.resolver(ctx(sector=Sector.ALBERGUE), {"plazas": 12.0})
    assert s.plazas == 12


def test_un_numero_desmesurado_de_peregrinos_se_rechaza_con_un_mensaje():
    with pytest.raises(ValueError, match="entre 0 y 2.000.000"):
        sup.resolver(ctx(), {"peregrinos_anuales": 10**400})


# ------------------------------------------------------------------ el local: superficie, alquiler y compra
PALAS = sup.Inmueble(municipio="Palas de Rei", alquiler_m2=2.0, alquiler_p25=1.5, alquiler_p75=2.5, sustituto=False,
                     relacion_local=1.5, compra_m2=800.0, compra_p25=600.0, compra_p75=1000.0)
GASTOS = {"consumos_pct": 0.4189, "arrendamientos_pct": 0.0639, "serv_ext_sin_alquiler_pct": 0.1075}


def ctx_local(sector=Sector.BAR, inmueble=PALAS, gastos=None):
    return sup.Contexto(sector=sector, peregrinos_anuales=36_500.0, reparto_mensual=REPARTO,
                        ocupacion_albergues=OCUPACION, coste_laboral_mes=1800.0, competidores=0,
                        inmueble=inmueble, gastos_sector=gastos or {})


def _valores(finales):
    return {x.clave: x for x in finales}


def test_el_alquiler_es_superficie_por_precio_del_municipio_con_la_relacion_local_piso():
    s, finales = sup.resolver(ctx_local(), {})
    v = _valores(finales)
    assert v["precio_alquiler_m2"].valor == pytest.approx(3.0)          # 2 €/m² de vivienda × 1,5 por ser local
    assert v["alquiler_mes"].valor == 80 * 3.0 and v["alquiler_mes"].origen == "modelo"
    assert s.alquiler_mes == 240 and s.inversion_inicial == 60_000
    assert "Palas de Rei" in v["precio_alquiler_m2"].nota


def test_cambiar_la_superficie_recalcula_el_alquiler_salvo_que_lo_hayas_fijado_tu():
    s, _ = sup.resolver(ctx_local(), {"superficie_m2": 100})
    assert s.alquiler_mes == 300
    s, finales = sup.resolver(ctx_local(), {"superficie_m2": 100, "alquiler_mes": 900})
    assert s.alquiler_mes == 900 and _valores(finales)["alquiler_mes"].origen == "usuario"


def test_comprar_el_local_quita_el_alquiler_y_suma_la_compra_a_la_inversion():
    s, finales = sup.resolver(ctx_local(), {"local_en_propiedad": 1})
    v = _valores(finales)
    assert s.alquiler_mes == 0 and v["alquiler_mes"].valor == 0
    assert v["compra_local"].valor == 80 * 1200                         # 800 €/m² × 1,5 × 80 m²
    assert s.inversion_inicial == 60_000 + 96_000


def test_el_regimen_solo_admite_alquilar_o_comprar_y_la_compra_no_se_edita():
    with pytest.raises(ValueError):
        sup.resolver(ctx_local(), {"local_en_propiedad": 0.5})
    with pytest.raises(ValueError):
        sup.resolver(ctx_local(), {"local_en_propiedad": 2})
    with pytest.raises(ValueError):
        sup.resolver(ctx_local(), {"compra_local": 1000})


def test_la_superficie_del_albergue_sigue_a_las_plazas_y_usa_el_precio_de_vivienda():
    s, finales = sup.resolver(ctx_local(Sector.ALBERGUE), {"plazas": 40})
    v = _valores(finales)
    assert v["superficie_m2"].valor == 40 * sup.M2_POR_PLAZA
    assert v["precio_alquiler_m2"].valor == pytest.approx(2.0)          # una casa entera: sin relación local/piso
    assert s.alquiler_mes == round(40 * sup.M2_POR_PLAZA * 2.0, -1)


def test_sin_precio_del_municipio_vuelve_al_alquiler_fijo_marcado_como_supuesto():
    v = _valores(sup.por_defecto(ctx_local(inmueble=None)))
    assert v["alquiler_mes"].origen == "supuesto" and v["alquiler_mes"].valor == 900
    assert "superficie_m2" not in v and "compra_local" not in v


def test_el_coste_variable_sale_de_la_eee_cuando_hay_dato():
    v = _valores(sup.por_defecto(ctx_local(gastos=GASTOS)))
    assert v["coste_variable_pct"].valor == 0.42 and v["coste_variable_pct"].fuente_id == "ine-eee"
    assert "6,4 %" in v["alquiler_mes"].nota and "11 %" in v["otros_fijos_mes"].nota
    sin = _valores(sup.por_defecto(ctx_local()))
    assert sin["coste_variable_pct"].origen == "supuesto"


def test_ocupacion_del_albergue_sigue_a_los_peregrinos_por_plaza():
    from app.dominio.supuestos import factor_ocupacion
    # en la media gallega, la media del INE; el doble de peregrinos por plaza, √2; los extremos se acotan
    assert factor_ocupacion(330 * 100, 70, 30, 330) == pytest.approx(1.0)
    assert factor_ocupacion(660 * 100, 70, 30, 330) == pytest.approx(1.41)
    assert factor_ocupacion(10, 500, 30, 330) == 0.5
    assert factor_ocupacion(10**7, 0, 30, 330) == 1.6
    assert factor_ocupacion(1000, 0, 30, 0) == 1.0           # sin referencia, la media


def test_equipo_por_defecto_atiende_la_demanda_media_en_medias_jornadas():
    from app.dominio.supuestos import demanda_media_dia, equipo_para
    reparto = tuple(d / 365 for d in DIAS_MES)
    # 36.500 al año = 100 al día; 25 % entra + 30 locales = 55 clientes
    assert demanda_media_dia(36_500, reparto, (True,) * 12, 0.25, 30) == pytest.approx(55)
    assert equipo_para(55, 60, 2) == 2                        # no baja del mínimo del sector
    assert equipo_para(250, 60, 2) == 4.5                     # 250 / 60 = 4,17 → 4,5
    assert equipo_para(10_000, 60, 2) == 8                    # tope
