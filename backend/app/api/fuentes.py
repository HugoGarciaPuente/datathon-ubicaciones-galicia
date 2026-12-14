"""Fuentes, licencias, metodología y validación del modelo; estado del servicio."""
from typing import Any

from fastapi import APIRouter, Response

from app.db import Con
from app.repositorios import camino as repo

router = APIRouter(prefix="/api/v1", tags=["fuentes"])


@router.get("/fuentes")
def fuentes(con: Con, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    meta = repo.metadatos(con)
    return {"fuentes": repo.fuentes(con), "modelo": repo.metricas_modelo(con),
            "flujo": meta.get("fuentes_flujo", []), "fecha_carga": meta.get("fecha_carga")}


@router.get("/salud")
def salud(con: Con) -> dict[str, Any]:
    s = repo.salud(con)
    return {"estado": "ok", "fecha_carga": s["fecha_carga"], "tramos": s["tramos"]}
