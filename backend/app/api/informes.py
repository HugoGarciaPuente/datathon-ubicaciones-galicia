"""Informes descargables (PDF y XLSX) del mismo análisis que muestra el simulador."""
import re

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.esquemas import PeticionViabilidad
from app.api.viabilidad import ejecutar
from app.db import Con
from app.i18n import fuente
from app.informes import pdf, xlsx
from app.repositorios import camino as repo

router = APIRouter(prefix="/api/v1/informes", tags=["informes"])
TIPOS = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def _nombre(a: dict, ext: str) -> str:
    lugar = a["tramo"]["lugar"] or a["tramo"]["municipio"] or str(a["tramo"]["tramo_id"])
    base = re.sub(r"[^a-z0-9]+", "-", lugar.lower().encode("ascii", "ignore").decode()).strip("-") or "camino"
    return f"viabilidad-{a['sector']}-{base}.{ext}"


def _respuesta(contenido: bytes, a: dict, ext: str) -> Response:
    return Response(contenido, media_type=TIPOS[ext],
                    headers={"Content-Disposition": f'attachment; filename="{_nombre(a, ext)}"', "Cache-Control": "no-store"})


@router.post("/pdf", response_class=Response, responses={200: {"content": {TIPOS["pdf"]: {}}}})
def informe_pdf(con: Con, p: PeticionViabilidad) -> Response:
    a = ejecutar(con, p)
    return _respuesta(pdf.generar(a, [fuente(f) for f in repo.fuentes(con)]), a, "pdf")


@router.post("/xlsx", response_class=Response, responses={200: {"content": {TIPOS["xlsx"]: {}}}})
def informe_xlsx(con: Con, p: PeticionViabilidad) -> Response:
    a = ejecutar(con, p)
    return _respuesta(xlsx.generar(a, [fuente(f) for f in repo.fuentes(con)]), a, "xlsx")
