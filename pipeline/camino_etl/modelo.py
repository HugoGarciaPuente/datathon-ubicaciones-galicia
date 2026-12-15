"""Modelo espacial y de aprendizaje automático para O camiño das oportunidades.

Para cada tramo (cada 500 m del Camino) y sector (alojamiento, bar, restaurante, tienda):
  1. Ingeniería espacial y socioeconómica: flujo de peregrinos, geometría de etapas (distancia a final de etapa,
     posición en etapa, últimos 100 km), demografía/renta (INE), turismo y dinamismo empresarial (VTE, CODEM, EMCR),
     densidades kernel continuas de servicios complementarios e índice de completitud de OSM.
  2. Etapa 1 — Oferta esperada λ (benchmark fuera de muestra por Camino con GroupKFold):
     compara HGB Poisson (v2.0), HGB Poisson monotónico, LightGBM Poisson monotónico y Tweedie GLM; selecciona por
     devianza de Poisson OOF en tramos del Camino.
  3. Etapa 2 — Probabilidad calibrada de apertura (benchmark GroupKFold + split temporal 2023→2024 vs 2024→2026):
     compara Regresión Logística v2.0 (4 vars), Logística enriquecida calibrada y LightGBM calibrado; reporta
     ROC-AUC (IC 95 % bootstrap), PR-AUC, Brier Score, ECE, estudio de ablación y análisis de error por slices.
  4. Acoplamiento espacial con el motor económico:
     - Competencia efectiva Empirical Bayes (contracción hacia λ según completitud OSM para evitar falsos ceros).
     - Cuota gravitatoria de Huff sobre el vecindario del Camino con efecto etapa.
     - Demanda local estimada por contrafactual ML λ(flujo=0).
     - Factor de etapa para ocupación de albergues.
  5. Explicabilidad local (TreeSHAP exacto de LightGBM agrupado en bloques comprensibles) y tramos gemelos (k-NN).
"""
from __future__ import annotations

import json
import warnings
from typing import Any

import geopandas as gpd
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, TweedieRegressor
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from camino_etl.comun import PROC as PROC_RAIZ
from camino_etl.comun import log

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

PROC = PROC_RAIZ / "camino"
OUTD = PROC / "modelo"

