"""Motor probabilístico de viabilidad (Monte Carlo correlacionado con NumPy).

Propagación de incertidumbre anclada en datos reales:
- Alquiler / compra: distribución log-normal ajustada a los percentiles P25–P75 de SERPAVI/MIVAU
  (ensanchada si el municipio usa sustituto provincial o tiene pocos contratos).
- Demanda peregrina: volatilidad real interanual de la ruta (2023–2025) + incertidumbre espacial del reparto.
- Captura / ocupación: dispersión calibrada con la completitud de OSM (o variabilidad EOA del INE en albergues).
- Correlación entre factores mediante cópula gaussiana (Cholesky).
- Regla de respeto al usuario: cualquier variable editada por el usuario colapsa su varianza a 0 (valor exacto),
  mientras las demás siguen propagando su incertidumbre real.

Dominio puro: sin E/S ni base de datos. 2.500 trayectorias × 12 meses en ~10 ms.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.dominio.viabilidad import DIAS_MES, HORIZONTE_MESES, Sector, Supuestos
from app.i18n import t

Z_75 = 0.67448975  # cuantíl normal del percentil 75

# Matriz de correlación (cópula gaussiana) entre [demanda, captura_o_ocup, ticket, coste_var, alquiler_y_fijos, personal]
_CORR = np.array([
    [1.00,  0.20,  0.25, -0.10,  0.20,  0.10],
    [0.20,  1.00,  0.10,  0.00,  0.05,  0.00],
    [0.25,  0.10,  1.00,  0.15,  0.15,  0.15],
    [-0.10, 0.00,  0.15,  1.00,  0.10,  0.10],
    [0.20,  0.05,  0.15,  0.10,  1.00,  0.20],
    [0.10,  0.00,  0.15,  0.10,  0.20,  1.00],
], dtype=float)
_CHOL = np.linalg.cholesky(_CORR)


@dataclass(frozen=True)
class Incertidumbre:
    """Parámetros de dispersión real por punto (todos derivados de fuentes oficiales o del modelo)."""

    sigma_demanda: float = 0.16            # volatilidad de peregrinos + reparto espacial
    deriva_demanda: float = 0.0            # tendencia anual conservadora de la ruta (acotada a ±5 %)
    sigma_captura: float = 0.18            # incertidumbre en captura o factor de ocupación
    sigma_locales: float = 0.22            # incertidumbre en clientes locales/día
    sigma_ticket: float = 0.08             # variación de ticket medio
    sigma_coste_var: float = 0.08          # variación de consumos/ventas
    sigma_alquiler: float = 0.20           # log-normal ajustada a P25–P75 de SERPAVI
    sigma_compra: float = 0.18             # log-normal ajustada a P25–P75 de MIVAU
    sigma_personal: float = 0.06           # dispersión de coste laboral (ETCL)
    sigma_otros_fijos: float = 0.12        # dispersión de otros gastos fijos
    local_en_propiedad: bool = False
    compra_local_eur: float = 0.0
    claves_usuario: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SensibilidadGlobal:
    variable: str
    etiqueta: str
    prcc: float        # correlación parcial de rangos en [-1, 1]
    peso_pct: float    # contribución relativa normalizada en [0, 1]


@dataclass(frozen=True)
class ResultadoProbabilistico:
    n_simulaciones: int
    probabilidad_rentable: float               # P(EBITDA > 0)
    probabilidad_recuperacion_5a: float        # P(payback <= 60 meses)
    percentiles_resultado: dict[str, float]    # p10, p25, p50, p75, p90
    media_resultado: float
    desviacion_resultado: float
    cvar_5_resultado: float                    # media del peor 5 % de escenarios
    percentiles_ventas: dict[str, float]       # p10, p50, p90
    percentiles_mes_p10: tuple[float, ...]
    percentiles_mes_p50: tuple[float, ...]
    percentiles_mes_p90: tuple[float, ...]
    colchon_caja_p50: float                    # máxima caída acumulada de caja en el año tipo (mediana)
    colchon_caja_p95: float                    # colchón recomendado para aguantar el invierno (percentil 95)
    meses_recuperacion_p10: int | None
    meses_recuperacion_p50: int | None
    meses_recuperacion_p90: int | None
    sensibilidad_global: tuple[SensibilidadGlobal, ...]
    variables_fijadas: tuple[str, ...]


def sigma_desde_iqr(p25: float, p75: float, sustituto: bool = False, contratos: int | None = None) -> float:
    """Ajusta σ log-normal a partir de P25 y P75 reales; ensancha si el dato municipal es sustituto o escaso."""
    base = 0.22 if p25 <= 0 or p75 <= p25 else math.log(p75 / p25) / (2.0 * Z_75)
    if sustituto:
        base *= 1.25
    elif contratos is not None and contratos < 15:
        base *= 1.15
    return float(min(0.45, max(0.08, base)))


def semilla_estable(*partes: Any) -> int:
    """Semilla determinista de 32 bits para que dos llamadas iguales devuelvan exactamente las mismas cifras."""
    h = hashlib.blake2b("|".join(str(p) for p in partes).encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(h, "little")


def _lognormal(z: np.ndarray, media: float, sigma: float) -> np.ndarray:
    """Genera factores log-normales con mediana exacta = media (sesgo controlado)."""
    if sigma <= 0 or media <= 0:
        return np.full(len(z), max(media, 0.0), dtype=float)
    return media * np.exp(sigma * z)


def generar_muestras(n: int, semilla: int) -> tuple[np.ndarray, ...]:
    """Genera las 8 normales correlacionadas de Monte Carlo una sola vez para reutilizarlas entre candidatos."""
    rng = np.random.default_rng(semilla)
    Z = rng.standard_normal((n, 6)) @ _CHOL.T
    z_dem, z_cap, z_tick, z_cvar, z_alq, z_pers = (Z[:, i] for i in range(6))
    z_loc = 0.35 * z_dem + math.sqrt(1 - 0.35**2) * rng.standard_normal(n)
    z_ofi = 0.25 * z_alq + math.sqrt(1 - 0.25**2) * rng.standard_normal(n)
    return z_dem, z_cap, z_tick, z_cvar, z_alq, z_pers, z_loc, z_ofi


def _meses_recuperacion_vec(inversion: np.ndarray, res_mes: np.ndarray, meses_abiertos: tuple[bool, ...]) -> np.ndarray:
    """Vectoriza `meses_hasta_recuperar` en O(12·N) sin alojar matrices (N, 120). Devuelve -1 si supera HORIZONTE_MESES."""
    inicio = meses_abiertos.index(True)
    orden = [(inicio + k) % 12 for k in range(12)]
    flujos = res_mes[:, orden]                                 # (N, 12)
    cum12 = np.cumsum(flujos, axis=1)                          # (N, 12)
    anual = cum12[:, 11]                                       # (N,)
    pico12 = np.max(cum12, axis=1)                             # (N,)
    max_anios = HORIZONTE_MESES // 12

    n = len(inversion)
    out = np.full(n, -1, dtype=np.int32)
    cero = inversion <= 0.0
    out[cero] = 0

    en_anio0 = (~cero) & (pico12 >= inversion)
    if np.any(en_anio0):
        alcanza0 = cum12[en_anio0] >= inversion[en_anio0, None]
        out[en_anio0] = np.argmax(alcanza0, axis=1) + 1

    post = (~cero) & (~en_anio0) & (anual > 0.0)
    if np.any(post):
        inv_p = inversion[post]
        anual_p = anual[post]
        pico_p = pico12[post]
        y = np.ceil((inv_p - pico_p) / anual_p).astype(np.int64)
        # Ajuste defensivo por redondeo en coma flotante
        y = np.where(y * anual_p + pico_p < inv_p, y + 1, y)
        valido = (y >= 1) & (y < max_anios)
        res_post = np.full(len(inv_p), -1, dtype=np.int32)
        if np.any(valido):
            yv = y[valido]
            alcanza_y = (yv * anual_p[valido])[:, None] + cum12[post][valido] >= inv_p[valido, None]
            res_post[valido] = (yv * 12 + np.argmax(alcanza_y, axis=1) + 1).astype(np.int32)
        out[post] = res_post
    return out


def _peor_racha_caja(res_mes: np.ndarray) -> np.ndarray:
    """Máxima caída acumulada de caja (en € positivos) en un ciclo anual repetido (captura racha nov–feb)."""
    doble = np.concatenate([res_mes, res_mes], axis=1)         # (N, 24) para capturar rachas que cruzan diciembre→enero
    peor = np.zeros(res_mes.shape[0], dtype=float)
    racha = np.zeros(res_mes.shape[0], dtype=float)
    for k in range(24):
        racha = np.minimum(0.0, racha + doble[:, k])
        peor = np.minimum(peor, racha)
    return -peor


def _rangos(x: np.ndarray) -> np.ndarray:
    """Rangos medios sin depender de scipy.stats (compatible con backend ligero solo con NumPy)."""
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(1, len(x) + 1, dtype=float)
    return ranks


def _prcc(X_cols: list[tuple[str, str, np.ndarray]], y: np.ndarray) -> tuple[SensibilidadGlobal, ...]:
    """Correlación parcial de rangos (PRCC) de cada variable estocástica respecto al EBITDA anual."""
    activas = [(k, etq, arr) for k, etq, arr in X_cols if float(np.std(arr)) > 1e-12]
    if not activas or float(np.std(y)) <= 1e-12:
        return ()
    R = np.column_stack([_rangos(arr) for _, _, arr in activas])
    ry = _rangos(y)
    # Estandarizar rangos y resolver correlación parcial vía matriz de precisión (inversa de correlación)
    M = np.column_stack([R, ry])
    C = np.corrcoef(M, rowvar=False)
    # Regularización mínima para estabilidad numérica si dos variables son casi colineales
    C = C + np.eye(C.shape[0]) * 1e-6
    try:
        P = np.linalg.pinv(C)
    except np.linalg.LinAlgError:
        return ()
    p = len(activas)
    prccs = []
    for i, (k, etq, _) in enumerate(activas):
        denom = math.sqrt(max(abs(P[i, i] * P[p, p]), 1e-12))
        val = float(np.clip(-P[i, p] / denom, -1.0, 1.0))
        prccs.append((k, etq, val))
    suma = sum(abs(v) for _, _, v in prccs) or 1.0
    out = [SensibilidadGlobal(k, etq, round(v, 3), round(abs(v) / suma, 3)) for k, etq, v in prccs]
    out.sort(key=lambda s: -abs(s.prcc))
    return tuple(out)


def _percentiles_meses_triple(meses: np.ndarray) -> tuple[int | None, int | None, int | None]:
    """Calcula P10, P50 y P90 de meses de recuperación ordenando una sola vez."""
    orden = np.sort(np.where(meses < 0, float("inf"), meses.astype(float)))
    ultimo = len(orden) - 1
    out: list[int | None] = []
    for q in (0.10, 0.50, 0.90):
        v = float(orden[min(ultimo, int(round(q * ultimo)))])
        out.append(None if not math.isfinite(v) else int(round(v)))
    return out[0], out[1], out[2]


def simular_montecarlo(
    s: Supuestos,
    inc: Incertidumbre,
    n: int = 2500,
    semilla: int = 42,
    empleados_mes: tuple[float, ...] | None = None,
    *,
    solo_metricas: bool = False,
    calcular_recuperacion: bool = True,
    muestras: tuple[np.ndarray, ...] | None = None,
) -> ResultadoProbabilistico:
    """Ejecuta N trayectorias mensuales correlacionadas y devuelve distribución, riesgo y sensibilidad PRCC."""
    if muestras is not None:
        z_dem, z_cap, z_tick, z_cvar, z_alq, z_pers, z_loc, z_ofi = muestras
    else:
        z_dem, z_cap, z_tick, z_cvar, z_alq, z_pers, z_loc, z_ofi = generar_muestras(n, semilla)

    fijas = inc.claves_usuario
    # Cualquier parámetro editado por el usuario fija su valor (σ = 0)
    sig_dem = 0.0 if "peregrinos_anuales" in fijas else inc.sigma_demanda
    deriva = 0.0 if "peregrinos_anuales" in fijas else inc.deriva_demanda
    sig_cap = 0.0 if (
        ("factor_ocupacion" in fijas) if s.sector is Sector.ALBERGUE else ("captura_pct" in fijas)
    ) else inc.sigma_captura
    sig_loc = 0.0 if "clientes_locales_dia" in fijas else inc.sigma_locales
    sig_tick = 0.0 if "ticket_medio" in fijas else inc.sigma_ticket
    sig_cvar = 0.0 if "coste_variable_pct" in fijas else inc.sigma_coste_var
    sig_alq = 0.0 if (inc.local_en_propiedad or "alquiler_mes" in fijas or "precio_alquiler_m2" in fijas) else inc.sigma_alquiler
    sig_comp = 0.0 if (not inc.local_en_propiedad or "precio_compra_m2" in fijas) else inc.sigma_compra
    sig_pers = 0.0 if ("coste_empleado_mes" in fijas or "empleados" in fijas) else inc.sigma_personal
    sig_ofi = 0.0 if "otros_fijos_mes" in fijas else inc.sigma_otros_fijos

    peregrinos = _lognormal(z_dem, s.peregrinos_anuales * (1.0 + deriva), sig_dem)
    ticket = _lognormal(z_tick, s.ticket_medio, sig_tick)
    coste_var_pct = np.clip(_lognormal(z_cvar, s.coste_variable_pct, sig_cvar), 0.0, 0.98)
    coste_emp = _lognormal(z_pers, s.coste_empleado_mes, sig_pers)
    alquiler = _lognormal(z_alq, s.alquiler_mes, sig_alq) if not inc.local_en_propiedad else np.zeros(n)
    otros_fijos = _lognormal(z_ofi, s.otros_fijos_mes, sig_ofi)

    if inc.local_en_propiedad and inc.compra_local_eur > 0:
        inv_base = max(0.0, s.inversion_inicial - inc.compra_local_eur)
        compra_sim = _lognormal(z_alq, inc.compra_local_eur, sig_comp)
        inversion = inv_base + compra_sim
    else:
        inversion = np.full(n, s.inversion_inicial, dtype=float)

    dias = np.array(DIAS_MES, dtype=float)                     # (12,)
    reparto = np.array(s.reparto_mensual, dtype=float)         # (12,)
    abiertos = np.array(s.meses_abiertos, dtype=bool)          # (12,)
    emp_vec = np.array(empleados_mes if empleados_mes is not None else (s.empleados,) * 12, dtype=float)  # (12,)

    pasan_dia = peregrinos[:, None] * (reparto / dias)[None, :]   # (N, 12)
    if s.sector is Sector.ALBERGUE:
        f_ocup = _lognormal(z_cap, s.factor_ocupacion, sig_cap)
        ocup_base = np.array(s.ocupacion_mensual, dtype=float)    # (12,)
        ocupadas = s.plazas * np.minimum(1.0, ocup_base[None, :] * f_ocup[:, None])
        ocupadas = np.minimum(ocupadas, pasan_dia)
        unidades_mes = np.where(abiertos[None, :], ocupadas * dias[None, :], 0.0)
        var_dem_clave, var_dem_arr = ("ocupacion", f_ocup)
    else:
        captura = np.clip(_lognormal(z_cap, s.captura_pct, sig_cap), 0.0, 1.0)
        locales = _lognormal(z_loc, s.clientes_locales_dia, sig_loc)
        demanda_dia = pasan_dia * captura[:, None] + locales[:, None]
        if s.capacidad_persona_dia > 0:
            tope = emp_vec[None, :] * s.capacidad_persona_dia
            atendidos = np.minimum(demanda_dia, tope)
        else:
            atendidos = demanda_dia
        unidades_mes = np.where(abiertos[None, :], atendidos * dias[None, :], 0.0)
        var_dem_clave, var_dem_arr = ("peregrinos_captados", captura)

    ventas_mes = unidades_mes * ticket[:, None]
    var_mes = ventas_mes * coste_var_pct[:, None]
    pers_mes = np.where(abiertos[None, :], emp_vec[None, :] * coste_emp[:, None], 0.0)
    fijos_mes = (alquiler + otros_fijos)[:, None]
    res_mes = ventas_mes - var_mes - pers_mes - fijos_mes

    res_anual = res_mes.sum(axis=1)
    colchon = _peor_racha_caja(res_mes)
    col_p50, col_p95 = np.percentile(colchon, [50, 95])

    if calcular_recuperacion:
        meses_rec = _meses_recuperacion_vec(inversion, res_mes, s.meses_abiertos)
        prob_rec_5a = round(float(np.mean((meses_rec >= 0) & (meses_rec <= 60))), 3)
        rec_p10, rec_p50, rec_p90 = _percentiles_meses_triple(meses_rec)
    else:
        prob_rec_5a = 0.0
        rec_p10 = rec_p50 = rec_p90 = None

    if solo_metricas:
        p10, p25, p50, p75, p90 = np.percentile(res_anual, [10, 25, 50, 75, 90])
        ceros12 = (0.0,) * 12
        return ResultadoProbabilistico(
            n_simulaciones=n,
            probabilidad_rentable=round(float(np.mean(res_anual > 0.0)), 3),
            probabilidad_recuperacion_5a=prob_rec_5a,
            percentiles_resultado={"p10": float(p10), "p25": float(p25), "p50": float(p50), "p75": float(p75), "p90": float(p90)},
            media_resultado=0.0,
            desviacion_resultado=0.0,
            cvar_5_resultado=0.0,
            percentiles_ventas={"p10": 0.0, "p50": 0.0, "p90": 0.0},
            percentiles_mes_p10=ceros12,
            percentiles_mes_p50=ceros12,
            percentiles_mes_p90=ceros12,
            colchon_caja_p50=float(col_p50),
            colchon_caja_p95=float(col_p95),
            meses_recuperacion_p10=rec_p10,
            meses_recuperacion_p50=rec_p50,
            meses_recuperacion_p90=rec_p90,
            sensibilidad_global=(),
            variables_fijadas=tuple(sorted(fijas)),
        )

    ventas_anual = ventas_mes.sum(axis=1)
    umbral_5, p10, p25, p50, p75, p90 = np.percentile(res_anual, [5, 10, 25, 50, 75, 90])
    vp10, vp50, vp90 = np.percentile(ventas_anual, [10, 50, 90])
    cola = res_anual[res_anual <= umbral_5]
    cvar_5 = float(np.mean(cola)) if len(cola) else float(umbral_5)
    mes_p10, mes_p50, mes_p90 = np.percentile(res_mes, [10, 50, 90], axis=0)

    # PRCC sobre las fuentes de incertidumbre relevantes
    cols_prcc: list[tuple[str, str, np.ndarray]] = [
        ("peregrinos_anuales", t("sens.peregrinos_anuales"), peregrinos),
        (var_dem_clave, t("sens.ocupacion" if s.sector is Sector.ALBERGUE else "sens.peregrinos_captados"), var_dem_arr),
        ("ticket_medio", t("sens.ticket_medio.albergue" if s.sector is Sector.ALBERGUE else "sens.ticket_medio"), ticket),
        ("coste_variable_pct", t("sens.coste_variable_pct"), coste_var_pct),
        ("personal", t("sens.personal"), coste_emp),
        ("alquiler_mes", t("sens.alquiler_mes"), alquiler),
        ("otros_fijos_mes", t("sens.otros_fijos_mes"), otros_fijos),
    ]
    if s.sector is not Sector.ALBERGUE:
        cols_prcc.append(("clientes_locales_dia", t("sens.clientes_locales_dia"), locales))

    return ResultadoProbabilistico(
        n_simulaciones=n,
        probabilidad_rentable=round(float(np.mean(res_anual > 0.0)), 3),
        probabilidad_recuperacion_5a=prob_rec_5a,
        percentiles_resultado={"p10": float(p10), "p25": float(p25), "p50": float(p50), "p75": float(p75), "p90": float(p90)},
        media_resultado=float(np.mean(res_anual)),
        desviacion_resultado=float(np.std(res_anual)),
        cvar_5_resultado=cvar_5,
        percentiles_ventas={"p10": float(vp10), "p50": float(vp50), "p90": float(vp90)},
        percentiles_mes_p10=tuple(float(x) for x in mes_p10),
        percentiles_mes_p50=tuple(float(x) for x in mes_p50),
        percentiles_mes_p90=tuple(float(x) for x in mes_p90),
        colchon_caja_p50=float(col_p50),
        colchon_caja_p95=float(col_p95),
        meses_recuperacion_p10=rec_p10,
        meses_recuperacion_p50=rec_p50,
        meses_recuperacion_p90=rec_p90,
        sensibilidad_global=_prcc(cols_prcc, res_anual),
        variables_fijadas=tuple(sorted(fijas)),
    )
