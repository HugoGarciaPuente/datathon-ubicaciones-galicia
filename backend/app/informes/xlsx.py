"""Informe XLSX de viabilidad: un modelo vivo, no una tabla muerta.

La hoja «Supuestos» tiene los valores en azul (editables); «Año tipo» calcula con fórmulas el año mes a mes, el
punto de equilibrio y la recuperación. Si el usuario cambia un supuesto en Excel, todo se recalcula.
"""
from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.dominio.supuestos import MESES
from app.dominio.viabilidad import DIAS_MES

FUENTE = "Arial"
AZUL = Font(name=FUENTE, color="0000FF")
NEGRO = Font(name=FUENTE)
NEGRITA = Font(name=FUENTE, bold=True)
TITULO = Font(name=FUENTE, bold=True, size=14)
GRIS = Font(name=FUENTE, color="666666", italic=True, size=9)
AMARILLO = PatternFill("solid", fgColor="FFF2CC")
EUR = '#,##0 "€";-#,##0 "€";-'
PCT = "0.0%"
NUM = "#,##0;-#,##0;-"
ORIGEN = {"oficial": "Dato oficial", "modelo": "Estimación del modelo", "supuesto": "Supuesto (cámbialo)",
          "usuario": "Cambiado por el usuario"}


def _fila(ws, fila: int, valores: list[Any], fuente: Font = NEGRO, formatos: dict[int, str] | None = None) -> None:
    for i, v in enumerate(valores, 1):
        c = ws.cell(fila, i, v)
        c.font = fuente
        if formatos and i in formatos:
            c.number_format = formatos[i]


