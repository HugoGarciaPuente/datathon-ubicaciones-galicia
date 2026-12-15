"""Motor de viabilidad de un negocio en un punto del Camino.

Dominio puro: sin base de datos, sin HTTP. Recibe supuestos ya resueltos (cada uno con su origen en la capa
de aplicación) y devuelve la cuenta de resultados mensual de un año tipo, el punto de equilibrio, los meses
hasta recuperar la inversión y la sensibilidad de cada variable.

Convenciones:
- Euros corrientes, sin IVA, antes de impuestos y amortizaciones (resultado ≈ EBITDA).
- Año tipo de 365 días; cada mes con sus días naturales.
- Albergue: la unidad de venta es la plaza-noche; el "ticket" es el precio por plaza.
- Resto: la unidad de venta es el cliente; demanda = peregrinos que pasan × captura + clientes locales, con un tope
  de clientes al día por persona trabajando (lo que el equipo puede atender).
- Meses cerrados: sin ventas, sin costes variables ni de personal (contratación de temporada); el alquiler y
  los otros costes fijos se pagan los doce meses.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum

from app.i18n import t

DIAS_MES: tuple[int, ...] = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
HORIZONTE_MESES = 120  # más allá de 10 años, "no se recupera" es la respuesta honesta


class Sector(StrEnum):
    ALBERGUE = "albergue"
    BAR = "bar"
    RESTAURANTE = "restaurante"
    TIENDA = "tienda"


@dataclass(frozen=True)
class Supuestos:
    sector: Sector
    peregrinos_anuales: float
    reparto_mensual: tuple[float, ...]
    ticket_medio: float
    meses_abiertos: tuple[bool, ...]
    coste_variable_pct: float
    empleados: float
    coste_empleado_mes: float
    alquiler_mes: float
    otros_fijos_mes: float
    inversion_inicial: float
    captura_pct: float = 0.0
    clientes_locales_dia: float = 0.0
    plazas: int = 0
    ocupacion_mensual: tuple[float, ...] | None = None
    factor_ocupacion: float = 1.0
    capacidad_persona_dia: float = 0.0  # clientes al día que atiende cada persona; 0 = sin tope

    def __post_init__(self) -> None:
        if len(self.reparto_mensual) != 12 or len(self.meses_abiertos) != 12:
            raise ValueError("reparto_mensual y meses_abiertos deben tener 12 valores")
        if any(x < 0 for x in self.reparto_mensual) or not math.isclose(sum(self.reparto_mensual), 1.0, abs_tol=1e-3):
            raise ValueError("reparto_mensual debe ser no negativo y sumar 1")
        if not any(self.meses_abiertos):
            raise ValueError(t("err.abrir_un_mes"))
        for nombre in ("peregrinos_anuales", "ticket_medio", "empleados", "coste_empleado_mes", "alquiler_mes",
                       "otros_fijos_mes", "inversion_inicial", "clientes_locales_dia", "factor_ocupacion",
                       "capacidad_persona_dia"):
            if getattr(self, nombre) < 0:
                raise ValueError(f"{nombre} no puede ser negativo")
        for nombre in ("captura_pct", "coste_variable_pct"):
            if not 0 <= getattr(self, nombre) <= 1:
                raise ValueError(f"{nombre} debe estar entre 0 y 1")
        if self.sector is Sector.ALBERGUE:
            if self.plazas <= 0:
                raise ValueError("un albergue necesita plazas > 0")
            if self.ocupacion_mensual is None or len(self.ocupacion_mensual) != 12:
                raise ValueError("un albergue necesita 12 valores de ocupación mensual")
            if any(not 0 <= x <= 1 for x in self.ocupacion_mensual):
                raise ValueError("la ocupación mensual debe estar entre 0 y 1")


@dataclass(frozen=True)
class AjusteEscenario:
    """Multiplicadores sobre los supuestos base. Son supuestos del usuario, editables."""

    demanda: float = 1.0  # peregrinos, clientes locales y ocupación
    ticket: float = 1.0
    costes: float = 1.0  # coste variable, personal, alquiler y otros fijos


ESCENARIOS_POR_DEFECTO: dict[str, AjusteEscenario] = {
    "pesimista": AjusteEscenario(demanda=0.75, ticket=0.95, costes=1.10),
    "base": AjusteEscenario(),
    "optimista": AjusteEscenario(demanda=1.20, ticket=1.05, costes=0.95),
}


@dataclass(frozen=True)
class Resultado:
    ventas_mes: tuple[float, ...]
    resultado_mes: tuple[float, ...]
    unidades_mes: tuple[float, ...]  # clientes o pernoctaciones
    ventas: float
    costes_variables: float
    costes_personal: float
    costes_fijos: float  # alquiler + otros fijos
    resultado: float
    unidades_dia_abierto: float  # clientes/día o plazas ocupadas/noche, media de los días abiertos
    equilibrio_unidades_dia: float | None  # lo mismo, en el punto de equilibrio
    equilibrio_ocupacion: float | None  # solo albergue: ocupación media necesaria (0-1)
    meses_recuperacion: int | None
    pernoctan_pct_de_los_que_pasan: float | None  # solo albergue: coherencia con la demanda
    limitado_por_demanda: bool  # albergue: la ocupación supuesta superaba a los peregrinos que pasan
    meses_limitados_capacidad: int = 0  # meses en que la demanda supera lo que el equipo puede atender

    @property
    def margen(self) -> float | None:
        return self.resultado / self.ventas if self.ventas > 0 else None


def _aplicar(s: Supuestos, a: AjusteEscenario) -> Supuestos:
    return replace(
        s,
        peregrinos_anuales=s.peregrinos_anuales * a.demanda,
        clientes_locales_dia=s.clientes_locales_dia * a.demanda,
        factor_ocupacion=s.factor_ocupacion * a.demanda,
        ticket_medio=s.ticket_medio * a.ticket,
        coste_variable_pct=min(1.0, s.coste_variable_pct * a.costes),
        coste_empleado_mes=s.coste_empleado_mes * a.costes,
        alquiler_mes=s.alquiler_mes * a.costes,
        otros_fijos_mes=s.otros_fijos_mes * a.costes,
    )


def simular(s: Supuestos, ajuste: AjusteEscenario | None = None) -> Resultado:
    if ajuste is not None:
        s = _aplicar(s, ajuste)
    ventas_mes, resultado_mes, unidades_mes = [], [], []
    personal_total = variable_total = 0.0
    limitado = False
    limitados = 0
    fijos_mes = s.alquiler_mes + s.otros_fijos_mes
    for m in range(12):
        dias = DIAS_MES[m]
        abierto = s.meses_abiertos[m]
        pasan_dia = s.peregrinos_anuales * s.reparto_mensual[m] / dias
        if not abierto:
            unidades = 0.0
        elif s.sector is Sector.ALBERGUE:
            ocupadas = s.plazas * min(1.0, s.ocupacion_mensual[m] * s.factor_ocupacion)  # type: ignore[index]
            if ocupadas > pasan_dia:
                limitado = True
                ocupadas = pasan_dia
            unidades = ocupadas * dias
        else:
            demanda_dia = pasan_dia * s.captura_pct + s.clientes_locales_dia
            tope = s.empleados * s.capacidad_persona_dia if s.capacidad_persona_dia > 0 else math.inf
            if demanda_dia > tope:
                limitados += 1
            unidades = min(demanda_dia, tope) * dias
        ventas = unidades * s.ticket_medio
        variable = ventas * s.coste_variable_pct
        personal = s.empleados * s.coste_empleado_mes if abierto else 0.0
        ventas_mes.append(ventas)
        unidades_mes.append(unidades)
        resultado_mes.append(ventas - variable - personal - fijos_mes)
        personal_total += personal
        variable_total += variable

    dias_abiertos = sum(d for d, a in zip(DIAS_MES, s.meses_abiertos, strict=True) if a)
    ventas_total = sum(ventas_mes)
    fijos_total = fijos_mes * 12
    contribucion = s.ticket_medio * (1 - s.coste_variable_pct)  # margen por unidad
    estructura = personal_total + fijos_total
    eq_unidades_dia = estructura / (contribucion * dias_abiertos) if contribucion > 0 else None
    eq_ocupacion = None
    pernoctan = None
    if s.sector is Sector.ALBERGUE:
        if eq_unidades_dia is not None:
            eq_ocupacion = eq_unidades_dia / s.plazas
        pasan_abiertos = sum(s.peregrinos_anuales * r for r, a in zip(s.reparto_mensual, s.meses_abiertos, strict=True) if a)
        pernoctan = sum(unidades_mes) / pasan_abiertos if pasan_abiertos > 0 else None

    return Resultado(
        ventas_mes=tuple(ventas_mes),
        resultado_mes=tuple(resultado_mes),
        unidades_mes=tuple(unidades_mes),
        ventas=ventas_total,
        costes_variables=variable_total,
        costes_personal=personal_total,
        costes_fijos=fijos_total,
        resultado=sum(resultado_mes),
        unidades_dia_abierto=sum(unidades_mes) / dias_abiertos,
        equilibrio_unidades_dia=eq_unidades_dia,
        equilibrio_ocupacion=eq_ocupacion,
        meses_recuperacion=meses_hasta_recuperar(s.inversion_inicial, resultado_mes, s.meses_abiertos),
        pernoctan_pct_de_los_que_pasan=pernoctan,
        limitado_por_demanda=limitado,
        meses_limitados_capacidad=limitados,
    )


def meses_hasta_recuperar(inversion: float, resultado_mes: list[float] | tuple[float, ...],
                          meses_abiertos: tuple[bool, ...]) -> int | None:
    """Meses desde la apertura (primer mes abierto del año) hasta que el flujo acumulado cubre la inversión.

    Repite el año tipo; None si no se recupera en el horizonte (10 años).
    """
    if inversion <= 0:
        return 0
    inicio = meses_abiertos.index(True)
    acumulado = -inversion
    for k in range(HORIZONTE_MESES):
        acumulado += resultado_mes[(inicio + k) % 12]
        if acumulado >= 0:
            return k + 1
    return None


@dataclass(frozen=True)
class Sensibilidad:
    variable: str
    etiqueta: str
    resultado_bajo: float  # resultado anual con la variable al -variacion
    resultado_alto: float  # con la variable al +variacion

    @property
    def amplitud(self) -> float:
        return abs(self.resultado_alto - self.resultado_bajo)


def _escalar(campo: str) -> Callable[[Supuestos, float], Supuestos]:
    return lambda s, f: replace(s, **{campo: getattr(s, campo) * f})


def _variables(s: Supuestos) -> list[tuple[str, str, Callable[[Supuestos, float], Supuestos]]]:
    comunes = [
        ("ticket_medio", t("sens.ticket_medio.albergue" if s.sector is Sector.ALBERGUE else "sens.ticket_medio"),
         _escalar("ticket_medio")),
        ("coste_variable_pct", t("sens.coste_variable_pct"),
         lambda s, f: replace(s, coste_variable_pct=min(1.0, s.coste_variable_pct * f))),
        ("personal", t("sens.personal"), _escalar("coste_empleado_mes")),
        ("alquiler_mes", t("sens.alquiler_mes"), _escalar("alquiler_mes")),
        ("otros_fijos_mes", t("sens.otros_fijos_mes"), _escalar("otros_fijos_mes")),
    ]
    if s.sector is Sector.ALBERGUE:
        demanda = [
            ("ocupacion", t("sens.ocupacion"), _escalar("factor_ocupacion")),
            ("peregrinos_anuales", t("sens.peregrinos_anuales"), _escalar("peregrinos_anuales")),
        ]
    else:
        demanda = [
            ("peregrinos_captados", t("sens.peregrinos_captados"), _escalar("peregrinos_anuales")),
            ("clientes_locales_dia", t("sens.clientes_locales_dia"), _escalar("clientes_locales_dia")),
        ]
    return demanda + comunes


def sensibilidad(s: Supuestos, variacion: float = 0.2) -> list[Sensibilidad]:
    """Resultado anual al mover cada variable ±variacion, con el resto fijo. Ordenado de mayor a menor impacto."""
    if not 0 < variacion < 1:
        raise ValueError("la variación debe estar entre 0 y 1")
    filas = []
    for nombre, etiqueta, escalar in _variables(s):
        bajo = simular(escalar(s, 1 - variacion)).resultado
        alto = simular(escalar(s, 1 + variacion)).resultado
        filas.append(Sensibilidad(nombre, etiqueta, bajo, alto))
    return sorted(filas, key=lambda f: -f.amplitud)


def redondeo_significativo(x: float, cifras: int = 2) -> float:
    """Redondea a `cifras` cifras significativas: una estimación no merece más precisión."""
    if x == 0 or not math.isfinite(x):
        return x
    return round(x, cifras - 1 - int(math.floor(math.log10(abs(x)))))
