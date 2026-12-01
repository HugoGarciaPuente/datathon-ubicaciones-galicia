"""Public EV charging sites v3: trained on the whole peninsula, scored and validated in Galicia.

Supply: DGT National Access Point feed (DATEX II, source MITERD / REVE registry), snapshots recovered from the
Internet Archive: 2024-09-16, 2025-12-22, 2026-09-06. An opening is a site with no earlier site within 100 m.

Periods
  train: cutoff 2024-09-16, openings by 2025-12-22   (15 months)
  test : cutoff 2025-12-22, openings by 2026-09-06   (8.5 months, never used to fit or select)
  hoy  : sites on 2026-09-06 (what the map recommends)

λ variables: the common candidates (variables.py) + EV fleet and nearby gas stations, chosen by backward
elimination on the training period (`python cargadores.py --seleccion`).
"""
import json, os, sys
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression
from sklearn.inspection import permutation_importance
from sklearn.ensemble import HistGradientBoostingRegressor
import pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # own src dir only (-I drops it)
from comun import PROC, log, Grid, count_by_cell, fit_lambda_oof, evaluate, to_cells, HGB
from variables import build, LABELS, COMMON, EV_ONLY, NEW_V3, POI_COLS, select

SIN_POIS = os.environ.get("SIN_POIS") == "1"
SELECCION = "--seleccion" in sys.argv
OUTD = PROC / ("cargadores_sin_pois" if SIN_POIS else "cargadores"); OUTD.mkdir(exist_ok=True)
base = pd.read_parquet(PROC / "base_celdas.parquet")
base = base[base.region == "Península"].sort_values("cell").reset_index(drop=True)
GAL = (base.CCA == "12").values
G = Grid(base.cell.values)
cellset = set(base.cell.values)
CANDS = COMMON + EV_ONLY


def sites(ts):
    s = pd.read_parquet(PROC / "ve" / f"electrolineras_{ts}.parquet").dropna(subset=["lat", "lon"])
    s = s[s.lat.between(35, 44.5) & s.lon.between(-10, 5) & (s.n_puntos > 0)].copy()
    s["x"], s["y"], s["cell"] = to_cells(s.lat.values, s.lon.values)
    return s[s.cell.isin(cellset)].reset_index(drop=True)


S0, S1, S3 = sites("20240916"), sites("20251222"), sites("20260906")
log("sitios de recarga (península): 2024-09", len(S0), "· 2025-12", len(S1), "· 2026-09", len(S3))


def new_locations(later, *earlier, r=100):
    prev = pd.concat(earlier)
    d, _ = cKDTree(np.c_[prev.x, prev.y]).query(np.c_[later.x, later.y], k=1)
    return later[d >= r]


open_tr = new_locations(S1, S0)
open_te = new_locations(S3, S1, S0)
log("nuevas ubicaciones: entrenamiento", len(open_tr), "· test", len(open_te))

gas = pd.read_parquet(PROC / "gasolineras" / "estaciones_peninsula.parquet")
gas_cut, gas_now = gas[gas.estado != "apertura"].cell, gas[gas.estado != "cierre"].cell   # network at 1/1/2025 vs today
PER = {"train": dict(supply=S0, pop=2023, poi="2024-01-01", until="202408", gas=gas_cut),
       "test": dict(supply=S1, pop=2025, poi="2025-12-01", until="202511", gas=gas_cut),
       "hoy": dict(supply=S3, pop=2025, poi="now", until="202511", gas=gas_now)}
V2_FEATS = ["pob", "pob_2km", "pob_5km", "pob_10km", "renta_persona_eur", "viajes_max", "viajes_vecindad"] + POI_COLS + EV_ONLY
TERMS = ["Demanda esperada (log λ)", "Hueco a 5 km", "Cargadores en la celda", "Cargadores a 2 km", "Distancia al más cercano"]


def supply(st):
    cnt = count_by_cell(st.cell)
    return pd.DataFrame({"own": base.cell.map(cnt).fillna(0).values, "r2": G.disk_sum(cnt, 2),
                         "r5": G.disk_sum(cnt, 5), "dist": G.nearest(st.x.values, st.y.values)})


def design(lam, e5, s):
    return np.c_[np.log(lam + 1e-3), np.log((e5 + 1) / (s.r5 + 1)), np.log1p(s.own), np.log1p(s.r2), np.log1p(s.dist / 1000)]


