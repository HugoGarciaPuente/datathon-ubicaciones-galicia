"""Candidate demand variables for the λ model, shared by both sectors (v3).

`build(...)` returns every candidate; each sector keeps the subset chosen by backward elimination on its
training period (seleccion_{sector}.json, written by `python <sector>.py --seleccion`).
"""
import json
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
from comun import PROC, count_by_cell, load_pois, log

LABELS = {
    "pob": "Población en la celda", "pob_2km": "Población a 2 km", "pob_5km": "Población a 5 km",
    "pob_10km": "Población a 10 km", "habitadas_5km": "Núcleos habitados a 5 km (dispersión)",
    "crec_pob": "Crecimiento de población desde 2021 (municipio)",
    "renta_persona_eur": "Renta neta por persona",
    "pct_mayores": "% de mayores de 64 (a 2 km)", "pct_superior": "% con estudios superiores (a 2 km)",
    "pct_activos": "% de población activa (a 2 km)", "pct_extranjeros": "% de extranjeros (a 2 km)",
    "motorizacion": "Turismos nuevos por 1.000 hab. (municipio, 2 años)",
    "viajes_max": "Viajes/día por carretera", "viajes_vecindad": "Viajes/día en celdas vecinas",
    "imd_vecindad": "IMD estatal (celda y vecinas)", "pesados_vecindad": "IMD de pesados (celda y vecinas)",
    "dist_autovia_km": "Distancia a autovía o autopista", "dist_portugal_km": "Distancia a Portugal",
    "super_2km": "Supermercados y centros comerciales a 2 km", "hotel_2km": "Hoteles a 2 km",
    "industrial": "Suelo industrial (celda y vecinas)", "comercial": "Suelo comercial (celda y vecinas)",
    "ve_5km": "Coches eléctricos de particulares a 5 km", "ve_tasa": "Eléctricos por 1.000 hab. (municipio)",
    "gas_2km": "Gasolineras a 2 km",
}
NEW_V3 = {"habitadas_5km", "crec_pob", "pct_mayores", "pct_superior", "pct_activos", "pct_extranjeros",
          "motorizacion", "imd_vecindad", "pesados_vecindad", "dist_autovia_km", "dist_portugal_km"}
COMMON = [k for k in LABELS if k not in ("ve_5km", "ve_tasa", "gas_2km")]
EV_ONLY = ["ve_5km", "ve_tasa", "gas_2km"]
POI_COLS = ["super_2km", "hotel_2km", "industrial", "comercial"]

flota = pd.read_parquet(PROC / "ve" / "flota_municipio.parquet")


def _yyyymm_minus(yyyymm, months):
    y, m = divmod(int(yyyymm[:4]) * 12 + int(yyyymm[4:]) - 1 - months, 12)
    return f"{y:04d}{m + 1:02d}"


