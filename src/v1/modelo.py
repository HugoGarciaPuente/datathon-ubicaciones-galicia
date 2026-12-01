"""Expected-stations model, opening-propensity score and honest temporal backtest.

1. λ (lambda) = public stations a 1 km² cell *should* have given only its demand and access
   (population around it, income, state-road traffic, big-data trips). Poisson gradient boosting,
   fitted out-of-fold by province (no cell is scored by a model that saw its province).
2. Gap in a 5 km radius: E5 = Σ λ (expected) vs R5 = real stations at the cutoff.
3. Score = logistic model of "a public station opens in this cell next year" on five interpretable
   terms: log λ, log gap 5 km, stations already in the cell, stations within 2 km, distance to the
   nearest one. Learned on the 2024 period (cutoff 2024-01-01, openings during 2024), then frozen.
4. Test: the frozen score, recomputed with the 2025-01-01 cutoff, against openings from
   2025-01-01 to today. Nothing in the test period is used to fit or tune anything.
"""
import json, pathlib
import numpy as np, pandas as pd
from scipy import ndimage
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.inspection import permutation_importance

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = ROOT / "data" / "processed"
c = pd.read_parquet(P / "celdas.parquet")
rng = np.random.default_rng(0)

FEATS = {
    "pob": "Población en la celda",
    "pob_2km": "Población a 2 km",
    "pob_5km": "Población a 5 km",
    "pob_10km": "Población a 10 km",
    "renta_persona_eur": "Renta neta por persona",
    "imd_max": "IMD carretera estatal",
    "imd_pesados_max": "IMD de pesados",
    "imd_vecindad": "IMD estatal en celdas vecinas",
    "viajes_max": "Viajes/día por carretera (big data)",
    "viajes_vecindad": "Viajes/día en celdas vecinas",
}
X = c[list(FEATS)].astype(float)
groups = c.CPRO.values
PARAMS = dict(loss="poisson", learning_rate=0.06, max_iter=500, max_leaf_nodes=31,
              min_samples_leaf=80, l2_regularization=1.0, random_state=0)