groups = base.CPRO.values
P = {k: dict(X=build(base, G, v["pop"], v["poi"], v["until"], gas_cells=v["gas"], sin_pois=SIN_POIS), S=supply(v["supply"]))
     for k, v in PER.items()}
y_tr = base.cell.map(count_by_cell(open_tr.cell)).fillna(0).values
y_te = base.cell.map(count_by_cell(open_te.cell)).fillna(0).values
y_te_fast = base.cell.map(count_by_cell(open_te.cell[open_te.kw_max >= 50])).fillna(0).values

if SELECCION:
    Str = P["train"]["S"]
    sel = select(P["train"]["X"], CANDS, Str.own.values, y_tr, groups,
                 lambda lam: design(lam, G.disk_sum_values(lam, 5), Str), n_terms=5)
    json.dump(sel, open(PROC / "seleccion_cargadores.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("selección guardada:", sel["variables"])
    sys.exit()

sel_path = PROC / "seleccion_cargadores.json"
sel = json.load(open(sel_path, encoding="utf-8")) if sel_path.exists() else {"variables": CANDS, "terminos": list(range(5))}
FEATS = sel["variables"]
log("variables λ:", FEATS)


def backtest(feats, label):
    out = {}
    for per in ("train", "test"):
        lam, r2 = fit_lambda_oof(P[per]["X"][feats], P[per]["S"].own.values, groups, f"{label} {per}")
        out[per] = dict(lam=lam, r2=r2, e5=G.disk_sum_values(lam, 5))
    lg = LogisticRegression(C=1.0, max_iter=5000).fit(design(out["train"]["lam"], out["train"]["e5"], P["train"]["S"]), y_tr > 0)
    s = lg.predict_proba(design(out["test"]["lam"], out["test"]["e5"], P["test"]["S"]))[:, 1]
    return out, lg, s


comparison = {}
for label, feats in [("Variables de la v2", V2_FEATS), ("Todas las candidatas", CANDS), ("Seleccionadas", FEATS)]:
    out, lg, s_te = backtest(feats, label)
    comparison[label] = {"n": len(feats), "galicia": evaluate(s_te[GAL], y_te[GAL])[0], "peninsula": evaluate(s_te, y_te)[0]}
    log(f"TEST {label} ({len(feats)} variables): Galicia {comparison[label]['galicia']} · península {comparison[label]['peninsula']}")
for per in ("train", "test"):
    P[per].update(out[per])
logit, COEF = lg, lg.coef_[0]
log("coeficientes apertura VE:", dict(zip(TERMS, COEF.round(3))))
full = HistGradientBoostingRegressor(**HGB).fit(P["test"]["X"][FEATS], P["test"]["S"].own.values)
P["hoy"]["lam"] = full.predict(P["hoy"]["X"][FEATS]); P["hoy"]["e5"] = G.disk_sum_values(P["hoy"]["lam"], 5)

Xte, yg = P["test"]["X"], y_te[GAL]
cands = {"Score": s_te, "Solo demanda esperada (λ)": P["test"]["lam"], "Población a 5 km": Xte.pob_5km.values,
         "Cargadores ya existentes a 2 km": P["test"]["S"].r2.values, "Azar": np.random.default_rng(1).random(len(base))}
valid, curves = [], {}
for k, v in cands.items():
    m, cv = evaluate(v[GAL], yg); valid.append({"metodo": k, **m}); curves[k] = cv
fast = evaluate(s_te[GAL], y_te_fast[GAL])[0] if y_te_fast[GAL].sum() >= 5 else None
val_prov = {}
for pr in ["Coruña, A", "Lugo", "Ourense", "Pontevedra"]:
    msk = GAL & (base.NPRO == pr).values
    n = int(y_te[msk].sum())
    val_prov[pr] = {**(evaluate(s_te[msk], y_te[msk])[0] if n >= 3 else {"auc": None, "top5": None}), "n": n}
free = GAL & (P["test"]["S"].own.values == 0)
val_free = evaluate(s_te[free], y_te[free])[0]
dec = pd.qcut(pd.Series(s_te[GAL]).rank(method="first"), 10, labels=False)
lift = (pd.Series(yg).groupby(dec.values).sum() / yg.sum() * 10).round(2).tolist()
log("TEST Galicia VE:", valid[0], "· rápidos:", fast, "· provincias:", val_prov)

# ------------------------------------------------------------------ today
Dh = design(P["hoy"]["lam"], P["hoy"]["e5"], P["hoy"]["S"])
Xh, Sh = P["hoy"]["X"], P["hoy"]["S"]
c = base.copy()
for col in CANDS:
    c[col] = Xh[col].values
c["lambda"], c["esperadas_5km"] = P["hoy"]["lam"], P["hoy"]["e5"]
c["est_celda"], c["est_2km"], c["reales_5km"], c["dist_estacion_m"] = Sh.own.values, Sh.r2.values, Sh.r5.values, Sh.dist.values
c["score_raw"] = logit.predict_proba(Dh)[:, 1]
contrib = (Dh - Dh[GAL & (Sh.own.values > 0)].mean(0)) * COEF
for i in range(5):
    c[f"c_{i}"] = contrib[:, i]
c = c[GAL].reset_index(drop=True)
c["score"] = (c.score_raw.rank(pct=True) * 100).round(1)
c["tipo"] = np.where(c.pob_2km >= 2000, "urbana", "carretera")
cand = c[(~c.natura2000) & (c.est_celda == 0) & (c.viajes_max > 0)].sort_values("score_raw", ascending=False)
tops = []
for tipo, spacing, n in [("urbana", 3000, 15), ("carretera", 8000, 15)]:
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

smp = P["test"]["X"][FEATS].sample(30000, random_state=0)
imp = permutation_importance(full, smp, P["test"]["S"].own.values[smp.index], n_repeats=3, random_state=0,
                             scoring="neg_mean_poisson_deviance")
tot = imp.importances_mean.clip(0).sum()
importances = sorted(((LABELS[f], round(float(max(v, 0) / tot), 3)) for f, v in zip(FEATS, imp.importances_mean)), key=lambda t: -t[1])


def selection_table(sel):
    rows, tr = [], pd.DataFrame(sel.get("traza", []))
    for f in CANDS:
        r = {"variable": LABELS[f], "nueva": f in NEW_V3, "estado": "se queda" if f in sel["variables"] else "fuera"}
        if len(tr) and f in set(tr.variable):
            t = tr[tr.variable == f].sort_values("paso").iloc[0]
            r["delta_auc"] = round(float(t.auc_sin - t.auc_con), 4)
        rows.append(r)
    return sorted(rows, key=lambda r: (r["estado"] != "se queda", r.get("delta_auc", 0)))


galcells = set(c.cell)
S3o = S3[S3.cell.isin(galcells)].copy(); S3o["estado"] = np.where(S3o.id.isin(open_te.id), "apertura", "existente")
c.to_parquet(OUTD / "celdas.parquet", index=False)
top.to_parquet(OUTD / "candidatas.parquet", index=False)
S3o.to_parquet(OUTD / "estaciones.parquet", index=False)
meta = {"sector": "cargadores", "n_celdas": int(len(c)), "n_oferta_hoy": int(len(S3o)),
        "n_puntos_hoy": int(S3o.n_puntos.sum()), "n_rapidos_hoy": int((S3o.kw_max >= 50).sum()),
        "n_aperturas": int(yg.sum()), "n_aperturas_peninsula": int(y_te.sum()), "n_aperturas_train": int(y_tr.sum()),
        "n_aperturas_rapidas": int(y_te_fast[GAL].sum()),
        "pseudo_r2": round(P["test"]["r2"], 3), "terminos": TERMS, "coeficientes": dict(zip(TERMS, COEF.round(3).tolist())),
        "validacion": valid, "curvas": curves, "lift_deciles": lift, "validacion_provincias": val_prov,
        "validacion_rapidos": fast, "test_celdas_libres": val_free, "n_aperturas_celdas_libres": int(y_te[free].sum()),
        "importancias": importances, "comparacion": comparison, "seleccion": selection_table(sel),
        "seleccion_auc": {"todas": sel.get("auc_cv_todas"), "final": sel.get("auc_cv_final")},
        "operadores_aperturas": S3o[S3o.estado == "apertura"].operador.fillna("?").value_counts().head(6).to_dict()}
json.dump(meta, open(OUTD / "metricas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("guardado", OUTD)
