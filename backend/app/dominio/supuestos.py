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
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from app.dominio.viabilidad import DIAS_MES, Sector, Supuestos
from app.i18n import cifra, pct, t

Origen = Literal["oficial", "modelo", "supuesto", "usuario"]
# Supuestos que dependen del punto: no se copian de un punto a otro (comparador, cambio de punto)
SUPUESTOS_DEL_PUNTO = frozenset({"peregrinos_anuales", "captura_pct", "precio_alquiler_m2", "precio_compra_m2",
                                 "clientes_locales_dia"})
# Superficie de un albergue por plaza: dormitorios, baños, cocina y zonas comunes
M2_POR_PLAZA = 8
ALQUILER, COMPRA = 0, 1   # valores de «local_en_propiedad»


@dataclass(frozen=True)
class Inmueble:
    """Precio del inmueble en el municipio del punto (tabla precio_inmueble, ver pipeline/camino_etl/costes.py)."""

    municipio: str
    alquiler_m2: float          # €/m²/mes de vivienda en contrato nuevo, con P25 y P75
    alquiler_p25: float
    alquiler_p75: float
    sustituto: bool             # sin contratos suficientes: mediana de su provincia y tamaño
    relacion_local: float       # valor catastral del m² de local / el de vivienda colectiva, mismo municipio
    compra_m2: float            # €/m² de vivienda libre, con P25 y P75
    compra_p25: float
    compra_p75: float


@dataclass(frozen=True)
class Contexto:
    """Lo que la base de datos sabe del punto elegido."""

    sector: Sector
    peregrinos_anuales: float
    reparto_mensual: tuple[float, ...]          # cuotas oficiales por mes (suman 1)
    ocupacion_albergues: tuple[float, ...]      # INE EOA Galicia, media de cada mes
    coste_laboral_mes: float                    # INE ETCL del sector, media de cuatro trimestres
    competidores: int                           # negocios del mismo sector a ≤ 1 km (unos 12 minutos a pie)
    plazas_albergue_1km: int = 0
    plazas_albergue_5km: int = 0
    # mediana gallega de peregrinos al año por plaza de albergue a ≤ 5 km (referencia de la ocupación del INE)
    peregrinos_por_plaza_galicia: float | None = None
    inmueble: Inmueble | None = None
    # INE EEE 2024 de la actividad (CNAE a 2 dígitos): consumos_pct, arrendamientos_pct, serv_ext_sin_alquiler_pct
    gastos_sector: dict[str, float] = field(default_factory=dict)
    # Acoplamiento con el modelo espacial/ML (opcional: si es None, usa el respaldo determinista)
    cuota_huff: float | None = None
    comp_efectiva_eb: float | None = None
    demanda_local_est: float | None = None
    factor_etapa: float | None = None
    completitud_osm: float | None = None
    es_fin_etapa: bool = False
    dist_fin_etapa_km: float | None = None
    contratos_inmueble: int | None = None
    variacion_ruta_3a: float | None = None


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
    superficie: float = 0.0         # m² (el albergue va por plazas)
    captura_sector: float = 0.0     # parte de los peregrinos que pasan que compra en algún negocio del sector
    clientes_persona: float = 0.0   # clientes al día que puede atender cada persona trabajando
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
        inversion=60_000, superficie=80, meses_abiertos=TODO_EL_ANIO, captura_sector=0.25, locales_dia=30, clientes_persona=60),
    Sector.RESTAURANTE: Defectos(
        ticket=15, ticket_refs=("ref-gasto-usc",),
        coste_variable=0.35, empleados=3, alquiler=1200, otros_fijos=700, inversion=120_000, superficie=150,
        meses_abiertos=TODO_EL_ANIO, captura_sector=0.12, locales_dia=15, clientes_persona=25),
    Sector.TIENDA: Defectos(
        ticket=9, ticket_refs=("ref-gasto-usc",),
        coste_variable=0.72, empleados=1.5, alquiler=700, otros_fijos=400, inversion=50_000, superficie=60,
        meses_abiertos=TODO_EL_ANIO, captura_sector=0.12, locales_dia=40, clientes_persona=70),
}

