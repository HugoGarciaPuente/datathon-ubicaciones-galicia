"""Paso 1 del pipeline: rutas, ejes, tramos, flujo de peregrinos, negocios y contexto (parte gallega de los Caminos).

1. Rutas: relaciones de OpenStreetMap (extracto Geofabrik de Galicia, ODbL).
2. Eje de cada ruta: el camino más corto por la red de la ruta desde su punto más alejado dentro de Galicia hasta la
   Catedral. Es la línea sobre la que se hace la referenciación lineal (km a Santiago) en PostGIS.
3. Tramos: un punto cada 500 m sobre la unión de las rutas (más 3.000 pueblos de control lejos del Camino, que solo
   usa el modelo).
4. Peregrinos por tramo (estimación): cada lugar de inicio oficial dentro de Galicia (Oficina del Peregrino 2025)
   aporta sus compostelas a los tramos que quedan entre él y Santiago; el resto del total oficial de la ruta entra por
   la frontera gallega (ver datos/peregrinos/README.md).
5. Negocios: alojamientos del REAT (Xunta, CC BY-SA 4.0; 2025-03 y 2026-11) y bares, restaurantes, tiendas y
   farmacias de OSM (2023-01, 2024-01 y 2026-11).
6. Contexto: población (censo en rejilla + padrón), renta, tráfico, edificios y núcleos.

Salida: data/processed/camino/{puntos,negocios,rutas,ejes,etapas}.parquet
"""
import gzip
import io
import json
import pathlib
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from camino_etl.comun import CRS, RAW, SEMILLAS, log
from camino_etl.comun import PROC as PROC_RAIZ

PROC = PROC_RAIZ / "camino"
CACHE = PROC / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
SNAP = {"2023-01": "galicia-230101.osm.pbf", "2024-01": "galicia-240101.osm.pbf", "2026-11": "galicia-261129.osm.pbf"}
LATEST = RAW / "osm_galicia" / SNAP["2026-11"]
STEP = 500          # m entre tramos
CATCH = 300         # m: un negocio pertenece al tramo más cercano a esta distancia o menos
CATEDRAL = (-8.5446, 42.8806)

# Relaciones OSM de cada ruta. rels = las propias; net = las que recorre un peregrino de esa ruta hasta Santiago.
FR = [2163565, 2163559]
PT = [12786090]
SAN = [2164354, 2164353]
PRIM = [19586856, 19586855, 19586854, 19586853, 10526092]
RUTAS = {
    "frances":         {"nombre": "Camino Francés", "color": "#c8102e", "rels": FR, "net": FR},
    "portugues":       {"nombre": "Camino Portugués", "color": "#1e4fa3", "rels": PT, "net": PT},
    "portugues-costa": {"nombre": "Camino Portugués da Costa", "color": "#0e7c86", "rels": [12786089], "net": [12786089] + PT},
    "norte":           {"nombre": "Camino del Norte", "color": "#6b4fa0", "rels": [1554697], "net": [1554697] + FR},
    "primitivo":       {"nombre": "Camino Primitivo", "color": "#9a5b13", "rels": PRIM, "net": PRIM + FR},
    "ingles":          {"nombre": "Camino Inglés", "color": "#2f6f3e", "rels": [1102966], "net": [1102966]},
    "sanabres":        {"nombre": "Vía de la Plata - Sanabrés", "color": "#7a6a00", "rels": SAN, "net": SAN},
    "invierno":        {"nombre": "Camino de Invierno", "color": "#4a5d73", "rels": [1868399], "net": [1868399] + SAN},
    "fisterra-muxia":  {"nombre": "Fisterra-Muxía", "color": "#b0476b", "rels": [385098], "net": [385098]},
}


def tag(s, k):
    m = re.search(rf'"{re.escape(k)}"=>"([^"]*)"', s if isinstance(s, str) else "")
    return m.group(1) if m else None


def pt(lon, lat):
    return gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs=4326).to_crs(CRS).iloc[0]


