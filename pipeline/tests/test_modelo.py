"""Tests unitarios de las funciones puras del modelo espacial y ML."""
import numpy as np

from camino_etl.modelo import (
    cuota_huff_punto,
    devianza_poisson,
    ece_calibracion,
    factor_etapa_albergue,
    kernel_gaussiano,
)


def test_devianza_poisson_cero_si_perfecta():
    obs = np.array([0.0, 1.0, 3.0, 5.0])
    assert devianza_poisson(obs, obs) < 1e-4
    assert devianza_poisson(np.full_like(obs, 2.0), obs) > 0.5


def test_ece_calibracion_en_rango():
    y = np.array([0, 0, 1, 1])
    assert ece_calibracion(np.array([0.0, 0.0, 1.0, 1.0]), y) == 0.0
    assert ece_calibracion(np.array([1.0, 1.0, 0.0, 0.0]), y) == 1.0


def test_kernel_gaussiano_decrece_con_distancia():
    target = np.array([[0.0, 0.0], [1000.0, 0.0], [5000.0, 0.0]])
    src = np.array([[0.0, 0.0]])
    k = kernel_gaussiano(target, src, sigma_m=1000.0)
    assert k[0] == 1.0
    assert 0.5 < k[1] < 0.7
    assert k[2] == 0.0


def test_cuota_huff_baja_con_competencia_y_latentes_y_sube_en_etapa():
    xy = np.array([[0.0, 0.0], [0.0, 0.0]])
    sin_comp, _ = cuota_huff_punto(xy, np.array([0.0, 1.0]), np.empty((0, 2)), np.array([0.0, 0.0]))
    assert sin_comp[0] == 1.0 and sin_comp[1] == 1.0

    con_rival, canib = cuota_huff_punto(xy, np.array([0.0, 1.0]), np.array([[200.0, 0.0]]), np.array([0.0, 0.0]))
    assert con_rival[1] > con_rival[0]  # final de etapa capta mayor cuota frente al mismo rival
    assert 0.0 < canib[0] < 1.0

    con_latentes, _ = cuota_huff_punto(xy, np.array([0.0, 0.0]), np.empty((0, 2)), np.array([0.0, 2.0]))
    assert con_latentes[1] < con_latentes[0]


def test_factor_etapa_albergue_monotono_decreciente():
    f = factor_etapa_albergue(np.array([0.0, 1.0, 5.0, 15.0]))
    assert f[0] > f[1] > f[2] > f[3]
    assert 1.15 <= f[0] <= 1.25
    assert 0.75 <= f[3] <= 0.85
