"""Shared helpers: paths, 1 km grid keys (EPSG:3035), raster neighbourhood sums, loaders and metrics."""
import json, pathlib
import numpy as np, pandas as pd, geopandas as gpd
from scipy import ndimage
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, PROC, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "output"
PROC.mkdir(parents=True, exist_ok=True)
CRS = 3035
RNG = np.random.default_rng(0)


def log(*a):
    print("·", *a, flush=True)


def key_from_xy(x, y):
    return np.floor(np.asarray(y) / 1000).astype(np.int64) * 10000 + np.floor(np.asarray(x) / 1000).astype(np.int64)


def xy_from_key(k):
    k = np.asarray(k, dtype=np.int64)
    return (k % 10000) * 1000 + 500.0, (k // 10000) * 1000 + 500.0


def to_cells(lat, lon):
    g = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(CRS)
    return g.x.values, g.y.values, key_from_xy(g.x.values, g.y.values)


class Grid:
    """Dense raster over a set of cell keys, for fast disk sums and nearest-neighbour lookups."""

    def __init__(self, keys, pad=12):
        self.keys = np.asarray(keys, dtype=np.int64)
        xs, ys = self.keys % 10000, self.keys // 10000
        self.x0, self.y0 = xs.min() - pad, ys.min() - pad
        self.W, self.H = xs.max() - self.x0 + pad + 1, ys.max() - self.y0 + pad + 1
        self.ix, self.iy = xs - self.x0, ys - self.y0
        self.cx, self.cy = xy_from_key(self.keys)

    def raster(self, counts: pd.Series):
        a = np.zeros((self.H, self.W))
        k = counts.index.values.astype(np.int64)
        kx, ky = k % 10000 - self.x0, k // 10000 - self.y0
        ok = (kx >= 0) & (kx < self.W) & (ky >= 0) & (ky < self.H)
        np.add.at(a, (ky[ok], kx[ok]), counts.values[ok])
        return a

    def disk_sum(self, counts: pd.Series, r):
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        return ndimage.convolve(self.raster(counts), (xx ** 2 + yy ** 2 <= r * r).astype(float), mode="constant")[self.iy, self.ix]

    def disk_sum_values(self, values, r):
        return self.disk_sum(pd.Series(values, index=self.keys), r)

    def max_filter(self, values, size=3):
        return ndimage.maximum_filter(self.raster(pd.Series(values, index=self.keys)), size=size)[self.iy, self.ix]

    def nearest(self, x, y):
        if len(x) == 0:
            return np.full(len(self.keys), 1e6)
        d, _ = cKDTree(np.c_[x, y]).query(np.c_[self.cx, self.cy], k=1)
        return d


def count_by_cell(cells):
    return pd.Series(cells).value_counts().astype(float)


def poisson_dev(y, mu):
    mu = np.clip(mu, 1e-9, None)
    return 2 * np.sum(y * np.log(np.where(y > 0, y, 1) / mu) * (y > 0) - (y - mu))


HGB = dict(loss="poisson", learning_rate=0.06, max_iter=500, max_leaf_nodes=31, min_samples_leaf=80,
           l2_regularization=1.0, random_state=0)


def fit_lambda_oof(X, y, groups, label):
    """Poisson gradient boosting, out-of-fold by groups of provinces. Returns λ, pseudo-R², fitted full model."""
    lam = np.zeros(len(y))
    for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
        lam[te] = HistGradientBoostingRegressor(**HGB).fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
    r2 = 1 - poisson_dev(y, lam) / poisson_dev(y, np.full_like(lam, y.mean()))
    log(f"λ {label}: observadas {y.sum():.0f}, esperadas {lam.sum():.0f}, pseudo-R² OOF {r2:.3f}, "
        f"AUC presencia {roc_auc_score(y > 0, lam):.3f}")
    return lam, float(r2)


def evaluate(score, outcome):
    """AUC and capture (share of events in the top 1/5/10 % of cells) + the capture curve."""
    s = np.asarray(score, float) + RNG.random(len(score)) * 1e-12
    o = np.asarray(outcome, float)
    n = o.sum()
    cap = lambda q: float(o[s >= np.quantile(s, 1 - q)].sum() / n)
    m = {"auc": round(float(roc_auc_score(o > 0, s)), 3), "top1": round(cap(0.01), 3),
         "top5": round(cap(0.05), 3), "top10": round(cap(0.10), 3)}
    qs = np.r_[np.linspace(0.001, 0.02, 20), np.linspace(0.025, 0.2, 36), np.linspace(0.22, 1, 40)]
    curve = [[round(float(q) * 100, 2), round(cap(q) * 100, 1)] for q in qs]
    return m, curve


def load_pois(date):
    """OSM points of interest as of `date` (Overpass attic query): supermarkets/malls, hotels, land use centroids."""
    els = []
    for part in ("a", "b"):          # a = shops + hotels, b = land use (two lighter Overpass queries)
        f = RAW / "osm" / f"poi_{date}_{part}.json"
        if not f.exists():           # attic snapshot not downloaded: fall back to today's (documented leakage)
            log(f"AVISO: falta {f.name}; uso los POIs actuales")
            f = RAW / "osm" / f"poi_now_{part}.json"
        els += json.load(open(f, encoding="utf-8"))["elements"]
    rows = []
    for e in els:
        lat = e.get("lat", e.get("center", {}).get("lat")); lon = e.get("lon", e.get("center", {}).get("lon"))
        if lat is None:
            continue
        t = e.get("tags", {})
        if t.get("shop") in ("supermarket", "mall", "department_store"):
            cat = "super"
        elif t.get("tourism") in ("hotel", "motel"):
            cat = "hotel"
        elif t.get("landuse") == "industrial":
            cat = "industrial"
        elif t.get("landuse") in ("retail", "commercial"):
            cat = "comercial"
        else:
            continue
        rows.append((lat, lon, cat))
    df = pd.DataFrame(rows, columns=["lat", "lon", "cat"])
    df["x"], df["y"], df["cell"] = to_cells(df.lat.values, df.lon.values)
    return df
