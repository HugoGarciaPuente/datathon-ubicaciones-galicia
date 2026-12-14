"""Rutas, su trazado, el perfil por kilómetros y las etapas de referencia."""
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Response

from app.db import Con
from app.dominio import supuestos as sup
from app.repositorios import camino as repo

router = APIRouter(prefix="/api/v1", tags=["rutas"])
CACHE = "public, max-age=3600"     # los datos cambian con cada carga (mensual), no con cada visita


def _ruta_o_404(con, ruta_id: str) -> dict[str, Any]:
    r = repo.ruta(con, ruta_id)
    if r is None:
        raise HTTPException(404, f"no existe la ruta «{ruta_id}»")
    return r


@router.get("/rutas")
def listar_rutas(con: Con, response: Response) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = CACHE
    return repo.rutas(con)


@router.get("/mapa/rutas.geojson")
def trazados(con: Con, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = CACHE
    return repo.trazados_geojson(con)


@router.get("/mapa/etapas.geojson")
def finales_etapa(con: Con, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = CACHE
    return repo.etapas_geojson(con)


@router.get("/mapa/tramos")
def tramos(con: Con, response: Response) -> dict[str, Any]:
    """Tramos cada 500 m en formato columnar (una lista por campo): pesa la mitad que GeoJSON."""
    response.headers["Cache-Control"] = CACHE
    filas = repo.tramos_mapa(con)
    reparto = sup.reparto_desde_conteos([f["valor"] for f in repo.series(con)["compostelas_mes_2025"]])
    cols: dict[str, list[Any]] = {k: [f[k] for f in filas] for k in filas[0]} if filas else {}
    cols["peregrinos_dia_pico"] = [round(sup.pico_diario(p, reparto)) for p in cols.get("peregrinos", [])]
    return {"n": len(filas), "campos": cols,
            "notas": {"negocios": "a 300 m o menos del tramo", "indice": "percentil 0-100 en el Camino (modelo)",
                      "peregrinos": "estimación anual (compostelas 2025, mínimo)"}}


@router.get("/rutas/{ruta_id}/perfil")
def perfil(con: Con, response: Response, ruta_id: str,
           paso_km: Annotated[float, Query(ge=1, le=20)] = 5) -> dict[str, Any]:
    response.headers["Cache-Control"] = CACHE
    r = _ruta_o_404(con, ruta_id)
    reparto = sup.reparto_desde_conteos([f["valor"] for f in repo.series(con)["compostelas_mes_2025"]])
    tramos_ = repo.perfil(con, ruta_id, paso_km)
    for t in tramos_:
        pico = sup.pico_diario(t["peregrinos"] or 0, reparto)
        t["peregrinos_dia_pico"] = round(pico)
        # saturación: plazas de albergue del intervalo por cada 100 peregrinos al día en el mes de más paso
        t["plazas_por_100_peregrinos_pico"] = round(100 * t["plazas_albergue"] / pico, 1) if pico > 0 else None
    return {"ruta": r, "paso_km": paso_km, "tramos": tramos_, "etapas": repo.etapas(con, ruta_id)}


@router.get("/rutas/{ruta_id}/etapas")
def etapas(con: Con, response: Response, ruta_id: str) -> dict[str, Any]:
    response.headers["Cache-Control"] = CACHE
    return {"ruta": _ruta_o_404(con, ruta_id), "etapas": repo.etapas(con, ruta_id)}