SECTORES: dict[str, dict[str, Any]] = {
    "alojamiento": {"nombre": "Alojamiento", "fuente": "REAT", "t0": "2025-03", "t1": "2026-11", "ta": None},
    "bar": {"nombre": "Bar / cafetería", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
    "restaurante": {"nombre": "Restaurante", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
    "tienda": {"nombre": "Tienda de alimentación", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
}
OSM_FOR = {"2023-01": "2023-01", "2024-01": "2024-01", "2025-03": "2024-01", "2026-11": "2026-11"}
REAT_FOR = {"2023-01": "2025-03", "2024-01": "2025-03", "2025-03": "2025-03", "2026-11": "2026-11"}

# Referencia sectorial de clientes locales/día (mediana gallega) y cotas plausibles
LOCALES_REF = {"bar": (30.0, 4.0, 140.0), "restaurante": (15.0, 2.0, 80.0), "tienda": (40.0, 5.0, 160.0)}

BASE_COLS = ["log_flujo", "dist_santiago_km", "n_caminos", "pob_celda", "pob_2km", "pob_5km", "renta", "imd_max",
             "edificios_300m", "nucleos_1km", "dist_pueblo_km"]
ETAPA_COLS = ["en_ultimos_100km", "dist_fin_etapa_km", "es_fin_etapa", "pos_en_etapa"]
INE_COLS = ["plazas_turisticas_hab", "crecimiento_neto_emp", "crecimiento_neto_aut", "saldo_migratorio_rel"]
STATIC = BASE_COLS + ETAPA_COLS + INE_COLS

# Restricciones de monotonicidad físicamente justificadas (+1 crece, -1 decrece, 0 libre)
MONOTONIA = {
    "log_flujo": 1, "pob_celda": 1, "pob_2km": 1, "pob_5km": 1, "edificios_300m": 1,
    "es_fin_etapa": 1, "dist_fin_etapa_km": -1, "dist_pueblo_km": -1,
}

LABEL = {
    "log_flujo": "Peregrinos al año (log)", "dist_santiago_km": "Distancia a Santiago", "n_caminos": "Caminos que confluyen",
    "en_ultimos_100km": "Últimos 100 km", "dist_fin_etapa_km": "Distancia a final de etapa",
    "es_fin_etapa": "En final de etapa", "pos_en_etapa": "Posición en la etapa",
    "pob_celda": "Población en el km²", "pob_2km": "Población a 2 km", "pob_5km": "Población a 5 km",
    "renta": "Renta por persona", "imd_max": "Tráfico de la carretera", "edificios_300m": "Edificios a 300 m",
    "nucleos_1km": "Núcleos a 1 km", "dist_pueblo_km": "Distancia al pueblo más cercano",
    "plazas_turisticas_hab": "Plazas turísticas (VTE)", "crecimiento_neto_emp": "Dinamismo empresas (CODEM)",
    "crecimiento_neto_aut": "Dinamismo autónomos (CODEM)", "saldo_migratorio_rel": "Saldo migratorio (EMCR)",
    "alojamiento_k1": "Alojamientos cercanos", "bar_k1": "Bares cercanos", "restaurante_k1": "Restaurantes cercanos",
    "tienda_k1": "Tiendas cercanas", "farmacia_k1": "Farmacias cercanas", "albergue_osm_k1": "Albergues cercanos",
}

BLOQUE_SHAP = {
    "log_flujo": "peregrinos", "dist_santiago_km": "peregrinos", "n_caminos": "peregrinos", "en_ultimos_100km": "peregrinos",
    "dist_fin_etapa_km": "etapa", "es_fin_etapa": "etapa", "pos_en_etapa": "etapa",
    "pob_celda": "mercado_local", "pob_2km": "mercado_local", "pob_5km": "mercado_local", "renta": "mercado_local",
    "imd_max": "mercado_local", "edificios_300m": "mercado_local", "nucleos_1km": "mercado_local",
    "dist_pueblo_km": "mercado_local", "plazas_turisticas_hab": "mercado_local",
    "crecimiento_neto_emp": "dinamismo", "crecimiento_neto_aut": "dinamismo", "saldo_migratorio_rel": "dinamismo",
}


def devianza_poisson(pred: np.ndarray, obs: np.ndarray) -> float:
    pred = np.clip(pred, 1e-6, None)
    pos = obs > 0
    termino = np.zeros_like(obs, dtype=float)
    termino[pos] = obs[pos] * np.log(obs[pos] / pred[pos])
    return float(2.0 * np.mean(termino - (obs - pred)))


def ece_calibracion(prob: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error (ECE) sobre bins uniformes en [0, 1]."""
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y)
    if n == 0:
        return 0.0
    for i in range(n_bins):
        m = (prob >= bins[i]) & (prob < bins[i + 1] if i < n_bins - 1 else prob <= bins[i + 1])
        if np.any(m):
            ece += (m.sum() / n) * abs(float(y[m].mean()) - float(prob[m].mean()))
    return float(ece)


def kernel_gaussiano(xy_target: np.ndarray, xy_src: np.ndarray, sigma_m: float, radio_m: float | None = None) -> np.ndarray:
    """Suma de pesos gaussianos exp(-d²/(2σ²)) alrededor de cada punto objetivo."""
    if len(xy_src) == 0:
        return np.zeros(len(xy_target), dtype=float)
    rmax = radio_m if radio_m is not None else 3.0 * sigma_m
    tree = cKDTree(xy_src)
    vecinos = tree.query_ball_point(xy_target, rmax)
    inv_2s2 = 1.0 / (2.0 * sigma_m * sigma_m)
    out = np.zeros(len(xy_target), dtype=float)
    for i, idxs in enumerate(vecinos):
        if idxs:
            diff = xy_src[idxs] - xy_target[i]
            d2 = np.einsum("ij,ij->i", diff, diff)
            out[i] = float(np.sum(np.exp(-d2 * inv_2s2)))
    return out


def cuota_huff_punto(
    xy_target: np.ndarray,
    es_fin_etapa: np.ndarray,
    xy_comp: np.ndarray,
    comp_latentes: np.ndarray,
    radio_m: float = 3000.0,
    escala_m: float = 500.0,
    beta: float = 1.6,
) -> tuple[np.ndarray, np.ndarray]:
    """Modelo gravitatorio de Huff continuo con corrección Empirical Bayes de competidores latentes.

    Devuelve (cuota_huff, canibalizacion_pct) para cada punto candidato si se abre un nuevo local allí.
    """
    n = len(xy_target)
    atractivo = 1.0 + 0.35 * es_fin_etapa
    peso_comp = np.zeros(n, dtype=float)
    if len(xy_comp) > 0:
        tree = cKDTree(xy_comp)
        vecinos = tree.query_ball_point(xy_target, radio_m)
        for i, idxs in enumerate(vecinos):
            if idxs:
                diff = xy_comp[idxs] - xy_target[i]
                d = np.hypot(diff[:, 0], diff[:, 1])
                peso_comp[i] = float(np.sum((1.0 + d / escala_m) ** (-beta)))
    # Competidores latentes estimados por Empirical Bayes (media espacial a 600 m)
    peso_latente = np.maximum(0.0, comp_latentes) * ((1.0 + 600.0 / escala_m) ** (-beta))
    total_rival = peso_comp + peso_latente
    cuota = atractivo / (atractivo + total_rival)
    canibalizacion = total_rival / (atractivo + total_rival)
    return np.clip(cuota, 0.02, 1.0), np.clip(canibalizacion, 0.0, 0.98)


def factor_etapa_albergue(dist_fin_etapa_km: np.ndarray) -> np.ndarray:
    """Efecto de proximidad a final de etapa sobre la ocupación de un albergue (calibrado en torno a 1,0).

    En final de etapa (≤ 1,5 km) el atractivo de pernocta sube hasta ~1,20×; a mitad de etapa (~10–15 km) baja a ~0,80×.
    """
    d = np.clip(dist_fin_etapa_km, 0.0, 20.0)
    return np.round(0.78 + 0.42 * np.exp(-((d / 4.5) ** 1.4)), 3)


def enriquecer_puntos(P: pd.DataFrame, N: pd.DataFrame, mun: pd.DataFrame, etapas: gpd.GeoDataFrame) -> pd.DataFrame:
    """Añade geometría de etapas, variables municipales del INE y completitud de OSM a `P`."""
    P = P.copy()
    P["log_flujo"] = np.log1p(P.flujo)
    P["dist_santiago_km"] = P.dist_santiago_km.fillna(P.dist_santiago_km.max())
    P["en_ultimos_100km"] = ((~P.control) & (P.dist_santiago_km <= 105.0)).astype(float)

    # 1. Geometría de etapas (distancia al final de etapa de su ruta y posición en etapa)
    et_xy = np.c_[etapas.geometry.x.values, etapas.geometry.y.values]
    et_rutas = etapas.ruta_id.values
    dist_fin = np.full(len(P), 25.0, dtype=float)
    pos_etapa = np.full(len(P), 0.5, dtype=float)
    xy = np.c_[P.x.values, P.y.values]
    for ruta_id in sorted(set(et_rutas)):
        m_et = et_rutas == ruta_id
        if m_et.sum() == 0:
            continue
        t_et = cKDTree(et_xy[m_et])
        m_p = (~P.control.values) & (P.grupo.values == ruta_id)
        if not np.any(m_p):
            continue
        d1, _ = t_et.query(xy[m_p], k=min(2, int(m_et.sum())))
        if np.ndim(d1) == 1:
            dist_fin[m_p] = np.clip(d1 / 1000.0, 0.0, 25.0)
        else:
            dist_fin[m_p] = np.clip(d1[:, 0] / 1000.0, 0.0, 25.0)
            # Posición relativa entre los dos finales de etapa más cercanos: 1 cerca de final, 0 en punto medio
            suma = np.maximum(d1[:, 0] + d1[:, 1], 1.0)
            pos_etapa[m_p] = np.clip(1.0 - 2.0 * np.minimum(d1[:, 0], d1[:, 1]) / suma, 0.0, 1.0)
    P["dist_fin_etapa_km"] = dist_fin
    P["es_fin_etapa"] = ((~P.control.values) & (dist_fin <= 1.5)).astype(float)
    P["pos_en_etapa"] = pos_etapa

    # 2. Variables municipales del INE (VTE, CODEM, EMCR)
    m_idx = mun.set_index("ine")
    pob_m = P["CUMUN"].map(m_idx["poblacion"])
    plz_tur = P["CUMUN"].map(m_idx["plazas_turisticas"]).fillna(0.0)
    P["plazas_turisticas_hab"] = np.log1p(plz_tur / np.maximum(pob_m.fillna(500.0), 100.0) * 1000.0)
    for col in ("crecimiento_neto_emp", "crecimiento_neto_aut", "saldo_migratorio_rel"):
        P[col] = P["CUMUN"].map(m_idx[col])

    # 3. Completitud local de OSM (ratio de POIs OSM a 2 km frente a edificios/población y contraste con REAT)
    osm_ult = N[(N.fuente == "OSM") & (N.fecha == "2026-11")]
    reat_ult = N[(N.fuente == "REAT") & (N.fecha == "2026-11")]
    pois_2km = kernel_gaussiano(xy, np.c_[osm_ult.x.values, osm_ult.y.values], sigma_m=1200.0, radio_m=3000.0)
    reat_2km = kernel_gaussiano(xy, np.c_[reat_ult.x.values, reat_ult.y.values], sigma_m=1200.0, radio_m=3000.0)
    esperado_proxy = np.maximum(0.5, P.pob_2km.fillna(0.0).values / 350.0 + P.edificios_300m.fillna(0.0).values / 45.0 + 0.6 * reat_2km)
    ratio = pois_2km / esperado_proxy
    # Sigmoide suave en [0.25, 1.0]: 1.0 cuando OSM tiene densidad normal o alta, ~0.30 en rural sin mapear
    P["completitud_osm"] = np.round(np.clip(0.25 + 0.75 * (ratio / (ratio + 0.65)), 0.25, 1.0), 3)
    return P


def _monotonia(cols: list[str]) -> list[int]:
    return [MONOTONIA.get(c, 0) for c in cols]


def _modelos_etapa1(cols: list[str]) -> dict[str, Any]:
    mono = _monotonia(cols)
    return {
        "HGB Poisson (v2.0)": lambda: HistGradientBoostingRegressor(
            loss="poisson", max_iter=250, learning_rate=0.05, max_leaf_nodes=15,
            min_samples_leaf=30, l2_regularization=1.0, random_state=0,
        ),
        "HGB Poisson monotónico": lambda: HistGradientBoostingRegressor(
            loss="poisson", max_iter=250, learning_rate=0.05, max_leaf_nodes=15,
            min_samples_leaf=30, l2_regularization=1.5, monotonic_cst=mono, random_state=0,
        ),
        "LightGBM Poisson monotónico": lambda: lgb.LGBMRegressor(
            objective="poisson", n_estimators=250, learning_rate=0.05, num_leaves=15,
            min_child_samples=30, reg_lambda=2.0, subsample=0.85, colsample_bytree=0.85,
            monotone_constraints=mono, random_state=0, verbose=-1, n_jobs=-1,
        ),
        "Tweedie GLM": lambda: make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            TweedieRegressor(power=1.2, alpha=1.0, max_iter=500),
        ),
    }


def lam_oof_modelo(X: pd.DataFrame, y: np.ndarray, groups: np.ndarray, factory) -> np.ndarray:
    out = np.zeros(len(y), dtype=float)
    gkf = GroupKFold(n_splits=len(set(groups)))
    for tr, te in gkf.split(X, y, groups):
        m = factory()
        m.fit(X.iloc[tr], y[tr])
        out[te] = m.predict(X.iloc[te])
    return np.clip(out, 1e-4, None)


def _modelos_etapa2() -> dict[str, Any]:
    return {
        "Logística v2.0 (4 vars)": lambda: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                                         LogisticRegression(C=1.0, max_iter=2000)),
        "Logística enriquecida calibrada": lambda: CalibratedClassifierCV(
            make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)),
            method="sigmoid", cv=3,
        ),
        "LightGBM calibrado": lambda: CalibratedClassifierCV(
            lgb.LGBMClassifier(n_estimators=120, learning_rate=0.04, num_leaves=7, min_child_samples=30,
                               reg_lambda=3.0, subsample=0.8, colsample_bytree=0.8, random_state=0, verbose=-1, n_jobs=-1),
            method="sigmoid", cv=3,
        ),
    }


def metricas_clf(prob: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    y_int = y.astype(int)
    if y_int.sum() == 0 or y_int.all():
        return {"auc": None, "ap": None, "brier": None, "ece": None,
                "prevalencia": float(y_int.mean()) if len(y_int) else None,
                "top10": None, "top20": None, "n": int(y_int.sum())}
    order = np.argsort(-prob)
    k10, k20 = max(1, int(len(y_int) * 0.1)), max(1, int(len(y_int) * 0.2))
    rng, boots = np.random.default_rng(0), []
    for _ in range(300):
        b = rng.integers(0, len(y_int), len(y_int))
        if 0 < y_int[b].sum() < len(b):
            boots.append(roc_auc_score(y_int[b], prob[b]))
    p_clip = np.clip(prob, 0.0, 1.0)
    return {
        "auc": float(roc_auc_score(y_int, prob)),
        "auc_ic95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        "ap": float(average_precision_score(y_int, prob)),
        "brier": float(brier_score_loss(y_int, p_clip)),
        "ece": ece_calibracion(p_clip, y_int),
        "prevalencia": float(y_int.mean()),
        "top10": float(y_int[order[:k10]].sum() / y_int.sum()),
        "top20": float(y_int[order[:k20]].sum() / y_int.sum()),
        "n": int(y_int.sum()),
    }


def capture(score: np.ndarray, y: np.ndarray, steps: int = 50) -> list[list[float]]:
    order = np.argsort(-score)
    cum = np.cumsum(y[order]) / max(int(y.sum()), 1)
    xs = np.linspace(0, 1, steps + 1)[1:]
    return [[0, 0]] + [[round(float(x) * 100, 1), round(float(cum[int(x * len(y)) - 1]) * 100, 1)] for x in xs]


def calcular_treeshap_bloques(
    model_lgb: lgb.LGBMRegressor,
    X: pd.DataFrame,
    hueco_5km: np.ndarray,
) -> tuple[list[str], list[list[Any]]]:
    """Calcula contribuciones exactas TreeSHAP (en C++) agrupadas en 5 bloques legibles + importancia global."""
    contrib = np.asarray(model_lgb.predict(X, pred_contrib=True))  # (n, p + 1); última col = bias
    cols = list(X.columns)
    shap_vals = contrib[:, :-1]

    # Importancia global por variable (media de |TreeSHAP|)
    abs_mean = np.mean(np.abs(shap_vals), axis=0)
    tot = float(abs_mean.sum()) or 1.0
    importancias = sorted([[LABEL.get(c, c), round(float(v / tot), 4)] for c, v in zip(cols, abs_mean, strict=True)],
                          key=lambda d: -d[1])

    # Agrupación por bloque legible para cada punto
    bloques = ["peregrinos", "etapa", "mercado_local", "dinamismo", "servicios"]
    matriz = np.zeros((len(X), len(bloques)), dtype=float)
    for j, c in enumerate(cols):
        b = BLOQUE_SHAP.get(c, "servicios")
        matriz[:, bloques.index(b)] += shap_vals[:, j]

    # Añadir hueco competitivo como 6.º factor en escala comparable (z-score truncado)
    h_std = float(np.std(hueco_5km)) or 1.0
    h_norm = np.clip((hueco_5km - float(np.mean(hueco_5km))) / h_std * 0.35, -1.5, 1.5)
    bloques_todos = bloques + ["competencia"]
    matriz = np.c_[matriz, h_norm]

    factores_json = []
    for i in range(len(X)):
        fila = [{"factor": b, "impacto": round(float(matriz[i, k]), 3)} for k, b in enumerate(bloques_todos)]
        fila.sort(key=lambda d: -abs(d["impacto"]))
        factores_json.append(json.dumps(fila, ensure_ascii=False))
    return factores_json, importancias


def calcular_gemelos(
    P_ev: pd.DataFrame,
    own_t0_ev: np.ndarray,
    own_t1_ev: np.ndarray,
    y_open_ev: np.ndarray,
    surv_ev: np.ndarray,
    k: int = 3,
) -> list[str]:
    """Encuentra los `k` tramos gemelos más parecidos a > 3 km de distancia en espacio estandarizado de features."""
    feat_cols = ["log_flujo", "pob_2km", "renta", "dist_fin_etapa_km", "es_fin_etapa",
                 "dist_santiago_km", "edificios_300m", "plazas_turisticas_hab"]
    X = P_ev[feat_cols].copy()
    X = SimpleImputer(strategy="median").fit_transform(X)
    Z = StandardScaler().fit_transform(X)
    nn = NearestNeighbors(n_neighbors=min(40, len(P_ev)), metric="euclidean").fit(Z)
    dists, idxs = nn.kneighbors(Z)
    xy = np.c_[P_ev.x.values, P_ev.y.values]
    puntos = P_ev.punto.values
    lugares = P_ev.lugar.values
    municipios = P_ev.NMUN.values
    rutas = P_ev.grupo.values

    out = []
    for i in range(len(P_ev)):
        lista = []
        vistos_mun: set[str] = set()
        for d_feat, j in zip(dists[i], idxs[i], strict=True):
            if j == i:
                continue
            d_geo = float(np.hypot(xy[j, 0] - xy[i, 0], xy[j, 1] - xy[i, 1]))
            if d_geo < 3000.0:
                continue
            mun_j = str(municipios[j] or "")
            if mun_j and mun_j in vistos_mun:
                continue
            if mun_j:
                vistos_mun.add(mun_j)
            sim = round(float(np.exp(-0.35 * d_feat) * 100.0), 1)
            lista.append({
                "tramo_id": int(puntos[j]),
                "lugar": str(lugares[j]) if pd.notna(lugares[j]) else mun_j,
                "municipio": mun_j,
                "ruta_id": str(rutas[j]),
                "similitud_pct": sim,
                "negocios_hoy": int(own_t1_ev[j]),
                "negocios_antes": int(own_t0_ev[j]),
                "hubo_apertura": bool(y_open_ev[j]),
                "permanencia_pct": None if np.isnan(surv_ev[j]) else round(float(surv_ev[j]), 3),
            })
            if len(lista) >= k:
                break
        out.append(json.dumps(lista, ensure_ascii=False))
    return out


def main() -> None:
    OUTD.mkdir(exist_ok=True)
    P = pd.read_parquet(PROC / "puntos.parquet")
    N = pd.read_parquet(PROC / "negocios.parquet")
    mun = pd.read_parquet(PROC / "municipios.parquet")
    etapas = gpd.read_parquet(PROC / "etapas.parquet")

    P = P[(P.flujo > 0) | P.control].reset_index(drop=True)
    P = enriquecer_puntos(P, N, mun, etapas)
    EV = ~P.control.values
    idx = {p: i for i, p in enumerate(P.punto)}
    N = N[(N.punto < 0) | N.punto.isin(idx)].copy()
    N["i"] = N.punto.map(idx).fillna(-1).astype(int)
    XY = np.c_[P.x.values, P.y.values]
    TREE = cKDTree(XY)
    GROUPS = P.grupo.values
    FLOW = P.flujo.values + 1e-3 * P.pob_2km.fillna(0.0).values
    log("puntos del Camino:", int(EV.sum()), "· de control:", int((~EV).sum()),
        "· finales de etapa (≤1,5 km):", int(P.es_fin_etapa[EV].sum()))

    def biz(sector: str, t: str) -> pd.DataFrame:
        src = REAT_FOR[t] if sector == "alojamiento" else OSM_FOR[t]
        return N[(N.sector == sector) & (N.fecha == src)]

    def own_count(df: pd.DataFrame) -> np.ndarray:
        return np.bincount(df.i[df.i >= 0], minlength=len(P)).astype(float)

    def features(sector: str, t: str, cols_static: list[str] | None = None, con_kernels: bool = True) -> pd.DataFrame:
        X = P[cols_static if cols_static is not None else STATIC].copy()
        if con_kernels:
            for other in ["alojamiento", "bar", "restaurante", "tienda", "farmacia", "albergue_osm"]:
                if other != sector:
                    b = biz(other, t)
                    X[f"{other}_k1"] = kernel_gaussiano(XY, np.c_[b.x.values, b.y.values], sigma_m=1000.0)
        return X

    def openings_y_permanencia(sector: str, t0: str, t1: str) -> tuple[np.ndarray, pd.DataFrame, np.ndarray]:
        a, b = biz(sector, t0), biz(sector, t1)
        new = b[~b.id.isin(a.id)]
        if SECTORES[sector]["fuente"] == "OSM" and len(a):
            d, _ = cKDTree(np.c_[a.x.values, a.y.values]).query(np.c_[new.x.values, new.y.values])
            new = new[d > 30]
        y = np.zeros(len(P), bool)
        y[new.i[new.i >= 0]] = True
        # Permanencia local: fracción de negocios presentes en t0 que siguen en t1 (mismo ID o <30 m en OSM)
        if len(a) and len(b):
            stay = a.id.isin(b.id).values
            if SECTORES[sector]["fuente"] == "OSM":
                d_b, _ = cKDTree(np.c_[b.x.values, b.y.values]).query(np.c_[a.x.values, a.y.values])
                stay = stay | (d_b <= 30)
            a_st = a[stay]
            c0 = np.bincount(a.i[a.i >= 0], minlength=len(P)).astype(float)
            cs = np.bincount(a_st.i[a_st.i >= 0], minlength=len(P)).astype(float)
            surv = np.full(len(P), np.nan, dtype=float)
            np.divide(cs, c0, out=surv, where=c0 > 0)
        else:
            surv = np.full(len(P), np.nan)
        return y, new, surv

    nb5 = [np.array(lst) for lst in TREE.query_ball_point(XY, 5000)]
    nb1 = [np.array(lst) for lst in TREE.query_ball_point(XY, 1000)]

    def design(lam: np.ndarray, sector: str, t: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        b = biz(sector, t)
        own = own_count(b)
        E5 = np.array([lam[lst].sum() for lst in nb5])
        R5 = np.array([own[lst].sum() for lst in nb5])
        hueco5 = np.log((E5 + 1.0) / (R5 + 1.0))
        dist = cKDTree(np.c_[b.x.values, b.y.values]).query(XY)[0] / 1000.0 if len(b) else np.full(len(P), 10.0)
        k_propio = kernel_gaussiano(XY, np.c_[b.x.values, b.y.values], sigma_m=1000.0)
        hueco_k = np.log((lam + 0.5) / (k_propio + 0.5))
        D_v2 = np.c_[np.log(lam), hueco5, own, np.log(np.clip(dist, 0.05, 20.0))]
        D_full = np.c_[D_v2, P.es_fin_etapa.values, P.completitud_osm.values, hueco_k]
        return D_v2, D_full, own, dist, hueco5

    TERMS = ["Oferta esperada (log λ)", "Hueco a 5 km", "Negocios ya en el punto",
             "Distancia al más cercano (log)", "Final de etapa", "Completitud OSM", "Hueco kernel 1 km"]

    res: dict[str, Any] = {}
    scores: dict[str, Any] = {
        "punto": P.punto.values[EV],
        "dist_fin_etapa_km": np.round(P.dist_fin_etapa_km.values[EV], 2),
        "es_fin_etapa": P.es_fin_etapa.values[EV].astype(bool),
        "pos_en_etapa": np.round(P.pos_en_etapa.values[EV], 3),
        "en_ultimos_100km": P.en_ultimos_100km.values[EV].astype(bool),
        "completitud_osm": P.completitud_osm.values[EV],
    }
    aper: dict[str, list[str]] = {}
    gkf = GroupKFold(n_splits=len(set(GROUPS)))

    for s, cfg in SECTORES.items():
        log(f"== {cfg['nombre']} ({cfg['fuente']})")
        t0, t1 = cfg["t0"], cfg["t1"]
        X0 = features(s, t0)
        own0 = own_count(biz(s, t0))
        y, new, surv = openings_y_permanencia(s, t0, t1)
        aper[s] = new.id.tolist()

        # ---------- Benchmark Etapa 1 (regresión Poisson/Tweedie de oferta esperada λ)
        m1_defs = _modelos_etapa1(list(X0.columns))
        bench_etapa1: dict[str, dict[str, float]] = {}
        lams_oof: dict[str, np.ndarray] = {}
        for nombre_m, factory in m1_defs.items():
            lam_m = lam_oof_modelo(X0, own0, GROUPS, factory)
            lams_oof[nombre_m] = lam_m
            bench_etapa1[nombre_m] = {
                "devianza_poisson": round(devianza_poisson(lam_m[EV], own0[EV]), 4),
                "mae": round(float(np.mean(np.abs(lam_m[EV] - own0[EV]))), 4),
            }
        # Elegimos el mejor modelo monotónico (o ganador global por devianza)
        ganador_e1 = min(bench_etapa1, key=lambda k: bench_etapa1[k]["devianza_poisson"])
        lam0 = lams_oof[ganador_e1]
        log(f"  Etapa 1 ganador: {ganador_e1} (dev={bench_etapa1[ganador_e1]['devianza_poisson']:.4f})")

        # ---------- Benchmark Etapa 2 (probabilidad calibrada de apertura, GroupKFold por Camino)
        D0_v2, D0_full, _, _, _ = design(lam0, s, t0)
        m2_defs = _modelos_etapa2()
        bench_etapa2: dict[str, dict[str, Any]] = {}
        probs_oof: dict[str, np.ndarray] = {}
        for nombre_c, factory in m2_defs.items():
            D_use = D0_v2 if "v2.0" in nombre_c else D0_full
            pr = np.zeros(len(P), dtype=float)
            for tr, te in gkf.split(D_use, y, GROUPS):
                clf = factory()
                clf.fit(D_use[tr], y[tr])
                pr[te] = clf.predict_proba(D_use[te])[:, 1]
            probs_oof[nombre_c] = pr
            bench_etapa2[nombre_c] = metricas_clf(pr[EV], y[EV])
        # Selección por combinación de PR-AUC y Brier (con preferencia a calibrados sobre v2.0)
        ganador_e2 = max(
            bench_etapa2,
            key=lambda k: (bench_etapa2[k]["ap"] or 0.0) - 0.5 * (bench_etapa2[k]["brier"] or 1.0),
        )
        prob_gan = probs_oof[ganador_e2]
        log(f"  Etapa 2 ganador: {ganador_e2} · AUC {bench_etapa2[ganador_e2]['auc']:.3f} · "
            f"PR-AUC {bench_etapa2[ganador_e2]['ap']:.3f} · Brier {bench_etapa2[ganador_e2]['brier']:.4f}")

        # ---------- Estudio de ablación (GroupKFold)
        ablacion: dict[str, dict[str, Any]] = {}
        for nombre_ab, cols_ab, con_k in [
            ("Solo flujo y población", BASE_COLS, False),
            ("+ Etapas y red del Camino", BASE_COLS + ETAPA_COLS, False),
            ("+ INE (VTE, CODEM, EMCR)", STATIC, False),
            ("Modelo completo (+ kernels)", STATIC, True),
        ]:
            X_ab = features(s, t0, cols_static=cols_ab, con_kernels=con_k)
            lam_ab = lam_oof_modelo(X_ab, own0, GROUPS, _modelos_etapa1(list(X_ab.columns))["LightGBM Poisson monotónico"])
            _, D_ab, _, _, _ = design(lam_ab, s, t0)
            pr_ab = np.zeros(len(P), dtype=float)
            for tr, te in gkf.split(D_ab, y, GROUPS):
                pr_ab[te] = m2_defs["Logística enriquecida calibrada"]().fit(D_ab[tr], y[tr]).predict_proba(D_ab[te])[:, 1]
            m_ab = metricas_clf(pr_ab[EV], y[EV])
            ablacion[nombre_ab] = {
                "devianza_lambda": round(devianza_poisson(lam_ab[EV], own0[EV]), 4),
                "auc": m_ab["auc"], "ap": m_ab["ap"], "brier": m_ab["brier"], "top10": m_ab["top10"],
            }

        # ---------- Análisis por slices (tramos del Camino)
        slices = {
            "ultimos_100km": EV & (P.en_ultimos_100km.values == 1),
            "mas_de_100km": EV & (P.en_ultimos_100km.values == 0),
            "final_etapa": EV & (P.es_fin_etapa.values == 1),
            "en_ruta": EV & (P.es_fin_etapa.values == 0),
            "rural": EV & (P.pob_2km.fillna(0).values < 500),
            "urbano_villa": EV & (P.pob_2km.fillna(0).values >= 500),
        }
        val_slices = {k: metricas_clf(prob_gan[mask], y[mask]) for k, mask in slices.items()}

        M: dict[str, Any] = {
            "nombre": cfg["nombre"], "fuente": cfg["fuente"], "t0": t0, "t1": t1,
            "stock_t0": int(own0[EV].sum()), "aperturas": int(y[EV].sum()),
            "ganador_etapa1": ganador_e1, "ganador_etapa2": ganador_e2,
            "benchmark_etapa1": bench_etapa1, "benchmark_etapa2": bench_etapa2,
            "ablacion": ablacion, "val_slices": val_slices,
        }
        M["val_camino"] = {
            "Score": bench_etapa2[ganador_e2],
            "Solo oferta esperada (λ)": metricas_clf(lam0[EV] / max(float(lam0[EV].max()), 1.0), y[EV]),
            "Solo peregrinos": metricas_clf(FLOW[EV] / max(float(FLOW[EV].max()), 1.0), y[EV]),
            "Solo población a 2 km": metricas_clf(P.pob_2km.fillna(0).values[EV] / max(float(P.pob_2km.max()), 1.0), y[EV]),
        }
        M["val_camino_grupo"] = {
            g: metricas_clf(prob_gan[EV & (GROUPS == g)], y[EV & (GROUPS == g)]) for g in sorted(set(GROUPS[EV]))
        }
        M["curva_camino"] = {
            "Score": capture(prob_gan[EV], y[EV]),
            "Solo peregrinos": capture(FLOW[EV], y[EV]),
            "Población a 2 km": capture(P.pob_2km.fillna(0).values[EV], y[EV]),
            "Azar": [[0, 0], [100, 100]],
        }

        # ---------- Validación temporal estricta (2023→2024 entrena, 2024→2026 prueba)
        if cfg["ta"]:
            ta = cfg["ta"]
            Xa = features(s, ta)
            owna = own_count(biz(s, ta))
            lama = lam_oof_modelo(Xa, owna, GROUPS, _modelos_etapa1(list(Xa.columns))[ganador_e1])
            ya, _, _ = openings_y_permanencia(s, ta, t0)
            Da_v2, Da_full, _, _, _ = design(lama, s, ta)
            bench_t: dict[str, Any] = {}
            for nombre_c, factory in m2_defs.items():
                Du_a = Da_v2 if "v2.0" in nombre_c else Da_full
                Du_0 = D0_v2 if "v2.0" in nombre_c else D0_full
                pr_t = factory().fit(Du_a, ya).predict_proba(Du_0)[:, 1]
                bench_t[nombre_c] = metricas_clf(pr_t[EV], y[EV])
            pr_t_gan = m2_defs[ganador_e2]().fit(
                Da_v2 if "v2.0" in ganador_e2 else Da_full, ya
            ).predict_proba(D0_v2 if "v2.0" in ganador_e2 else D0_full)[:, 1]
            M["val_tiempo"] = {
                "train": f"{ta}→{t0}", "test": f"{t0}→{t1}", "aperturas_train": int(ya.sum()),
                "Score": bench_t[ganador_e2],
                "benchmark": bench_t,
                "Solo oferta esperada (λ)": M["val_camino"]["Solo oferta esperada (λ)"],
                "Solo peregrinos": M["val_camino"]["Solo peregrinos"],
                "Solo población a 2 km": M["val_camino"]["Solo población a 2 km"],
            }
            M["curva_tiempo"] = {
                "Score": capture(pr_t_gan[EV], y[EV]),
                "Solo peregrinos": capture(FLOW[EV], y[EV]),
                "Población a 2 km": capture(P.pob_2km.fillna(0).values[EV], y[EV]),
                "Azar": [[0, 0], [100, 100]],
            }
            log(f"  temporal ({int(ya.sum())} aperturas): AUC {bench_t[ganador_e2]['auc']:.3f} · "
                f"PR-AUC {bench_t[ganador_e2]['ap']:.3f} · Brier {bench_t[ganador_e2]['brier']:.4f}")

        # ---------- Ajuste final sobre el stock actual (t1) + XAI + Huff + Empirical Bayes + Gemelos
        Xn = features(s, t1)
        ownn = own_count(biz(s, t1))
        m1_hoy = _modelos_etapa1(list(Xn.columns))
        lamn = lam_oof_modelo(Xn, ownn, GROUPS, m1_hoy[ganador_e1])
        Dn_v2, Dn_full, ownn, distn, hueco5n = design(lamn, s, t1)

        # Coeficientes interpretables de la regresión logística enriquecida
        log_ref = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.5, max_iter=2000))
        log_ref.fit(D0_full, y)
        M["coeficientes"] = dict(zip(TERMS, map(float, log_ref[-1].coef_[0])))

        # Probabilidad calibrada actual
        clf_final = m2_defs[ganador_e2]().fit(D0_v2 if "v2.0" in ganador_e2 else D0_full, y)
        prob_hoy = clf_final.predict_proba(Dn_v2 if "v2.0" in ganador_e2 else Dn_full)[:, 1]
        pctl = pd.Series(prob_hoy[EV]).rank(pct=True).values * 100.0
        M["n_hoy"] = int(ownn[EV].sum())

        # Modelo LightGBM Poisson sobre t1 para TreeSHAP exacto y contrafactual local
        lgb_full = m1_hoy["LightGBM Poisson monotónico"]().fit(Xn, ownn)
        factores_ev, importancias = calcular_treeshap_bloques(lgb_full, Xn.iloc[EV], hueco5n[EV])
        M["importancias"] = importancias

        # Competencia efectiva Empirical Bayes a 1 km (OSM regularizado hacia λ; REAT sin contracción)
        b_hoy = biz(s, t1)
        xy_comp = np.c_[b_hoy.x.values, b_hoy.y.values] if len(b_hoy) else np.empty((0, 2))
        R1 = np.array([ownn[lst].sum() for lst in nb1], dtype=float)
        E1 = np.array([lamn[lst].sum() for lst in nb1], dtype=float)
        if cfg["fuente"] == "OSM":
            w_osm = P.completitud_osm.values
            comp_eb = w_osm * R1 + (1.0 - w_osm) * E1
            latentes = np.maximum(0.0, comp_eb - R1)
        else:
            comp_eb = R1.copy()
            latentes = np.zeros(len(P), dtype=float)

        # Cuota gravitatoria de Huff (con competidores reales + latentes EB)
        cuota_huff, _ = cuota_huff_punto(XY[EV], P.es_fin_etapa.values[EV], xy_comp, latentes[EV])

        # Demanda local estimada por contrafactual ML λ(flujo=0), repartida entre la competencia local efectiva
        if s in LOCALES_REF:
            X_loc = Xn.iloc[EV].copy()
            X_loc["log_flujo"] = 0.0
            X_loc["n_caminos"] = 0.0
            X_loc["en_ultimos_100km"] = 0.0
            X_loc["es_fin_etapa"] = 0.0
            X_loc["dist_fin_etapa_km"] = 25.0
            lam_loc = np.clip(lgb_full.predict(X_loc), 1e-4, None)
            # La demanda local del entorno se reparte entre el nuevo local y los competidores efectivos (EB)
            loc_por_local = lam_loc / (1.0 + 0.5 * comp_eb[EV])
            p75_ref = float(np.percentile(loc_por_local, 75)) or 1.0
            ref, lo, hi = LOCALES_REF[s]
            # Calibrado: en un tramo típico (P75) iguala la referencia sectorial; rural baja a lo, urbano sube hasta hi*0.6
            demanda_local = np.round(np.clip(ref * ((loc_por_local / p75_ref) ** 0.55), lo, hi * 0.6), 1)
        else:
            demanda_local = np.zeros(int(EV.sum()), dtype=float)

        # Factor de etapa para ocupación (relevante sobre todo en albergues)
        f_etapa = factor_etapa_albergue(P.dist_fin_etapa_km.values[EV])

        # Tramos gemelos (k-NN a > 3 km)
        gemelos_ev = calcular_gemelos(P.iloc[EV], own0[EV], ownn[EV], y[EV], surv[EV], k=3)

        scores.update({
            f"{s}_indice": np.round(pctl),
            f"{s}_lambda": np.round(lamn[EV], 4),
            f"{s}_n": ownn[EV].astype(int),
            f"{s}_dist_km": np.round(distn[EV], 3),
            f"{s}_prob_apertura": np.round(prob_hoy[EV], 4),
            f"{s}_cuota_huff": np.round(cuota_huff, 4),
            f"{s}_comp_eb": np.round(comp_eb[EV], 2),
            f"{s}_demanda_local": demanda_local,
            f"{s}_factor_etapa": f_etapa,
            f"{s}_factores": factores_ev,
            f"{s}_gemelos": gemelos_ev,
        })
        res[s] = M

    S = pd.DataFrame(scores)
    S.to_parquet(OUTD / "scores.parquet")
    (OUTD / "aperturas.json").write_text(json.dumps(aper), encoding="utf-8")
    (OUTD / "metricas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log("guardado", OUTD)


if __name__ == "__main__":
    main()
