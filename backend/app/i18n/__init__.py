"""Idiomas de la API: español (por defecto), gallego e inglés.

El idioma de cada petición llega en el parámetro `?lang=es|gl|en` y lo fija un middleware en una variable de
contexto, así que el dominio, los avisos, los errores y los informes lo leen sin pasarlo de función en función.
Los textos están en `textos.py` (todas las claves en los tres idiomas; un test lo comprueba) y las fichas de las
fuentes en `fuentes.py`. Los nombres propios (lugares, municipios, organismos) no se traducen.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Literal

from app.i18n.fuentes import FUENTES
from app.i18n.textos import MESES, NOMBRES_RUTA, TEXTOS, TRADUCCION_DATOS

Idioma = Literal["es", "gl", "en"]
IDIOMAS: tuple[Idioma, ...] = ("es", "gl", "en")
_actual: ContextVar[Idioma] = ContextVar("idioma", default="es")


def idioma() -> Idioma:
    return _actual.get()


def normalizar(valor: str | None) -> Idioma:
    """Un `lang` desconocido o ausente es español: no rompe la petición."""
    return valor if valor in IDIOMAS else "es"  # type: ignore[return-value]


def fijar(valor: str | None):
    return _actual.set(normalizar(valor))


@contextmanager
def en_idioma(valor: str) -> Iterator[None]:
    token = fijar(valor)
    try:
        yield
    finally:
        _actual.reset(token)


# En gallego la preposición se contrae con el artículo indefinido que entra por un parámetro
# («de» + «un bar» → «dun bar», «en» + «unha tenda» → «nunha tenda»), como recomienda la RAG.
_CONTRACCIONES_GL = re.compile(r"\b(de|en|con) (un|unha|uns|unhas)\b")
_PREPOSICION_GL = {"de": "d", "en": "n", "con": "c"}


def _contraer_gl(texto: str) -> str:
    return _CONTRACCIONES_GL.sub(lambda m: _PREPOSICION_GL[m.group(1)] + m.group(2), texto)


def t(clave: str, /, **valores: Any) -> str:
    texto = TEXTOS[clave][idioma()]
    if not valores:
        return texto
    texto = texto.format(**valores)
    return _contraer_gl(texto) if idioma() == "gl" else texto


def meses() -> tuple[str, ...]:
    return MESES[idioma()]


# ------------------------------------------------------------------ cifras
def num(x: float | None, dec: int = 0) -> str:
    """1.234,5 en español y gallego; 1,234.5 en inglés."""
    if x is None:
        return "—"
    s = f"{x:,.{dec}f}"
    if idioma() == "en":
        return s
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def eur(x: float | None) -> str:
    if x is None:
        return "—"
    if idioma() == "en":
        return f"-€{num(-x)}" if x < 0 else f"€{num(x)}"
    return f"{num(x)} €"


def pct(proporcion: float | None, dec: int = 0) -> str:
    if proporcion is None:
        return "—"
    v = num(proporcion * 100, dec)
    return f"{v}%" if idioma() == "en" else f"{v} %"


def cifra(x: float | None) -> str:
    """Para un mensaje: 2.000.000 o 0,5, sin notación científica ni decimales de sobra."""
    if x is None:
        return "—"
    return num(x) if x == int(x) else num(x, len(f"{x:g}".split(".")[1]) if "." in f"{x:g}" else 0)


def meses_txt(m: int | None) -> str:
    return t("comun.mas_de_10_anios") if m is None else t("comun.n_meses", n=m)


# ------------------------------------------------------------------ datos
def nombre_ruta(ruta_id: str, nombre: str) -> str:
    return NOMBRES_RUTA.get(ruta_id, {}).get(idioma(), nombre)


def dato(texto: str) -> str:
    """Etiquetas que vienen de los datos cargados (p. ej. variables del modelo): se traducen si se conocen."""
    return TRADUCCION_DATOS.get(texto, {}).get(idioma(), texto)


def localizar(obj: Any) -> Any:
    """Recorre una respuesta y traduce los nombres de ruta (todo dict con `ruta_id` y `nombre`)."""
    if idioma() == "es":
        return obj
    if isinstance(obj, list):
        return [localizar(x) for x in obj]
    if isinstance(obj, dict):
        out = {k: localizar(v) for k, v in obj.items()}
        if isinstance(out.get("ruta_id"), str) and isinstance(out.get("nombre"), str):
            out["nombre"] = nombre_ruta(out["ruta_id"], out["nombre"])
        return out
    return obj


def fuente(f: dict[str, Any]) -> dict[str, Any]:
    """Ficha de una fuente en el idioma de la petición. La atribución se deja tal como la exige cada licencia."""
    trad = FUENTES.get(idioma(), {}).get(f["fuente_id"], {})
    return {**f, **trad}