def graph(lines):
    """Grafo de un conjunto de líneas (EPSG:3035). Nodos = vértices; se puentean huecos pequeños entre vías (≤ 400 m)."""
    segs = []
    for g in lines:
        for part in getattr(g, "geoms", [g]):
            c = np.asarray(part.coords)[:, :2]
            c = c[np.r_[True, np.any(np.diff(c, axis=0) != 0, axis=1)]]
            if len(c) > 1:
                segs.append(c)
    allc = np.vstack(segs)
    key, inv = np.unique(np.round(allc).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    nodes = key.astype(float)
    a, b, w, o = [], [], [], 0
    for c in segs:
        idx = inv[o:o + len(c)]
        o += len(c)
        a += list(idx[:-1]); b += list(idx[1:]); w += list(np.hypot(*(c[1:] - c[:-1]).T))
    n = len(nodes)
    deg = np.bincount(np.r_[a, b], minlength=n)
    tree = cKDTree(nodes)
    for i in np.where(deg == 1)[0]:                     # une cabos sueltos con el nodo más cercano de otro tramo
        d, j = tree.query(nodes[i], k=8, distance_upper_bound=400)
        for dd, jj in zip(d[1:], j[1:]):
            if np.isfinite(dd) and abs(jj - i) > 3:
                a.append(i); b.append(jj); w.append(dd)
                break
    m = coo_matrix((np.r_[w, w] + 1e-6, (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    return nodes, tree, m


def osm(snap):
    f = CACHE / f"osm_{snap}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    src = RAW / "osm_galicia" / SNAP[snap]
    log("leyendo OSM", snap)
    a = pyogrio.read_dataframe(src, layer="points", columns=["osm_id", "name", "place", "other_tags"],
                               where="place IS NOT NULL OR other_tags LIKE '%\"amenity\"=>%' OR other_tags LIKE '%\"shop\"=>%' OR other_tags LIKE '%\"tourism\"=>%'")
    a["amenity"] = a.other_tags.map(lambda s: tag(s, "amenity"))
    a["shop"] = a.other_tags.map(lambda s: tag(s, "shop"))
    a["tourism"] = a.other_tags.map(lambda s: tag(s, "tourism"))
    a["id"] = "n" + a.osm_id.astype(str)
    w = pyogrio.read_dataframe(src, layer="multipolygons", columns=["osm_id", "osm_way_id", "name", "amenity", "shop", "tourism"],
                               where="amenity IS NOT NULL OR shop IS NOT NULL OR tourism IS NOT NULL")
    w["id"] = np.where(w.osm_way_id.notna(), "w" + w.osm_way_id.astype(str), "r" + w.osm_id.astype(str))
    w["geometry"] = w.geometry.representative_point()
    w["place"] = None
    cols = ["id", "name", "place", "amenity", "shop", "tourism", "geometry"]
    g = gpd.GeoDataFrame(pd.concat([a[cols], w[cols]]), geometry="geometry", crs=4326)
    ll = g.geometry
    g = g.to_crs(CRS)
    out = pd.DataFrame({"id": g.id, "name": g.name, "place": g.place, "amenity": g.amenity, "shop": g.shop, "tourism": g.tourism,
                        "x": g.geometry.x, "y": g.geometry.y, "lon": ll.x.values, "lat": ll.y.values})
    out.to_parquet(f)
    return out


TIENDA = {"supermarket", "convenience", "bakery", "greengrocer", "butcher", "deli", "general", "pastry", "frozen_food", "farm"}


def sector_osm(r):
    if r.amenity in ("bar", "cafe", "pub"):
        return "bar"
    if r.amenity in ("restaurant", "fast_food"):
        return "restaurante"
    if r.shop in TIENDA:
        return "tienda"
    if r.amenity == "pharmacy":
        return "farmacia"
    if r.tourism == "hostel":
        return "albergue_osm"
    return None


def reat(path):
    raw = pathlib.Path(path).read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    txt = raw.decode("utf-8", errors="replace")
    lines = txt.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith('"signatura"'))
    fecha = re.search(r"\d{4}-\d{2}-\d{2}", txt[:300]).group(0)
    body = lines[start:]
    if body[-1].count('"') % 2:
        body = body[:-1]        # la copia de 2025 (archive.org) está cortada a media línea
    df = pd.read_csv(io.StringIO("\n".join(body)), sep=";", dtype=str)
    for c in ("latitud", "longitud"):
        df[c] = pd.to_numeric(df[c].str.replace(",", "."), errors="coerce")
    df["plazas"] = pd.to_numeric(df.plazas, errors="coerce")
    return fecha, df


def main():
    # ------------------------------------------------------------------ relaciones y contorno de Galicia
    rel_ids = sorted({r for c in RUTAS.values() for r in c["net"]})
    f_rel = CACHE / "relaciones.parquet"
    if not f_rel.exists():
        log("leyendo relaciones del Camino en OSM")
        rel = pyogrio.read_dataframe(LATEST, layer="multilinestrings", columns=["osm_id", "name"],
                                     where="osm_id IN ({})".format(",".join(f"'{r}'" for r in rel_ids)))
        rel.to_crs(CRS).to_parquet(f_rel)
    rel = gpd.read_parquet(f_rel)
    rel["osm_id"] = rel.osm_id.astype(int)
    assert set(rel.osm_id) == set(rel_ids), set(rel_ids) - set(rel.osm_id)
    geom = dict(zip(rel.osm_id, rel.geometry))

    base = pd.read_parquet(PROC_RAIZ / "base_celdas.parquet")
    gal = base[base.CCA == "12"]
    gal_shape = shapely.union_all(shapely.box(gal.x - 500, gal.y - 500, gal.x + 500, gal.y + 500)).buffer(200)
    cat = pt(*CATEDRAL)

    # ------------------------------------------------------------------ tramos cada 500 m
    union = shapely.line_merge(shapely.union_all([geom[r] for r in rel_ids]).intersection(gal_shape))
    pts = []
    for part in getattr(union, "geoms", [union]):
        for s in np.arange(0, part.length, STEP):
            p = part.interpolate(s)
            pts.append((p.x, p.y))
    pts = np.array(pts)
    keep, tree_p = np.ones(len(pts), bool), cKDTree(pts)
    for i in range(len(pts)):                              # quita duplicados en vías paralelas o duplicadas
        if keep[i]:
            for j in tree_p.query_ball_point(pts[i], STEP * 0.6):
                if j > i:
                    keep[j] = False
    pts = pts[keep]
    P = pd.DataFrame({"x": pts[:, 0], "y": pts[:, 1]})
    log("tramos cada", STEP, "m:", len(P))

    # ------------------------------------------------------------------ lugares de OSM (para situar inicios y etapas)
    o26 = osm("2026-11")
    places = o26[o26.place.isin(["city", "town", "village", "hamlet", "isolated_dwelling", "neighbourhood", "suburb", "quarter", "locality"])]
    places = places[places.name.notna()]

    def situar(nombre, cerca_de, max_m=3000):
        """Lugar de OSM con ese nombre más cercano a la geometría dada; None si no hay ninguno a ≤ max_m."""
        cand = places[places.name.str.casefold() == nombre.casefold()]
        if cand.empty:
            return None
        d = shapely.distance(shapely.points(cand.x.values, cand.y.values), cerca_de)
        i = int(np.argmin(d))
        return (cand.x.values[i], cand.y.values[i]) if d[i] <= max_m else None

    # ------------------------------------------------------------------ ejes, flujos y km a Santiago por ruta
    rutas_csv = pd.read_csv(SEMILLAS / "peregrinos" / "rutas.csv").set_index("ruta_id")
    inicios = pd.read_csv(SEMILLAS / "peregrinos" / "inicios_galicia_2025.csv")
    P["peregrinos"] = 0.0
    P["caminos"] = [[] for _ in range(len(P))]
    ejes, fuentes_flujo, km_red = [], [], []
    for rid, c in RUTAS.items():
        own = shapely.union_all([geom[r] for r in c["rels"]])
        own_gal = own.intersection(gal_shape)
        near = shapely.distance(shapely.points(pts), own_gal) <= 80
        for i in np.where(near)[0]:
            P.at[i, "caminos"] = P.at[i, "caminos"] + [rid]
        nodes, tree, m = graph([geom[r] for r in c["net"]])
        _, sant = tree.query([cat.x, cat.y])
        d_s, pred = dijkstra(m, indices=sant, return_predecessors=True)
        # entrada: el nodo de la ruta propia, dentro de Galicia, más alejado de Santiago por la red
        own_nodes = np.where((shapely.distance(shapely.points(nodes), own_gal) <= 50) & np.isfinite(d_s))[0]
        entrada = own_nodes[np.argmax(d_s[own_nodes])]
        camino_nodos = [entrada]
        while camino_nodos[-1] != sant:
            camino_nodos.append(pred[camino_nodos[-1]])
        eje = shapely.LineString(nodes[camino_nodos]).simplify(2)
        ejes.append({"ruta_id": rid, "longitud_km": eje.length / 1000, "geometry": eje})
        log(f"  eje {rid:16s} {eje.length / 1000:6.1f} km desde la entrada en Galicia")

        dn, nn = tree.query(pts)
        net_gal = shapely.union_all([geom[r] for r in c["net"]]).intersection(gal_shape)
        en_red = shapely.distance(shapely.points(pts), net_gal) <= 80
        on = en_red & (dn <= 120) & np.isfinite(d_s[nn])
        # tramos de la ruta: los de sus propias relaciones (con variantes) y, de la red compartida, solo los que quedan
        # entre su entrada y Santiago (el Primitivo no incluye el Francés de O Cebreiro a Melide)
        e0 = dijkstra(m, indices=entrada)
        de_la_ruta = on & (near | (e0[nn] + d_s[nn] <= d_s[entrada] + 1500))
        # km a Santiago por la red de la ruta, para los tramos de variantes que no tocan el eje
        for i in np.where(de_la_ruta)[0]:
            km_red.append({"i": int(i), "ruta_id": rid, "km_red": float(d_s[nn[i]] / 1000)})
        total = int(rutas_csv.loc[rid, "compostelas_2025"])
        dentro = inicios[inicios.ruta_id == rid]
        fuentes = []
        for r in dentro.itertuples():
            xy = situar(r.nombre_osm, own, max_m=6000)   # algunos inicios están en variantes (Samos)
            if xy is None:
                raise ValueError(f"no se encuentra el inicio '{r.nombre_osm}' cerca de la ruta {rid}")
            fuentes.append((r.lugar, xy, int(r.compostelas_2025)))
        resto = total - sum(f[2] for f in fuentes)
        if resto < 0:
            raise ValueError(f"los inicios dentro de Galicia superan el total oficial de {rid}")
        if resto > 0:
            fuentes.append(("Entrada en Galicia (resto de la ruta)", tuple(nodes[entrada]), resto))
        for lugar, xy, n in fuentes:
            _, si = tree.query(xy)
            e = dijkstra(m, indices=si)
            aguas_abajo = on & (e[nn] + d_s[nn] <= d_s[si] + 1500)   # el tramo está entre el inicio y Santiago
            P.loc[aguas_abajo, "peregrinos"] += n
            fuentes_flujo.append({"ruta_id": rid, "lugar": lugar, "compostelas_2025": n,
                                  "km_santiago": round(d_s[si] / 1000, 1), "tramos": int(aguas_abajo.sum())})
            log(f"    {lugar:38s} {n:7,d} · {d_s[si] / 1000:5.0f} km · {aguas_abajo.sum()} tramos")
    P["i_orig"] = np.arange(len(P))
    P = P[P.caminos.str.len() > 0].reset_index(drop=True)
    P["camino"] = P.caminos.map(lambda l: " + ".join(sorted(l, key=list(RUTAS).index)))
    P["grupo"] = P.caminos.map(lambda l: min(l, key=list(RUTAS).index))
    P["n_caminos"] = P.caminos.str.len()
    # distancia a Santiago por la red (para el modelo; el km oficial de cada ruta se calcula en PostGIS sobre el eje)
    _, tree_all, m_all = graph([geom[r] for r in rel_ids])
    _, sant_all = tree_all.query([cat.x, cat.y])
    d_all = dijkstra(m_all, indices=sant_all)
    P["dist_santiago_km"] = d_all[tree_all.query(np.c_[P.x, P.y])[1]] / 1000
    P["flujo"] = P.peregrinos
    log("tramos con camino:", len(P), "· sin peregrinos:", int((P.peregrinos == 0).sum()))

    # ------------------------------------------------------------------ etapas de referencia
    fin_etapa = pd.read_csv(SEMILLAS / "etapas" / "finales_de_etapa.csv")
    etapas = []
    for rid, g in fin_etapa.groupby("ruta_id", sort=False):
        own = shapely.union_all([geom[r] for r in RUTAS[rid]["net"]])
        for r in g.sort_values("orden").itertuples():
            if pd.notna(r.cerca_lat):       # nombre ambiguo: el homónimo más cercano al punto de referencia
                xy = situar(r.nombre_osm, pt(r.cerca_lon, r.cerca_lat), max_m=5000)
            else:
                xy = situar(r.nombre_osm, own)
            if xy is None:
                log(f"  ! etapa: no se sitúa '{r.lugar}' en {rid}; se omite")
                continue
            etapas.append({"ruta_id": rid, "orden": int(r.orden), "lugar": r.lugar, "geometry": shapely.Point(xy)})
    log("finales de etapa situados:", len(etapas), "de", len(fin_etapa))

    # ------------------------------------------------------------------ puntos de control fuera del Camino
    pl = places[places.place.isin(["city", "town", "village", "hamlet"])]
    pl = pl[shapely.contains_xy(gal_shape, pl.x.values, pl.y.values)]
    pl = pl[cKDTree(np.c_[P.x, P.y]).query(np.c_[pl.x, pl.y])[0] > 3000]
    pl = pl.sample(min(3000, len(pl)), random_state=0)
    near_g = P.grupo.values[cKDTree(np.c_[P.x, P.y]).query(np.c_[pl.x, pl.y])[1]]
    C = pd.DataFrame({"x": pl.x.values, "y": pl.y.values, "flujo": 0.0, "peregrinos": 0.0, "camino": "", "grupo": near_g,
                      "n_caminos": 0, "dist_santiago_km": np.hypot(pl.x.values - cat.x, pl.y.values - cat.y) / 1000 * 1.25})
    P["control"] = False
    C["control"] = True
    P = pd.concat([P.drop(columns=["caminos"]), C], ignore_index=True)
    log("puntos de control fuera del Camino:", len(C))

    # ------------------------------------------------------------------ censo, renta y tráfico (celdas de 1 km)
    cell = np.floor(P.y / 1000).astype(np.int64) * 10000 + np.floor(P.x / 1000).astype(np.int64)
    b = base.set_index("cell")
    for col in ["pob_2025", "renta_persona_eur", "imd_max", "NMUN", "NPRO", "CUMUN"]:
        P[col] = b[col].reindex(cell).values
    gc = base[base.CCA.isin(["12", "03", "07"])]
    tree_c = cKDTree(np.c_[gc.x, gc.y])
    for r in (2, 5):
        P[f"pob_{r}km"] = [gc.pob_2025.values[i].sum() for i in tree_c.query_ball_point(np.c_[P.x, P.y], r * 1000)]
    P = P.rename(columns={"pob_2025": "pob_celda", "renta_persona_eur": "renta"})
    # unos pocos tramos de costa caen fuera de la rejilla censal: municipio del vecino más cercano
    con = P.CUMUN.notna()
    _, k = cKDTree(np.c_[P.x[con], P.y[con]]).query(np.c_[P.x[~con], P.y[~con]])
    for col in ("CUMUN", "NMUN", "NPRO"):
        P.loc[~con, col] = P.loc[con, col].values[k]

    # ------------------------------------------------------------------ negocios de OSM
    neg = []
    tree_P = cKDTree(np.c_[P.x, P.y])
    for snap in SNAP:
        o = osm(snap)
        o = o[o.place.isna()].copy()
        o["sector"] = [sector_osm(r) for r in o.itertuples()]
        o = o[o.sector.notna()]
        d, i = tree_P.query(np.c_[o.x, o.y], distance_upper_bound=3000)
        o = o[d <= 3000].copy()
        o["punto"] = np.where(d[d <= 3000] <= CATCH, i[d <= 3000], -1)
        o["dist_camino_m"] = d[d <= 3000]
        o["fecha"] = snap
        o["fuente"] = "OSM"
        neg.append(o[["id", "name", "sector", "x", "y", "lon", "lat", "punto", "dist_camino_m", "fecha", "fuente"]])
        log(f"OSM {snap}: " + ", ".join(f"{k} {v}" for k, v in o[o.punto >= 0].sector.value_counts().items()), "(a ≤ 300 m)")

    f_b = CACHE / "edificios.parquet"
    if not f_b.exists():
        bb = pyogrio.read_dataframe(LATEST, layer="multipolygons", columns=["building"], where="building IS NOT NULL").to_crs(CRS)
        c = bb.geometry.centroid
        pd.DataFrame({"x": c.x, "y": c.y}).to_parquet(f_b)
    bb = pd.read_parquet(f_b)
    tb = cKDTree(np.c_[bb.x, bb.y])
    P["edificios_300m"] = [len(l) for l in tb.query_ball_point(np.c_[P.x, P.y], 300)]
    tpl = cKDTree(np.c_[places.x, places.y])
    P["nucleos_1km"] = [len(l) for l in tpl.query_ball_point(np.c_[P.x, P.y], 1000)]
    nm = places[places.place.isin(["city", "town", "village", "hamlet", "suburb", "neighbourhood", "quarter"])]
    dn, inn = cKDTree(np.c_[nm.x, nm.y]).query(np.c_[P.x, P.y])
    P["lugar"] = np.where(dn < 1500, nm.name.values[inn], None)
    big = places[places.place.isin(["city", "town", "village"])]
    P["dist_pueblo_km"] = cKDTree(np.c_[big.x, big.y]).query(np.c_[P.x, P.y])[0] / 1000

    # ------------------------------------------------------------------ alojamientos del REAT (registro oficial)
    aloj = {"ALBERGUES TURÍSTICOS": "albergue", "PENSIONES": "pension", "HOTELES": "hotel", "HOTEL": "hotel", "TURISMO RURAL": "rural"}
    fn, new = reat(RAW / "reat" / "reat_directorio-alojamientos_esp.csv")
    fo, old = reat(RAW / "reat" / "aloj_20250315173132.csv")
    log("REAT:", fo, len(old), "·", fn, len(new))
    new, old = new[new.tipo.isin(aloj)], old[old.tipo.isin(aloj)]
    coords = pd.concat([new[["signatura", "latitud", "longitud"]], old[["signatura", "latitud", "longitud"]]]).dropna().drop_duplicates("signatura")
    coords = coords[coords.latitud.between(41.7, 44) & coords.longitud.between(-9.5, -6.6)].set_index("signatura")
    for snap, df in (("2025-03", old), ("2026-11", new)):
        df = df[df.signatura.isin(coords.index)].copy()
        df["lat"], df["lon"] = coords.latitud.reindex(df.signatura).values, coords.longitud.reindex(df.signatura).values
        g = gpd.GeoSeries(gpd.points_from_xy(df.lon, df.lat), crs=4326).to_crs(CRS)
        df["x"], df["y"] = g.x.values, g.y.values
        d, i = tree_P.query(np.c_[df.x, df.y], distance_upper_bound=3000)
        df = df[d <= 3000].copy()
        df["punto"] = np.where(d[d <= 3000] <= CATCH, i[d <= 3000], -1)
        df["dist_camino_m"] = d[d <= 3000]
        # minimización (RGPD): del registro no se conserva el nombre, que puede identificar a una persona física
        df = df.rename(columns={"signatura": "id"})
        df["name"] = None
        df["sector"] = "alojamiento"
        df["fecha"] = snap
        df["fuente"] = "REAT"
        df["tipo_aloj"] = df.tipo.map(aloj)
        neg.append(df[["id", "name", "sector", "x", "y", "lon", "lat", "punto", "dist_camino_m", "fecha", "fuente", "tipo_aloj", "plazas"]])
        log(f"REAT {snap}: {(df.punto >= 0).sum()} alojamientos a ≤ 300 m (" +
            ", ".join(f"{k} {v}" for k, v in df[df.punto >= 0].tipo_aloj.value_counts().items()) + ")")
    N = pd.concat(neg, ignore_index=True)

    ll = gpd.GeoSeries(gpd.points_from_xy(P.x, P.y), crs=CRS).to_crs(4326)
    P["lon"], P["lat"] = ll.x.values, ll.y.values
    P["punto"] = np.arange(len(P))
    idx = pd.Series(P.index[P.i_orig.notna()], index=P.i_orig[P.i_orig.notna()].astype(int))
    kr = pd.DataFrame(km_red)
    kr = kr[kr.i.isin(idx.index)]
    kr["punto"] = idx.reindex(kr.i).values
    kr[["punto", "ruta_id", "km_red"]].to_parquet(PROC / "km_red.parquet")
    P = P.drop(columns=["i_orig"])
    P.to_parquet(PROC / "puntos.parquet")
    N.to_parquet(PROC / "negocios.parquet")

    # trazado para el mapa (todas las variantes de la ruta, parte gallega, simplificado)
    rows = []
    for rid, c in RUTAS.items():
        g = gpd.GeoSeries([shapely.union_all([geom[r] for r in c["rels"]]).intersection(gal_shape)], crs=CRS)
        rows.append({"ruta_id": rid, "nombre": c["nombre"], "color": c["color"], "orden": list(RUTAS).index(rid),
                     "geometry": g.simplify(15).to_crs(4326).iloc[0]})
    gpd.GeoDataFrame(rows, crs=4326).to_parquet(PROC / "rutas.parquet")
    gpd.GeoDataFrame(ejes, crs=CRS).to_parquet(PROC / "ejes.parquet")
    gpd.GeoDataFrame(etapas, crs=CRS).to_parquet(PROC / "etapas.parquet")
    (PROC / "fuentes_flujo.json").write_text(json.dumps(fuentes_flujo, ensure_ascii=False, indent=1), encoding="utf-8")
    log("guardado", PROC)


if __name__ == "__main__":
    main()
