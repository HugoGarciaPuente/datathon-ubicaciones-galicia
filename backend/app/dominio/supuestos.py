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

Origen = Literal["oficial", "modelo", "supuesto", "usuario"]
# Supuestos que dependen del punto: no se copian de un punto a otro (comparador, cambio de punto)
SUPUESTOS_DEL_PUNTO = frozenset({"peregrinos_anuales", "captura_pct"})
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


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


@dataclass(frozen=True)
class Defectos:
    ticket: float
    ticket_nota: str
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
        ticket=15, ticket_nota="Precio por plaza y noche. Referencias: 10 € en la red pública de la Xunta; 13-22 € "
        "de gasto por noche en albergues del Camino Francés en Castilla y León (2025).",
        ticket_refs=("ref-albergue-xunta", "ref-albergues-cyl"),
        coste_variable=0.15, empleados=2, alquiler=1500, otros_fijos=700, inversion=150_000,
        meses_abiertos=MARZO_OCTUBRE, plazas=30),
    Sector.BAR: Defectos(
        ticket=6, ticket_nota="Gasto por visita. Referencia: unos 50 € al día por peregrino, el 61 % en comida y bebida.",
        ticket_refs=("ref-gasto-usc",), coste_variable=0.32, empleados=2, alquiler=900, otros_fijos=500,
        inversion=60_000, meses_abiertos=TODO_EL_ANIO, captura_sector=0.25, locales_dia=30),
    Sector.RESTAURANTE: Defectos(
        ticket=15, ticket_nota="Gasto por comensal (menú del peregrino y carta).", ticket_refs=("ref-gasto-usc",),
        coste_variable=0.35, empleados=3, alquiler=1200, otros_fijos=700, inversion=120_000,
        meses_abiertos=TODO_EL_ANIO, captura_sector=0.12, locales_dia=15),
    Sector.TIENDA: Defectos(
        ticket=9, ticket_nota="Compra media (agua, fruta, avituallamiento).", ticket_refs=("ref-gasto-usc",),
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
        Supuesto("peregrinos_anuales", "Peregrinos que pasan al año", round(ctx.peregrinos_anuales), "peregrinos",
                 "modelo", "modelo-flujo",
                 "Compostelas de 2025 de los inicios oficiales que quedan aguas arriba de este punto. Es un mínimo: "
                 "no cuenta a quien no pide la compostela.", minimo=0, maximo=2_000_000),
        Supuesto("reparto_mensual", "Reparto de los peregrinos por mes", [round(x, 4) for x in ctx.reparto_mensual],
                 "proporción", "oficial", "oficina-peregrino",
                 "Compostelas entregadas cada mes de 2025.", editable=False),
    ]
    if s is Sector.ALBERGUE:
        out += [
            Supuesto("plazas", "Plazas", d.plazas, "plazas", "supuesto", "supuesto", minimo=1, maximo=500),
            Supuesto("ocupacion_mensual", "Ocupación de referencia por mes",
                     [round(x, 3) for x in ctx.ocupacion_albergues], "proporción de plazas", "oficial", "ine-eoa",
                     "Media de los albergues de Galicia en ese mes (INE, últimos tres años).", editable=False),
            Supuesto("factor_ocupacion", "Ocupación frente a la media gallega", 1.0, "veces", "supuesto", "supuesto",
                     "1 = como la media de Galicia; 1,5 = un 50 % más llena. Un albergue en final de etapa suele "
                     "superar la media.", minimo=0, maximo=4),
        ]
    else:
        cap = captura_repartida(d.captura_sector, ctx.competidores_300m)
        out += [
            Supuesto("captura_pct", "Peregrinos que entran", round(cap, 4), "proporción de los que pasan", "modelo",
                     "supuesto",
                     f"Supone que el {d.captura_sector:.0%} de los peregrinos compra en un {s.value} al pasar y que se "
                     f"reparten entre los {ctx.competidores_300m} que ya hay a 300 m o menos y el nuevo.",
                     minimo=0, maximo=1),
            Supuesto("clientes_locales_dia", "Clientes locales al día", d.locales_dia, "clientes/día", "supuesto",
                     "supuesto", "Vecinos y visitantes que no son peregrinos. Depende del pueblo: cámbialo.",
                     minimo=0, maximo=2000),
        ]
    out += [
        Supuesto("ticket_medio", "Precio por plaza" if s is Sector.ALBERGUE else "Ticket medio", d.ticket, "€",
                 "supuesto", "supuesto", d.ticket_nota, minimo=0, maximo=500, referencias=d.ticket_refs),
        Supuesto("meses_abiertos", "Meses abiertos", list(d.meses_abiertos), "mes", "supuesto", "supuesto",
                 "Muchos albergues privados cierran en invierno." if s is Sector.ALBERGUE else ""),
        Supuesto("coste_variable_pct", "Coste variable", d.coste_variable, "proporción de las ventas", "supuesto",
                 "supuesto", "Mercancía, materias primas, lavandería, comisiones de reserva.", minimo=0, maximo=1),
        Supuesto("empleados", "Personas trabajando (incluido el titular)", d.empleados, "personas", "supuesto",
                 "supuesto", minimo=0, maximo=50),
        Supuesto("coste_empleado_mes", "Coste por persona y mes", round(ctx.coste_laboral_mes), "€/mes", "oficial",
                 "ine-etcl", "Coste laboral medio del sector en España (salario y cotizaciones), media de los cuatro "
                 "últimos trimestres. Incluye contratos a tiempo parcial.", minimo=0, maximo=20_000),
        Supuesto("alquiler_mes", "Alquiler", d.alquiler, "€/mes", "supuesto", "supuesto", minimo=0, maximo=50_000),
        Supuesto("otros_fijos_mes", "Otros costes fijos", d.otros_fijos, "€/mes", "supuesto", "supuesto",
                 "Suministros, seguros, gestoría, licencias, mantenimiento.", minimo=0, maximo=50_000),
        Supuesto("inversion_inicial", "Inversión inicial", d.inversion, "€", "supuesto", "supuesto",
                 "Obra, equipamiento, licencias y fondo de maniobra.", minimo=0, maximo=10_000_000),
    ]
    return out


