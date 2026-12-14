"""Supuestos por defecto de cada sector y su procedencia.

Cada valor que entra en el simulador lleva su origen, y la interfaz lo muestra:
- «oficial»: dato publicado por una fuente oficial (INE, Oficina del Peregrino), con su fuente_id;
- «modelo»: estimación de la plataforma a partir de datos (peregrinos por tramo, captura repartida);
- «supuesto»: valor razonable por defecto, documentado con referencias, que el usuario debe sustituir;
- «usuario»: lo ha cambiado el usuario.

Dominio puro: recibe el contexto ya leído de la base de datos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from app.dominio.viabilidad import DIAS_MES, Sector, Supuestos
from app.i18n import cifra, pct, t

Origen = Literal["oficial", "modelo", "supuesto", "usuario"]
# Supuestos que dependen del punto: no se copian de un punto a otro (comparador, cambio de punto)
SUPUESTOS_DEL_PUNTO = frozenset({"peregrinos_anuales", "captura_pct"})


@dataclass(frozen=True)
class Contexto:
    """Lo que la base de datos sabe del punto elegido."""

    sector: Sector
    peregrinos_anuales: float
    reparto_mensual: tuple[float, ...]          # cuotas oficiales por mes (suman 1)
    ocupacion_albergues: tuple[float, ...]      # INE EOA Galicia, media de cada mes
    coste_laboral_mes: float                    # INE ETCL del sector, media de cuatro trimestres
    competidores_300m: int                      # negocios del mismo sector a ≤ 300 m
    plazas_albergue_1km: int = 0


@dataclass(frozen=True)
class Supuesto:
    clave: str
    etiqueta: str
    valor: Any
    unidad: str
    origen: Origen
    fuente_id: str | None = None
    nota: str = ""
    editable: bool = True
    minimo: float | None = None
    maximo: float | None = None
    referencias: tuple[str, ...] = field(default_factory=tuple)
    # `unidad` es un código estable (la lógica de informes y frontend lo lee); `unidad_texto`, lo que se muestra
    unidad_texto: str = ""

    def __post_init__(self) -> None:
        if not self.unidad_texto:
            object.__setattr__(self, "unidad_texto", t(f"unidad.{self.unidad}"))


@dataclass(frozen=True)
class Defectos:
    ticket: float
    ticket_refs: tuple[str, ...]
    coste_variable: float
    empleados: float
    alquiler: float
    otros_fijos: float
    inversion: float
    meses_abiertos: tuple[bool, ...]
    captura_sector: float = 0.0     # parte de los peregrinos que pasan que compra en algún negocio del sector
    locales_dia: float = 0.0
    plazas: int = 0


TODO_EL_ANIO = (True,) * 12
MARZO_OCTUBRE = (False, False, True, True, True, True, True, True, True, True, False, False)

DEFECTOS: dict[Sector, Defectos] = {
    Sector.ALBERGUE: Defectos(
        ticket=15, ticket_refs=("ref-albergue-xunta", "ref-albergues-cyl"),
        coste_variable=0.15, empleados=2, alquiler=1500, otros_fijos=700, inversion=150_000,
        meses_abiertos=MARZO_OCTUBRE, plazas=30),
    Sector.BAR: Defectos(
        ticket=6, ticket_refs=("ref-gasto-usc",), coste_variable=0.32, empleados=2, alquiler=900, otros_fijos=500,
        inversion=60_000, meses_abiertos=TODO_EL_ANIO, captura_sector=0.25, locales_dia=30),
    Sector.RESTAURANTE: Defectos(
        ticket=15, ticket_refs=("ref-gasto-usc",),
        coste_variable=0.35, empleados=3, alquiler=1200, otros_fijos=700, inversion=120_000,
        meses_abiertos=TODO_EL_ANIO, captura_sector=0.12, locales_dia=15),
    Sector.TIENDA: Defectos(
        ticket=9, ticket_refs=("ref-gasto-usc",),
        coste_variable=0.72, empleados=1.5, alquiler=700, otros_fijos=400, inversion=50_000,
        meses_abiertos=TODO_EL_ANIO, captura_sector=0.12, locales_dia=40),
}

# Actividad CNAE de referencia del INE (EEE) y serie ETCL de coste laboral de cada sector
CNAE_REFERENCIA = {Sector.ALBERGUE: "5520", Sector.BAR: "5630", Sector.RESTAURANTE: "5610", Sector.TIENDA: None}
SERIE_ETCL = {Sector.ALBERGUE: "coste_laboral_etcl629", Sector.BAR: "coste_laboral_etcl622",
              Sector.RESTAURANTE: "coste_laboral_etcl622", Sector.TIENDA: "coste_laboral_etcl671"}


def captura_repartida(captura_sector: float, competidores: int) -> float:
    """La parte de los peregrinos que compra en el sector se reparte entre los negocios a ≤ 300 m más el nuevo."""
    return captura_sector / (competidores + 1)


def por_defecto(ctx: Contexto) -> list[Supuesto]:
    d = DEFECTOS[ctx.sector]
    s = ctx.sector
    out = [
        Supuesto("peregrinos_anuales", t("sup.peregrinos_anuales"), round(ctx.peregrinos_anuales), "peregrinos",
                 "modelo", "modelo-flujo", t("sup.peregrinos_anuales.nota"), minimo=0, maximo=2_000_000),
        Supuesto("reparto_mensual", t("sup.reparto_mensual"), [round(x, 4) for x in ctx.reparto_mensual],
                 "proporción", "oficial", "oficina-peregrino", t("sup.reparto_mensual.nota"), editable=False),
    ]
    if s is Sector.ALBERGUE:
        out += [
            Supuesto("plazas", t("sup.plazas"), d.plazas, "plazas", "supuesto", "supuesto", minimo=1, maximo=500),
            Supuesto("ocupacion_mensual", t("sup.ocupacion_mensual"), [round(x, 3) for x in ctx.ocupacion_albergues],
                     "proporción de plazas", "oficial", "ine-eoa", t("sup.ocupacion_mensual.nota"), editable=False),
            Supuesto("factor_ocupacion", t("sup.factor_ocupacion"), 1.0, "veces", "supuesto", "supuesto",
                     t("sup.factor_ocupacion.nota"), minimo=0, maximo=4),
        ]
    else:
        cap = captura_repartida(d.captura_sector, ctx.competidores_300m)
        variante = str(ctx.competidores_300m) if ctx.competidores_300m < 2 else "n"
        out += [
            Supuesto("captura_pct", t("sup.captura_pct"), round(cap, 4), "proporción de los que pasan", "modelo",
                     "supuesto", t(f"sup.captura_pct.nota.{variante}", pct=pct(d.captura_sector),
                                   articulo=t(f"sector.un.{s.value}"), n=ctx.competidores_300m),
                     minimo=0, maximo=1),
            Supuesto("clientes_locales_dia", t("sup.clientes_locales_dia"), d.locales_dia, "clientes/día", "supuesto",
                     "supuesto", t("sup.clientes_locales_dia.nota"), minimo=0, maximo=2000),
        ]
    out += [
        Supuesto("ticket_medio", t("sup.ticket_medio.albergue" if s is Sector.ALBERGUE else "sup.ticket_medio"),
                 d.ticket, "€", "supuesto", "supuesto", t(f"sup.ticket_medio.nota.{s.value}"), minimo=0, maximo=500,
                 referencias=d.ticket_refs),
        Supuesto("meses_abiertos", t("sup.meses_abiertos"), list(d.meses_abiertos), "mes", "supuesto", "supuesto",
                 t("sup.meses_abiertos.nota.albergue") if s is Sector.ALBERGUE else ""),
        Supuesto("coste_variable_pct", t("sup.coste_variable_pct"), d.coste_variable, "proporción de las ventas",
                 "supuesto", "supuesto", t("sup.coste_variable_pct.nota"), minimo=0, maximo=1),
        Supuesto("empleados", t("sup.empleados"), d.empleados, "personas", "supuesto", "supuesto", minimo=0, maximo=50),
        Supuesto("coste_empleado_mes", t("sup.coste_empleado_mes"), round(ctx.coste_laboral_mes), "€/mes", "oficial",
                 "ine-etcl", t("sup.coste_empleado_mes.nota"), minimo=0, maximo=20_000),
        Supuesto("alquiler_mes", t("sup.alquiler_mes"), d.alquiler, "€/mes", "supuesto", "supuesto", minimo=0,
                 maximo=50_000),
        Supuesto("otros_fijos_mes", t("sup.otros_fijos_mes"), d.otros_fijos, "€/mes", "supuesto", "supuesto",
                 t("sup.otros_fijos_mes.nota"), minimo=0, maximo=50_000),
        Supuesto("inversion_inicial", t("sup.inversion_inicial"), d.inversion, "€", "supuesto", "supuesto",
                 t("sup.inversion_inicial.nota"), minimo=0, maximo=10_000_000),
    ]
    return out


def resolver(ctx: Contexto, cambios: dict[str, Any]) -> tuple[Supuestos, list[Supuesto]]:
    """Aplica los cambios del usuario a los valores por defecto y construye los supuestos del simulador.

    Las claves no editables o desconocidas se rechazan: el usuario no puede cambiar un dato oficial sin que se note.
    """
    base = {x.clave: x for x in por_defecto(ctx)}
    for k in cambios:
        if k not in base:
            raise ValueError(t("err.supuesto_desconocido", clave=k))
        if not base[k].editable:
            raise ValueError(t("err.dato_oficial", etiqueta=base[k].etiqueta))
    finales = []
    for clave, x in base.items():
        if clave in cambios and cambios[clave] != x.valor:
            v = cambios[clave]
            numerico = isinstance(x.valor, (int, float)) and not isinstance(x.valor, bool)
            if numerico:
                # un int de Python nunca es infinito (y float() de uno enorme desborda): solo se mira el float
                if not isinstance(v, (int, float)) or isinstance(v, bool) or (isinstance(v, float) and not math.isfinite(v)):
                    raise ValueError(t("err.numero", etiqueta=x.etiqueta))
                if (x.minimo is not None and v < x.minimo) or (x.maximo is not None and v > x.maximo):
                    raise ValueError(t("err.entre", etiqueta=x.etiqueta, min=cifra(x.minimo), max=cifra(x.maximo))
                                     if x.maximo is not None else t("err.minimo", etiqueta=x.etiqueta,
                                                                    min=cifra(x.minimo)))
            if clave == "plazas" and v != int(v):
                raise ValueError(t("err.entero", etiqueta=x.etiqueta))
            if clave == "meses_abiertos" and (len(v) != 12 or not all(isinstance(b, bool) for b in v)):
                raise ValueError(t("err.meses_12", etiqueta=x.etiqueta))
            finales.append(Supuesto(x.clave, x.etiqueta, v, x.unidad, "usuario", None, x.nota, x.editable,
                                    x.minimo, x.maximo, x.referencias))
        else:
            finales.append(x)
    v = {x.clave: x.valor for x in finales}
    sup = Supuestos(
        sector=ctx.sector,
        peregrinos_anuales=float(v["peregrinos_anuales"]),
        reparto_mensual=tuple(ctx.reparto_mensual),
        ticket_medio=float(v["ticket_medio"]),
        meses_abiertos=tuple(bool(b) for b in v["meses_abiertos"]),
        coste_variable_pct=float(v["coste_variable_pct"]),
        empleados=float(v["empleados"]),
        coste_empleado_mes=float(v["coste_empleado_mes"]),
        alquiler_mes=float(v["alquiler_mes"]),
        otros_fijos_mes=float(v["otros_fijos_mes"]),
        inversion_inicial=float(v["inversion_inicial"]),
        captura_pct=float(v.get("captura_pct", 0.0)),
        clientes_locales_dia=float(v.get("clientes_locales_dia", 0.0)),
        plazas=int(v.get("plazas", 0)),
        ocupacion_mensual=tuple(ctx.ocupacion_albergues) if ctx.sector is Sector.ALBERGUE else None,
        factor_ocupacion=float(v.get("factor_ocupacion", 1.0)),
    )
    return sup, finales


def reparto_desde_conteos(conteos: list[float]) -> tuple[float, ...]:
    total = sum(conteos)
    if len(conteos) != 12 or total <= 0:
        raise ValueError("hacen falta 12 meses con algún peregrino")
    return tuple(c / total for c in conteos)


def ocupacion_media_por_mes(serie: list[tuple[str, float]]) -> tuple[float, ...]:
    """Media de cada mes del año a partir de una serie 'AAAA-MNN' → valor."""
    sumas, n = [0.0] * 12, [0] * 12
    for periodo, valor in serie:
        m = int(periodo.split("-M")[1]) - 1
        sumas[m] += valor
        n[m] += 1
    if not all(n):
        raise ValueError("la serie de ocupación no cubre los doce meses")
    return tuple(s / k for s, k in zip(sumas, n, strict=True))


def pico_diario(peregrinos_anuales: float, reparto: tuple[float, ...]) -> float:
    """Peregrinos al día en el mes de más paso."""
    return max(peregrinos_anuales * r / d for r, d in zip(reparto, DIAS_MES, strict=True))
