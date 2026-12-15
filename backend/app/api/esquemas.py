"""Modelos de entrada de la API (la salida la describen los propios endpoints)."""
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.dominio.viabilidad import Sector

Multiplicador = Annotated[float, Field(ge=0.1, le=5)]
TramoId = Annotated[int, Field(ge=0, le=2_147_483_647)]


class Escenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    demanda: Multiplicador = 1.0
    ticket: Multiplicador = 1.0
    costes: Multiplicador = 1.0


class Escenarios(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pesimista: Escenario
    base: Escenario
    optimista: Escenario


class PeticionViabilidad(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tramo_id: TramoId
    sector: Sector
    supuestos: Annotated[dict[str, Any], Field(max_length=30)] = {}
    escenarios: Escenarios | None = None
    variacion: Annotated[float, Field(gt=0, lt=1)] = 0.2


class PeticionComparar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tramos: Annotated[list[TramoId], Field(min_length=2, max_length=4)]
    sector: Sector
    supuestos: Annotated[dict[str, Any], Field(max_length=30)] = {}
    escenarios: Escenarios | None = None
    incluir_recomendacion: bool = True
