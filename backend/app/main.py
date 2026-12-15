"""Aplicación FastAPI: API de viabilidad del Camino y, en producción, el frontend compilado."""
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from psycopg import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import fuentes, informes, lugares, resumen, rutas, viabilidad
from app.config import Ajustes, ajustes
from app.db import crear_pool
from app.i18n import fijar, t
from app.servicios.cache import LimitadorTasa

log = logging.getLogger("camino")

CABECERAS_SEGURIDAD = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(self)",
    # Mapa: estilo, teselas y fuentes de OpenFreeMap; el resto, del mismo origen
    "Content-Security-Policy": (
        "default-src 'self'; object-src 'none'; img-src 'self' data: blob: https://tiles.openfreemap.org; "
        "connect-src 'self' https://tiles.openfreemap.org; worker-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline'; font-src 'self'; script-src 'self'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
}


def error(codigo: int, mensaje: str, detalles=None, cabeceras_extra: dict[str, str] | None = None) -> JSONResponse:
    cuerpo = {"error": {"codigo": codigo, "mensaje": mensaje}}
    if detalles is not None:
        cuerpo["error"]["detalles"] = detalles
    # los 500 se generan fuera del middleware de seguridad: todas las cabeceras van aquí también
    cab = {**CABECERAS_SEGURIDAD, "Cache-Control": "no-store"}
    if cabeceras_extra:
        cab.update(cabeceras_extra)
    return JSONResponse(cuerpo, status_code=codigo, headers=cab)


def crear_app(a: Ajustes | None = None) -> FastAPI:
    a = a or ajustes()
    en_prod = a.entorno == "produccion"
    corp = "same-origin" if en_prod else "same-site"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.pool = crear_pool(a)
        app.state.pool.open(wait=False)
        yield
        app.state.pool.close()

    app = FastAPI(
        title="O camiño das oportunidades",
        version="2.0.0",
        summary="Demanda, oferta y viabilidad de negocios a lo largo del Camino de Santiago en Galicia. Todas las rutas "
                "aceptan ?lang=es|gl|en para los textos.",
        lifespan=lifespan,
        docs_url=None if en_prod else "/api/docs",
        redoc_url=None,
        openapi_url=None if en_prod else "/api/openapi.json",
        max_body_size=64 * 1024,
    )
    app.state.ajustes = a
    app.state.limitador_calculos = LimitadorTasa(a.limite_calculos_min)
    app.state.limitador_informes = LimitadorTasa(a.limite_informes_min)
    app.state.semaforo_pesado = threading.BoundedSemaphore(max(1, a.max_trabajos_pesados))
    app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=5)
    if a.cors_origenes and not en_prod:
        app.add_middleware(CORSMiddleware, allow_origins=a.cors_origenes, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type"])

    @app.middleware("http")
    async def seguridad(request: Request, call_next):
        # idioma de la petición (?lang=es|gl|en): lo leen el dominio, los errores y los informes
        fijar(request.query_params.get("lang"))
        respuesta = await call_next(request)
        for k, v in CABECERAS_SEGURIDAD.items():
            respuesta.headers.setdefault(k, v)
        respuesta.headers.setdefault("Cross-Origin-Resource-Policy", corp)
        if en_prod and request.url.scheme == "https":
            respuesta.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        ruta = request.url.path
        if ruta.startswith("/assets/"):          # nombres con hash de contenido: caché de un año
            respuesta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif ruta == "/favicon.svg":
            respuesta.headers.setdefault("Cache-Control", "public, max-age=86400")
        elif ruta.startswith("/api/") and "Cache-Control" not in respuesta.headers:
            respuesta.headers["Cache-Control"] = "no-store"
        elif not ruta.startswith("/api/"):
            respuesta.headers.setdefault("Cache-Control", "no-cache")
        return respuesta

    # el de Starlette también cubre las rutas inexistentes (404) y los métodos no permitidos (405)
    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, e: StarletteHTTPException):
        return error(e.status_code, str(e.detail), cabeceras_extra=dict(e.headers) if e.headers else None)
    # los manejadores fijan el idioma otra vez: el de los 500 corre fuera del middleware

    @app.exception_handler(RequestValidationError)
    async def validacion(request: Request, e: RequestValidationError):
        fijar(request.query_params.get("lang"))
        detalles = [{"campo": ".".join(str(x) for x in err["loc"][1:]), "mensaje": err["msg"]} for err in e.errors()]
        return error(422, t("err.validacion"), detalles)

    @app.exception_handler(OperationalError)
    async def bd_caida(request: Request, e: OperationalError):
        fijar(request.query_params.get("lang"))
        log.error("base de datos no disponible: %s", e)
        return error(503, t("err.bd"))

    @app.exception_handler(Exception)
    async def inesperado(request: Request, e: Exception):
        fijar(request.query_params.get("lang"))
        log.exception("error no controlado")
        return error(500, t("err.interno"))

    for r in (rutas.router, lugares.router, viabilidad.router, informes.router, fuentes.router, resumen.router):
        app.include_router(r)

    if a.frontend_dir and Path(a.frontend_dir).is_dir():
        app.frontend("/", directory=a.frontend_dir)
    return app


app = crear_app()
