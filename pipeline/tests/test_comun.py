import numpy as np

from camino_etl.comun import key_from_xy, xy_from_key


def test_la_clave_de_celda_devuelve_el_centro_de_su_kilometro():
    # dos puntos del mismo km cuadrado (EPSG:3035) comparten clave y el centro cae a 500 m de las esquinas
    x = np.array([2_950_001.0, 2_950_999.0, 2_951_000.0])
    y = np.array([2_350_400.0, 2_350_400.0, 2_350_400.0])
    k = key_from_xy(x, y)
    assert k[0] == k[1] != k[2]
    cx, cy = xy_from_key(k)
    assert (cx[0], cy[0]) == (2_950_500.0, 2_350_500.0)
    assert cx[2] == 2_951_500.0
