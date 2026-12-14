"""Informe PDF de viabilidad de un negocio en un punto del Camino (reportlab, A4).

Estructura: resumen con rangos, el punto (rutas, km, demanda, competencia), supuestos con su origen, año tipo,
escenarios, sensibilidad, avisos y fuentes. Gráficos según la guía de visualización: barras finas con extremo
redondeado, una sola escala, colores por polaridad (azul beneficio, rojo pérdida; validados para daltonismo) y siempre con la tabla al lado.
"""
from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.dominio.supuestos import MESES

TINTA = colors.HexColor("#1C2430")
SECUNDARIA = colors.HexColor("#5B6573")
HAIRLINE = colors.HexColor("#DCDFE3")
COBALTO = colors.HexColor("#1E4FA3")
OXIDO = colors.HexColor("#A63A2B")
PIEDRA = colors.HexColor("#F1F2EE")
ORIGEN = {"oficial": "Dato oficial", "modelo": "Estimación", "supuesto": "Supuesto", "usuario": "Tuyo"}

E = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=TINTA, spaceAfter=4),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=TINTA, spaceBefore=10,
                         spaceAfter=4),
    "p": ParagraphStyle("p", fontName="Helvetica", fontSize=9, leading=12.5, textColor=TINTA, alignment=TA_LEFT),
    "nota": ParagraphStyle("nota", fontName="Helvetica", fontSize=7.5, leading=10, textColor=SECUNDARIA),
    "cifra": ParagraphStyle("cifra", fontName="Helvetica-Bold", fontSize=15, leading=18, textColor=TINTA),
    "celda": ParagraphStyle("celda", fontName="Helvetica", fontSize=8, leading=10, textColor=TINTA),
}


def _t(s: Any) -> str:
    """Texto seguro para Paragraph: escapado y limitado a cp1252 (las fuentes base de PDF no tienen más glifos)."""
    s = "" if s is None else str(s)
    s = s.replace("≤", "<=").replace("≥", ">=").replace("→", "->").replace("−", "-")
    return escape(s.encode("cp1252", "replace").decode("cp1252"))


def eur(x: float | None) -> str:
    if x is None:
        return "-"
    return f"{x:,.0f} €".replace(",", ".")


def num(x: float | None, dec: int = 0) -> str:
    if x is None:
        return "-"
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def meses_txt(m: int | None) -> str:
    return "más de 10 años" if m is None else f"{m} meses"


def _equilibrio_albergue(ocupacion: float | None) -> str:
    if ocupacion is None:
        return "—"
    if ocupacion > 1:
        return "No se alcanza ni con el albergue lleno"
    return f"{num(ocupacion * 100)} % de ocupación"


def _tabla(filas: list[list[Any]], anchos: list[float], cabecera: bool = True, derecha: tuple[int, ...] = ()) -> Table:
    datos = [[Paragraph(_t(c), E["celda"]) if isinstance(c, str) else c for c in f] for f in filas]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIRLINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if cabecera:
        estilo += [("LINEBELOW", (0, 0), (-1, 0), 0.8, TINTA)]
    for c in derecha:
        estilo.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(estilo))
    return t


