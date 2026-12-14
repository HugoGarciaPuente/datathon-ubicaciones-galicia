"""Simulador de viabilidad, comparador de ubicaciones y catálogo de sectores."""
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path

from app.api.esquemas import PeticionComparar, PeticionViabilidad
from app.db import Con
from app.dominio import supuestos as sup
from app.dominio.viabilidad import AjusteEscenario, Sector
from app.servicios import analisis

router = APIRouter(prefix="/api/v1", tags=["viabilidad"])


def ejecutar(con, p: PeticionViabilidad) -> dict[str, Any]:
    esc = {k: AjusteEscenario(**e.model_dump()) for k, e in p.escenarios.items()} if p.escenarios else None
    try:
        return analisis.analizar(con, p.tramo_id, p.sector, p.supuestos, esc, p.variacion)
    except analisis.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    except LookupError as e:
        raise HTTPException(503, str(e)) from e
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e)) from e


@router.post("/viabilidad")
def viabilidad(con: Con, p: PeticionViabilidad) -> dict[str, Any]:
    return ejecutar(con, p)


@router.post("/comparar")
def comparar(con: Con, p: PeticionComparar) -> dict[str, Any]:
    """Mismo negocio y mismos supuestos editados en varios puntos: lo que cambia es la demanda y la competencia."""
    if len(set(p.tramos)) != len(p.tramos):
        raise HTTPException(422, "los tramos a comparar deben ser distintos")
    # Los supuestos que dependen del punto (peregrinos, captura repartida) no se copian de un punto a otro
    comunes = {k: v for k, v in p.supuestos.items() if k not in sup.SUPUESTOS_DEL_PUNTO}
    return {"sector": p.sector.value, "supuestos_comunes": comunes, "puntos": [
        ejecutar(con, PeticionViabilidad(tramo_id=t, sector=p.sector, supuestos=comunes, escenarios=p.escenarios))
        for t in p.tramos]}


@router.get("/sectores")
def sectores() -> list[dict[str, Any]]:
    return [{"sector": s.value, "nombre": {"albergue": "Albergue", "bar": "Bar o cafetería", "restaurante": "Restaurante",
                                           "tienda": "Tienda de alimentación"}[s.value],
             "unidad": "plaza-noche" if s is Sector.ALBERGUE else "cliente",
             "captura_sector": sup.DEFECTOS[s].captura_sector or None} for s in Sector]


@router.get("/sectores/{sector}/supuestos/{tramo_id}")
def supuestos_por_defecto(con: Con, sector: Sector, tramo_id: Annotated[int, Path(ge=0)]) -> list[dict[str, Any]]:
    try:
        ctx, _ = analisis.contexto(con, tramo_id, sector)
    except analisis.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    return [x.__dict__ for x in sup.por_defecto(ctx)]
