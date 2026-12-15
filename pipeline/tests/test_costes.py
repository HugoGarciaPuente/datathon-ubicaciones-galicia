"""Cálculo del precio del inmueble: tramos de población y alquiler por m² de SERPAVI."""
import pytest

from camino_etl.costes import alquiler_m2, tramo


def test_los_tramos_son_los_de_la_estadistica_de_fianzas():
    assert [tramo(p) for p in (None, 1200, 4999, 5000, 19_999, 20_000, 49_999, 50_000)] == [
        "<5000", "<5000", "<5000", "5000-20000", "5000-20000", "20000-50000", "20000-50000", "50000+"]


def test_el_alquiler_por_m2_divide_cada_renta_por_la_superficie_mediana():
    m = {("PRECIO", "COLECTIVA", "MEDIANA"): 300.0, ("PRECIO", "COLECTIVA", "PERCENT25"): 240.0,
         ("PRECIO", "COLECTIVA", "PERCENT75"): 360.0, ("SUPERFICIE", "COLECTIVA", "MEDIANA"): 100.0}
    assert alquiler_m2(m) == pytest.approx((3.0, 2.4, 3.6))


def test_sin_superficie_no_hay_alquiler():
    assert alquiler_m2({("PRECIO", "COLECTIVA", "MEDIANA"): 300.0}) is None