def _escala(vmin: float, vmax: float) -> list[float]:
    """Marcas redondas que cubren [vmin, vmax] e incluyen el cero."""
    vmin, vmax = min(vmin, 0), max(vmax, 0)
    rango = vmax - vmin or 1
    paso = 10 ** int(f"{rango:e}".split("e")[1])
    for m in (1, 2, 5, 10):
        if rango / (paso * m / 10) <= 6:
            paso = paso * m / 10
            break
    ini = (vmin // paso) * paso
    marcas, v = [], ini
    while v <= vmax + paso * 0.01:
        marcas.append(v)
        v += paso
    if marcas[-1] < vmax:
        marcas.append(marcas[-1] + paso)
    return marcas


def grafico_mensual(resultado_mes: list[float], ancho: float = 170 * mm, alto: float = 55 * mm) -> Drawing:
    """Resultado de cada mes del año tipo (escenario base): columnas finas desde el cero, verde/rojo por signo."""
    d = Drawing(ancho, alto)
    izq, abajo, der, arriba = 16 * mm, 8 * mm, 2 * mm, 4 * mm
    w, h = ancho - izq - der, alto - abajo - arriba
    marcas = _escala(min(resultado_mes), max(resultado_mes))
    lo, hi = marcas[0], marcas[-1]
    y = lambda v: abajo + (v - lo) / (hi - lo) * h  # noqa: E731
    for m in marcas:
        d.add(Line(izq, y(m), izq + w, y(m), strokeColor=HAIRLINE, strokeWidth=0.5))
        d.add(String(izq - 2, y(m) - 2.5, num(m), fontName="Helvetica", fontSize=6.5, fillColor=SECUNDARIA,
                     textAnchor="end"))
    d.add(Line(izq, y(0), izq + w, y(0), strokeColor=SECUNDARIA, strokeWidth=0.7))
    banda = w / 12
    barra = min(banda * 0.55, 18)
    for i, v in enumerate(resultado_mes):
        x = izq + banda * i + (banda - barra) / 2
        y0, y1 = sorted((y(0), y(v)))
        if y1 - y0 > 0.3:
            d.add(Rect(x, y0, barra, y1 - y0, fillColor=COBALTO if v >= 0 else OXIDO, strokeColor=None))
        d.add(String(x + barra / 2, 2, MESES[i], fontName="Helvetica", fontSize=6.5, fillColor=SECUNDARIA,
                     textAnchor="middle"))
    return d


def grafico_sensibilidad(variables: list[dict[str, Any]], base: float, ancho: float = 170 * mm) -> Drawing:
    """Tornado: cuánto se mueve el resultado anual al subir o bajar cada variable, centrado en el resultado base."""
    filas = variables[:7]
    alto_fila = 7 * mm
    alto = alto_fila * len(filas) + 10 * mm
    d = Drawing(ancho, alto)
    izq, der = 58 * mm, 4 * mm
    w = ancho - izq - der
    valores = [base] + [v for f in filas for v in (f["resultado_bajo"], f["resultado_alto"])]
    marcas = _escala(min(valores), max(valores))
    lo, hi = marcas[0], marcas[-1]
    x = lambda v: izq + (v - lo) / (hi - lo) * w  # noqa: E731
    techo = alto - 2 * mm
    for m in marcas:
        d.add(Line(x(m), 8 * mm, x(m), techo, strokeColor=HAIRLINE, strokeWidth=0.5))
        d.add(String(x(m), 3 * mm, num(m), fontName="Helvetica", fontSize=6.5, fillColor=SECUNDARIA, textAnchor="middle"))
    for i, f in enumerate(filas):
        yc = techo - alto_fila * (i + 0.5)
        d.add(String(izq - 3, yc - 2.5, f["etiqueta"][:42], fontName="Helvetica", fontSize=7.5, fillColor=TINTA,
                     textAnchor="end"))
        for v in (f["resultado_bajo"], f["resultado_alto"]):
            a, b = sorted((x(base), x(v)))
            if b - a > 0.3:
                d.add(Rect(a, yc - 2.2 * mm, b - a, 4.4 * mm, fillColor=COBALTO if v >= base else OXIDO, strokeColor=None))
    d.add(Line(x(base), 8 * mm, x(base), techo, strokeColor=TINTA, strokeWidth=1, strokeDashArray=[3, 2]))
    return d


def generar(a: dict[str, Any], fuentes: list[dict[str, Any]]) -> bytes:
    buf = BytesIO()
    t = a["tramo"]
    lugar = t["lugar"] or t["municipio"] or f"tramo {t['tramo_id']}"
    nombre_sector = {"albergue": "un albergue", "bar": "un bar", "restaurante": "un restaurante",
                     "tienda": "una tienda de alimentación"}[a["sector"]]

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(SECUNDARIA)
        canvas.drawString(15 * mm, 10 * mm, _t(f"Viabilidad de {nombre_sector} en {lugar}. Generado el "
                                               f"{date.today():%d/%m/%Y}. No es asesoramiento financiero."))
        canvas.drawRightString(195 * mm, 10 * mm, f"{doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                            bottomMargin=18 * mm, title=f"Viabilidad de {nombre_sector} en {lugar}",
                            author="Camino: viabilidad de negocios", subject="Informe de viabilidad")
    h: list[Any] = []
    base = a["resultados"]["base"]
    rr = a["rango_resultado"]
    rm = a["rango_recuperacion_meses"]
    h.append(Paragraph(_t(f"¿Es viable {nombre_sector} en {lugar}?"), E["h1"]))
    rutas = "; ".join(f"{r['nombre']}, km {num(r['km_santiago'])} a Santiago" for r in t["rutas"]) or "sin ruta asignada"
    h.append(Paragraph(_t(f"{t['municipio']} ({t['provincia']}). {rutas}."), E["p"]))
    h.append(Spacer(1, 6))
    resumen = [
        [Paragraph("Resultado anual antes de impuestos", E["nota"]), Paragraph("Meses para recuperar la inversión",
                                                                                E["nota"]),
         Paragraph("Para cubrir costes hacen falta", E["nota"])],
        [Paragraph(_t(f"{eur(rr[0])} a {eur(rr[1])}"), E["cifra"]),
         Paragraph(_t(f"{meses_txt(rm[0])} a {meses_txt(rm[1])}" if rm[0] != rm[1] else meses_txt(rm[0])), E["cifra"]),
         Paragraph(_t(_equilibrio_albergue(base['equilibrio_ocupacion'])
                       if a["sector"] == "albergue" else f"{num(base['equilibrio_unidades_dia'])} clientes al día"),
                   E["cifra"])],
        [Paragraph(_t(f"Escenario base: {eur(base['resultado'])}. Del pesimista al optimista."), E["nota"]),
         Paragraph("Del optimista al pesimista, contando desde la apertura.", E["nota"]),
         Paragraph(_t(f"Escenario base: {num(base['unidades_dia_abierto'])} "
                      f"{'plazas ocupadas por noche' if a['sector'] == 'albergue' else 'clientes al día'}."), E["nota"])],
    ]
    rt = Table(resumen, colWidths=[60 * mm, 60 * mm, 60 * mm])
    rt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PIEDRA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, -1), (-1, -1), 6)]))
    h.append(rt)
    h.append(Spacer(1, 4))
    h.append(Paragraph(_t(a["aviso_legal"]), E["nota"]))

    h.append(Paragraph("El punto", E["h2"]))
    comp = a["competencia"]
    filas = [["Concepto", "Valor", "Origen"],
             ["Peregrinos que pasan al año", num(next(s["valor"] for s in a["supuestos"]
                                                      if s["clave"] == "peregrinos_anuales")), "Estimación (mínimo)"],
             ["Peregrinos al día en el mes de más paso", num(t["peregrinos_dia_pico"]), "Estimación"],
             ["Negocios del mismo tipo a 300 m o menos", num(comp["a_300m"]), "OSM / REAT"],
             ["Plazas de albergue a 1 km o menos", num(comp["plazas_albergue_1km"]), "REAT (Xunta)"]]
    h.append(_tabla(filas, [95 * mm, 35 * mm, 50 * mm], derecha=(1,)))

    h.append(Paragraph("Supuestos", E["h2"]))
    filas = [["Supuesto", "Valor", "Origen", "Nota"]]
    for s in a["supuestos"]:
        if isinstance(s["valor"], list):
            continue
        v = s["valor"]
        if s["unidad"].startswith("proporción"):
            txt = f"{num(v * 100, 1)} %"
        elif "€" in s["unidad"]:
            txt = eur(v)
        elif s["unidad"] == "veces":
            txt = f"× {num(v, 2)}"
        else:
            txt = f"{num(v, 1 if isinstance(v, float) and v % 1 else 0)} {s['unidad']}"
        filas.append([s["etiqueta"], txt, ORIGEN[s["origen"]], s["nota"]])
    abiertos = next(s["valor"] for s in a["supuestos"] if s["clave"] == "meses_abiertos")
    filas.append(["Meses abiertos", ", ".join(m for m, ab in zip(MESES, abiertos, strict=True) if ab), "", ""])
    h.append(_tabla(filas, [45 * mm, 28 * mm, 22 * mm, 85 * mm], derecha=(1,)))

    h.append(KeepTogether([
        Paragraph("Año tipo, escenario base", E["h2"]),
        Paragraph("Resultado de cada mes después de pagar personal, alquiler y otros fijos. En azul, meses con "
                  "beneficio; en rojo, con pérdida.", E["nota"]),
        grafico_mensual(base["resultado_mes"]),
        _tabla([["", *MESES], ["Ventas", *(num(v / 1000, 1) for v in base["ventas_mes"])],
                ["Resultado", *(num(v / 1000, 1) for v in base["resultado_mes"])]],
               [18 * mm] + [13.5 * mm] * 12, derecha=tuple(range(1, 13))),
        Paragraph("Miles de euros.", E["nota"]),
    ]))

    h.append(Paragraph("Escenarios", E["h2"]))
    filas = [["Escenario", "Demanda", "Ticket", "Costes", "Ventas", "Resultado", "Recuperación"]]
    for k in ("pesimista", "base", "optimista"):
        e, r = a["escenarios"][k], a["resultados"][k]
        filas.append([k.capitalize(), f"× {num(e['demanda'], 2)}", f"× {num(e['ticket'], 2)}",
                      f"× {num(e['costes'], 2)}", eur(r["ventas"]), eur(r["resultado"]), meses_txt(r["meses_recuperacion"])])
    h.append(_tabla(filas, [25 * mm, 20 * mm, 20 * mm, 20 * mm, 30 * mm, 30 * mm, 35 * mm], derecha=(1, 2, 3, 4, 5)))

    sens = a["sensibilidad"]
    h.append(KeepTogether([
        Paragraph("Qué variable pesa más", E["h2"]),
        Paragraph(_t(f"Resultado anual si cada variable sube o baja un {num(sens['variacion'] * 100)} % y el resto "
                     "se queda igual. La línea discontinua es el escenario base."), E["nota"]),
        grafico_sensibilidad(sens["variables"], base["resultado"]),
        _tabla([["Variable", "Si baja", "Si sube"]] + [[s["etiqueta"], eur(s["resultado_bajo"]), eur(s["resultado_alto"])]
                                                        for s in sens["variables"]],
               [90 * mm, 40 * mm, 40 * mm], derecha=(1, 2)),
    ]))

    ref = a.get("referencia_sector") or {}
    if ref:
        margen = base["margen"]
        h.append(Paragraph("Comparación con el sector", E["h2"]))
        h.append(Paragraph(_t(
            f"Margen del escenario base: {num((margen or 0) * 100, 0)} % de las ventas. Excedente bruto de explotación "
            f"medio de la actividad CNAE {ref['cnae']} en España en {ref['periodo']}: {num(ref['margen_ebe'] * 100, 0)} % "
            "(INE, Estadística Estructural de Empresas). "
            + ("Un margen muy por encima del sector pide revisar los supuestos." if (margen or 0) > ref["margen_ebe"] * 1.5
               else "Con estos supuestos el negocio no cubre sus costes." if (margen or 0) < 0 else "")),
            E["p"]))

    if a["avisos"]:
        h.append(Paragraph("Avisos", E["h2"]))
        for x in a["avisos"]:
            h.append(Paragraph(_t(f"- {x}"), E["p"]))

    h.append(Paragraph("Fuentes", E["h2"]))
    usadas = {s["fuente_id"] for s in a["supuestos"] if s["fuente_id"]} | {"oficina-peregrino", "modelo-flujo", "osm",
                                                                           "reat", "ine-padron"}
    filas = [["Fuente", "Licencia y atribución", "Datos de"]]
    for f in fuentes:
        if f["fuente_id"] in usadas:
            filas.append([f"{f['nombre']}. {f['organismo']}. {f['url']}", f"{f['licencia']} {f['atribucion']}",
                          f["fecha_datos"]])
    h.append(_tabla(filas, [95 * mm, 55 * mm, 30 * mm]))
    h.append(Spacer(1, 4))
    h.append(Paragraph("Mapa base y comercios: © colaboradores de OpenStreetMap (ODbL). Alojamientos: Fonte dos datos: "
                       "Xunta de Galicia (CC BY-SA 4.0). Estadísticas: Fuente: INE (CC BY 4.0).", E["nota"]))
    doc.build(h, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
