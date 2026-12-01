"""Build output/mapa_galicia.html: simple map of Galicia for two sectors (gas stations, EV charging).

Satellite base map + main state roads (motorways, dual carriageways and N- roads from the 2025 traffic map)
+ three kinds of points: proposed candidates, current supply and the openings used to test the model.
"""
import json
import numpy as np, pandas as pd
import pyogrio, shapely
from pyproj import Transformer
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # own src dir only (-I drops it)
from comun import PROC, RAW, OUT, ROOT, log

OUT.mkdir(exist_ok=True)
cg = pd.read_parquet(PROC / "gasolineras" / "celdas.parquet").sort_values("cell").reset_index(drop=True)


def es(n, d=0):
    return f"{n:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


to_ll = Transformer.from_crs(3035, 4326, always_xy=True)


def reasons(name, r):
    unit = "gasolineras" if name == "gasolineras" else "puntos de recarga"
    out = [f"{es(r.pob_5km)} habitantes a 5 km; el modelo espera {es(r['lambda'], 2)} {unit} en esta celda y no hay ninguno."]
    if r.imd_max > 0:
        out.append(f"Junto a la {r.carretera}: {es(r.imd_max)} vehículos/día (IMD 2025).")
    elif r.viajes_max > 0:
        out.append(f"Vía con {es(r.viajes_max)} viajes/día (big data de movilidad).")
    if name == "cargadores":
        out.append(f"{es(r.ve_5km)} coches eléctricos de particulares a 5 km ({es(r.ve_tasa, 1)} por 1.000 hab. en el municipio).")
    if r.dist_portugal_km < 25:
        out.append(f"A {es(r.dist_portugal_km)} km de Portugal, donde el carburante es más caro.")
    out.append(f"El más cercano está a {es(r.dist_estacion_m / 1000, 1)} km.")
    if name == "gasolineras":
        out.append(f"Riesgo de cierre {r.riesgo} frente a las otras candidatas ({es(r.p_cierre * 100, 2)} % anual estimado para una low-cost 24 h).")
    return out


def sector(name):
    d = PROC / name
    c = pd.read_parquet(d / "celdas.parquet").sort_values("cell").reset_index(drop=True)
    assert (c.cell.values == cg.cell.values).all()
    top = pd.read_parquet(d / "candidatas.parquet")
    st = pd.read_parquet(d / "estaciones.parquet")
    meta = json.load(open(d / "metricas.json", encoding="utf-8"))
    abl = PROC / f"{name}_sin_pois" / "metricas.json"      # robustness run without OSM features
    if abl.exists():
        meta["sin_pois"] = json.load(open(abl, encoding="utf-8"))["validacion"][0]
    nterm = len(meta["terminos"])
    cand = []
    for _, r in top.iterrows():
        x0, y0 = r.x - 500, r.y - 500
        lon, lat = to_ll.transform([x0, x0 + 1000, x0 + 1000, x0], [y0, y0, y0 + 1000, y0 + 1000])
        cand.append({"rank": int(r["rank"]), "tipo": r.tipo, "muni": r.NMUN, "prov": r.NPRO,
                     "lat": round(r.lat, 5), "lon": round(r.lon, 5), "score": float(r.score),
                     "prob": round(float(r.score_raw) * 100, 2),
                     "poly": [[round(a, 5), round(b, 5)] for a, b in zip(lat, lon)],
                     "road": r.carretera if isinstance(r.carretera, str) else "", "why": reasons(name, r),
                     "contrib": [round(float(r[f"c_{i}"]), 2) for i in range(nterm)],
                     "riesgo": r["riesgo"] if "riesgo" in r else None})
    if name == "gasolineras":
        pts = [[round(r.lat, 5), round(r.lon, 5), r.rotulo or "", r.direccion or "", r.municipio or "",
                {"existente": 0, "apertura": 1, "cierre": 2}[r.estado],
                None if pd.isna(r.g95) else round(r.g95, 3), None if pd.isna(r.goa) else round(r.goa, 3), r.marca]
               for r in st.itertuples()]
    else:
        pts = [[round(r.lat, 5), round(r.lon, 5), r.nombre or "", r.operador or "", r.municipio or "",
                1 if r.estado == "apertura" else 0, int(r.n_puntos), round(float(r.kw_max), 1)] for r in st.itertuples()]
    return {"cand": cand, "pts": pts, "meta": meta}


# main roads of Galicia (state network): high-capacity roads and national roads, simplified to ~15 m
rd = pyogrio.read_dataframe(RAW / "trafico/Capas_x/si_tramotrafimd2025_l.shp", columns=["carretera", "clase", "provincia"])
rd = rd[rd.provincia.isin(["A Coruña", "Lugo", "Ourense", "Pontevedra"])]
rd["alta"] = rd.clase.str.contains("Autov|Autopista|multicarril", na=False)
rd = rd[rd.alta | rd.carretera.str.match(r"^N-\d+$")].to_crs(4326)
roads = []
for (name, alta), g in rd.groupby(["carretera", "alta"]):
    geom = shapely.line_merge(shapely.union_all(g.geometry.values)).simplify(0.00015)
    parts = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    roads.append({"n": name, "a": bool(alta),
                  "c": [[[round(y, 4), round(x, 4)] for x, y in part.coords] for part in parts if part.length > 0]})
log("vías principales:", len(roads), "· alta capacidad", sum(r["a"] for r in roads))

data = {"roads": roads, "sectors": {"gas": sector("gasolineras"), "ve": sector("cargadores")}}
html = (ROOT / "src" / "plantilla_mapa.html").read_text(encoding="utf-8")
html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
out = OUT / "mapa_galicia.html"
out.write_text(html, encoding="utf-8")
log("guardado", out, f"{out.stat().st_size / 1e6:.1f} MB")
(ROOT / "docs" / "gasolineras").mkdir(parents=True, exist_ok=True)   # GitHub Pages copy (previous project)
(ROOT / "docs" / "gasolineras" / "index.html").write_text(html, encoding="utf-8")
