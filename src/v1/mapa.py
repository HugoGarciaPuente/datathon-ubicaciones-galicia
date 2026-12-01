"""Build output/mapa_gasolineras.html: an interactive, self-contained map of the score.

Rasters (score, expected demand, 5 km gap) are rendered to Web-Mercator PNGs from the 1 km cells and
embedded as data URIs; stations, openings and candidates are embedded as JSON. The page loads
Leaflet + proj4 + CARTO basemap tiles from public CDNs.
"""
import base64, io, json, pathlib
import numpy as np, pandas as pd
from PIL import Image
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
P, OUT = ROOT / "data" / "processed", ROOT / "output"
OUT.mkdir(exist_ok=True)
c = pd.read_parquet(P / "celdas_score.parquet").sort_values("cell").reset_index(drop=True)
top = pd.read_parquet(P / "top_candidatas.parquet")
st = pd.read_parquet(P / "estaciones.parquet")
meta = json.load(open(P / "metricas.json", encoding="utf-8"))


def es(n, d=0):
    """Spanish number format: 1.234,5"""
    s = f"{n:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ------------------------------------------------------------------ rasters in Web Mercator
LAT0, LAT1, LON0, LON1 = 35.85, 43.85, -9.45, 3.45
WIDTH = 2600
to_merc = Transformer.from_crs(4326, 3857, always_xy=True)
mx0, my0 = to_merc.transform(LON0, LAT0)
mx1, my1 = to_merc.transform(LON1, LAT1)
HEIGHT = int(round(WIDTH * (my1 - my0) / (mx1 - mx0)))
gx = mx0 + (np.arange(WIDTH) + 0.5) * (mx1 - mx0) / WIDTH
gy = my1 - (np.arange(HEIGHT) + 0.5) * (my1 - my0) / HEIGHT
MX, MY = np.meshgrid(gx, gy)
X3035, Y3035 = Transformer.from_crs(3857, 3035, always_xy=True).transform(MX.ravel(), MY.ravel())
keys = (np.floor(Y3035 / 1000).astype(np.int64) * 10000 + np.floor(X3035 / 1000).astype(np.int64))
pos = np.searchsorted(c.cell.values, keys).clip(0, len(c) - 1)
hit = c.cell.values[pos] == keys


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def render(values, bins, colors, alpha=200, per_pixel=False):
    """values per cell (or per pixel) → RGBA PNG data URI. bins: lower edges; colors: hex per bin; NaN/below → transparent."""
    v = values if per_pixel else np.where(hit, values[pos], np.nan)
    rgba = np.zeros((len(v), 4), np.uint8)
    for lo, col in zip(bins, colors):
        m = v >= lo
        rgba[m, :3] = hexrgb(col); rgba[m, 3] = alpha
    img = Image.fromarray(rgba.reshape(HEIGHT, WIDTH, 4), "RGBA")
    buf = io.BytesIO(); img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SCORE_BINS = [50, 75, 90, 95, 98, 99, 99.8]
