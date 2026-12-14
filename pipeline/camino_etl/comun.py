"""Rutas de ficheros, CRS y utilidades comunes del pipeline."""
import os
import pathlib

import numpy as np

ROOT = pathlib.Path(os.environ.get("CAMINO_ROOT", pathlib.Path(__file__).resolve().parents[2]))
RAW = ROOT / "data" / "raw"                 # descargas originales (fuera de git)
PROC = ROOT / "data" / "processed"          # intermedios (fuera de git)
ARTEFACTOS = ROOT / "data" / "artefactos"   # salida del pipeline, lo que se carga en PostGIS
SEMILLAS = ROOT / "datos"                   # datos pequeños y versionados: INE, peregrinos, etapas, fuentes
CRS = 3035                                  # ETRS89-LAEA, metros
for d in (PROC, ARTEFACTOS):
    d.mkdir(parents=True, exist_ok=True)


def log(*a):
    print("·", *a, flush=True)


def key_from_xy(x, y):
    """Clave de celda de 1 km (EPSG:3035) a partir de coordenadas en metros."""
    return np.floor(np.asarray(y) / 1000).astype(np.int64) * 10000 + np.floor(np.asarray(x) / 1000).astype(np.int64)


def xy_from_key(k):
    k = np.asarray(k, dtype=np.int64)
    return (k % 10000) * 1000 + 500.0, (k // 10000) * 1000 + 500.0
