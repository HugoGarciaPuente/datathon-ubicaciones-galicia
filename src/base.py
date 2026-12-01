"""Static base table: one row per inhabited or road-crossed 1 km² cell of ALL Spain (peninsula, Balearic and
Canary Islands, Ceuta and Melilla).

- population: INE census grid 2021, rescaled per municipality with the padrón (1 Jan 2023, 2024, 2025)
- income per person 2022 (ADRH, census section)
- roads: big-data trips per road segment (MITMA, covers every road incl. islands) and, where available,
  state-road AADT 2025 (peninsula only; used for explanations, not in the models)
- Natura 2000 flag, municipality / province / region labels
- v3 additions: census-grid profile counts (65+, foreigners, higher education, active population),
  high-capacity roads (motorways / dual carriageways: in the cell and distance), distance to Portugal
Output: data/processed/base_celdas.parquet
"""
import json, re
import numpy as np, pandas as pd, geopandas as gpd, pyogrio, shapely
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # own src dir only (-I drops it)
from comun import RAW, PROC, CRS, log, key_from_xy, xy_from_key

REGION = {"04": "Baleares", "05": "Canarias", "18": "Ceuta", "19": "Melilla"}

secc = pyogrio.read_dataframe(RAW / "cartografia/secc_x/Seccionado_2021/SECC_CE_20210101.shp",
                              columns=["CUSEC", "CUMUN", "CPRO", "CCA", "NPRO", "NMUN"]).to_crs(CRS)
renta = {}
pat = re.compile(r"^[^;]*;[^;]*;(\d{10}) [^;]*;Renta neta media por persona;2022;(\d[\d.]*)")
with open(RAW / "ine/adrh_30824.csv", encoding="utf-8-sig") as fh:
    for line in fh:
        if ";2022;" in line and "por persona;" in line:
            m = pat.match(line)
            if m:
                renta[m.group(1)] = float(m.group(2).replace(".", ""))
secc["renta_persona_eur"] = secc.CUSEC.map(renta)
log("secciones", len(secc), "· con renta 2022", int(secc.renta_persona_eur.notna().sum()))

# census grid: total + profile counts (columns: total, men, women, <16, 16-64, >64, Spanish, foreign,
# primary, secondary 1, secondary 2, higher, n/a <15, active, inactive, n/a <15)
GRID_COLS = {0: "grd", 1: "pob", 6: "n_mayores", 8: "n_extranjeros", 12: "n_superior", 13: "n_menores15",
             14: "n_activos", 15: "n_inactivos"}
pop = pd.read_csv(RAW / "ine/Poblacion_Rejilla_Europea.csv", sep=";", header=1, usecols=list(GRID_COLS),
                  encoding="latin-1", thousands=".")