xs, ys = (c.cell % 10000).values, (c.cell // 10000).values
x0, y0 = xs.min() - 10, ys.min() - 10
W, H = xs.max() - x0 + 11, ys.max() - y0 + 11
ix, iy = xs - x0, ys - y0
yy, xx = np.mgrid[-5:6, -5:6]
DISK5 = (xx ** 2 + yy ** 2 <= 25).astype(float)


def poisson_dev(y, mu):
    mu = np.clip(mu, 1e-9, None)
    return 2 * np.sum(y * np.log(np.where(y > 0, y, 1) / mu) * (y > 0) - (y - mu))


def fit_lambda(y, label):
    lam = np.zeros(len(c))
    for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
        lam[te] = HistGradientBoostingRegressor(**PARAMS).fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
    r2 = 1 - poisson_dev(y, lam) / poisson_dev(y, np.full_like(lam, y.mean()))
    auc = roc_auc_score(y > 0, lam)
    print(f"· λ {label}: estaciones {y.sum():.0f}, esperadas {lam.sum():.0f}, pseudo-R² Poisson OOF {r2:.3f}, "
          f"AUC presencia {auc:.3f}")
    return lam, float(r2), float(auc)


def expected_5km(lam):
    g = np.zeros((H, W)); g[iy, ix] = lam
    return ndimage.convolve(g, DISK5, mode="constant")[iy, ix]


TERMS = ["Demanda esperada (log λ)", "Hueco a 5 km (log esperadas/reales)", "Gasolineras en la celda",
         "Gasolineras a 2 km", "Distancia a la más cercana"]


def design(lam, e5, r5, own, r2, dist):
    return np.c_[np.log(lam + 1e-3), np.log((e5 + 1) / (r5 + 1)), np.log1p(own), np.log1p(r2), np.log1p(dist / 1000)]


def evaluate(s, opened):
    s = np.asarray(s, float) + rng.random(len(s)) * 1e-12       # break ties
    n = opened.sum()
    cap = lambda q: float(opened[s >= np.quantile(s, 1 - q)].sum() / n)
    return {"auc": round(float(roc_auc_score(opened > 0, s)), 3), "top1": round(cap(0.01), 3),
            "top5": round(cap(0.05), 3), "top10": round(cap(0.10), 3)}, cap


# ------------------------------------------------------------------ TUNING period: cutoff 2024-01-01, openings 2024
lam24, r2_24, _ = fit_lambda(c.est_celda_24.values, "2024")
e5_24 = expected_5km(lam24)
X24 = design(lam24, e5_24, c.est_5km_24, c.est_celda_24, c.est_2km_24, c.dist_estacion_m_24)
logit = LogisticRegression(C=1.0, max_iter=5000).fit(X24, (c.aperturas_24 > 0).astype(int))
COEF = logit.coef_[0]
m24, _ = evaluate(logit.decision_function(X24), c.aperturas_24.values)
print("· coeficientes (aprendidos con aperturas 2024):", dict(zip(TERMS, COEF.round(3))), "· en 2024:", m24)

# ------------------------------------------------------------------ TEST period: cutoff 2025-01-01, openings since
y = c.est_celda.values
lam, r2, auc_pres = fit_lambda(y, "2025")
c["lambda"] = lam
c["esperadas_5km"] = expected_5km(lam)
c["reales_5km"] = c.est_5km
c["cobertura_5km"] = (c.reales_5km + 1) / (c.esperadas_5km + 1)    # <1 under-served, >1 saturated
Xte = design(lam, c.esperadas_5km, c.reales_5km, c.est_celda, c.est_2km, c.dist_estacion_m)
c["score_raw"] = logit.predict_proba(Xte)[:, 1]          # P(opening in the next ~year), cutoff 2025
contrib = (Xte - Xte.mean(0)) * COEF                       # per-term contribution in log-odds
for i, k in enumerate(["c_demanda", "c_hueco", "c_celda", "c_2km", "c_dist"]):
    c[k] = contrib[:, i]
c["score"] = (c.score_raw.rank(pct=True) * 100).round(1)

opened = c.aperturas.values
n_open = int(opened.sum())
candidatos = {
    "Score (modelo aprendido en 2024)": c.score_raw,
    "Solo demanda esperada (λ)": c["lambda"],
    "Población a 5 km": c.pob_5km,
    "Tráfico (IMD estatal)": c.imd_max + 1e-6 * c.viajes_max,
    "Gasolineras ya existentes a 2 km": c.est_2km,
    "Azar": pd.Series(rng.random(len(c))),
}
qs = np.r_[np.linspace(0.001, 0.02, 20), np.linspace(0.025, 0.2, 36), np.linspace(0.22, 1, 40)]
valid, curves = [], {}
for name, s in candidatos.items():
    m, cap = evaluate(s.values, opened)
    valid.append({"metodo": name, **m})
    curves[name] = [[round(float(q) * 100, 2), round(cap(q) * 100, 1)] for q in qs]
valid = pd.DataFrame(valid)
free = (c.est_celda == 0).values
sub = {}
for name in ["Score (modelo aprendido en 2024)", "Solo demanda esperada (λ)", "Población a 5 km", "Azar"]:
    m, _ = evaluate(candidatos[name].values[free], opened[free])
    sub[name] = m
print("· TEST solo celdas sin gasolinera (", int(opened[free].sum()), "aperturas):", sub)
print("· TEST 2025-26:\n", valid.to_string(index=False))
dec = pd.qcut(c.score_raw.rank(method="first"), 10, labels=False)
lift = (c.groupby(dec).aperturas.sum() / n_open * 10).round(2).tolist()

full = HistGradientBoostingRegressor(**PARAMS).fit(X, y)
smp = X.sample(30000, random_state=0)
imp = permutation_importance(full, smp, y[smp.index], n_repeats=3, random_state=0,
                             scoring="neg_mean_poisson_deviance")
tot = imp.importances_mean.clip(0).sum()
importances = sorted(((FEATS[f], round(float(max(v, 0) / tot), 3)) for f, v in zip(FEATS, imp.importances_mean)),
                     key=lambda t: -t[1])

# ------------------------------------------------------------------ top candidates for a NEW station
# Cells with no station yet, outside Natura 2000, with a road that has traffic data.
# Two kinds, chosen greedily by score with a minimum spacing so the list covers the territory:
#   urbana    = ≥ 2,000 inhabitants within 2 km (spacing 3 km)
#   carretera = fewer inhabitants, on a road with data (spacing 10 km)
c["tipo"] = np.where(c.pob_2km >= 2000, "urbana", "carretera")
cand = c[(~c.natura2000) & (c.est_celda == 0) & ((c.imd_max > 0) | (c.viajes_max > 0))]     .sort_values("score_raw", ascending=False)
tops = []
for tipo, spacing, n in [("urbana", 3000, 60), ("carretera", 10000, 60)]:
    picked, pts = [], np.empty((0, 2))
    for r in cand[cand.tipo == tipo].itertuples():
        p = np.array([r.x, r.y])
        if len(pts) and np.min(np.hypot(*(pts - p).T)) < spacing:
            continue
        picked.append(r.Index); pts = np.vstack([pts, p])
        if len(picked) == n:
            break
    t = c.loc[picked].copy(); t["rank"] = np.arange(1, len(t) + 1); tops.append(t)
top = pd.concat(tops)

c.to_parquet(P / "celdas_score.parquet", index=False)
top.to_parquet(P / "top_candidatas.parquet", index=False)
meta = {
    "n_celdas": int(len(c)), "n_estaciones_corte": int(y.sum()), "n_aperturas": n_open,
    "n_aperturas_2024": int(c.aperturas_24.sum()), "coeficientes": dict(zip(TERMS, COEF.round(3).tolist())),
    "metricas_2024": m24, "test_celdas_libres": sub, "n_aperturas_celdas_libres": int(opened[free].sum()),
    "pseudo_r2": round(r2, 3), "auc_presencia": round(auc_pres, 3), "pseudo_r2_2024": round(r2_24, 3),
    "importancias": importances,
    "validacion": valid.to_dict("records"), "curvas": curves, "lift_deciles": lift,
}
json.dump(meta, open(P / "metricas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("· lift por decil:", lift)
print("· importancias:", importances[:5])
print(top[top.tipo == "carretera"][["rank", "NMUN", "NPRO", "lambda", "esperadas_5km", "reales_5km", "pob_5km", "imd_max",
           "carretera", "dist_estacion_m"]].head(15).to_string(index=False))
