"""Business feasibility along the Camino de Santiago (Galicia), one model per business type.

For each point (every 500 m of Camino) and business type:
  1. Expected supply λ: Poisson gradient boosting of the number of businesses within 300 m, from pilgrim flow,
     distance to Santiago, population, settlement, income, traffic and the other services around. Always predicted
     out of sample: the model that predicts a point never saw that point's Camino (GroupKFold by Camino).
  2. Feasibility score: logistic regression of "a new business opens here" on log λ, the supply gap within 5 km,
     the businesses already at the point and the distance to the nearest one.

Validation:
  - by Camino: trained on the other Caminos, tested on openings of the held-out one (all business types);
  - in time (OpenStreetMap types): trained with 2023-01 stock and 2023->2024 openings, tested on 2024-01 -> 2026-11.
Accommodation uses the official register (REAT): openings = registrations between 2025-03 and 2026-11.
"""
import json
import warnings

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from camino_etl.comun import PROC as PROC_RAIZ
from camino_etl.comun import log

warnings.filterwarnings("ignore", category=FutureWarning)
PROC = PROC_RAIZ / "camino"
OUTD = PROC / "modelo"
OUTD.mkdir(exist_ok=True)

P = pd.read_parquet(PROC / "puntos.parquet")
N = pd.read_parquet(PROC / "negocios.parquet")
P = P[(P.flujo > 0) | P.control].reset_index(drop=True)   # Camino stretches with a flow estimate + control villages
EV = ~P.control.values                                       # metrics and candidates: Camino points only
idx = {p: i for i, p in enumerate(P.punto)}
N = N[(N.punto < 0) | N.punto.isin(idx)].copy()
N["i"] = N.punto.map(idx).fillna(-1).astype(int)
XY = np.c_[P.x, P.y]
TREE = cKDTree(XY)
GROUPS = P.grupo.values
log("puntos del Camino:", EV.sum(), "· de control:", (~EV).sum(), "· Caminos:", ", ".join(f"{k} {v}" for k, v in P[EV].grupo.value_counts().items()))

SECTORES = {
    "alojamiento": {"nombre": "Alojamiento", "fuente": "REAT", "t0": "2025-03", "t1": "2026-11", "ta": None},
    "bar":         {"nombre": "Bar / cafetería", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
    "restaurante": {"nombre": "Restaurante", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
    "tienda":      {"nombre": "Tienda de alimentación", "fuente": "OSM", "t0": "2024-01", "t1": "2026-11", "ta": "2023-01"},
}
OSM_FOR = {"2023-01": "2023-01", "2024-01": "2024-01", "2025-03": "2024-01", "2026-11": "2026-11"}
REAT_FOR = {"2023-01": "2025-03", "2024-01": "2025-03", "2025-03": "2025-03", "2026-11": "2026-11"}
STATIC = ["log_flujo", "dist_santiago_km", "n_caminos", "pob_celda", "pob_2km", "pob_5km", "renta", "imd_max",
          "edificios_300m", "nucleos_1km", "dist_pueblo_km"]
LABEL = {"log_flujo": "Peregrinos al año (log)", "dist_santiago_km": "Distancia a Santiago", "n_caminos": "Caminos que confluyen",
         "pob_celda": "Población en el km²", "pob_2km": "Población a 2 km", "pob_5km": "Población a 5 km", "renta": "Renta por persona",
         "imd_max": "Tráfico de la carretera", "edificios_300m": "Edificios a 300 m", "nucleos_1km": "Núcleos a 1 km",
         "dist_pueblo_km": "Distancia al pueblo más cercano", "farmacia_1km": "Farmacias a 1 km", "albergue_osm_1km": "Albergues (OSM) a 1 km",
         "alojamiento_1km": "Alojamientos a 1 km", "bar_1km": "Bares a 1 km", "restaurante_1km": "Restaurantes a 1 km", "tienda_1km": "Tiendas a 1 km"}
P["log_flujo"] = np.log1p(P.flujo)
P["dist_santiago_km"] = P.dist_santiago_km.fillna(P.dist_santiago_km.max())


def biz(sector, t):
    src = REAT_FOR[t] if sector == "alojamiento" else OSM_FOR[t]
    return N[(N.sector == sector) & (N.fecha == src)]


def counts_near(df, r):
    if len(df) == 0: return np.zeros(len(P))
    t = cKDTree(np.c_[df.x, df.y])
    return np.array([len(l) for l in t.query_ball_point(XY, r)], float)


def own_count(df):
    return np.bincount(df.i[df.i >= 0], minlength=len(P)).astype(float)


def features(sector, t):
    X = P[STATIC].copy()
    for other in ["alojamiento", "bar", "restaurante", "tienda", "farmacia", "albergue_osm"]:
        if other != sector: X[f"{other}_1km"] = counts_near(biz(other, t), 1000)
    return X


def openings(sector, t0, t1):
    a, b = biz(sector, t0), biz(sector, t1)
    new = b[~b.id.isin(a.id)]
    if SECTORES[sector]["fuente"] == "OSM" and len(a):     # drop re-mapped objects (same place, new OSM id)
        d, _ = cKDTree(np.c_[a.x, a.y]).query(np.c_[new.x, new.y])
        new = new[d > 30]
    y = np.zeros(len(P), bool); y[new.i[new.i >= 0]] = True
    return y, new


def lam_oof(X, y):
    out = np.zeros(len(y))
    for tr, te in GroupKFold(n_splits=len(set(GROUPS))).split(X, y, GROUPS):
        m = HistGradientBoostingRegressor(loss="poisson", max_iter=250, learning_rate=0.05, max_leaf_nodes=15,
                                          min_samples_leaf=30, l2_regularization=1.0, random_state=0)
        m.fit(X.iloc[tr], y[tr]); out[te] = m.predict(X.iloc[te])
    return np.clip(out, 1e-4, None)


TERMS = ["Oferta esperada (log λ)", "Hueco a 5 km", "Negocios ya en el punto", "Distancia al más cercano (log)"]


def design(lam, sector, t):
    b = biz(sector, t)
    own = own_count(b)
    nb5 = [np.array(l) for l in TREE.query_ball_point(XY, 5000)]
    E5 = np.array([lam[l].sum() for l in nb5]); R5 = np.array([own[l].sum() for l in nb5])
    dist = cKDTree(np.c_[b.x, b.y]).query(XY)[0] / 1000 if len(b) else np.full(len(P), 10.0)
    return np.c_[np.log(lam), np.log((E5 + 1) / (R5 + 1)), own, np.log(np.clip(dist, 0.05, 20))], own, dist


def logit():
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))