# Actividad CNAE de referencia del INE (EEE) y serie ETCL de coste laboral de cada sector
CNAE_REFERENCIA = {Sector.ALBERGUE: "5520", Sector.BAR: "5630", Sector.RESTAURANTE: "5610", Sector.TIENDA: None}
SERIE_ETCL = {Sector.ALBERGUE: "coste_laboral_etcl629", Sector.BAR: "coste_laboral_etcl622",
              Sector.RESTAURANTE: "coste_laboral_etcl622", Sector.TIENDA: "coste_laboral_etcl671"}
# Actividad a 2 dígitos con desglose de gastos en la EEE (servicios exteriores, arrendamientos)
CNAE_GASTOS = {Sector.ALBERGUE: "55", Sector.BAR: "56", Sector.RESTAURANTE: "56", Sector.TIENDA: "47"}


def _e(x: float, dec: int = 2) -> str:
    return cifra(round(x, dec))


def _supuestos_local(ctx: Contexto, d: Defectos) -> list[Supuesto]:
    """Superficie, alquiler y compra del local con el precio del municipio; sin él, el alquiler fijo de antes."""
    s, im = ctx.sector, ctx.inmueble
    if im is None:
        return [Supuesto("alquiler_mes", t("sup.alquiler_mes"), d.alquiler, "€/mes", "supuesto", "supuesto",
                         minimo=0, maximo=50_000)]
    albergue = s is Sector.ALBERGUE
    sup_m2 = M2_POR_PLAZA * d.plazas if albergue else d.superficie
    rel = 1.0 if albergue else im.relacion_local
    alq, compra = im.alquiler_m2 * rel, im.compra_m2 * rel
    datos = {"municipio": im.municipio, "base": _e(im.alquiler_m2), "rel": _e(rel), "p25": _e(im.alquiler_p25 * rel),
             "p75": _e(im.alquiler_p75 * rel), "c25": cifra(round(im.compra_p25 * rel, -1)),
             "c75": cifra(round(im.compra_p75 * rel, -1))}
    sustituto = t("sup.inmueble.sustituto", municipio=im.municipio) if im.sustituto else ""
    nota_alq = " ".join(x for x in (t(f"sup.precio_alquiler_m2.nota.{'vivienda' if albergue else 'local'}", **datos),
                                    sustituto) if x)
    nota_compra = " ".join(x for x in (t(f"sup.precio_compra_m2.nota.{'vivienda' if albergue else 'local'}", **datos),
                                       sustituto) if x)
    g = ctx.gastos_sector
    nota_mes = t("sup.alquiler_mes.nota")
    if "arrendamientos_pct" in g:
        nota_mes += " " + t("sup.alquiler_mes.nota.ine", ambito=t(f"gasto.ambito.{CNAE_GASTOS[s]}"),
                            pct=pct(g["arrendamientos_pct"], 1))
    return [
        Supuesto("superficie_m2", t("sup.superficie_m2"), sup_m2, "m²", "supuesto", "supuesto",
                 t("sup.superficie_m2.nota.albergue" if albergue else "sup.superficie_m2.nota", m2=M2_POR_PLAZA),
                 minimo=5, maximo=10_000),
        Supuesto("local_en_propiedad", t("sup.local_en_propiedad"), ALQUILER, "régimen", "supuesto", "supuesto",
                 t("sup.local_en_propiedad.nota"), minimo=0, maximo=1),
        Supuesto("precio_alquiler_m2", t("sup.precio_alquiler_m2"), round(alq, 2), "€/m²/mes", "modelo",
                 "mivau-serpavi", nota_alq, minimo=0, maximo=200, referencias=("xunta-fianzas", "catastro-estadistica")),
        Supuesto("alquiler_mes", t("sup.alquiler_mes"), round(sup_m2 * alq, -1), "€/mes", "modelo", "mivau-serpavi",
                 nota_mes, minimo=0, maximo=50_000, referencias=("ine-eee",)),
        Supuesto("precio_compra_m2", t("sup.precio_compra_m2"), round(compra, -1), "€/m²", "modelo",
                 "mivau-valor-tasado", nota_compra, minimo=0, maximo=20_000,
                 referencias=("mivau-serpavi", "catastro-estadistica")),
        Supuesto("compra_local", t("sup.compra_local"), 0, "€", "modelo", "mivau-valor-tasado",
                 t("sup.compra_local.nota.alquiler"), editable=False),
    ]


