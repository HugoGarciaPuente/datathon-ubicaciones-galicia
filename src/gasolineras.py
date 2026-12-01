"""Gas stations v3: trained on the whole peninsula, scored and validated in Galicia.

Periods (MITECO snapshots; a station "exists" at a cutoff if seen in any snapshot of the last quarter):
  2024 → train: cutoff 2024-01-01, openings and closures during 2024
  2025 → test : cutoff 2025-01-01, openings and closures from then to today (never used to fit or select)
  hoy  → score: stations today (what the map recommends)

1. λ = stations a cell should have given demand only (variables.py). Poisson GBM, out-of-fold by provinces.
   Which variables enter is decided by backward elimination on the 2024 period only:
   `python gasolineras.py --seleccion` writes data/processed/seleccion_gasolineras.json.
2. Opening score = logistic model on interpretable terms (log λ, gap at 5 km, stations in the cell, within
   2 km, distance to the nearest, optionally the local diesel price vs. the province), learned on 2024.
3. Viability = L1 logistic model of "this station disappears within a year", learned on 2024 closures
   (penalty picked by cross-validation, so useless variables get a zero weight), tested on 2025-26.
"""
import json, os, sys, warnings
warnings.filterwarnings("ignore", category=FutureWarning)   # sklearn 1.9 API transition notices
import numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression, LogisticRegressionCV
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.inspection import permutation_importance
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score
import pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # own src dir only (-I drops it)
from comun import RAW, PROC, CRS, log, key_from_xy, Grid, count_by_cell, fit_lambda_oof, evaluate, HGB
from variables import build, LABELS, COMMON, NEW_V3, POI_COLS, select

SIN_POIS = os.environ.get("SIN_POIS") == "1"        # robustness run with the OSM features blanked
SELECCION = "--seleccion" in sys.argv
OUTD = PROC / ("gasolineras_sin_pois" if SIN_POIS else "gasolineras"); OUTD.mkdir(exist_ok=True)
base = pd.read_parquet(PROC / "base_celdas.parquet")
base = base[base.region == "Península"].sort_values("cell").reset_index(drop=True)
GAL = (base.CCA == "12").values                      # Galicia: what is scored, validated and mapped
G = Grid(base.cell.values)
cellpos = pd.Series(np.arange(len(base)), index=base.cell.values)
cxy = np.c_[G.cx, G.cy]

# ------------------------------------------------------------------ stations
MAJOR = {"REPSOL", "CEPSA", "MOEVE", "GALP", "SHELL", "BP", "PETRONOR", "CAMPSA", "ENI", "Q8", "AVIA", "DISA", "TAMOIL"}
LOWCOST = {"BALLENOIL", "PLENERGY", "PETROPRIX", "CARREFOUR", "ALCAMPO", "EROSKI", "BONAREA", "ESCLATOIL", "GASEXPRESS",
           "HAM", "BEROIL", "AUTONETOIL", "PETROL&GO", "FAST FUEL", "JUST FUEL", "VALCARCE", "MEROIL", "AGLA", "LOW COST REPOST"}
BRAND = lambda r: r.str.upper().map(lambda b: "major" if b in MAJOR else "lowcost" if b in LOWCOST else "indep")


def load_stations(path):
    d = pd.DataFrame(json.load(open(path, encoding="utf-8"))["ListaEESSPrecio"])
    num = lambda s: pd.to_numeric(s.str.replace(",", ".", regex=False), errors="coerce")
    out = pd.DataFrame({
        "ideess": d["IDEESS"].astype(str), "rotulo": d["Rótulo"].str.strip(), "direccion": d["Dirección"].str.strip(),
        "municipio": d["Municipio"].str.strip(), "provincia": d["Provincia"].str.strip(), "tipo_venta": d["Tipo Venta"],
        "lat": num(d["Latitud"]), "lon": num(d["Longitud (WGS84)"]),
        "g95": num(d["Precio Gasolina 95 E5"]), "goa": num(d["Precio Gasoleo A"]), "horario": d["Horario"].fillna(""),
    }).dropna(subset=["lat", "lon"])
    out = out[out.lat.between(35, 44.5) & out.lon.between(-10, 5)]
    g = gpd.GeoSeries(gpd.points_from_xy(out.lon, out.lat), crs=4326).to_crs(CRS)
    out["x"], out["y"] = g.x.values, g.y.values
    out["cell"] = key_from_xy(out.x.values, out.y.values)
    out = out[out.cell.isin(cellpos.index)]               # peninsula cells of the base
    return out[out.tipo_venta == "P"].reset_index(drop=True)