def metrics(score, y):
    if y.sum() == 0 or y.all(): return {"auc": None, "ap": None, "prevalencia": float(y.mean()) if len(y) else None, "top10": None, "top20": None, "n": int(y.sum())}
    order = np.argsort(-score); k10, k20 = int(len(y) * .1), int(len(y) * .2)
    # intervalo bootstrap del AUC (95 %): con 40-140 aperturas la incertidumbre no es despreciable
    rng, boots = np.random.default_rng(0), []
    for _ in range(300):
        b = rng.integers(0, len(y), len(y))
        if 0 < y[b].sum() < len(b): boots.append(roc_auc_score(y[b], score[b]))
    return {"auc": float(roc_auc_score(y, score)), "auc_ic95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))], "ap": float(average_precision_score(y, score)), "prevalencia": float(y.mean()),
            "top10": float(y[order[:k10]].sum() / y.sum()), "top20": float(y[order[:k20]].sum() / y.sum()), "n": int(y.sum())}


def capture(score, y, steps=50):
    order = np.argsort(-score); cum = np.cumsum(y[order]) / max(y.sum(), 1)
    xs = np.linspace(0, 1, steps + 1)[1:]
    return [[0, 0]] + [[round(float(x) * 100, 1), round(float(cum[int(x * len(y)) - 1]) * 100, 1)] for x in xs]


FLOW = P.flujo.values + 1e-3 * P.pob_2km.values        # "pilgrims only" baseline (population breaks ties)


def mets(score, y):
    return metrics(score[EV], y[EV])


def baselines(lam, y):
    return {"Solo oferta esperada (λ)": mets(lam, y), "Solo peregrinos": mets(FLOW, y), "Solo población a 2 km": mets(P.pob_2km.values, y)}


def curves(score, y):
    return {"Score": capture(score[EV], y[EV]), "Solo peregrinos": capture(FLOW[EV], y[EV]), "Población a 2 km": capture(P.pob_2km.values[EV], y[EV]),
            "Azar": [[0, 0], [100, 100]]}


HGB = {"loss": "poisson", "max_iter": 250, "learning_rate": 0.05, "max_leaf_nodes": 15, "min_samples_leaf": 30,
       "l2_regularization": 1.0, "random_state": 0}