def generar(a: dict[str, Any], fuentes: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    albergue = a["sector"] == "albergue"
    sup = {s["clave"]: s for s in a["supuestos"]}

    # ------------------------------------------------------------------ Supuestos
    ws = wb.active
    ws.title = "Supuestos"
    t = a["tramo"]
    lugar = t["lugar"] or t["municipio"] or f"tramo {t['tramo_id']}"
    # los nombres vienen de OSM: un carácter de control haría fallar la hoja entera
    ws["A1"] = ILLEGAL_CHARACTERS_RE.sub("", f"Viabilidad de un {a['sector']} en {lugar} ({t['municipio']})")
    ws["A1"].font = TITULO
    ws["A2"] = a["aviso_legal"]
    ws["A2"].font = GRIS
    ws["A3"] = "Celdas en azul: supuestos que puedes cambiar; el resto se recalcula. Fondo amarillo: revísalo primero."
    ws["A3"].font = GRIS
    _fila(ws, 5, ["Supuesto", "Valor", "Unidad", "Origen", "Fuente", "Nota"], NEGRITA)
    ref: dict[str, str] = {}
    fila = 6
    escalares = [k for k, s in sup.items() if not isinstance(s["valor"], list)]
    for k in escalares:
        s = sup[k]
        es_pct = s["unidad"].startswith("proporción")
        fmt = PCT if es_pct else (EUR if "€" in s["unidad"] else "#,##0.##")
        _fila(ws, fila, [s["etiqueta"], s["valor"], s["unidad"], ORIGEN[s["origen"]], s["fuente_id"] or "", s["nota"]],
              formatos={2: fmt})
        ws.cell(fila, 2).font = AZUL if s["editable"] else NEGRO
        if s["origen"] == "supuesto":
            ws.cell(fila, 2).fill = AMARILLO
        ref[k] = f"Supuestos!$B${fila}"
        fila += 1
    for col, ancho in zip("ABCDEF", (38, 14, 22, 24, 22, 70), strict=True):
        ws.column_dimensions[col].width = ancho
    ws.freeze_panes = "A6"

    # ------------------------------------------------------------------ Año tipo (fórmulas)
    an = wb.create_sheet("Año tipo")
    an["A1"] = "Año tipo, mes a mes"
    an["A1"].font = TITULO
    an["A2"] = ("Abierto: 1 = sí, 0 = no (editable). Los meses cerrados no tienen ventas ni personal; "
                "alquiler y otros fijos se pagan todo el año.")
    an["A2"].font = GRIS
    cab = ["Mes", "Días", "Reparto de peregrinos (oficial)", "Abierto", "Peregrinos que pasan"]
    cab += ["Ocupación de referencia (INE)", "Plazas-noche vendidas"] if albergue else ["Clientes"]
    cab += ["Ventas", "Coste variable", "Personal", "Alquiler y otros fijos", "Resultado"]
    _fila(an, 4, cab, NEGRITA)
    reparto = sup["reparto_mensual"]["valor"]
    abiertos = sup["meses_abiertos"]["valor"]
    ocup = sup["ocupacion_mensual"]["valor"] if albergue else None
    c_ = {n: get_column_letter(i) for i, n in enumerate(cab, 1)}
    u = c_["Plazas-noche vendidas" if albergue else "Clientes"]
    for m in range(12):
        r = 5 + m
        an.cell(r, 1, MESES[m]).font = NEGRO
        an.cell(r, 2, DIAS_MES[m]).font = NEGRO
        an.cell(r, 3, reparto[m]).number_format = PCT
        ab = an.cell(r, 4, 1 if abiertos[m] else 0)
        ab.font = AZUL
        an.cell(r, 5, f"={ref['peregrinos_anuales']}*C{r}").number_format = NUM
        if albergue:
            an.cell(r, 6, ocup[m]).number_format = PCT
            an[f"{u}{r}"] = (f"=IF(D{r}=1,MIN({ref['plazas']}*MIN(1,F{r}*{ref['factor_ocupacion']}),E{r}/B{r})*B{r},0)")
        else:
            an[f"{u}{r}"] = (f"=IF(D{r}=1,(E{r}/B{r}*{ref['captura_pct']}+{ref['clientes_locales_dia']})*B{r},0)")
        an[f"{u}{r}"].number_format = NUM
        v, cv, pe, fi, re = (c_[k] for k in ("Ventas", "Coste variable", "Personal", "Alquiler y otros fijos", "Resultado"))
        an[f"{v}{r}"] = f"={u}{r}*{ref['ticket_medio']}"
        an[f"{cv}{r}"] = f"={v}{r}*{ref['coste_variable_pct']}"
        an[f"{pe}{r}"] = f"=IF(D{r}=1,{ref['empleados']}*{ref['coste_empleado_mes']},0)"
        an[f"{fi}{r}"] = f"={ref['alquiler_mes']}+{ref['otros_fijos_mes']}"
        an[f"{re}{r}"] = f"={v}{r}-{cv}{r}-{pe}{r}-{fi}{r}"
        for col in (v, cv, pe, fi, re):
            an[f"{col}{r}"].number_format = EUR
    tot = 17
    an.cell(tot, 1, "Año").font = NEGRITA
    for col in [c_["Peregrinos que pasan"], u, *(c_[k] for k in ("Ventas", "Coste variable", "Personal",
                                                                    "Alquiler y otros fijos", "Resultado"))]:
        an[f"{col}{tot}"] = f"=SUM({col}5:{col}16)"
        an[f"{col}{tot}"].font = NEGRITA
        an[f"{col}{tot}"].number_format = NUM if col in (c_["Peregrinos que pasan"], u) else EUR
    re = c_["Resultado"]
    v = c_["Ventas"]
    pe = c_["Personal"]
    fi = c_["Alquiler y otros fijos"]
    filas = [
        ("Margen sobre ventas", f"=IF({v}{tot}>0,{re}{tot}/{v}{tot},0)", PCT),
        ("Días abiertos", "=SUMPRODUCT(B5:B16,D5:D16)", NUM),
        (("Plazas ocupadas por noche (media de los días abiertos)" if albergue else
          "Clientes al día (media de los días abiertos)"), f"=IF(B20>0,{u}{tot}/B20,0)", "#,##0.0"),
        (("Plazas ocupadas por noche para cubrir costes" if albergue else "Clientes al día para cubrir costes"),
         f"=IF({ref['ticket_medio']}*(1-{ref['coste_variable_pct']})*B20>0,({pe}{tot}+{fi}{tot})/"
         f"({ref['ticket_medio']}*(1-{ref['coste_variable_pct']})*B20),0)", "#,##0.0"),
        ("Meses para recuperar la inversión (aprox.)",
         f'=IF({re}{tot}>0,{ref["inversion_inicial"]}/({re}{tot}/12),"no se recupera")', "#,##0"),
    ]
    for i, (etq, f, fmt) in enumerate(filas):
        an.cell(19 + i, 1, etq).font = NEGRO
        c = an.cell(19 + i, 2, f)
        c.number_format = fmt
        c.font = NEGRITA
    an.cell(19 + len(filas), 1, "La web cuenta la recuperación mes a mes desde la apertura; aquí es la división simple "
            "(inversión entre resultado mensual medio).").font = GRIS
    an.column_dimensions["A"].width = 52
    for i in range(2, len(cab) + 1):
        an.column_dimensions[get_column_letter(i)].width = 16
    an.freeze_panes = "B5"

    # ------------------------------------------------------------------ Escenarios y sensibilidad (valores de la web)
    es = wb.create_sheet("Escenarios")
    es["A1"] = "Escenarios y sensibilidad (calculados por la plataforma con los supuestos de la hoja Supuestos)"
    es["A1"].font = NEGRITA
    _fila(es, 3, ["Escenario", "Demanda ×", "Ticket ×", "Costes ×", "Ventas", "Resultado", "Meses para recuperar"], NEGRITA)
    for i, k in enumerate(("pesimista", "base", "optimista")):
        e, r = a["escenarios"][k], a["resultados"][k]
        _fila(es, 4 + i, [k, e["demanda"], e["ticket"], e["costes"], r["ventas"], r["resultado"],
                          r["meses_recuperacion"] if r["meses_recuperacion"] is not None else "más de 10 años"],
              formatos={5: EUR, 6: EUR})
    es.cell(8, 1, f"Sensibilidad: resultado anual al mover cada variable ±{a['sensibilidad']['variacion']:.0%}").font = NEGRITA
    _fila(es, 9, ["Variable", "Resultado con -", "Resultado con +", "Amplitud"], NEGRITA)
    for i, s in enumerate(a["sensibilidad"]["variables"]):
        _fila(es, 10 + i, [s["etiqueta"], s["resultado_bajo"], s["resultado_alto"], s["amplitud"]],
              formatos={2: EUR, 3: EUR, 4: EUR})
    es.cell(4, 1).comment = Comment("Cifras redondeadas a dos cifras significativas: son estimaciones.", "Camino")
    es.column_dimensions["A"].width = 40
    for col in "BCDEFG":
        es.column_dimensions[col].width = 18

    # ------------------------------------------------------------------ Fuentes
    fu = wb.create_sheet("Fuentes")
    _fila(fu, 1, ["Fuente", "Nombre", "Organismo", "Licencia", "Atribución", "Datos de", "Método", "Limitaciones", "URL"],
          NEGRITA)
    for i, f in enumerate(fuentes, 2):
        _fila(fu, i, [f["fuente_id"], f["nombre"], f["organismo"], f["licencia"], f["atribucion"], f["fecha_datos"],
                      f["metodo"], f["limitaciones"], f["url"]])
        for col in (2, 7, 8):
            fu.cell(i, col).alignment = Alignment(wrap_text=True, vertical="top")
    for col, ancho in zip("ABCDEFGHI", (20, 40, 28, 28, 30, 18, 60, 60, 50), strict=True):
        fu.column_dimensions[col].width = ancho

    for hoja in wb.worksheets:
        for fila_ in hoja.iter_rows():
            for c in fila_:
                if c.font.name != FUENTE:
                    c.font = Font(name=FUENTE, bold=c.font.bold, italic=c.font.italic, color=c.font.color,
                                  size=c.font.size)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