H = RAW / "miteco_hist"
h = lambda *ds: [H / f"est_{d}.json" for d in ds]
union = lambda files: pd.concat([load_stations(f) for f in files]).drop_duplicates("ideess", keep="first").reset_index(drop=True)
cut24 = union(h("01-01-2024", "01-10-2023", "01-11-2023", "01-12-2023", "20-12-2023"))
seen24 = set(cut24.ideess) | set(union(h("01-07-2023")).ideess)
cut25 = union([RAW / "miteco/estaciones_2025-01-01.json"] + h("01-10-2024", "01-11-2024", "01-12-2024", "20-12-2024"))
seen25 = set(cut25.ideess) | set(union(h("01-07-2024")).ideess)
# today = current list + the autumn-2026 snapshots (a station that skipped reporting one day did not close)
now = union([RAW / "miteco/estaciones_actual.json"] + h("15-11-2026", "01-11-2026", "01-10-2026"))
log("estaciones públicas (península): corte 2024", len(cut24), "· corte 2025", len(cut25), "· hoy", len(now))


def changes(cut, seen, later):
    """openings (new id, not a re-registration within 75 m of a vanished one) and closures (vanished, not replaced)."""
    gone = cut[~cut.ideess.isin(later.ideess)]
    new = later[~later.ideess.isin(seen)]
    d_new, _ = cKDTree(np.c_[gone.x, gone.y]).query(np.c_[new.x, new.y], k=1)
    d_gone, _ = cKDTree(np.c_[new.x, new.y]).query(np.c_[gone.x, gone.y], k=1)
    opened, closed = new[d_new >= 75], gone[d_gone >= 75]
    log(f"aperturas {len(opened)} · cierres {len(closed)} · reasignaciones de id {int((d_new < 75).sum())}")
    return opened, closed


open24, close24 = changes(cut24, seen24, pd.concat([cut25, now[~now.ideess.isin(cut25.ideess)]]))
open25, close25 = changes(cut25, seen25, now)

# ------------------------------------------------------------------ features per period
PER = {"2024": dict(st=cut24, pop=2023, poi="2024-01-01", until="202312"),
       "2025": dict(st=cut25, pop=2024, poi="2025-01-01", until="202412"),
       "hoy": dict(st=now, pop=2025, poi="now", until="202511")}
V2_FEATS = ["pob", "pob_2km", "pob_5km", "pob_10km", "renta_persona_eur", "viajes_max", "viajes_vecindad"] + POI_COLS
TERMS = ["Demanda esperada (log λ)", "Hueco a 5 km", "Gasolineras en la celda", "Gasolineras a 2 km",
         "Distancia a la más cercana", "Gasóleo en la zona vs. provincia"]


def zone_premium(st, col="goa"):
    """price of `col` at stations within 10 km of each cell minus the provincial mean, cents per litre."""
    v = st[col].values
    nb = cKDTree(np.c_[st.x, st.y]).query_ball_point(cxy, 10000)
    loc = np.array([np.nanmean(v[i]) if len(i) and np.isfinite(v[i]).any() else np.nan for i in nb])
    prov = pd.Series(v).groupby(base.CPRO.values[cellpos[st.cell].values]).mean()
    return np.nan_to_num((loc - base.CPRO.map(prov).values) * 100, nan=0.0), loc


def supply_features(st):
    cnt = count_by_cell(st.cell)
    prima, _ = zone_premium(st)
    return pd.DataFrame({"own": base.cell.map(cnt).fillna(0).values, "r2": G.disk_sum(cnt, 2),
                         "r5": G.disk_sum(cnt, 5), "dist": G.nearest(st.x.values, st.y.values), "prima": prima})