pop.columns = [GRID_COLS[i] for i in sorted(GRID_COLS)]
m = pop.grd.str.extract(r"N(\d+)E(\d+)")
pop["cell"] = (m[0].astype(np.int64) // 1000) * 10000 + (m[1].astype(np.int64) // 1000)
profile = pop.groupby("cell")[["n_mayores", "n_extranjeros", "n_superior", "n_menores15", "n_activos", "n_inactivos"]].sum()
pop = pop.groupby("cell").pob.sum()
log("celdas con población", len(pop), "· habitantes 2021", int(pop.sum()))


def lines_to_cells(gdf, cols, step=200):
    gdf = gdf.to_crs(CRS)
    coords, idx = shapely.get_coordinates(shapely.segmentize(gdf.geometry.values, step), return_index=True)
    df = pd.DataFrame({"cell": key_from_xy(coords[:, 0], coords[:, 1])})
    for c in cols:
        df[c] = gdf[c].values[idx]
    return df


rce = pyogrio.read_dataframe(RAW / "trafico/Capas_x/si_tramotrafimd2025_l.shp",
                             columns=["carretera", "imd_total", "imd_pesado", "clase"])
hc = rce[rce.clase.str.contains("Autov|Autopista|multicarril", na=False)].to_crs(CRS)   # high-capacity roads
hc_xy = shapely.get_coordinates(shapely.segmentize(hc.geometry.values, 200))
rce = lines_to_cells(rce[rce.imd_total > 0], ["imd_total", "imd_pesado", "carretera"])
rce_cells = rce.groupby("cell").agg(imd_max=("imd_total", "max"), imd_pesados_max=("imd_pesado", "max"))
rce_cells["carretera"] = rce.sort_values("imd_total").groupby("cell").carretera.last()

mt = pyogrio.read_dataframe(RAW / "movilidad/Geometria_tramos.shp")
mt["tramo"] = mt.id_tramo.astype(np.int64)
trips = pd.read_csv(RAW / "movilidad/20231011_Tramos_info_odmatrix.csv.gz", sep=";", usecols=["tramo", "total"])
mt = mt.merge(trips.astype({"tramo": np.int64}), on="tramo")
mt_cells = lines_to_cells(mt, ["total"]).groupby("cell").total.max().rename("viajes_max")
log("celdas con red estatal (IMD)", len(rce_cells), "· con viajes big data", len(mt_cells))

cells = pd.DataFrame({"cell": np.unique(np.r_[pop.index.values, rce_cells.index.values, mt_cells.index.values])})
cells["x"], cells["y"] = xy_from_key(cells.cell.values)
pts = gpd.GeoDataFrame(cells, geometry=gpd.points_from_xy(cells.x, cells.y), crs=CRS)
j = gpd.sjoin(pts, secc, how="inner", predicate="within").drop_duplicates("cell")
cells = pd.DataFrame(j.drop(columns=["geometry", "index_right"])).reset_index(drop=True)
cells["region"] = cells.CCA.map(REGION).fillna("Península")
cells = cells.join(pop.rename("pob_2021"), on="cell").join(rce_cells, on="cell").join(mt_cells, on="cell").join(profile, on="cell")
for c in ["pob_2021", "imd_max", "imd_pesados_max", "viajes_max", *profile.columns]:
    cells[c] = cells[c].fillna(0)

# padrón growth per municipality: pob_YYYY = census 2021 cell × padrón(YYYY) / padrón(2021)
pad = {}
for s in json.load(open(RAW / "ine/padron_29005.json", encoding="utf-8")):
    meta = s["MetaData"]
    if len(meta) >= 3 and meta[1]["Nombre"] == "Total" and meta[2]["Nombre"] == "Total habitantes" and len(meta[0]["Codigo"]) == 5:
        pad[meta[0]["Codigo"]] = {v["Anyo"]: v["Valor"] for v in s["Data"]}
pad = pd.DataFrame(pad).T
for yr in (2023, 2024, 2025):
    f = (pad[yr] / pad[2021]).replace([np.inf, -np.inf], np.nan).clip(0.5, 2.0)
    cells[f"pob_{yr}"] = cells.pob_2021 * cells.CUMUN.map(f).fillna(1.0)
log("habitantes padrón 2025 en celdas", int(cells.pob_2025.sum()), "· municipios con padrón", len(pad))

nat = pyogrio.read_dataframe(RAW / "natura/n2000_2025_shp_x/n2000_spatial_es_pibal_proy_end25.shp",
                             columns=["site_code"]).to_crs(CRS)
pts = gpd.GeoDataFrame(cells[["cell"]], geometry=gpd.points_from_xy(cells.x, cells.y), crs=CRS)
cells["natura2000"] = cells.cell.isin(gpd.sjoin(pts, nat, how="inner", predicate="within").cell.unique())
from scipy.spatial import cKDTree
cxy = np.c_[cells.x, cells.y]
cells["dist_autovia_km"] = cKDTree(hc_xy).query(cxy, k=1)[0] / 1000
# Portugal (Natural Earth 1:10m, mainland polygon): distance to its border, km
ne = gpd.read_file(RAW / "naturalearth/ne_10m_admin_0_countries.geojson", columns=["ADMIN"])
pt = ne[ne.ADMIN == "Portugal"].to_crs(CRS).explode().geometry
pt = pt[pt.area == pt.area.max()].iloc[0]
pt_xy = shapely.get_coordinates(shapely.segmentize(pt.exterior, 500))
cells["dist_portugal_km"] = cKDTree(pt_xy).query(cxy, k=1)[0] / 1000
log("autovías: celdas a < 1 km", int((cells.dist_autovia_km < 1).sum()), "· Portugal: celdas a < 20 km", int((cells.dist_portugal_km < 20).sum()))
ll = gpd.GeoSeries(gpd.points_from_xy(cells.x, cells.y), crs=CRS).to_crs(4326)
cells["lon"], cells["lat"] = ll.x.values, ll.y.values
cells.to_parquet(PROC / "base_celdas.parquet", index=False)
log("guardado base:", cells.shape, cells.region.value_counts().to_dict())
