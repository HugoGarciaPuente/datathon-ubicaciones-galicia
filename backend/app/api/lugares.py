"""Situar un punto en el Camino, ficha de un tramo y de un municipio, y búsqueda de lugares."""
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query, Response

from app.db import Con
from app.dominio import supuestos as sup
from app.i18n import localizar, t
from app.repositorios import camino as repo
from app.servicios import cache

router = APIRouter(prefix="/api/v1", tags=["lugares"])
DISTANCIA_MAX_M = 3000
CACHE = "public, max-age=3600"


@router.get("/situar")
def situar(con: Con, response: Response, lat: Annotated[float, Query(ge=41.5, le=44)],
           lon: Annotated[float, Query(ge=-9.6, le=-6.5)]):
    """El tramo del Camino más cercano a un punto (Galicia). 404 si está a más de 3 km del Camino."""
    tr = repo.situar(con, lon, lat)
    if tr is None or tr["distancia_m"] > DISTANCIA_MAX_M:
        raise HTTPException(404, t("err.lejos"))
    response.headers["Cache-Control"] = CACHE
    return {"tramo_id": tr["tramo_id"], "distancia_m": round(tr["distancia_m"])}


@router.get("/buscar")
def buscar(con: Con, response: Response, q: Annotated[str, Query(min_length=2, max_length=60)]) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = CACHE
    return repo.buscar(con, q)


@router.get("/tramos/{tramo_id}")
def ficha_tramo(con: Con, response: Response,
                tramo_id: Annotated[int, Path(ge=0, le=2_147_483_647)]) -> dict[str, Any]:
    tr = repo.tramo(con, tramo_id, incluir_modelo=False)
    if tr is None:
        raise HTTPException(404, t("err.tramo", id=tramo_id))
    response.headers["Cache-Control"] = CACHE
    series = cache.obtener("series", con, repo.series)
    reparto = sup.reparto_desde_conteos([f["valor"] for f in series["compostelas_mes_2025"]])
    return {
        "tramo": tr,
        "peregrinos_dia_pico": round(sup.pico_diario(tr["peregrinos_anuales"], reparto)),
        "peregrinos_mes": [round(tr["peregrinos_anuales"] * r) for r in reparto],
        "rutas": localizar(repo.tramo_rutas(con, tramo_id)),
        "competencia": repo.competencia(con, tramo_id),
        "negocios": repo.negocios_cerca(con, tramo_id, 1000),
        "indices": repo.puntuaciones(con, tramo_id),
    }


@router.get("/municipios/{ine}")
def ficha_municipio(con: Con, response: Response,
                    ine: Annotated[str, Path(pattern=r"^[0-9]{5}$")]) -> dict[str, Any]:
    m = repo.municipio(con, ine)
    if m is None:
        raise HTTPException(404, t("err.municipio", ine=ine))
    response.headers["Cache-Control"] = CACHE
    return {"municipio": m, "camino": localizar(repo.municipio_camino(con, ine)), "oferta": repo.municipio_oferta(con, ine)}