res, scores, aper = {}, {"punto": P.punto.values[EV]}, {}
for s, cfg in SECTORES.items():
    log(f"== {cfg['nombre']} ({cfg['fuente']})")
    t0, t1 = cfg["t0"], cfg["t1"]
    X0 = features(s, t0); own0 = own_count(biz(s, t0))
    lam0 = lam_oof(X0, own0)
    y, new = openings(s, t0, t1)
    D0, _, _ = design(lam0, s, t0)
    aper[s] = new.id.tolist()
    log(f"  stock {t0}: {int(own0[EV].sum())} a ≤300 m del Camino · aperturas {t0}→{t1}: {int(y[EV].sum())} puntos del Camino, {int(y[~EV].sum())} de control")
    M = {"nombre": cfg["nombre"], "fuente": cfg["fuente"], "t0": t0, "t1": t1, "stock_t0": int(own0[EV].sum()), "aperturas": int(y[EV].sum())}

    # validation 1: by Camino (λ and logit trained without the held-out Camino and its surroundings)
    sc = np.zeros(len(P))
    for tr, te in GroupKFold(n_splits=len(set(GROUPS))).split(D0, y, GROUPS):
        sc[te] = logit().fit(D0[tr], y[tr]).decision_function(D0[te])
    M["val_camino"] = {"Score": mets(sc, y), **baselines(lam0, y)}
    M["val_camino_grupo"] = {g: metrics(sc[EV & (GROUPS == g)], y[EV & (GROUPS == g)]) for g in sorted(set(GROUPS[EV]))}
    M["curva_camino"] = curves(sc, y)
    vc = M["val_camino"]
    log(f"  por Camino: AUC {vc['Score']['auc']:.3f} · top10 {100 * vc['Score']['top10']:.0f} %",
        f"· solo peregrinos {vc['Solo peregrinos']['auc']:.3f} · solo población {vc['Solo población a 2 km']['auc']:.3f}")

    # validation 2: in time (train 2023 -> 2024, test 2024 -> 2026)
    if cfg["ta"]:
        ta = cfg["ta"]
        Xa = features(s, ta); owna = own_count(biz(s, ta)); lama = lam_oof(Xa, owna)
        ya, _ = openings(s, ta, t0)
        Da, _, _ = design(lama, s, ta)
        st = logit().fit(Da, ya).decision_function(D0)
        M["val_tiempo"] = {"train": f"{ta}→{t0}", "test": f"{t0}→{t1}", "aperturas_train": int(ya.sum()), "Score": mets(st, y), **baselines(lam0, y)}
        M["curva_tiempo"] = curves(st, y)
        log(f"  en el tiempo ({ya.sum()} aperturas de entrenamiento): AUC %.3f · top10 %.0f %%" % (M["val_tiempo"]["Score"]["auc"], 100 * M["val_tiempo"]["Score"]["top10"]))

    # final model: logit fitted on the latest period, applied to today's stock and features
    final = logit().fit(D0, y)
    M["coeficientes"] = dict(zip(TERMS, map(float, final[-1].coef_[0])))
    Xn = features(s, t1); ownn = own_count(biz(s, t1))
    lamn = lam_oof(Xn, ownn)
    Dn, ownn, distn = design(lamn, s, t1)
    raw = final.decision_function(Dn)
    pctl = pd.Series(raw[EV]).rank(pct=True).values * 100
    M["n_hoy"] = int(ownn[EV].sum())
    m_all = HistGradientBoostingRegressor(**HGB).fit(Xn, ownn)
    # importance of each context variable in λ: increase in Poisson deviance when it is shuffled
    def dev(pred, obs):
        pred = np.clip(pred, 1e-6, None)
        return 2 * np.sum(np.where(obs > 0, obs * np.log(np.where(obs > 0, obs, 1) / pred), 0) - (obs - pred))
    base_dev, imp, rng = dev(m_all.predict(Xn), ownn), {}, np.random.default_rng(0)
    for c in Xn.columns:
        Xs = Xn.copy(); Xs[c] = rng.permutation(Xs[c].values); imp[LABEL.get(c, c)] = float(dev(m_all.predict(Xs), ownn) - base_dev)
    tot = sum(max(v, 0) for v in imp.values()) or 1
    M["importancias"] = sorted([[k, max(v, 0) / tot] for k, v in imp.items()], key=lambda d: -d[1])
    scores.update({f"{s}_indice": np.round(pctl), f"{s}_lambda": lamn[EV], f"{s}_n": ownn[EV], f"{s}_dist_km": distn[EV]})

    res[s] = M

S = pd.DataFrame(scores)
S.to_parquet(OUTD / "scores.parquet")
(OUTD / "aperturas.json").write_text(json.dumps(aper), encoding="utf-8")
(OUTD / "metricas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
log("guardado", OUTD)
