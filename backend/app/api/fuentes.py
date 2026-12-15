"""Fuentes, licencias, metodología y validación del modelo; estado del servicio."""
from typing import Any

from fastapi import APIRouter, Response

from app.db import Con
from app.i18n import dato, fuente
from app.repositorios import camino as repo

router = APIRouter(prefix="/api/v1", tags=["fuentes"])


@router.get("/fuentes")
def fuentes(con: Con, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    meta = repo.metadatos(con)
    # las claves de las métricas del modelo son estables (el frontend las lee); se traduce lo que se muestra tal cual
    modelo = {k: {**m, "nombre": dato(m.get("nombre", ""))} for k, m in repo.metricas_modelo(con).items()}
    flujo = [{**f, "lugar": dato(f["lugar"])} for f in meta.get("fuentes_flujo", [])]
    return {"fuentes": [fuente(f) for f in repo.fuentes(con)], "modelo": modelo, "flujo": flujo,
            "fecha_carga": meta.get("fecha_carga")}


@router.get("/salud")
def salud(con: Con) -> dict[str, Any]:
    s = repo.salud(con)
    return {"estado": "ok", "fecha_carga": s["fecha_carga"], "tramos": s["tramos"]}