EMPLEADOS_MAX = 8.0


def demanda_media_dia(peregrinos: float, reparto: tuple[float, ...] | list[float], abiertos: tuple[bool, ...] | list[bool],
                      captura: float, locales: float) -> float:
    """Clientes de un día abierto medio: los peregrinos que pasan en los meses abiertos, por la captura, más los locales."""
    dias = sum(DIAS_MES[m] for m in range(12) if abiertos[m])
    if not dias:
        return 0.0
    pasan = peregrinos * sum(reparto[m] for m in range(12) if abiertos[m])
    return pasan / dias * captura + locales


def equipo_para(demanda_dia: float, capacidad: float, minimo: float) -> float:
    """Personas para atender la demanda de un día abierto medio, en medias jornadas, sin bajar del mínimo del sector.

    No se dimensiona para el pico: en los meses fuertes el equipo se queda corto (y el cálculo topa con su capacidad),
    que es lo que pasa cuando no se contrata solo para la temporada.
    """
    if capacidad <= 0:
        return minimo
    return min(EMPLEADOS_MAX, max(minimo, math.ceil(2 * demanda_dia / capacidad) / 2))


FACTOR_OCUPACION_MIN, FACTOR_OCUPACION_MAX = 0.5, 1.6


def factor_ocupacion(peregrinos: float, plazas_zona: int, plazas: int, referencia: float) -> float:
    """Ocupación del punto frente a la media gallega del INE, según los peregrinos que pasan por cada plaza.

    Peregrinos al año por plaza de albergue a ≤ 5 km (contando las nuevas) frente a la mediana gallega. Se toma
    la raíz cuadrada porque los peregrinos se reparten entre pueblos cercanos y no duermen todos donde pasan;
    se acota entre 0,5 y 1,6 veces la media.
    """
    if referencia <= 0 or plazas + plazas_zona <= 0:
        return 1.0
    r = (peregrinos / (plazas_zona + plazas)) / referencia
    return round(min(FACTOR_OCUPACION_MAX, max(FACTOR_OCUPACION_MIN, math.sqrt(max(r, 0.0)))), 2)


def captura_repartida(captura_sector: float, competidores: int) -> float:
    """La parte de los peregrinos que compra en el sector se reparte entre los negocios a ≤ 1 km (unos 12 minutos a pie) más el nuevo."""
    return captura_sector / (competidores + 1)


def _supuesto_equipo(ctx: Contexto, peregrinos: float, captura: float, locales: float, capacidad: float,
                     abiertos: tuple[bool, ...] | list[bool]) -> Supuesto:
    d = DEFECTOS[ctx.sector]
    dem = demanda_media_dia(peregrinos, ctx.reparto_mensual, abiertos, captura, locales)
    n = equipo_para(dem, capacidad, d.empleados)
    return Supuesto("empleados", t("sup.empleados"), n, "personas", "modelo", "modelo-flujo",
                    t("sup.empleados.nota.modelo", demanda=cifra(round(dem)), cap=cifra(round(capacidad)),
                      minimo=_e(d.empleados), max=_e(EMPLEADOS_MAX)),
                    minimo=0, maximo=50)


