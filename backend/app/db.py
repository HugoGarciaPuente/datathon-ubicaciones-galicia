"""Pool de conexiones a PostGIS (psycopg 3). Filas como dict; consultas parametrizadas siempre."""
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, Request
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Ajustes


def crear_pool(a: Ajustes) -> ConnectionPool:
    return ConnectionPool(
        a.database_url,
        min_size=a.pool_min,
        max_size=a.pool_max,
        max_waiting=16,
        timeout=5.0,
        max_lifetime=1800.0,
        max_idle=300.0,
        kwargs={
            "row_factory": dict_row,
            "autocommit": True,
            "connect_timeout": 5,
            "options": "-c statement_timeout=15000 -c default_transaction_read_only=on",
        },
        open=False,
        name="camino",
    )


def obtener_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


def conexion(request: Request) -> Iterator[Connection[dict[str, Any]]]:
    pool: ConnectionPool = request.app.state.pool
    with pool.connection() as con:
        yield con


Con = Annotated[Connection, Depends(conexion)]
Pool = Annotated[ConnectionPool, Depends(obtener_pool)]