SCORE_LABELS = ["50–75", "75–90", "90–95", "95–98", "98–99", "99–99,8", "top 0,2 %"]
BLUE_D = BLUE[::-1]                      # dark mode: light = more, on a dark basemap
BLUE_D[0] = "#104281"
img_score = render(c.score.values, SCORE_BINS, BLUE)
img_score_d = render(c.score.values, SCORE_BINS, BLUE_D, alpha=215)
# national view: each pixel shows the best score within a 5x5 km window, so hot spots stay visible when zoomed out
from scipy import ndimage
gx_, gy_ = (c.cell % 10000).values, (c.cell // 10000).values
ox, oy = gx_.min() - 3, gy_.min() - 3
G = np.full((gy_.max() - oy + 4, gx_.max() - ox + 4), -1.0)
G[gy_ - oy, gx_ - ox] = c.score.values
G = ndimage.maximum_filter(G, size=5)
kx, ky = keys % 10000 - ox, keys // 10000 - oy
inside = (kx >= 0) & (kx < G.shape[1]) & (ky >= 0) & (ky < G.shape[0])
v_lo = np.full(len(keys), np.nan)
v_lo[inside] = G[ky[inside], kx[inside]]
v_lo[v_lo < 0] = np.nan
img_score_lo = render(v_lo, SCORE_BINS, BLUE, per_pixel=True)
img_score_lo_d = render(v_lo, SCORE_BINS, BLUE_D, alpha=215, per_pixel=True)

lam = c["lambda"].values
LAM_BINS = [0.05, 0.1, 0.2, 0.35, 0.6, 1.0, 1.5]
LAM_LABELS = ["0,05", "0,1", "0,2", "0,35", "0,6", "1", "1,5+"]
img_lam = render(lam, LAM_BINS, BLUE)
img_lam_d = render(lam, LAM_BINS, BLUE_D, alpha=215)

# 5 km gap: log(expected/real); red = under-served (more demand than stations), blue = saturated
gap = np.log((c.esperadas_5km.values + 1) / (c.reales_5km.values + 1))
gap = np.where(c.esperadas_5km.values >= 0.5, gap, np.nan)
GAP_COLORS = ["#184f95", "#3987e5", "#9ec5f4", "#d9d8d4", "#f4b0a6", "#e66767", "#b8282a"]
GAP_EDGES = [-9, -0.7, -0.35, -0.12, 0.12, 0.35, 0.7]
GAP_LABELS = ["< ½×", "½–0,7×", "0,7–0,9×", "≈ lo esperado", "1,1–1,4×", "1,4–2×", "> 2×"]
img_gap = render(gap, GAP_EDGES, GAP_COLORS, alpha=190)
GAP_COLORS_D = ["#3987e5", "#6da7ec", "#9ec5f4", "#5a5a55", "#f4b0a6", "#e66767", "#e23c3c"]
img_gap_d = render(gap, GAP_EDGES, GAP_COLORS_D, alpha=200)

# ------------------------------------------------------------------ per-cell data for the click popup
munis = (c.NMUN.fillna("?") + " (" + c.NPRO.fillna("?") + ")")
muni_list, muni_idx = np.unique(munis.values, return_inverse=True)
roads = c.carretera.fillna("")
road_list, road_idx = np.unique(roads.values, return_inverse=True)
cells_js = {
    "k": c.cell.astype(int).tolist(),
    "s": (c.score * 10).round().astype(int).tolist(),
    "p": (c.score_raw * 10000).round(1).tolist(),
    "l": (c["lambda"] * 100).round().astype(int).tolist(),
    "e": (c.esperadas_5km * 10).round().astype(int).tolist(),
    "r": c.reales_5km.astype(int).tolist(),
    "o": c.est_celda.astype(int).tolist(),
    "q": c.pob_5km.astype(int).tolist(),
    "i": c.imd_max.astype(int).tolist(),
    "v": c.viajes_max.round().astype(int).tolist(),
    "n": c.renta_persona_eur.fillna(-1).astype(int).tolist(),
    "d": (c.dist_estacion_m / 100).round().astype(int).tolist(),
    "z": c.natura2000.astype(int).tolist(),
    "a": c.aperturas.astype(int).tolist(),
    "m": muni_idx.tolist(), "c": road_idx.tolist(),
    "M": muni_list.tolist(), "C": road_list.tolist(),
}

# ------------------------------------------------------------------ stations (peninsula only)
pen = set(c.cell.values)
st = st[st.cell.isin(pen)].copy()
st_js = [[round(r.lat, 5), round(r.lon, 5), r.rotulo or "", r.direccion or "", r.municipio or "",
          {"existente": 0, "apertura": 1, "reemplazo": 0}[r.estado],
          None if pd.isna(r.precio_g95) else round(r.precio_g95, 3),
          None if pd.isna(r.precio_goa) else round(r.precio_goa, 3)] for r in st.itertuples()]

# ------------------------------------------------------------------ candidates with plain-language reasons
to_ll = Transformer.from_crs(3035, 4326, always_xy=True)


def reasons(r):
    out = [f"{es(r.pob_5km)} habitantes a 5 km; el modelo espera {es(r['lambda'], 1)} gasolineras en esta celda y no hay ninguna."]
    cov = (r.reales_5km + 1) / (r.esperadas_5km + 1)
    if cov < 0.9:
        out.append(f"Zona infra-servida: {es(r.reales_5km)} gasolineras a 5 km frente a {es(r.esperadas_5km)} esperadas.")
    elif cov > 1.1:
        out.append(f"Zona ya bien servida ({es(r.reales_5km)} reales frente a {es(r.esperadas_5km)} esperadas a 5 km): "
                   "tira la demanda, no el hueco.")
    else:
        out.append(f"Oferta a 5 km en línea con lo esperado ({es(r.reales_5km)} reales, {es(r.esperadas_5km)} esperadas).")
    if r.imd_max > 0:
        out.append(f"Junto a la {r.carretera}: {es(r.imd_max)} vehículos/día (IMD 2025), {es(r.imd_pesados_max)} pesados.")
    elif r.viajes_max > 0:
        out.append(f"Vía principal con {es(r.viajes_max)} viajes/día (big data de movilidad).")
    out.append(f"Gasolinera más cercana a {es(r.dist_estacion_m / 1000, 1)} km.")
    if r.renta_persona_eur > 0:
        out.append(f"Renta neta media: {es(r.renta_persona_eur)} € por persona (2022).")
    return out


cand_js = []
for _, r in top.iterrows():
    x0, y0 = r.x - 500, r.y - 500
    lon, lat = to_ll.transform([x0, x0 + 1000, x0 + 1000, x0], [y0, y0, y0 + 1000, y0 + 1000])
    cand_js.append({
        "rank": int(r["rank"]), "tipo": r.tipo, "muni": r.NMUN, "prov": r.NPRO,
        "lat": round(r.lat, 5), "lon": round(r.lon, 5), "score": float(r.score),
        "prob": round(float(r.score_raw) * 100, 2),
        "poly": [[round(a, 5), round(b, 5)] for a, b in zip(lat, lon)],
        "road": r.carretera if isinstance(r.carretera, str) else "",
        "why": reasons(r),
        "contrib": [round(float(r[k]), 2) for k in ["c_demanda", "c_hueco", "c_celda", "c_2km", "c_dist"]],
    })

# ------------------------------------------------------------------ page
data = {
    "bounds": [[LAT0, LON0], [LAT1, LON1]],
    "img": {"score": img_score, "lam": img_lam, "gap": img_gap, "score_lo": img_score_lo},
    "img_d": {"score": img_score_d, "lam": img_lam_d, "gap": img_gap_d, "score_lo": img_score_lo_d},
    "legend": {
        "score": {"title": "Score (percentil)", "colors": BLUE, "colors_d": BLUE_D, "labels": SCORE_LABELS,
                  "note": "Solo se pintan las celdas por encima de la mediana."},
        "lam": {"title": "Gasolineras esperadas por km² (λ)", "colors": BLUE, "colors_d": BLUE_D, "labels": LAM_LABELS,
                "note": "Lo que justifica la demanda y el tráfico, sin mirar la competencia."},
        "gap": {"title": "Esperadas ÷ reales a 5 km", "colors": GAP_COLORS, "colors_d": GAP_COLORS_D, "labels": GAP_LABELS,
                "note": "Rojo: más demanda que gasolineras. Azul: zona saturada."},
    },
    "cells": cells_js, "st": st_js, "cand": cand_js, "meta": meta,
}
html = (ROOT / "src" / "plantilla_mapa.html").read_text(encoding="utf-8")
html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
out = OUT / "mapa_gasolineras.html"
out.write_text(html, encoding="utf-8")
print("· guardado", out, f"{out.stat().st_size / 1e6:.1f} MB", "· raster", WIDTH, "x", HEIGHT,
      "· estaciones", len(st_js), "· candidatas", len(cand_js))
