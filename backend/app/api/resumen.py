"""Portada: mejores lugares por sector y evolución de la afluencia."""
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.db import Con, Pool
from app.dominio.viabilidad import Sector
from app.i18n import localizar
from app.servicios import resumen

router = APIRouter(prefix="/api/v1", tags=["resumen"])
CACHE = "public, max-age=600"   # el modelo puede cambiar con cada versión, no solo con cada carga


@router.get("/ranking")
def ranking(pool: Pool, response: Response, sector: Sector = Sector.BAR,
            ruta: Annotated[str | None, Query(pattern=r"^[a-z0-9-]+$")] = None,
            n: Annotated[int, Query(ge=1, le=50)] = 10) -> dict[str, Any]:
    """Los lugares con mejor resultado anual estimado (supuestos de partida, escenario base)."""
    response.headers["Cache-Control"] = CACHE
    filas = resumen.ranking_desde_pool(pool, sector)
    if ruta:
        filas = [f for f in filas if f["ruta_id"] == ruta]
    else:                                   # un concello por el que pasan dos caminos sale una vez, con el mejor
        vistos: set[str] = set()
        filas = [f for f in filas if not (f["municipio"] in vistos or vistos.add(f["municipio"]))]
    positivos = sum(1 for f in filas if f["resultado"] > 0)
    return {"sector": sector.value, "lugares": len(filas), "positivos": positivos,
            "mejores": [{**f, "ruta": localizar({"ruta_id": f["ruta_id"], "nombre": f["ruta"]})["nombre"]}
                        for f in filas[:n]]}


@router.get("/afluencia")
def afluencia(con: Con, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = CACHE
    return localizar(resumen.afluencia(con))
