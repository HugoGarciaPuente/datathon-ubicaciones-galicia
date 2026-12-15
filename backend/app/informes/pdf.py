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

from app.i18n import eur, meses, meses_txt, num, pct, t

TINTA = colors.HexColor("#1C2430")
SECUNDARIA = colors.HexColor("#5B6573")
HAIRLINE = colors.HexColor("#DCDFE3")
COBALTO = colors.HexColor("#1E4FA3")
OXIDO = colors.HexColor("#A63A2B")
PIEDRA = colors.HexColor("#F1F2EE")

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


def _equilibrio_albergue(ocupacion: float | None) -> str:
    if ocupacion is None:
        return "—"
    if ocupacion > 1:
        return t("pdf.no_lleno")
    return t("pdf.ocupacion", pct=pct(ocupacion))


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
        d.add(String(x + barra / 2, 2, meses()[i], fontName="Helvetica", fontSize=6.5, fillColor=SECUNDARIA,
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


def _valor_supuesto(s: dict[str, Any]) -> str:
    v, unidad = s["valor"], s["unidad"]          # `unidad` es el código estable; `unidad_texto`, lo que se lee
    if unidad.startswith("proporción"):
        return pct(v, 1)
    if unidad == "régimen":
        return t(f"regimen.{int(v)}")
    if unidad.startswith("€/m²"):        # precio por m²: con céntimos el de alquiler, sin ellos el de compra
        return f"{num(v, 2 if unidad.endswith('mes') else 0)} {s.get('unidad_texto') or unidad}"
    if "€" in unidad:
        return eur(v)
    if unidad == "veces":
        return f"× {num(v, 2)}"
    return f"{num(v, 1 if isinstance(v, float) and v % 1 else 0)} {s.get('unidad_texto') or unidad}"


def generar(a: dict[str, Any], fuentes: list[dict[str, Any]]) -> bytes:
    buf = BytesIO()
    tr = a["tramo"]
    lugar = tr["lugar"] or tr["municipio"] or t("comun.tramo", id=tr["tramo_id"])
    sector = t(f"sector.un.{a['sector']}")
    albergue = a["sector"] == "albergue"
    fecha = date.today().strftime("%d/%m/%Y")

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(SECUNDARIA)
        canvas.drawString(15 * mm, 10 * mm, _t(t("pdf.pie", sector=sector, lugar=lugar, fecha=fecha)))
        canvas.drawRightString(195 * mm, 10 * mm, f"{doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                            bottomMargin=18 * mm, title=t("pdf.titulo", sector=sector, lugar=lugar),
                            author="O camiño das oportunidades", subject=t("pdf.asunto"))
    h: list[Any] = []
    base = a["resultados"]["base"]
    rr = a["rango_resultado"]
    rm = a["rango_recuperacion_meses"]
    h.append(Paragraph(_t(t("pdf.pregunta", sector=sector, lugar=lugar)), E["h1"]))
    rutas = "; ".join(t("pdf.ruta_km", ruta=r["nombre"], km=num(r["km_santiago"])) for r in tr["rutas"]) or t("pdf.sin_ruta")
    etapa_txt = f" · {t('pdf.fin_etapa')}" if tr.get("es_fin_etapa") else ""
    h.append(Paragraph(_t(f"{tr['municipio']} ({tr['provincia']}){etapa_txt}. {rutas}."), E["p"]))
    h.append(Spacer(1, 6))
    equilibrio = (_equilibrio_albergue(base["equilibrio_ocupacion"]) if albergue
                  else t("pdf.clientes_dia", n=num(base["equilibrio_unidades_dia"])))
    unidades = num(base["unidades_dia_abierto"])
    resumen = [
        [Paragraph(_t(t("pdf.res_anual")), E["nota"]), Paragraph(_t(t("pdf.meses_recuperar")), E["nota"]),
         Paragraph(_t(t("pdf.para_cubrir")), E["nota"])],
        [Paragraph(_t(t("comun.rango", a=eur(rr[0]), b=eur(rr[1]))), E["cifra"]),
         Paragraph(_t(t("comun.rango", a=meses_txt(rm[0]), b=meses_txt(rm[1])) if rm[0] != rm[1] else meses_txt(rm[0])),
                   E["cifra"]),
         Paragraph(_t(equilibrio), E["cifra"])],
        [Paragraph(_t(t("pdf.base_resultado", eur=eur(base["resultado"]))), E["nota"]),
         Paragraph(_t(t("pdf.del_optimista")), E["nota"]),
         Paragraph(_t(t("pdf.base_plazas" if albergue else "pdf.base_clientes", n=unidades)), E["nota"])],
    ]
    rt = Table(resumen, colWidths=[60 * mm, 60 * mm, 60 * mm])
    rt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PIEDRA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, -1), (-1, -1), 6)]))
    h.append(rt)
    h.append(Spacer(1, 4))
    prob = a.get("probabilistico")
    if prob:
        pr = prob["percentiles_resultado"]
        h.append(Paragraph(_t(t("pdf.prob_resumen", n=num(prob["n_simulaciones"]),
                                prob=pct(prob["probabilidad_rentable"]), p10=eur(pr["p10"]), p90=eur(pr["p90"]),
                                colchon=eur(prob["colchon_caja_p95"]))), E["p"]))
        h.append(Spacer(1, 3))
    h.append(Paragraph(_t(a["aviso_legal"]), E["nota"]))

    h.append(Paragraph(_t(t("pdf.el_punto")), E["h2"]))
    comp = a["competencia"]
    peregrinos = next(s for s in a["supuestos"] if s["clave"] == "peregrinos_anuales")
    filas = [[t("pdf.concepto"), t("pdf.valor"), t("pdf.origen")],
             [peregrinos["etiqueta"], num(peregrinos["valor"]), t("pdf.estimacion_minimo")],
             [t("pdf.pico"), num(tr["peregrinos_dia_pico"]), t("origen.modelo")],
             [t("pdf.mismo_tipo"), num(comp["a_1km"]), "OSM / REAT"],
             [t("pdf.plazas_1km"), num(comp["plazas_albergue_1km"]), "REAT (Xunta)"]]
    h.append(_tabla(filas, [95 * mm, 35 * mm, 50 * mm], derecha=(1,)))

    h.append(Paragraph(_t(t("pdf.supuestos")), E["h2"]))
    filas = [[t("pdf.supuesto"), t("pdf.valor"), t("pdf.origen"), t("pdf.nota")]]
    for s in a["supuestos"]:
        if not isinstance(s["valor"], list):
            filas.append([s["etiqueta"], _valor_supuesto(s), t(f"origen.{s['origen']}"), s["nota"]])
    abiertos = next(s for s in a["supuestos"] if s["clave"] == "meses_abiertos")
    filas.append([abiertos["etiqueta"], ", ".join(m for m, ab in zip(meses(), abiertos["valor"], strict=True) if ab),
                  "", ""])
    h.append(_tabla(filas, [45 * mm, 28 * mm, 22 * mm, 85 * mm], derecha=(1,)))

    h.append(KeepTogether([
        Paragraph(_t(t("pdf.anio_tipo")), E["h2"]),
        Paragraph(_t(t("pdf.anio_tipo.nota")), E["nota"]),
        grafico_mensual(base["resultado_mes"]),
        _tabla([["", *meses()], [t("pdf.ventas"), *(num(v / 1000, 1) for v in base["ventas_mes"])],
                [t("pdf.resultado"), *(num(v / 1000, 1) for v in base["resultado_mes"])]],
               [18 * mm] + [13.5 * mm] * 12, derecha=tuple(range(1, 13))),
        Paragraph(_t(t("pdf.miles")), E["nota"]),
    ]))

    h.append(Paragraph(_t(t("pdf.escenarios")), E["h2"]))
    filas = [[t("pdf.escenario"), t("pdf.demanda"), t("pdf.ticket"), t("pdf.costes"), t("pdf.ventas"),
              t("pdf.resultado"), t("pdf.recuperacion")]]
    for k in ("pesimista", "base", "optimista"):
        e, r = a["escenarios"][k], a["resultados"][k]
        filas.append([t(f"esc.{k}"), f"× {num(e['demanda'], 2)}", f"× {num(e['ticket'], 2)}",
                      f"× {num(e['costes'], 2)}", eur(r["ventas"]), eur(r["resultado"]), meses_txt(r["meses_recuperacion"])])
    h.append(_tabla(filas, [25 * mm, 20 * mm, 20 * mm, 20 * mm, 30 * mm, 30 * mm, 35 * mm], derecha=(1, 2, 3, 4, 5)))

    sens = a["sensibilidad"]
    h.append(KeepTogether([
        Paragraph(_t(t("pdf.pesa_mas")), E["h2"]),
        Paragraph(_t(t("pdf.pesa_mas.nota", pct=pct(sens["variacion"]))), E["nota"]),
        grafico_sensibilidad(sens["variables"], base["resultado"]),
        _tabla([[t("pdf.variable"), t("pdf.si_baja"), t("pdf.si_sube")]]
               + [[s["etiqueta"], eur(s["resultado_bajo"]), eur(s["resultado_alto"])] for s in sens["variables"]],
               [90 * mm, 40 * mm, 40 * mm], derecha=(1, 2)),
    ]))

    ref = a.get("referencia_sector") or {}
    if ref:
        margen = base["margen"] or 0
        cola = (t("pdf.sector.alto") if margen > ref["margen_ebe"] * 1.5
                else t("pdf.sector.negativo") if margen < 0 else "")
        h.append(Paragraph(_t(t("pdf.sector")), E["h2"]))
        h.append(Paragraph(_t(t("pdf.sector.texto", margen=pct(margen), cnae=ref["cnae"], periodo=ref["periodo"],
                                  ebe=pct(ref["margen_ebe"])) + (" " + cola if cola else "")), E["p"]))

    if a["avisos"]:
        h.append(Paragraph(_t(t("pdf.avisos")), E["h2"]))
        for x in a["avisos"]:
            h.append(Paragraph(_t(f"- {x}"), E["p"]))

    h.append(Paragraph(_t(t("pdf.fuentes")), E["h2"]))
    usadas = {s["fuente_id"] for s in a["supuestos"] if s["fuente_id"]} | {"oficina-peregrino", "modelo-flujo", "osm",
                                                                           "reat", "ine-padron"}
    filas = [[t("pdf.fuente"), t("pdf.licencia"), t("pdf.datos_de")]]
    for f in fuentes:
        if f["fuente_id"] in usadas:
            filas.append([f"{f['nombre']}. {f['organismo']}. {f['url']}", f"{f['licencia']} {f['atribucion']}",
                          f["fecha_datos"]])
    h.append(_tabla(filas, [95 * mm, 55 * mm, 30 * mm]))
    h.append(Spacer(1, 4))
    h.append(Paragraph(_t(t("pdf.atribucion")), E["nota"]))
    doc.build(h, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
