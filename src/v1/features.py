"""Build one row per 1 km² cell (INE/Eurostat grid, EPSG:3035) for peninsular Spain.

Inputs  (data/raw):  MITECO stations (2025-01-01 and today), INE census grid 2021,
                     INE census sections 2021 + income atlas (ADRH), state road traffic
                     map 2025 (IMD), MITMA big-data trips per road segment, Natura 2000.
Output  (data/processed/celdas.parquet, estaciones.parquet)
"""
import json, pathlib, re
import numpy as np, pandas as pd, geopandas as gpd, pyogrio, shapely
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
CRS = 3035
PENINSULA_CCA = {"01", "02", "03", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17"}
CUTOFF = "2025-01-01"


def log(*a):
    print("·", *a, flush=True)


# ------------------------------------------------------------------ grid helpers
def key_from_xy(x, y):
    return (np.floor(y / 1000).astype(np.int64) * 10000 + np.floor(x / 1000).astype(np.int64))


def xy_from_key(k):
    k = np.asarray(k, dtype=np.int64)
    return (k % 10000) * 1000 + 500.0, (k // 10000) * 1000 + 500.0  # cell centre


# ------------------------------------------------------------------ stations
def load_stations(path, label):
    d = json.load(open(path, encoding="utf-8"))["ListaEESSPrecio"]
    df = pd.DataFrame(d)
    num = lambda s: pd.to_numeric(s.str.replace(",", ".", regex=False), errors="coerce")
    out = pd.DataFrame({
        "ideess": df["IDEESS"].astype(str),
        "rotulo": df["Rótulo"].str.strip(),
        "direccion": df["Dirección"].str.strip(),
        "municipio": df["Municipio"].str.strip(),
        "provincia": df["Provincia"].str.strip(),
        "tipo_venta": df["Tipo Venta"],
        "lat": num(df["Latitud"]),
        "lon": num(df["Longitud (WGS84)"]),
        "precio_g95": num(df["Precio Gasolina 95 E5"]),
        "precio_goa": num(df["Precio Gasoleo A"]),
        "horario": df["Horario"],
    })
    out = out.dropna(subset=["lat", "lon"])
    out = out[out.lat.between(27, 44.5) & out.lon.between(-19, 5)]
    g = gpd.GeoDataFrame(out, geometry=gpd.points_from_xy(out.lon, out.lat), crs=4326).to_crs(CRS)
    g["x"], g["y"] = g.geometry.x, g.geometry.y
    g["cell"] = key_from_xy(g.x.values, g.y.values)
    log(label, len(g), "estaciones con coordenadas")
    return g


# A single daily snapshot misses stations that did not report prices that day (the 2025-01-01
# one lacks ~400 stations present in December). So for each period:
#   stations at the cutoff = any station seen in the last quarter before the cutoff or on the cutoff day;
#   "already existed"     = also any station seen six months before (wider net, so intermittent
#                           reporters are not counted as openings).
# Two periods: 2024 (cutoff 2024-01-01, openings during 2024) is used to TUNE the score;
#              2025-26 (cutoff 2025-01-01, openings until today) is used only to TEST it.
HIST = RAW / "miteco_hist"


def union(files):
    g = pd.concat([load_stations(f, f.stem) for f in files]).drop_duplicates("ideess", keep="first")
    return gpd.GeoDataFrame(g, geometry="geometry", crs=CRS)


def openings(st_cut, seen_before, st_later):
    """Stations in st_later never seen before, minus re-registrations (new id within 75 m of a station that vanished)."""
    gone = st_cut[~st_cut.ideess.isin(st_later.ideess)]
    new = st_later[~st_later.ideess.isin(seen_before)].copy()
    d, _ = cKDTree(np.c_[gone.x, gone.y]).query(np.c_[new.x, new.y], k=1)
    new["reemplazo"] = d < 75
    log("nuevas ids", len(new), "· reemplazos", int(new.reemplazo.sum()), "· aperturas",
        int((~new.reemplazo).sum()), "· desaparecidas", len(gone))
    return new


h = lambda *ds: [HIST / f"est_{d}.json" for d in ds]
st_cut = union([RAW / "miteco" / f"estaciones_{CUTOFF}.json"] + h("01-10-2024", "01-11-2024", "01-12-2024", "20-12-2024"))
seen_before = set(st_cut.ideess) | set(union(h("01-07-2024")).ideess)
st_cut24 = union(h("01-01-2024", "01-10-2023", "01-11-2023", "01-12-2023", "20-12-2023"))
seen_before24 = set(st_cut24.ideess) | set(union(h("01-07-2023")).ideess)
log("estaciones en el corte 2024:", len(st_cut24), "· en el corte 2025:", len(st_cut))
st_now = load_stations(RAW / "miteco" / "estaciones_actual.json", "actual")

new24 = openings(st_cut24, seen_before24, st_cut)          # opened during 2024 (tuning)
new = openings(st_cut, seen_before, st_now)                 # opened 2025-01-01 → today (test)
st_now["estado"] = "existente"
st_now.loc[st_now.ideess.isin(new.ideess[new.reemplazo]), "estado"] = "reemplazo"
st_now.loc[st_now.ideess.isin(new.ideess[~new.reemplazo]), "estado"] = "apertura"
st_now["en_corte"] = st_now.ideess.isin(st_cut.ideess)

# ------------------------------------------------------------------ census sections → municipality, province, income
secc = pyogrio.read_dataframe(RAW / "cartografia/secc_x/Seccionado_2021/SECC_CE_20210101.shp",
                              columns=["CUSEC", "CUMUN", "CPRO", "CCA", "NPRO", "NMUN"]).to_crs(CRS)
log("secciones", len(secc))

# income per person 2022 by census section (published 2024, before the cutoff)
renta = {}
pat = re.compile(r"^[^;]*;[^;]*;(\d{10}) [^;]*;Renta neta media por persona;2022;(\d[\d.]*)")
with open(RAW / "ine/adrh_30824.csv", encoding="utf-8-sig") as fh:
    for line in fh:
        if ";2022;" in line and "por persona;" in line:
            m = pat.match(line)
            if m:
                renta[m.group(1)] = float(m.group(2).replace(".", ""))
secc["renta_persona_eur"] = secc.CUSEC.map(renta)
log("renta 2022 para", int(secc.renta_persona_eur.notna().sum()), "secciones")

# ------------------------------------------------------------------ population grid
pop = pd.read_csv(RAW / "ine/Poblacion_Rejilla_Europea.csv", sep=";", header=1, usecols=[0, 1],
                  names=["grd", "pob"], encoding="latin-1", thousands=".")
m = pop.grd.str.extract(r"N(\d+)E(\d+)")
pop["cell"] = (m[0].astype(np.int64) // 1000) * 10000 + (m[1].astype(np.int64) // 1000)
pop = pop.groupby("cell", as_index=False).pob.sum()
log("celdas con población", len(pop), "· habitantes", int(pop.pob.sum()))


# ------------------------------------------------------------------ roads → cells
def lines_to_cells(gdf, value_cols, step=200):
    gdf = gdf.to_crs(CRS)
    geoms = shapely.segmentize(gdf.geometry.values, step)
    coords, idx = shapely.get_coordinates(geoms, return_index=True)
    df = pd.DataFrame({"cell": key_from_xy(coords[:, 0], coords[:, 1])})
    for c in value_cols:
        df[c] = gdf[c].values[idx]
    return df.groupby("cell").max()


rce = pyogrio.read_dataframe(RAW / "trafico/Capas_x/si_tramotrafimd2025_l.shp",
                             columns=["carretera", "clase", "imd_total", "imd_pesado"])
rce = rce[rce.imd_total > 0]
rce_cells = lines_to_cells(rce, ["imd_total", "imd_pesado"]).rename(
    columns={"imd_total": "imd_max", "imd_pesado": "imd_pesados_max"})
# road name of the busiest state road in the cell (for explanations)
tmp = rce.to_crs(CRS)
coords, idx = shapely.get_coordinates(shapely.segmentize(tmp.geometry.values, 200), return_index=True)
rn = pd.DataFrame({"cell": key_from_xy(coords[:, 0], coords[:, 1]), "imd": tmp.imd_total.values[idx],
                   "carretera": tmp.carretera.values[idx]})
rce_cells["carretera"] = rn.sort_values("imd").groupby("cell").carretera.last()
log("celdas con red estatal", len(rce_cells))

mt = pyogrio.read_dataframe(RAW / "movilidad/Geometria_tramos.shp")
mt["tramo"] = mt.id_tramo.astype(np.int64)
trips = pd.read_csv(RAW / "movilidad/20231011_Tramos_info_odmatrix.csv.gz", sep=";", usecols=["tramo", "total"])
trips["tramo"] = trips.tramo.astype(np.int64)
mt = mt.merge(trips, on="tramo", how="inner")
mt_cells = lines_to_cells(mt, ["total"]).rename(columns={"total": "viajes_max"})
log("celdas con viajes por carretera (movilidad)", len(mt_cells))

# ------------------------------------------------------------------ cell universe (peninsula)
cells = pd.DataFrame({"cell": np.unique(np.concatenate([pop.cell.values, rce_cells.index.values,
                                                        mt_cells.index.values]))})
cells["x"], cells["y"] = xy_from_key(cells.cell.values)
pts = gpd.GeoDataFrame(cells, geometry=gpd.points_from_xy(cells.x, cells.y), crs=CRS)
j = gpd.sjoin(pts, secc, how="left", predicate="within").drop_duplicates("cell")
cells = pd.DataFrame(j.drop(columns=["geometry", "index_right"]))
cells = cells[cells.CCA.isin(PENINSULA_CCA)].reset_index(drop=True)
log("celdas peninsulares", len(cells))

cells = cells.merge(pop, on="cell", how="left").merge(rce_cells, left_on="cell", right_index=True, how="left") \
             .merge(mt_cells, left_on="cell", right_index=True, how="left")
for c in ["pob", "imd_max", "imd_pesados_max", "viajes_max"]:
    cells[c] = cells[c].fillna(0)

# ------------------------------------------------------------------ raster neighbourhood sums
xs, ys = (cells.cell % 10000).values, (cells.cell // 10000).values
x0, y0 = xs.min() - 10, ys.min() - 10
W, H = xs.max() - x0 + 11, ys.max() - y0 + 11
ix, iy = xs - x0, ys - y0


def raster(values_by_cell):
    a = np.zeros((H, W))
    k = values_by_cell.index.values
    kx, ky = k % 10000 - x0, k // 10000 - y0
    ok = (kx >= 0) & (kx < W) & (ky >= 0) & (ky < H)
    np.add.at(a, (ky[ok], kx[ok]), values_by_cell.values[ok])
    return a


def disk(r):
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return (xx ** 2 + yy ** 2 <= r * r).astype(float)


def neigh_sum(a, r):
    return ndimage.convolve(a, disk(r), mode="constant")[iy, ix]


pop_r = raster(pop.set_index("cell").pob)
cells["pob_2km"] = neigh_sum(pop_r, 2)
cells["pob_5km"] = neigh_sum(pop_r, 5)
cells["pob_10km"] = neigh_sum(pop_r, 10)
imd_r = raster(cells.set_index("cell").imd_max)
cells["imd_vecindad"] = ndimage.maximum_filter(imd_r, size=3)[iy, ix]
via_r = raster(cells.set_index("cell").viajes_max)
cells["viajes_vecindad"] = ndimage.maximum_filter(via_r, size=3)[iy, ix]

def station_feats(st, suffix):
    st = st[st.tipo_venta == "P"]
    cnt = st.groupby("cell").size().astype(float)
    cells["est_celda" + suffix] = cells.cell.map(cnt).fillna(0)
    r = raster(cnt)
    cells["est_2km" + suffix] = neigh_sum(r, 2)
    cells["est_5km" + suffix] = neigh_sum(r, 5)
    d, _ = cKDTree(np.c_[st.x, st.y]).query(np.c_[cells.x, cells.y], k=1)
    cells["dist_estacion_m" + suffix] = d


station_feats(st_cut, "")
station_feats(st_cut24, "_24")

# ------------------------------------------------------------------ Natura 2000 (cell centre inside a site)
nat = pyogrio.read_dataframe(RAW / "natura/n2000_2025_shp_x/n2000_spatial_es_pibal_proy_end25.shp",
                             columns=["site_code"]).to_crs(CRS)
pts = gpd.GeoDataFrame(cells[["cell"]], geometry=gpd.points_from_xy(cells.x, cells.y), crs=CRS)
inside = gpd.sjoin(pts, nat, how="inner", predicate="within").cell.unique()
cells["natura2000"] = cells.cell.isin(inside)
log("celdas con centro en Red Natura 2000", int(cells.natura2000.sum()))

# ------------------------------------------------------------------ openings after the cutoff (validation target)
opn = st_now[(st_now.estado == "apertura") & (st_now.tipo_venta == "P")]
cells["aperturas"] = cells.cell.map(opn.groupby("cell").size()).fillna(0)
o24 = new24[~new24.reemplazo]
cells["aperturas_24"] = cells.cell.map(o24.groupby("cell").size()).fillna(0)
log("aperturas 2024 en celdas peninsulares", int(cells.aperturas_24.sum()))
log("aperturas públicas en celdas peninsulares", int(cells.aperturas.sum()))

ll = gpd.GeoSeries(gpd.points_from_xy(cells.x, cells.y), crs=CRS).to_crs(4326)
cells["lon"], cells["lat"] = ll.x.values, ll.y.values
cells.to_parquet(OUT / "celdas.parquet", index=False)
pd.DataFrame(st_now.drop(columns="geometry")).to_parquet(OUT / "estaciones.parquet", index=False)
log("guardado", OUT / "celdas.parquet", cells.shape)