def _supuesto_factor(ctx: Contexto, peregrinos: float, plazas: int) -> Supuesto:
    ref = ctx.peregrinos_por_plaza_galicia
    if not ref:
        return Supuesto("factor_ocupacion", t("sup.factor_ocupacion"), 1.0, "veces", "supuesto", "supuesto",
                        t("sup.factor_ocupacion.nota"), minimo=0, maximo=4)
    f_base = factor_ocupacion(peregrinos, ctx.plazas_albergue_5km, plazas, ref)
    por_plaza = peregrinos / max(1, ctx.plazas_albergue_5km + plazas)
    if ctx.factor_etapa is not None:
        f = round(min(FACTOR_OCUPACION_MAX, max(FACTOR_OCUPACION_MIN, f_base * ctx.factor_etapa)), 2)
        nota = t("sup.factor_ocupacion.nota.etapa", plazas=cifra(ctx.plazas_albergue_5km),
                 por_plaza=cifra(round(por_plaza)), ref=cifra(round(ref)), etapa=_e(ctx.factor_etapa), f=_e(f))
        return Supuesto("factor_ocupacion", t("sup.factor_ocupacion"), f, "veces", "modelo", "modelo-oportunidad",
                        nota, minimo=0, maximo=4, referencias=("modelo-flujo", "feaacs-etapas"))
    return Supuesto("factor_ocupacion", t("sup.factor_ocupacion"), f_base, "veces", "modelo", "modelo-flujo",
                    t("sup.factor_ocupacion.nota.modelo", plazas=cifra(ctx.plazas_albergue_5km),
                      por_plaza=cifra(round(por_plaza)), ref=cifra(round(ref)), f=_e(f_base)),
                    minimo=0, maximo=4)