def _cifra(x: float | None) -> str:
    """Cifra para un mensaje: 2.000.000, no 2e+06."""
    return f"{x:,.0f}".replace(",", ".") if x is not None and x == int(x) else f"{x:g}".replace(".", ",")


def resolver(ctx: Contexto, cambios: dict[str, Any]) -> tuple[Supuestos, list[Supuesto]]:
    """Aplica los cambios del usuario a los valores por defecto y construye los supuestos del simulador.

    Las claves no editables o desconocidas se rechazan: el usuario no puede cambiar un dato oficial sin que se note.
    """
    base = {x.clave: x for x in por_defecto(ctx)}
    for k in cambios:
        if k not in base:
            raise ValueError(f"supuesto desconocido: {k}")
        if not base[k].editable:
            raise ValueError(f"«{base[k].etiqueta}» es un dato oficial y no se puede cambiar")
    finales = []
    for clave, x in base.items():
        if clave in cambios and cambios[clave] != x.valor:
            v = cambios[clave]
            numerico = isinstance(x.valor, (int, float)) and not isinstance(x.valor, bool)
            if numerico:
                # un int de Python nunca es infinito (y float() de uno enorme desborda): solo se mira el float
                if not isinstance(v, (int, float)) or isinstance(v, bool) or (isinstance(v, float) and not math.isfinite(v)):
                    raise ValueError(f"«{x.etiqueta}» debe ser un número")
                if (x.minimo is not None and v < x.minimo) or (x.maximo is not None and v > x.maximo):
                    rango = (f"entre {_cifra(x.minimo)} y {_cifra(x.maximo)}" if x.maximo is not None
                             else f"mayor o igual que {_cifra(x.minimo)}")
                    raise ValueError(f"«{x.etiqueta}» debe estar {rango}")
            if clave == "plazas" and v != int(v):
                raise ValueError("«Plazas» debe ser un número entero")
            if clave == "meses_abiertos" and (len(v) != 12 or not all(isinstance(b, bool) for b in v)):
                raise ValueError("«Meses abiertos» necesita 12 valores verdadero/falso")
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
