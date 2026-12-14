"""Supuestos por defecto y su procedencia: lo que se puede tocar, lo que no y cómo se marca."""
import pytest

from app.dominio import supuestos as sup
from app.dominio.viabilidad import Sector, simular

REPARTO = tuple([1 / 12] * 12)
OCUPACION = tuple([0.3] * 12)


def ctx(sector=Sector.BAR, competidores=0, peregrinos=36_500.0):
    return sup.Contexto(sector=sector, peregrinos_anuales=peregrinos, reparto_mensual=REPARTO,
                        ocupacion_albergues=OCUPACION, coste_laboral_mes=1800.0, competidores_300m=competidores)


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
