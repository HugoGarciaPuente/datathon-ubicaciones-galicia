"""Build the Camino de Santiago base for Galicia.

1. Camino routes (OSM hiking relations) -> points every 500 m along the routes ("tramos").
2. Pilgrim flow at each point: annual pilgrims from each source (entry into Galicia or start town, Oficina del
   Peregrino 2025 figures) are routed along their Camino to Santiago; the flow at a point is the sum of the sources
   whose path passes through it.
3. Businesses near the Camino at several dates: accommodation from the official tourism register (REAT, Xunta,
   2025-03 and 2026-11) and bars / restaurants / food shops from OpenStreetMap (2023-01, 2024-01, 2026-11).
4. Context features: census population, settlement, income, road traffic, other services.

Output: data/processed/camino/{puntos,negocios,rutas}.parquet
"""
import re, json, pathlib, sys
import numpy as np, pandas as pd, geopandas as gpd
import pyogrio, shapely
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, PROC = ROOT / "data" / "raw", ROOT / "data" / "processed" / "camino"
PROC.mkdir(parents=True, exist_ok=True)
CACHE = PROC / "cache"; CACHE.mkdir(exist_ok=True)
CRS = 3035
SNAP = {"2023-01": "galicia-230101.osm.pbf", "2024-01": "galicia-240101.osm.pbf", "2026-11": "galicia-261129.osm.pbf"}
LATEST = RAW / "osm_galicia" / SNAP["2026-11"]
STEP = 500          # m between points along the Camino
CATCH = 300         # m: a business belongs to the nearest point within this distance
CATEDRAL = (-8.5446, 42.8806)


def log(*a):
    print("·", *a, flush=True)


def tag(s, k):
    m = re.search(r'"%s"=>"([^"]*)"' % re.escape(k), s if isinstance(s, str) else "")
    return m.group(1) if m else None


def pt(lon, lat):
    return gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs=4326).to_crs(CRS).iloc[0]


# ------------------------------------------------------------------ routes and pilgrim sources
# network = OSM relations a pilgrim of that Camino walks to reach Santiago (joins included).
# sources: (place, lon, lat, pilgrims/year). Figures: Oficina del Peregrino 2025 (route totals and main start towns,
# rounded); the split between pilgrims entering Galicia and those starting inside it is an estimate (see README).
FR = [2163565, 2163559]
PT = [12786090]
CAMINOS = {
    "Francés":   {"rels": FR, "net": FR, "src": [("O Cebreiro (entrada)", -7.0436, 42.7077, 80000), ("Sarria", -7.4146, 42.7807, 162000)]},
    "Portugués": {"rels": PT, "net": PT, "src": [("Tui", -8.6440, 42.0476, 100000)]},
    "Portugués da Costa": {"rels": [12786089], "net": [12786089] + PT, "src": [("A Guarda", -8.8742, 41.9017, 60000), ("Vigo", -8.7206, 42.2376, 25000)]},
    "Norte":     {"rels": [1554697], "net": [1554697] + FR, "src": [("Ribadeo (entrada)", -7.0400, 43.5360, 19000), ("Vilalba", -7.6806, 43.2967, 2500)]},
    "Primitivo": {"rels": [19586856, 19586855, 19586854, 19586853, 10526092], "net": [19586856, 19586855, 19586854, 19586853, 10526092] + FR,
                  "src": [("A Fonsagrada (entrada)", -6.9500, 43.1240, 17000), ("Lugo", -7.5567, 43.0097, 4500)]},
    "Inglés":    {"rels": [1102966], "net": [1102966], "src": [("Ferrol", -8.2333, 43.4831, 28000), ("A Coruña", -8.3960, 43.3713, 4000)]},
    "Sanabrés":  {"rels": [2164354, 2164353], "net": [2164354, 2164353], "src": [("A Gudiña (entrada)", -7.1383, 42.0603, 6000), ("Ourense", -7.8639, 42.3358, 6000)]},
    "Invierno":  {"rels": [1868399], "net": [1868399, 2164354, 2164353], "src": [("Rubiá (entrada)", -6.9000, 42.4600, 1500)]},
    "Fisterra-Muxía": {"rels": [385098], "net": [385098], "src": [], "const": 15000},   # walked from Santiago outwards
}
GRUPO = {"Francés": "Francés", "Portugués": "Portugués", "Portugués da Costa": "Portugués", "Norte": "Norte",
         "Primitivo": "Primitivo", "Inglés": "Inglés", "Sanabrés": "Sanabrés-Invierno", "Invierno": "Sanabrés-Invierno",
         "Fisterra-Muxía": "Fisterra-Muxía"}

