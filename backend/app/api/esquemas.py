"""Modelos de entrada de la API (la salida la describen los propios endpoints)."""
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.dominio.viabilidad import Sector

Multiplicador = Annotated[float, Field(ge=0.1, le=5)]


class Escenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    demanda: Multiplicador = 1.0
    ticket: Multiplicador = 1.0
    costes: Multiplicador = 1.0


class PeticionViabilidad(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tramo_id: Annotated[int, Field(ge=0)]
    sector: Sector
    supuestos: Annotated[dict[str, Any], Field(max_length=30)] = {}
    escenarios: dict[str, Escenario] | None = None
    variacion: Annotated[float, Field(gt=0, lt=1)] = 0.2


class PeticionComparar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tramos: Annotated[list[Annotated[int, Field(ge=0)]], Field(min_length=2, max_length=4)]
    sector: Sector
    supuestos: Annotated[dict[str, Any], Field(max_length=30)] = {}
    escenarios: dict[str, Escenario] | None = None
