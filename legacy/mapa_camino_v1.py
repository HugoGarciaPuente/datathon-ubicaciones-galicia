"""Build docs/index.html: satellite map of the Caminos de Santiago in Galicia with, for each business type, the proposed
locations, the current businesses and the openings used to test the model. Clicking on a Camino shows that stretch."""
import json, pathlib
import numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed" / "camino"
MOD = PROC / "modelo"

P = pd.read_parquet(PROC / "puntos.parquet")
N = pd.read_parquet(PROC / "negocios.parquet")
S = pd.read_parquet(MOD / "scores.parquet")
C = pd.read_json(MOD / "candidatas.json")
M = json.load(open(MOD / "metricas.json", encoding="utf-8"))
A = json.load(open(MOD / "aperturas.json"))
R = gpd.read_parquet(PROC / "rutas.parquet")
SECT = list(M)
UNIT = {"alojamiento": ("alojamiento", "alojamientos"), "bar": ("bar", "bares"), "restaurante": ("restaurante", "restaurantes"),
        "tienda": ("tienda", "tiendas")}
TIPO_ALOJ = {"albergue": "Albergue", "pension": "Pensión", "hotel": "Hotel", "rural": "Turismo rural"}


def es(n, d=0):
    return f"{n:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


Pc = P[~P.control].copy()
named = Pc[Pc.NMUN.notna()]                     # a few coastal points fall outside the census grid: nearest named point
miss = Pc.NMUN.isna()
Pc.loc[miss, "NMUN"] = named.NMUN.values[cKDTree(np.c_[named.x, named.y]).query(np.c_[Pc.x[miss], Pc.y[miss]])[1]]
Pc["sitio"] = [f"{l} ({m})" if isinstance(l, str) and l != m else m for l, m in zip(Pc.lugar, Pc.NMUN)]
MUNI = dict(zip(Pc.punto, Pc.sitio))
D = Pc.merge(S, on="punto")
tree = cKDTree(np.c_[Pc.x, Pc.y])

# stretches (click on the Camino): one row per point
pts = {"lat": D.lat.round(5).tolist(), "lon": D.lon.round(5).tolist(), "flujo": D.flujo.astype(int).tolist(),
       "ds": D.dist_santiago_km.fillna(-1).round(0).astype(int).tolist(), "cam": D.camino.tolist(), "muni": D.sitio.fillna("").tolist(),
       "pob": D.pob_2km.round(-1).astype(int).tolist()}
for s in SECT:
    pts[s] = {"sc": D[f"{s}_score"].round(1).tolist(), "lam": D[f"{s}_lambda"].round(2).tolist(), "n": D[f"{s}_n"].astype(int).tolist(),
              "d": D[f"{s}_dist_km"].round(1).tolist(), "ef": (D[f"{s}_efecto"].clip(lower=0) / D[f"{s}_ext"].clip(lower=1e-6)).clip(0, 1).round(2).tolist()}


def reasons(s, c):
    one, many = UNIT[s]
    out = [f"Unos {es(round(c.flujo, -2))} peregrinos al año pasan por aquí ({c.camino})" +
           (f", a {es(c.dist_santiago_km)} km de Santiago." if "Fisterra" not in c.camino else f", a {es(c.dist_santiago_km)} km de Santiago hacia Fisterra y Muxía.")]
    out.append(f"{'El' if s != 'tienda' else 'La'} {one} más cercan{'a' if s == 'tienda' else 'o'} está a {es(c.dist_mas_cercano_km, 1)} km.")
    exp = f"Para un punto así el modelo espera {es(c.lam_full, 1)} {many}"
    if c.efecto > 0.05 and c.lam_full > 0:
        exp += f"; {es(min(c.efecto / c.lam_full, 1) * 100)} % de esa demanda la ponen los peregrinos."
    else:
        exp += "; aquí la demanda es sobre todo local."
    out.append(exp)
    out.append(f"{es(round(c.pob_2km, -1))} habitantes a 2 km.")
    o = c.otros
    names = {"alojamiento_1km": ("alojamiento", "alojamientos"), "bar_1km": ("bar", "bares"), "restaurante_1km": ("restaurante", "restaurantes"),
             "tienda_1km": ("tienda", "tiendas"), "farmacia_1km": ("farmacia", "farmacias")}
    around = [f"{o[k]} {names[k][0] if o[k] == 1 else names[k][1]}" for k in names if k in o]
    out.append("A 1 km: " + ", ".join(around) + ".")
    return out


sectors = {}
for s in SECT:
    m = M[s]
    cand = []
    for c in C[C.sector == s].itertuples():
        cand.append({"rank": c.rank, "tipo": c.tipo, "lat": round(c.lat, 5), "lon": round(c.lon, 5), "muni": MUNI.get(c.punto, ""),
                     "camino": c.camino, "prob": round(c.prob * 100, 1), "score": round(c.score, 1), "why": reasons(s, c)})
    src = m["fuente"]
    now = N[(N.sector == s) & (N.fecha == "2026-11")].copy()
    d, _ = tree.query(np.c_[now.x, now.y])
    now = now[d <= 1000]
    test = set(A[s])
    biz = []
    for b in now.itertuples():
        extra = (TIPO_ALOJ.get(b.tipo_aloj, "") + (f" · {int(b.plazas)} plazas" if pd.notna(b.plazas) else "")) if src == "REAT" else ""
        biz.append([round(b.lat, 5), round(b.lon, 5), (b.name or "").strip().title() if src == "REAT" else (b.name or ""), extra, int(b.id in test)])
    vt = m.get("val_tiempo") or m["val_camino"]
    sectors[s] = {"nombre": m["nombre"], "fuente": src, "t0": m["t0"], "t1": m["t1"], "cand": cand, "biz": biz,
                  "n_hoy": m["n_hoy"], "aperturas": m["aperturas"],
                  "val": {"camino": m["val_camino"], "tiempo": m.get("val_tiempo")}, "efecto": m["efecto_camino"],
                  "imp": m["importancias"][:6]}

routes = []
for r in R.itertuples():
    parts = list(r.geometry.geoms) if hasattr(r.geometry, "geoms") else [r.geometry]
    fl = int(D[D.camino.str.contains(r.camino, regex=False)].flujo.max()) if (D.camino.str.contains(r.camino, regex=False)).any() else 0
    routes.append({"n": r.camino, "f": fl, "c": [[[round(y, 5), round(x, 5)] for x, y in p.coords] for p in parts if p.length > 0]})

# pilgrim effect by Camino (share of the expected supply that the model attributes to pilgrims)
ef = {}
for s in SECT:
    g = D.groupby(D.grupo).apply(lambda x: float(x[f"{s}_efecto"].clip(lower=0).sum() / max(x[f"{s}_ext"].sum(), 1e-9)), include_groups=False)
    ef[s] = {k: round(v * 100) for k, v in g.items()}

data = {"routes": routes, "pts": pts, "sectors": sectors, "efecto_grupo": ef,
        "fuentes": json.load(open(PROC / "fuentes_flujo.json", encoding="utf-8"))}
html = (ROOT / "camino" / "plantilla.html").read_text(encoding="utf-8")
html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
(ROOT / "docs").mkdir(exist_ok=True)
out = ROOT / "docs" / "index.html"
out.write_text(html, encoding="utf-8")
print("· guardado", out, f"{out.stat().st_size / 1e6:.1f} MB")
