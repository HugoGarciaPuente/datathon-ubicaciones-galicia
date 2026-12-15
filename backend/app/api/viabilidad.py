"""Simulador de viabilidad, comparador de ubicaciones y catálogo de sectores."""
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Request, Response

from app.api.esquemas import PeticionComparar, PeticionViabilidad
from app.db import Con, Pool
from app.dominio import supuestos as sup
from app.dominio.viabilidad import AjusteEscenario, Sector
from app.i18n import t
from app.servicios import analisis

router = APIRouter(prefix="/api/v1", tags=["viabilidad"])
CACHE = "public, max-age=3600"


def _ip_cliente(request: Request) -> str:
    return request.client.host if request.client else "local"


def exigir_cuota(request: Request, tipo: str = "calculos") -> None:
    limitador = request.app.state.limitador_informes if tipo == "informes" else request.app.state.limitador_calculos
    ok, espera = limitador.permitir(_ip_cliente(request))
    if not ok:
        raise HTTPException(429, t("err.limite"), headers={"Retry-After": str(espera)})


@contextmanager
def turno_pesado(request: Request):
    sem = request.app.state.semaforo_pesado
    if not sem.acquire(timeout=5.0):
        raise HTTPException(429, t("err.limite"), headers={"Retry-After": "3"})
    try:
        yield
    finally:
        sem.release()


def _escenarios_dominio(p: PeticionViabilidad | PeticionComparar) -> dict[str, AjusteEscenario] | None:
    if p.escenarios is None:
        return None
    d = p.escenarios.model_dump()
    return {k: AjusteEscenario(**v) for k, v in d.items()}


def ejecutar_pool(pool: Pool, p: PeticionViabilidad, *, incluir_recomendacion: bool = True) -> dict[str, Any]:
    esc = _escenarios_dominio(p)
    try:
        return analisis.analizar_desde_pool(
            pool, p.tramo_id, p.sector, p.supuestos, esc, p.variacion,
            incluir_recomendacion=incluir_recomendacion,
        )
    except analisis.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    except analisis.SerieFaltante as e:
        raise HTTPException(503, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/viabilidad")
def viabilidad(request: Request, pool: Pool, p: PeticionViabilidad) -> dict[str, Any]:
    exigir_cuota(request, "calculos")
    with turno_pesado(request):
        return ejecutar_pool(pool, p)


@router.post("/comparar")
def comparar(request: Request, pool: Pool, p: PeticionComparar) -> dict[str, Any]:
    """Mismo negocio y mismos supuestos editados en varios puntos: lo que cambia es la demanda y la competencia."""
    if len(set(p.tramos)) != len(p.tramos):
        raise HTTPException(422, t("err.tramos_distintos"))
    exigir_cuota(request, "calculos")
    # Los supuestos que dependen del punto (peregrinos, captura repartida) no se copian de un punto a otro
    comunes = {k: v for k, v in p.supuestos.items() if k not in sup.SUPUESTOS_DEL_PUNTO}
    with turno_pesado(request):
        puntos = [
            ejecutar_pool(
                pool,
                PeticionViabilidad(tramo_id=tramo, sector=p.sector, supuestos=comunes, escenarios=p.escenarios),
                incluir_recomendacion=p.incluir_recomendacion,
            )
            for tramo in p.tramos
        ]
    return {"sector": p.sector.value, "supuestos_comunes": comunes, "puntos": puntos}


@router.get("/sectores")
async def sectores(response: Response) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = CACHE
    return [{"sector": s.value, "nombre": t(f"sector.{s.value}"),
             "unidad": t("sector.unidad.albergue" if s is Sector.ALBERGUE else "sector.unidad.otro"),
             "captura_sector": sup.DEFECTOS[s].captura_sector or None} for s in Sector]


@router.get("/sectores/{sector}/supuestos/{tramo_id}")
def supuestos_por_defecto(
    con: Con,
    response: Response,
    sector: Sector,
    tramo_id: Annotated[int, Path(ge=0, le=2_147_483_647)],
) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = CACHE
    try:
        ctx, _ = analisis.contexto(con, tramo_id, sector)
    except analisis.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    return [x.__dict__ for x in sup.por_defecto(ctx)]