def design(lam, e5, s):
    return np.c_[np.log(lam + 1e-3), np.log((e5 + 1) / (s.r5 + 1)), np.log1p(s.own), np.log1p(s.r2),
                 np.log1p(s.dist / 1000), s.prima / 10]


groups = base.CPRO.values
P = {k: dict(X=build(base, G, v["pop"], v["poi"], v["until"], sin_pois=SIN_POIS), S=supply_features(v["st"]))
     for k, v in PER.items()}
y_open24 = base.cell.map(count_by_cell(open24.cell)).fillna(0).values
y_open25 = base.cell.map(count_by_cell(open25.cell)).fillna(0).values

if SELECCION:
    S24 = P["2024"]["S"]
    sel = select(P["2024"]["X"], COMMON, S24.own.values, y_open24, groups,
                 lambda lam: design(lam, G.disk_sum_values(lam, 5), S24), n_terms=5, optional_terms=[5])
    json.dump(sel, open(PROC / "seleccion_gasolineras.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("selección guardada:", sel["variables"], "· términos", sel["terminos"])
    sys.exit()

sel_path = PROC / "seleccion_gasolineras.json"
sel = json.load(open(sel_path, encoding="utf-8")) if sel_path.exists() else {"variables": COMMON, "terminos": list(range(5))}
FEATS, TIDX = sel["variables"], sel["terminos"]
log("variables λ:", FEATS, "· términos:", [TERMS[i] for i in TIDX])


def backtest(feats, label):
    """λ out-of-fold on both cutoffs with `feats`, logit learned on 2024, scored on the 2025 cutoff."""
    out = {}
    for per in ("2024", "2025"):
        lam, r2 = fit_lambda_oof(P[per]["X"][feats], P[per]["S"].own.values, groups, f"{label} {per}")
        out[per] = dict(lam=lam, r2=r2, e5=G.disk_sum_values(lam, 5))
    D24 = design(out["2024"]["lam"], out["2024"]["e5"], P["2024"]["S"])[:, TIDX]
    lg = LogisticRegression(C=1.0, max_iter=5000).fit(D24, y_open24 > 0)
    s25 = lg.predict_proba(design(out["2025"]["lam"], out["2025"]["e5"], P["2025"]["S"])[:, TIDX])[:, 1]
    return out, lg, s25


comparison = {}
for label, feats in [("Variables de la v2", V2_FEATS), ("Todas las candidatas", COMMON), ("Seleccionadas", FEATS)]:
    out, lg, s25 = backtest(feats, label)
    comparison[label] = {"n": len(feats), "galicia": evaluate(s25[GAL], y_open25[GAL])[0], "peninsula": evaluate(s25, y_open25)[0]}
    log(f"TEST {label} ({len(feats)} variables): Galicia {comparison[label]['galicia']} · península {comparison[label]['peninsula']}")
for per in ("2024", "2025"):
    P[per].update(out[per])                       # keep the selected-variable run (last one)
logit, COEF = lg, lg.coef_[0]
log("coeficientes apertura:", dict(zip([TERMS[i] for i in TIDX], COEF.round(3))))
full25 = HistGradientBoostingRegressor(**HGB).fit(P["2025"]["X"][FEATS], P["2025"]["S"].own.values)
P["hoy"]["lam"] = full25.predict(P["hoy"]["X"][FEATS]); P["hoy"]["e5"] = G.disk_sum_values(P["hoy"]["lam"], 5)

# ------------------------------------------------------------------ backtest details in Galicia (2025-26)
X25 = P["2025"]["X"]
yg = y_open25[GAL]
cands = {"Score": s25, "Solo demanda esperada (λ)": P["2025"]["lam"], "Población a 5 km": X25.pob_5km.values,
         "Gasolineras ya existentes a 2 km": P["2025"]["S"].r2.values, "Azar": np.random.default_rng(1).random(len(base))}
valid, curves = [], {}
for k, v in cands.items():
    m, cv = evaluate(v[GAL], yg); valid.append({"metodo": k, **m}); curves[k] = cv
val_prov = {}
for pr in ["Coruña, A", "Lugo", "Ourense", "Pontevedra"]:
    msk = GAL & (base.NPRO == pr).values
    n = int(y_open25[msk].sum())
    val_prov[pr] = {**(evaluate(s25[msk], y_open25[msk])[0] if n >= 3 else {"auc": None, "top5": None}), "n": n}
free = GAL & (P["2025"]["S"].own.values == 0)
val_free = evaluate(s25[free], y_open25[free])[0]
dec = pd.qcut(pd.Series(s25[GAL]).rank(method="first"), 10, labels=False)
lift = (pd.Series(yg).groupby(dec.values).sum() / yg.sum() * 10).round(2).tolist()
log("TEST Galicia:", valid[0], "· por provincia", val_prov)

# ------------------------------------------------------------------ viability: which stations close?
VNAMES = {"log_lam": "Demanda esperada en su celda", "cobertura": "Saturación a 5 km (reales/esperadas)",
          "comp_1km": "Competidores a 1 km", "comp_5km": "Competidores a 5 km", "dist_comp_km": "Distancia al competidor más cercano",
          "prima_g95": "Precio gasolina vs. su zona", "prima_goa": "Precio gasóleo vs. su zona", "pob_5km": "Población a 5 km",
          "viajes": "Viajes/día por su carretera", "super_2km": "Supermercados a 2 km", "h24": "Abre 24 h",
          "lowcost": "Marca low-cost", "major": "Marca de petrolera", "pct_mayores": "% de mayores de 64 (a 2 km)",
          "crec_pob": "Crecimiento de población (municipio)", "dist_portugal_km": "Distancia a Portugal",
          "imd_vecindad": "IMD estatal (celda y vecinas)", "dist_autovia_km": "Distancia a autovía"}
VFEATS = list(VNAMES)
LOGS = ["pob_5km", "viajes", "super_2km", "imd_vecindad", "dist_portugal_km", "dist_autovia_km"]


def station_table(st, per):
    pos = cellpos[st.cell].values
    lam, e5, X = P[per]["lam"], P[per]["e5"], P[per]["X"]
    tree = cKDTree(np.c_[st.x, st.y])
    n1 = np.array([len(i) - 1 for i in tree.query_ball_point(np.c_[st.x, st.y], 1000)])
    n5 = np.array([len(i) - 1 for i in tree.query_ball_point(np.c_[st.x, st.y], 5000)])
    d2, _ = tree.query(np.c_[st.x, st.y], k=2)
    nb = tree.query_ball_point(np.c_[st.x, st.y], 10000)

    def premium(col):
        v = st[col].values
        loc = np.array([np.nanmean(v[i]) if np.isfinite(v[i]).any() else np.nan for i in nb])
        return np.nan_to_num((v - loc) * 100, nan=0.0)       # cents per litre vs. stations within 10 km
    b = BRAND(st.rotulo)
    return pd.DataFrame({"log_lam": np.log(lam[pos] + 1e-3), "cobertura": (P[per]["S"].r5.values[pos] + 1) / (e5[pos] + 1),
                         "comp_1km": n1, "comp_5km": n5, "dist_comp_km": d2[:, 1] / 1000,
                         "prima_g95": premium("g95"), "prima_goa": premium("goa"), "pob_5km": X.pob_5km.values[pos],
                         "viajes": X.viajes_max.values[pos], "super_2km": X.super_2km.values[pos],
                         "h24": st.horario.str.contains("24H").astype(int).values,
                         "lowcost": (b == "lowcost").astype(int).values, "major": (b == "major").astype(int).values,
                         "pct_mayores": np.nan_to_num(X.pct_mayores.values[pos], nan=0.25), "crec_pob": X.crec_pob.values[pos],
                         "dist_portugal_km": X.dist_portugal_km.values[pos], "imd_vecindad": X.imd_vecindad.values[pos],
                         "dist_autovia_km": X.dist_autovia_km.values[pos]})


tf = lambda V: V.assign(**{c: np.log1p(V[c]) for c in LOGS}, cobertura=np.log(V.cobertura))
V24, V25 = station_table(cut24, "2024"), station_table(cut25, "2025")
yc24, yc25 = cut24.ideess.isin(close24.ideess).values, cut25.ideess.isin(close25.ideess).values
viab = make_pipeline(StandardScaler(), LogisticRegressionCV(Cs=12, cv=5, penalty="l1", solver="liblinear", scoring="roc_auc",
                                                            max_iter=5000)).fit(tf(V24)[VFEATS], yc24)
pc25 = viab.predict_proba(tf(V25)[VFEATS])[:, 1]
auc_close = roc_auc_score(yc25, pc25)
top10 = float(yc25[pc25 >= np.quantile(pc25, 0.9)].sum() / yc25.sum())
gal25 = GAL[cellpos[cut25.cell].values]
auc_close_gal = roc_auc_score(yc25[gal25], pc25[gal25]) if yc25[gal25].sum() >= 5 else None
vcoef = {VNAMES[f]: round(float(w), 3) for f, w in zip(VFEATS, viab[-1].coef_[0])}
log(f"VIABILIDAD test: {int(yc25.sum())} cierres (Galicia {int(yc25[gal25].sum())}), AUC {auc_close:.3f}, "
    f"Galicia {auc_close_gal}, top 10 % capta {top10:.1%}")
log("coef. viabilidad (L1, 0 = descartada):", vcoef)

# ------------------------------------------------------------------ today: score Galicia, candidates
Dh = design(P["hoy"]["lam"], P["hoy"]["e5"], P["hoy"]["S"])[:, TIDX]
Xh, Sh = P["hoy"]["X"], P["hoy"]["S"]
c = base.copy()
for col in COMMON:
    c[col] = Xh[col].values
c["lambda"], c["esperadas_5km"] = P["hoy"]["lam"], P["hoy"]["e5"]
c["est_celda"], c["est_2km"], c["reales_5km"], c["dist_estacion_m"] = Sh.own.values, Sh.r2.values, Sh.r5.values, Sh.dist.values
c["score_raw"] = logit.predict_proba(Dh)[:, 1]
ref = GAL & (Sh.own.values > 0)
contrib = (Dh - Dh[ref].mean(0)) * COEF            # vs. a typical Galician cell that already has a station
for i in range(len(TIDX)):
    c[f"c_{i}"] = contrib[:, i]

tree = cKDTree(np.c_[now.x, now.y])
lc_g95 = (now.g95[BRAND(now.rotulo) == "lowcost"].mean() - now.g95.mean()) * 100  # low-cost price gap, cents
lc_goa = (now.goa[BRAND(now.rotulo) == "lowcost"].mean() - now.goa.mean()) * 100
Vh = pd.DataFrame({"log_lam": np.log(c["lambda"] + 1e-3), "cobertura": (c.reales_5km + 1) / (c.esperadas_5km + 1),
                   "comp_1km": [len(i) for i in tree.query_ball_point(cxy, 1000)],
                   "comp_5km": [len(i) for i in tree.query_ball_point(cxy, 5000)],
                   "dist_comp_km": c.dist_estacion_m / 1000, "prima_g95": lc_g95, "prima_goa": lc_goa,
                   "pob_5km": c.pob_5km, "viajes": c.viajes_max, "super_2km": c.super_2km, "h24": 1, "lowcost": 1, "major": 0,
                   "pct_mayores": np.nan_to_num(c.pct_mayores, nan=0.25), "crec_pob": c.crec_pob,
                   "dist_portugal_km": c.dist_portugal_km, "imd_vecindad": c.imd_vecindad, "dist_autovia_km": c.dist_autovia_km})
c["p_cierre"] = viab.predict_proba(tf(Vh)[VFEATS])[:, 1]
c["prima_zona_goa"], c["precio_zona_goa"] = Sh.prima.values, zone_premium(now)[1]
base_close = float(yc24.mean())                    # 1-year rate, the window the viability model was trained on

c = c[GAL].reset_index(drop=True)
c["score"] = (c.score_raw.rank(pct=True) * 100).round(1)   # percentile within Galicia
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
top["riesgo"] = pd.qcut(top.p_cierre.rank(method="first"), 3, labels=["bajo", "medio", "alto"]).astype(str)

smp = P["2025"]["X"][FEATS].sample(30000, random_state=0)
imp = permutation_importance(full25, smp, P["2025"]["S"].own.values[smp.index], n_repeats=3, random_state=0,
                             scoring="neg_mean_poisson_deviance")
tot = imp.importances_mean.clip(0).sum()
importances = sorted(((LABELS[f], round(float(max(v, 0) / tot), 3)) for f, v in zip(FEATS, imp.importances_mean)), key=lambda t: -t[1])


def selection_table(sel):
    """one row per candidate variable: kept or dropped, and the CV AUC change it caused (training period)."""
    rows, tr = [], pd.DataFrame(sel.get("traza", []))
    for f in COMMON:
        r = {"variable": LABELS[f], "nueva": f in NEW_V3, "estado": "se queda" if f in sel["variables"] else "fuera"}
        if len(tr) and f in set(tr.variable):
            t = tr[tr.variable == f].sort_values("paso").iloc[0]  # last evaluation of this variable
            r["delta_auc"] = round(float(t.auc_sin - t.auc_con), 4)
        rows.append(r)
    return sorted(rows, key=lambda r: (r["estado"] != "se queda", r.get("delta_auc", 0)))


galcells = set(c.cell)
st_out = now[now.cell.isin(galcells)].copy()
st_out["estado"] = np.where(st_out.ideess.isin(open25.ideess), "apertura", "existente")
st_out["marca"] = BRAND(st_out.rotulo)
closed_out = close25[close25.cell.isin(galcells)].assign(estado="cierre", marca=BRAND(close25.rotulo))
c.to_parquet(OUTD / "celdas.parquet", index=False)
top.to_parquet(OUTD / "candidatas.parquet", index=False)
pd.concat([st_out, closed_out]).to_parquet(OUTD / "estaciones.parquet", index=False)
# peninsula network (cell + state) for the EV model's "gas stations within 2 km"
pd.concat([now.assign(estado=np.where(now.ideess.isin(open25.ideess), "apertura", "existente")),
           close25.assign(estado="cierre")])[["cell", "estado"]].to_parquet(OUTD / "estaciones_peninsula.parquet", index=False)
meta = {"sector": "gasolineras", "n_celdas": int(len(c)), "n_oferta_hoy": int(len(st_out)),
        "n_aperturas": int(yg.sum()), "n_aperturas_peninsula": int(y_open25.sum()), "n_aperturas_train": int(y_open24.sum()),
        "pseudo_r2": round(P["2025"]["r2"], 3), "terminos": [TERMS[i] for i in TIDX],
        "coeficientes": dict(zip([TERMS[i] for i in TIDX], COEF.round(3).tolist())),
        "validacion": valid, "curvas": curves, "lift_deciles": lift, "validacion_provincias": val_prov,
        "test_celdas_libres": val_free, "n_aperturas_celdas_libres": int(y_open25[free].sum()), "importancias": importances,
        "comparacion": comparison, "seleccion": selection_table(sel),
        "seleccion_auc": {"todas": sel.get("auc_cv_todas"), "final": sel.get("auc_cv_final")},
        "viabilidad": {"auc": round(float(auc_close), 3), "auc_galicia": None if auc_close_gal is None else round(float(auc_close_gal), 3),
                       "top10": round(top10, 3), "n_cierres": int(yc25.sum()), "n_cierres_galicia": int(yc25[gal25].sum()),
                       "n_cierres_train": int(yc24.sum()), "tasa_base": round(base_close, 4), "coef": vcoef},
        "marcas_aperturas": st_out[st_out.estado == "apertura"].rotulo.str.upper().value_counts().head(6).to_dict()}
json.dump(meta, open(OUTD / "metricas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("guardado", OUTD)