def por_defecto(ctx: Contexto) -> list[Supuesto]:
    d = DEFECTOS[ctx.sector]
    s = ctx.sector
    g = ctx.gastos_sector
    ambito = t(f"gasto.ambito.{CNAE_GASTOS[s]}")
    if "consumos_pct" in g:
        # media nacional de la actividad: compras de mercancía y materias primas (sin servicios exteriores) / ventas
        coste_variable = Supuesto("coste_variable_pct", t("sup.coste_variable_pct"), round(g["consumos_pct"], 2),
                                  "proporción de las ventas", "modelo", "ine-eee",
                                  t("sup.coste_variable_pct.nota.ine", ambito=ambito), minimo=0, maximo=1)
    else:
        coste_variable = Supuesto("coste_variable_pct", t("sup.coste_variable_pct"), d.coste_variable,
                                  "proporción de las ventas", "supuesto", "supuesto", t("sup.coste_variable_pct.nota"),
                                  minimo=0, maximo=1)
    nota_fijos = t("sup.otros_fijos_mes.nota")
    if "serv_ext_sin_alquiler_pct" in g:
        nota_fijos += " " + t("sup.otros_fijos_mes.nota.ine", ambito=ambito, pct=pct(g["serv_ext_sin_alquiler_pct"], 0))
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
            _supuesto_factor(ctx, ctx.peregrinos_anuales, d.plazas),
        ]
    else:
        if ctx.cuota_huff is not None:
            cap = d.captura_sector * ctx.cuota_huff
            sup_cap = Supuesto("captura_pct", t("sup.captura_pct"), round(cap, 4), "proporción de los que pasan",
                               "modelo", "modelo-oportunidad",
                               t("sup.captura_pct.nota.huff", articulo=t(f"sector.un.{s.value}"), n=ctx.competidores),
                               minimo=0, maximo=1, referencias=("osm", "feaacs-etapas"))
        else:
            cap = captura_repartida(d.captura_sector, ctx.competidores)
            variante = str(ctx.competidores) if ctx.competidores < 2 else "n"
            sup_cap = Supuesto("captura_pct", t("sup.captura_pct"), round(cap, 4), "proporción de los que pasan",
                               "modelo", "supuesto",
                               t(f"sup.captura_pct.nota.{variante}", pct=pct(d.captura_sector),
                                 articulo=t(f"sector.un.{s.value}"), n=ctx.competidores),
                               minimo=0, maximo=1)
        if ctx.demanda_local_est is not None:
            loc = round(ctx.demanda_local_est, 1)
            sup_loc = Supuesto("clientes_locales_dia", t("sup.clientes_locales_dia"), loc, "clientes/día", "modelo",
                               "modelo-oportunidad", t("sup.clientes_locales_dia.nota.modelo"), minimo=0, maximo=2000,
                               referencias=("ine-censo-rejilla", "ine-vte", "ine-codem-dinamismo"))
        else:
            loc = d.locales_dia
            sup_loc = Supuesto("clientes_locales_dia", t("sup.clientes_locales_dia"), loc, "clientes/día", "supuesto",
                               "supuesto", t("sup.clientes_locales_dia.nota"), minimo=0, maximo=2000)
        out += [sup_cap, sup_loc]
    out += [
        Supuesto("ticket_medio", t("sup.ticket_medio.albergue" if s is Sector.ALBERGUE else "sup.ticket_medio"),
                 d.ticket, "€", "supuesto", "supuesto", t(f"sup.ticket_medio.nota.{s.value}"), minimo=0, maximo=500,
                 referencias=d.ticket_refs),
        Supuesto("meses_abiertos", t("sup.meses_abiertos"), list(d.meses_abiertos), "mes", "supuesto", "supuesto",
                 t("sup.meses_abiertos.nota.albergue") if s is Sector.ALBERGUE else ""),
        coste_variable,
        Supuesto("empleados", t("sup.empleados"), d.empleados, "personas", "supuesto", "supuesto", minimo=0, maximo=50)
        if s is Sector.ALBERGUE else
        _supuesto_equipo(ctx, ctx.peregrinos_anuales, cap, loc, d.clientes_persona, d.meses_abiertos),
    ]
    if s is not Sector.ALBERGUE:
        out.append(Supuesto("capacidad_persona_dia", t("sup.capacidad_persona_dia"), d.clientes_persona,
                            "clientes/día por persona", "supuesto", "supuesto",
                            t(f"sup.capacidad_persona_dia.nota.{s.value}"), minimo=1, maximo=1000))
    out += [
        Supuesto("coste_empleado_mes", t("sup.coste_empleado_mes"), round(ctx.coste_laboral_mes), "€/mes", "oficial",
                 "ine-etcl", t("sup.coste_empleado_mes.nota"), minimo=0, maximo=20_000),
        *_supuestos_local(ctx, d),
        Supuesto("otros_fijos_mes", t("sup.otros_fijos_mes"), d.otros_fijos, "€/mes", "supuesto", "supuesto",
                 nota_fijos, minimo=0, maximo=50_000, referencias=("ine-eee",) if g else ()),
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
            raise ValueError(t("err.supuesto_desconocido", clave=str(k)[:64]))
        if k == "compra_local":
            raise ValueError(t("err.calculado", etiqueta=base[k].etiqueta))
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
            if clave in ("plazas", "local_en_propiedad") and v != int(v):
                raise ValueError(t("err.entero", etiqueta=x.etiqueta))
            if clave == "meses_abiertos" and (not isinstance(v, list) or len(v) != 12 or not all(isinstance(b, bool) for b in v)):
                raise ValueError(t("err.meses_12", etiqueta=x.etiqueta))
            finales.append(Supuesto(x.clave, x.etiqueta, v, x.unidad, "usuario", None, x.nota, x.editable,
                                    x.minimo, x.maximo, x.referencias))
        else:
            finales.append(x)
    finales = _local_derivado(ctx, cambios, finales)
    finales = _ocupacion_derivada(ctx, cambios, finales)
    finales = _equipo_derivado(ctx, cambios, finales)
    v = {x.clave: x.valor for x in finales}
    inversion = float(v["inversion_inicial"]) + float(v.get("compra_local", 0))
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
        inversion_inicial=inversion,
        captura_pct=float(v.get("captura_pct", 0.0)),
        clientes_locales_dia=float(v.get("clientes_locales_dia", 0.0)),
        plazas=int(v.get("plazas", 0)),
        ocupacion_mensual=tuple(ctx.ocupacion_albergues) if ctx.sector is Sector.ALBERGUE else None,
        factor_ocupacion=float(v.get("factor_ocupacion", 1.0)),
        capacidad_persona_dia=float(v.get("capacidad_persona_dia", 0.0)),
    )
    return sup, finales