rel_ids = sorted({r for c in CAMINOS.values() for r in c["net"]})
f_rel = CACHE / "relaciones.parquet"
if not f_rel.exists():
    log("leyendo relaciones del Camino en OSM")
    rel = pyogrio.read_dataframe(LATEST, layer="multilinestrings", columns=["osm_id", "name"],
                                 where="osm_id IN (%s)" % ",".join(f"'{r}'" for r in rel_ids))
    rel.to_crs(CRS).to_parquet(f_rel)
rel = gpd.read_parquet(f_rel)
rel["osm_id"] = rel.osm_id.astype(int)
assert set(rel.osm_id) == set(rel_ids), set(rel_ids) - set(rel.osm_id)
geom = dict(zip(rel.osm_id, rel.geometry))

# Galicia outline (census cells of CCA 12, dissolved and buffered) to clip the parts in Asturias / León / Portugal
base = pd.read_parquet(ROOT / "data" / "processed" / "base_celdas.parquet")
gal = base[base.CCA == "12"].copy()
gal_shape = shapely.union_all(shapely.box(gal.x - 500, gal.y - 500, gal.x + 500, gal.y + 500)).buffer(200)


def graph(lines):
    """Graph of a set of lines (EPSG:3035). Nodes = vertices; small gaps between ways are bridged (<= 400 m)."""
    segs = []
    for g in lines:
        for part in getattr(g, "geoms", [g]):
            c = np.asarray(part.coords)[:, :2]
            c = c[np.r_[True, np.any(np.diff(c, axis=0) != 0, axis=1)]]
            if len(c) > 1: segs.append(c)
    allc = np.vstack(segs)
    key, inv = np.unique(np.round(allc).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel(); nodes = key.astype(float)
    a, b, w, o = [], [], [], 0
    for c in segs:
        idx = inv[o:o + len(c)]; o += len(c)
        a += list(idx[:-1]); b += list(idx[1:]); w += list(np.hypot(*(c[1:] - c[:-1]).T))
    n = len(nodes)
    deg = np.bincount(np.r_[a, b], minlength=n)
    tree = cKDTree(nodes)
    for i in np.where(deg == 1)[0]:                     # bridge loose ends to the nearest node of another stretch
        d, j = tree.query(nodes[i], k=8, distance_upper_bound=400)
        for dd, jj in zip(d[1:], j[1:]):
            if np.isfinite(dd) and abs(jj - i) > 3:
                a.append(i); b.append(jj); w.append(dd); break
    m = coo_matrix((np.r_[w, w] + 1e-6, (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    return nodes, tree, m


# points every STEP m along the union of all routes (inside Galicia)
union = shapely.line_merge(shapely.union_all([geom[r] for r in rel_ids]).intersection(gal_shape))
pts = []
for part in getattr(union, "geoms", [union]):
    L = part.length
    for s in np.arange(0, L, STEP):
        p = part.interpolate(s); pts.append((p.x, p.y))
pts = np.array(pts)
keep, tree_p = np.ones(len(pts), bool), cKDTree(pts)
for i in range(len(pts)):                              # thin duplicates on parallel/duplicated ways
    if keep[i]:
        for j in tree_p.query_ball_point(pts[i], STEP * 0.6):
            if j > i: keep[j] = False
pts = pts[keep]
P = pd.DataFrame({"x": pts[:, 0], "y": pts[:, 1]})
log("puntos cada", STEP, "m:", len(P))

# which Caminos pass by each point, distance to Santiago and pilgrim flow
cat = pt(*CATEDRAL)
P["flujo"] = 0.0
P["dist_santiago_km"] = np.inf
P["caminos"] = [[] for _ in range(len(P))]
for name, c in CAMINOS.items():
    own = shapely.union_all([geom[r] for r in c["rels"]])
    near = shapely.distance(shapely.points(pts), own) <= 80
    for i in np.where(near)[0]: P.at[i, "caminos"] = P.at[i, "caminos"] + [name]
    nodes, tree, m = graph([geom[r] for r in c["net"]])
    _, sant = tree.query([cat.x, cat.y])
    d_s = dijkstra(m, indices=sant)
    dn, nn = tree.query(pts)
    ok = (dn <= 120) & np.isfinite(d_s[nn])
    on = near & ok
    P.loc[on, "dist_santiago_km"] = np.minimum(P.loc[on, "dist_santiago_km"], d_s[nn[on]] / 1000)
    if "const" in c:
        P.loc[near, "flujo"] += c["const"]; continue
    for (place, lon, lat, n) in c["src"]:
        s = pt(lon, lat); _, si = tree.query([s.x, s.y])
        e = dijkstra(m, indices=si)
        down = on & (e[nn] + d_s[nn] <= d_s[si] + 1500)      # point lies on the source's way to Santiago
        P.loc[down, "flujo"] += n
        log(f"  {name:20s} {place:24s} {n:7,d} peregrinos · {d_s[si] / 1000:5.0f} km a Santiago · {down.sum()} puntos")
P = P[P.caminos.str.len() > 0].reset_index(drop=True)
P["dist_santiago_km"] = P.dist_santiago_km.replace(np.inf, np.nan)
P["camino"] = P.caminos.map(lambda l: " + ".join(sorted(l, key=list(CAMINOS).index)))
P["grupo"] = P.caminos.map(lambda l: GRUPO[sorted(l, key=list(CAMINOS).index)[0]])
P["n_caminos"] = P.caminos.str.len()
log("puntos con camino:", len(P), "· sin flujo:", (P.flujo == 0).sum(), "· sin distancia:", P.dist_santiago_km.isna().sum())

# ------------------------------------------------------------------ OSM: places, buildings, businesses
def osm(snap):
    f = CACHE / f"osm_{snap}.parquet"
    if f.exists(): return pd.read_parquet(f)
    src = RAW / "osm_galicia" / SNAP[snap]
    log("leyendo OSM", snap)
    a = pyogrio.read_dataframe(src, layer="points", columns=["osm_id", "name", "place", "other_tags"],
                               where="place IS NOT NULL OR other_tags LIKE '%\"amenity\"=>%' OR other_tags LIKE '%\"shop\"=>%' OR other_tags LIKE '%\"tourism\"=>%'")
    a["amenity"] = a.other_tags.map(lambda s: tag(s, "amenity")); a["shop"] = a.other_tags.map(lambda s: tag(s, "shop"))
    a["tourism"] = a.other_tags.map(lambda s: tag(s, "tourism")); a["id"] = "n" + a.osm_id.astype(str)
    w = pyogrio.read_dataframe(src, layer="multipolygons", columns=["osm_id", "osm_way_id", "name", "amenity", "shop", "tourism"],
                               where="amenity IS NOT NULL OR shop IS NOT NULL OR tourism IS NOT NULL")
    w["id"] = np.where(w.osm_way_id.notna(), "w" + w.osm_way_id.astype(str), "r" + w.osm_id.astype(str))
    w["geometry"] = w.geometry.representative_point(); w["place"] = None
    g = pd.concat([a[["id", "name", "place", "amenity", "shop", "tourism", "geometry"]], w[["id", "name", "place", "amenity", "shop", "tourism", "geometry"]]])
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    ll = g.geometry
    g = g.to_crs(CRS)
    out = pd.DataFrame({"id": g.id, "name": g.name, "place": g.place, "amenity": g.amenity, "shop": g.shop, "tourism": g.tourism,
                        "x": g.geometry.x, "y": g.geometry.y, "lon": ll.x.values, "lat": ll.y.values})
    out.to_parquet(f); return out


TIENDA = {"supermarket", "convenience", "bakery", "greengrocer", "butcher", "deli", "general", "pastry", "frozen_food", "farm"}
def sector_osm(r):
    if r.amenity in ("bar", "cafe", "pub"): return "bar"
    if r.amenity in ("restaurant", "fast_food"): return "restaurante"
    if r.shop in TIENDA: return "tienda"
    if r.amenity == "pharmacy": return "farmacia"
    if r.tourism in ("hostel",): return "albergue_osm"
    return None


# ------------------------------------------------------------------ control points off the Camino
# Villages and hamlets more than 3 km from any Camino, with no pilgrims: they let the model separate the demand that
# comes from pilgrims from the demand of the people who live there.
o26 = osm("2026-11")
places = o26[o26.place.isin(["city", "town", "village", "hamlet", "isolated_dwelling", "neighbourhood", "suburb", "quarter"])]
pl = places[places.place.isin(["city", "town", "village", "hamlet"])]
pl = pl[shapely.contains_xy(gal_shape, pl.x.values, pl.y.values)]
pl = pl[cKDTree(np.c_[P.x, P.y]).query(np.c_[pl.x, pl.y])[0] > 3000]
pl = pl.sample(min(3000, len(pl)), random_state=0)
near_g = P.grupo.values[cKDTree(np.c_[P.x, P.y]).query(np.c_[pl.x, pl.y])[1]]
C = pd.DataFrame({"x": pl.x.values, "y": pl.y.values, "flujo": 0.0, "camino": "", "grupo": near_g, "n_caminos": 0,
                  "dist_santiago_km": np.hypot(pl.x.values - cat.x, pl.y.values - cat.y) / 1000 * 1.25})
P["control"] = False; C["control"] = True
P = pd.concat([P.drop(columns=["caminos"]), C], ignore_index=True)
log("puntos de control fuera del Camino:", len(C))

# ------------------------------------------------------------------ census, income, traffic (1 km cells)
cell = np.floor(P.y / 1000).astype(np.int64) * 10000 + np.floor(P.x / 1000).astype(np.int64)
b = base.set_index("cell")
for col in ["pob_2025", "renta_persona_eur", "imd_max", "NMUN", "NPRO", "CUMUN"]:
    P[col] = b[col].reindex(cell).values
gc = base[base.CCA.isin(["12", "03", "07"])]
tree_c = cKDTree(np.c_[gc.x, gc.y])
for r in (2, 5):
    P[f"pob_{r}km"] = [gc.pob_2025.values[i].sum() for i in tree_c.query_ball_point(np.c_[P.x, P.y], r * 1000)]
P = P.rename(columns={"pob_2025": "pob_celda", "renta_persona_eur": "renta"})



neg = []
tree_P = cKDTree(np.c_[P.x, P.y])
for snap in SNAP:
    o = osm(snap)
    o = o[o.place.isna()].copy()
    o["sector"] = [sector_osm(r) for r in o.itertuples()]
    o = o[o.sector.notna()]
    d, i = tree_P.query(np.c_[o.x, o.y], distance_upper_bound=3000)
    o = o[d <= 3000].copy(); o["punto"] = np.where(d[d <= 3000] <= CATCH, i[d <= 3000], -1)
    o["dist_camino_m"] = d[d <= 3000]; o["fecha"] = snap; o["fuente"] = "OSM"
    neg.append(o[["id", "name", "sector", "x", "y", "lon", "lat", "punto", "dist_camino_m", "fecha", "fuente"]])
    log(f"OSM {snap}: " + ", ".join(f"{k} {v}" for k, v in o[o.punto >= 0].sector.value_counts().items()), "(a ≤300 m de un punto)")

# buildings (settlement density) from the latest extract
f_b = CACHE / "edificios.parquet"
if not f_b.exists():
    bb = pyogrio.read_dataframe(LATEST, layer="multipolygons", columns=["building"], where="building IS NOT NULL").to_crs(CRS)
    c = bb.geometry.centroid; pd.DataFrame({"x": c.x, "y": c.y}).to_parquet(f_b)
bb = pd.read_parquet(f_b)
tb = cKDTree(np.c_[bb.x, bb.y])
P["edificios_300m"] = [len(l) for l in tb.query_ball_point(np.c_[P.x, P.y], 300)]
tpl = cKDTree(np.c_[places.x, places.y])
P["nucleos_1km"] = [len(l) for l in tpl.query_ball_point(np.c_[P.x, P.y], 1000)]
nm = places[places.name.notna() & places.place.isin(["city", "town", "village", "hamlet", "suburb", "neighbourhood", "quarter"])]
dn, inn = cKDTree(np.c_[nm.x, nm.y]).query(np.c_[P.x, P.y])
P["lugar"] = np.where(dn < 1500, nm.name.values[inn], None)
big = places[places.place.isin(["city", "town", "village"])]
P["dist_pueblo_km"] = cKDTree(np.c_[big.x, big.y]).query(np.c_[P.x, P.y])[0] / 1000


# ------------------------------------------------------------------ REAT accommodation (official register)
def reat(path):
    head = open(path, "rb").read(2)
    import gzip, io
    raw = gzip.open(path).read() if head == b"\x1f\x8b" else open(path, "rb").read()
    txt = raw.decode("utf-8", errors="replace")
    lines = txt.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith('"signatura"'))
    fecha = re.search(r"\d{4}-\d{2}-\d{2}", txt[:300]).group(0)
    body = lines[start:]
    if body[-1].count('"') % 2: body = body[:-1]        # the archived 2025 copy is cut short (inside the tourist flats)
    df = pd.read_csv(io.StringIO("\n".join(body)), sep=";", dtype=str)
    for c in ("latitud", "longitud"): df[c] = pd.to_numeric(df[c].str.replace(",", "."), errors="coerce")
    df["plazas"] = pd.to_numeric(df.plazas, errors="coerce")
    return fecha, df


ALOJ = {"ALBERGUES TURÍSTICOS": "albergue", "PENSIONES": "pension", "HOTELES": "hotel", "HOTEL": "hotel", "TURISMO RURAL": "rural"}
f_new = RAW / "reat" / "reat_directorio-alojamientos_esp.csv"
f_old = RAW / "reat" / "aloj_20250315173132.csv"
fn, new = reat(f_new); fo, old = reat(f_old)
log("REAT:", fo, len(old), "·", fn, len(new))
new, old = new[new.tipo.isin(ALOJ)], old[old.tipo.isin(ALOJ)]
coords = pd.concat([new[["signatura", "latitud", "longitud"]], old[["signatura", "latitud", "longitud"]]]).dropna().drop_duplicates("signatura")
coords = coords[coords.latitud.between(41.7, 44) & coords.longitud.between(-9.5, -6.6)].set_index("signatura")
for snap, df in (("2025-03", old), ("2026-11", new)):
    df = df[df.signatura.isin(coords.index)].copy()
    df["lat"], df["lon"] = coords.latitud.reindex(df.signatura).values, coords.longitud.reindex(df.signatura).values
    g = gpd.GeoSeries(gpd.points_from_xy(df.lon, df.lat), crs=4326).to_crs(CRS)
    df["x"], df["y"] = g.x.values, g.y.values
    d, i = tree_P.query(np.c_[df.x, df.y], distance_upper_bound=3000)
    df = df[d <= 3000].copy(); df["punto"] = np.where(d[d <= 3000] <= CATCH, i[d <= 3000], -1); df["dist_camino_m"] = d[d <= 3000]
    df = df.rename(columns={"signatura": "id", "denominacion": "name"}); df["sector"] = "alojamiento"; df["fecha"] = snap; df["fuente"] = "REAT"
    df["tipo_aloj"] = df.tipo.map(ALOJ)
    neg.append(df[["id", "name", "sector", "x", "y", "lon", "lat", "punto", "dist_camino_m", "fecha", "fuente", "tipo_aloj", "plazas"]])
    log(f"REAT {snap}: {(df.punto >= 0).sum()} alojamientos a ≤300 m de un punto (" +
        ", ".join(f"{k} {v}" for k, v in df[df.punto >= 0].tipo_aloj.value_counts().items()) + ")")
N = pd.concat(neg, ignore_index=True)

ll = gpd.GeoSeries(gpd.points_from_xy(P.x, P.y), crs=CRS).to_crs(4326)
P["lon"], P["lat"] = ll.x.values, ll.y.values
P["punto"] = np.arange(len(P))
P.to_parquet(PROC / "puntos.parquet")
N.to_parquet(PROC / "negocios.parquet")

# route geometry for the map (Galicia part, simplified)
rows = []
for name, c in CAMINOS.items():
    g = gpd.GeoSeries([shapely.union_all([geom[r] for r in c["rels"]]).intersection(gal_shape)], crs=CRS).simplify(15).to_crs(4326).iloc[0]
    rows.append({"camino": name, "grupo": GRUPO[name], "geometry": g})
gpd.GeoDataFrame(rows, crs=4326).to_parquet(PROC / "rutas.parquet")
json.dump({k: {"src": v["src"], "const": v.get("const")} for k, v in CAMINOS.items()}, open(PROC / "fuentes_flujo.json", "w", encoding="utf-8"), ensure_ascii=False)
log("guardado", PROC)
