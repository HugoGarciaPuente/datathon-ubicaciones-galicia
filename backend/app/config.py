from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(default="postgresql://camino:camino@localhost:5433/camino")
    pool_min: int = 2
    pool_max: int = 8
    # Orígenes permitidos para CORS (solo hace falta en desarrollo: en producción el frontend se sirve desde el mismo origen).
    cors_origenes: list[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])
    # Carpeta con el frontend compilado; si existe, la API lo sirve en "/".
    frontend_dir: str | None = None
    entorno: str = "desarrollo"
    # Protección frente a saturación de CPU en rutas de simulación e informes (0 = desactivado)
    limite_calculos_min: int = 120
    limite_informes_min: int = 25
    max_trabajos_pesados: int = 4


@lru_cache
def ajustes() -> Ajustes:
    return Ajustes()