def _local_derivado(ctx: Contexto, cambios: dict[str, Any], finales: list[Supuesto]) -> list[Supuesto]:
    """Recalcula lo que sale de otros supuestos: superficie del albergue (por plazas), alquiler y compra del local."""
    if ctx.inmueble is None:
        return finales
    v = {x.clave: x.valor for x in finales}
    nuevos: dict[str, dict[str, Any]] = {}
    superficie = float(v["superficie_m2"])
    if ctx.sector is Sector.ALBERGUE and "superficie_m2" not in cambios:
        superficie = M2_POR_PLAZA * int(v["plazas"])
        nuevos["superficie_m2"] = {"valor": superficie}
    compra = int(v["local_en_propiedad"]) == COMPRA
    if compra:
        nuevos["alquiler_mes"] = {"valor": 0, "nota": t("sup.alquiler_mes.nota.compra"), "editable": False}
        nuevos["compra_local"] = {"valor": round(superficie * float(v["precio_compra_m2"]), -2),
                                  "nota": t("sup.compra_local.nota.compra")}
    elif "alquiler_mes" not in cambios:
        nuevos["alquiler_mes"] = {"valor": round(superficie * float(v["precio_alquiler_m2"]), -1)}
    return [replace(x, **nuevos[x.clave]) if x.clave in nuevos else x for x in finales]


def _equipo_derivado(ctx: Contexto, cambios: dict[str, Any], finales: list[Supuesto]) -> list[Supuesto]:
    """El equipo por defecto sigue a la demanda (peregrinos, captura, locales, capacidad, meses), salvo que lo fijes."""
    if ctx.sector is Sector.ALBERGUE or "empleados" in cambios:
        return finales
    if not ({"peregrinos_anuales", "captura_pct", "clientes_locales_dia", "capacidad_persona_dia", "meses_abiertos"}
            & set(cambios)):
        return finales
    v = {x.clave: x.valor for x in finales}
    nuevo = _supuesto_equipo(ctx, float(v["peregrinos_anuales"]), float(v["captura_pct"]),
                             float(v["clientes_locales_dia"]), float(v["capacidad_persona_dia"]), v["meses_abiertos"])
    return [nuevo if x.clave == "empleados" else x for x in finales]


def _ocupacion_derivada(ctx: Contexto, cambios: dict[str, Any], finales: list[Supuesto]) -> list[Supuesto]:
    """El factor de ocupación del albergue sigue a las plazas y a los peregrinos, salvo que lo fije el usuario."""
    if ctx.sector is not Sector.ALBERGUE or "factor_ocupacion" in cambios or not ctx.peregrinos_por_plaza_galicia:
        return finales
    if not ({"plazas", "peregrinos_anuales"} & set(cambios)):
        return finales
    v = {x.clave: x.valor for x in finales}
    nuevo = _supuesto_factor(ctx, float(v["peregrinos_anuales"]), int(v["plazas"]))
    return [nuevo if x.clave == "factor_ocupacion" else x for x in finales]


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