def build(base, G, pop_year, poi_date, until, gas_cells=None, sin_pois=False):
    """all candidate variables for one period. `until` = last month of DGT registrations (YYYYMM)."""
    p = base[f"pob_{pop_year}"].values
    f = pd.DataFrame({"pob": p}, index=base.index)
    for r in (2, 5, 10):
        f[f"pob_{r}km"] = G.disk_sum_values(p, r)
    f["habitadas_5km"] = G.disk_sum_values((p > 0).astype(float), 5)
    f["crec_pob"] = np.where(base.pob_2021 > 0, p / base.pob_2021.replace(0, np.nan), 1.0)
    f["renta_persona_eur"] = base.renta_persona_eur.values
    p21 = base.pob_2021.values
    # shares within 2 km; the census grid perturbs small counts, so ratios are clipped to [0, 1]
    ratio = lambda num, den: np.clip(np.where(G.disk_sum_values(den, 2) > 0,
                                              G.disk_sum_values(num, 2) / np.maximum(G.disk_sum_values(den, 2), 1), np.nan), 0, 1)
    f["pct_mayores"] = ratio(base.n_mayores.values, p21)
    f["pct_superior"] = ratio(base.n_superior.values, p21 - base.n_menores15.values)
    f["pct_activos"] = ratio(base.n_activos.values, base.n_activos.values + base.n_inactivos.values)
    f["pct_extranjeros"] = ratio(base.n_extranjeros.values, p21)
    # private new cars in the municipality over the last 24 months before the cutoff, per 1,000 inhabitants
    fl = flota[(flota.yyyymm <= until) & (flota.yyyymm > _yyyymm_minus(until, 24))].groupby("cumun")
    pm = pd.Series(p).groupby(base.CUMUN.values).sum()
    f["motorizacion"] = (base.CUMUN.map(fl.turismos.sum()).fillna(0) / base.CUMUN.map(pm).replace(0, np.nan) * 1000).clip(upper=150).values   # tiny municipalities with company cars
    f["viajes_max"] = base.viajes_max.values
    f["viajes_vecindad"] = G.max_filter(base.viajes_max.values, 3)
    f["imd_vecindad"] = G.max_filter(base.imd_max.values, 3)
    f["pesados_vecindad"] = G.max_filter(base.imd_pesados_max.values, 3)
    f["dist_autovia_km"] = base.dist_autovia_km.values
    f["dist_portugal_km"] = base.dist_portugal_km.clip(upper=300).values
    poi = load_pois(poi_date)
    for cat, col, r in [("super", "super_2km", 2), ("hotel", "hotel_2km", 2), ("industrial", "industrial", 1), ("comercial", "comercial", 1)]:
        f[col] = G.disk_sum(count_by_cell(poi.cell[poi.cat == cat]), r) * (not sin_pois)
    # EV fleet: private BEV + PHEV registered since 2022 up to the cutoff, spread over the municipality by population
    fe = flota[flota.yyyymm <= until].groupby("cumun")[["bev", "phev"]].sum()
    ev = base.CUMUN.map(fe.bev + fe.phev).fillna(0).values
    share = np.nan_to_num(p / base.CUMUN.map(pm).replace(0, np.nan).values)
    f["ve_5km"] = G.disk_sum_values(ev * share, 5)
    f["ve_tasa"] = np.nan_to_num(ev / base.CUMUN.map(pm).replace(0, np.nan).values * 1000)
    f["gas_2km"] = G.disk_sum(count_by_cell(gas_cells), 2) if gas_cells is not None else 0.0
    return f


# ---------------------------------------------------------------- backward elimination (training period only)
FAST = dict(loss="poisson", learning_rate=0.1, max_iter=200, max_leaf_nodes=31, min_samples_leaf=80,
            l2_regularization=1.0, random_state=0)


def opening_auc(X, feats, own, y_open, groups, design_fn, terms):
    """out-of-fold AUC of the opening logit when λ uses `feats` (both stages cross-validated by provinces)."""
    folds = list(GroupKFold(5).split(X, own, groups))
    lam = np.zeros(len(own))
    for tr, te in folds:
        lam[te] = HistGradientBoostingRegressor(**FAST).fit(X[feats].iloc[tr], own[tr]).predict(X[feats].iloc[te])
    D = design_fn(lam)[:, terms]
    s = np.zeros(len(own))
    for tr, te in folds:
        s[te] = LogisticRegression(max_iter=5000).fit(D[tr], y_open[tr] > 0).predict_proba(D[te])[:, 1]
    return roc_auc_score(y_open > 0, s)


def select(X, feats, own, y_open, groups, design_fn, n_terms, optional_terms=(), protected=("pob",), tol=0.0005):
    """greedy backward elimination of λ variables, then of optional logit terms. Drops a variable while the
    cross-validated opening AUC stays within `tol` of the current one. Returns the choice and the trace."""
    feats, terms = list(feats), list(range(n_terms))
    cur = opening_auc(X, feats, own, y_open, groups, design_fn, terms)
    full_auc, trace = cur, []
    log(f"selección: AUC CV con todas = {cur:.4f}")
    while True:
        trial = {f: opening_auc(X, [g for g in feats if g != f], own, y_open, groups, design_fn, terms)
                 for f in feats if f not in protected}
        best = max(trial, key=trial.get)
        for f, a in trial.items():
            trace.append({"paso": len(feats), "variable": f, "auc_sin": round(a, 4), "auc_con": round(cur, 4)})
        if trial[best] < cur - tol:
            break
        log(f"  fuera {best}: {cur:.4f} -> {trial[best]:.4f}")
        feats.remove(best); cur = trial[best]
    for t in optional_terms:
        a = opening_auc(X, feats, own, y_open, groups, design_fn, terms + [t])
        log(f"  término opcional {t}: {cur:.4f} -> {a:.4f}")
        if a > cur + tol:
            terms.append(t); cur = a
    return {"variables": feats, "terminos": terms, "auc_cv_todas": round(full_auc, 4), "auc_cv_final": round(cur, 4), "traza": trace}
