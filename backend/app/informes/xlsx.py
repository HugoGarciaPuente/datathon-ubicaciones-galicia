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

from app.dominio.viabilidad import DIAS_MES
from app.i18n import meses, t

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


_PREFIJOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _sanear_celda(v: Any) -> Any:
    """Elimina caracteres ilegales XML y neutraliza prefijos de fórmula en texto procedente de fuentes externas."""
    if not isinstance(v, str):
        return v
    limpio = ILLEGAL_CHARACTERS_RE.sub("", v)
    if limpio and limpio[0] in _PREFIJOS_FORMULA:
        return "'" + limpio
    return limpio


def _fila(ws, fila: int, valores: list[Any], fuente: Font = NEGRO, formatos: dict[int, str] | None = None) -> None:
    for i, v in enumerate(valores, 1):
        c = ws.cell(fila, i, _sanear_celda(v))
        c.font = fuente
        if formatos and i in formatos:
            c.number_format = formatos[i]


def generar(a: dict[str, Any], fuentes: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    albergue = a["sector"] == "albergue"
    sup = {s["clave"]: s for s in a["supuestos"]}

    # ------------------------------------------------------------------ Supuestos
    ws = wb.active
    hoja_sup = t("xlsx.hoja.supuestos")
    ws.title = hoja_sup
    tr = a["tramo"]
    lugar = tr["lugar"] or tr["municipio"] or t("comun.tramo", id=tr["tramo_id"])
    # los nombres vienen de OSM: un carácter de control haría fallar la hoja entera
    ws["A1"] = ILLEGAL_CHARACTERS_RE.sub("", t("xlsx.titulo", sector=t(f"sector.un.{a['sector']}"), lugar=lugar,
                                                municipio=tr["municipio"]))
    ws["A1"].font = TITULO
    ws["A2"] = a["aviso_legal"]
    ws["A2"].font = GRIS
    ws["A3"] = t("xlsx.leyenda")
    ws["A3"].font = GRIS
    _fila(ws, 5, [t("pdf.supuesto"), t("pdf.valor"), t("xlsx.unidad"), t("pdf.origen"), t("pdf.fuente"), t("pdf.nota")],
          NEGRITA)
    ref: dict[str, str] = {}
    fila = 6
    escalares = [k for k, s in sup.items() if not isinstance(s["valor"], list)]
    for k in escalares:
        s = sup[k]
        es_pct = s["unidad"].startswith("proporción")
        fmt = PCT if es_pct else (EUR if "€" in s["unidad"] else "#,##0.##")
        _fila(ws, fila, [s["etiqueta"], s["valor"], s.get("unidad_texto") or s["unidad"], t(f"origen.largo.{s['origen']}"),
                         s["fuente_id"] or "", s["nota"]],
              formatos={2: fmt})
        ws.cell(fila, 2).font = AZUL if s["editable"] else NEGRO
        if s["origen"] == "supuesto":
            ws.cell(fila, 2).fill = AMARILLO
        ref[k] = f"'{hoja_sup}'!$B${fila}"
        fila += 1
    if "compra_local" in ref:
        # el alquiler y la compra del local siguen a la superficie, los precios por m² y el régimen
        celda = {k: ref[k].split("!")[1] for k in ref}
        regimen, superficie = celda["local_en_propiedad"], celda["superficie_m2"]
        alquiler = sup["alquiler_mes"]
        base = alquiler["valor"] if alquiler["origen"] == "usuario" else f"ROUND({superficie}*{celda['precio_alquiler_m2']},-1)"
        ws[celda["alquiler_mes"].replace("$", "")] = f"=IF({regimen}=1,0,{base})"
        ws[celda["compra_local"].replace("$", "")] = f"=IF({regimen}=1,ROUND({superficie}*{celda['precio_compra_m2']},-2),0)"
    for col, ancho in zip("ABCDEF", (38, 14, 22, 24, 22, 70), strict=True):
        ws.column_dimensions[col].width = ancho
    ws.freeze_panes = "A6"

    # ------------------------------------------------------------------ Año tipo (fórmulas)
    an = wb.create_sheet(t("xlsx.hoja.anio"))
    an["A1"] = t("xlsx.anio.titulo")
    an["A1"].font = TITULO
    an["A2"] = t("xlsx.anio.nota")
    an["A2"].font = GRIS
    # columnas por código; la cabecera visible va en el idioma de la petición
    cab = ["mes", "dias", "reparto", "abierto", "pasan"]
    cab += ["ocupacion", "plazas_noche"] if albergue else ["clientes"]
    cab += ["ventas", "coste_variable", "personal", "fijos", "resultado"]
    _fila(an, 4, [t(f"xlsx.col.{c}") for c in cab], NEGRITA)
    reparto = sup["reparto_mensual"]["valor"]
    abiertos = sup["meses_abiertos"]["valor"]
    ocup = sup["ocupacion_mensual"]["valor"] if albergue else None
    c_ = {n: get_column_letter(i) for i, n in enumerate(cab, 1)}
    u = c_["plazas_noche" if albergue else "clientes"]
    for m in range(12):
        r = 5 + m
        an.cell(r, 1, meses()[m]).font = NEGRO
        an.cell(r, 2, DIAS_MES[m]).font = NEGRO
        an.cell(r, 3, reparto[m]).number_format = PCT
        ab = an.cell(r, 4, 1 if abiertos[m] else 0)
        ab.font = AZUL
        an.cell(r, 5, f"={ref['peregrinos_anuales']}*C{r}").number_format = NUM
        if albergue:
            an.cell(r, 6, ocup[m]).number_format = PCT
            an[f"{u}{r}"] = (f"=IF(D{r}=1,MIN({ref['plazas']}*MIN(1,F{r}*{ref['factor_ocupacion']}),E{r}/B{r})*B{r},0)")
        else:
            demanda = f"E{r}/B{r}*{ref['captura_pct']}+{ref['clientes_locales_dia']}"
            if "capacidad_persona_dia" in ref:   # lo que el equipo puede atender al día pone el tope
                demanda = f"MIN({demanda},{ref['empleados']}*{ref['capacidad_persona_dia']})"
            an[f"{u}{r}"] = f"=IF(D{r}=1,({demanda})*B{r},0)"
        an[f"{u}{r}"].number_format = NUM
        v, cv, pe, fi, re = (c_[k] for k in ("ventas", "coste_variable", "personal", "fijos", "resultado"))
        an[f"{v}{r}"] = f"={u}{r}*{ref['ticket_medio']}"
        an[f"{cv}{r}"] = f"={v}{r}*{ref['coste_variable_pct']}"
        an[f"{pe}{r}"] = f"=IF(D{r}=1,{ref['empleados']}*{ref['coste_empleado_mes']},0)"
        an[f"{fi}{r}"] = f"={ref['alquiler_mes']}+{ref['otros_fijos_mes']}"
        an[f"{re}{r}"] = f"={v}{r}-{cv}{r}-{pe}{r}-{fi}{r}"
        for col in (v, cv, pe, fi, re):
            an[f"{col}{r}"].number_format = EUR
    tot = 17
    an.cell(tot, 1, t("xlsx.anio")).font = NEGRITA
    for col in [c_["pasan"], u, *(c_[k] for k in ("ventas", "coste_variable", "personal", "fijos", "resultado"))]:
        an[f"{col}{tot}"] = f"=SUM({col}5:{col}16)"
        an[f"{col}{tot}"].font = NEGRITA
        an[f"{col}{tot}"].number_format = NUM if col in (c_["pasan"], u) else EUR
    inversion = ref["inversion_inicial"] + (f"+{ref['compra_local']}" if "compra_local" in ref else "")
    re = c_["resultado"]
    v = c_["ventas"]
    pe = c_["personal"]
    fi = c_["fijos"]
    filas = [
        (t("xlsx.margen"), f"=IF({v}{tot}>0,{re}{tot}/{v}{tot},0)", PCT),
        (t("xlsx.dias_abiertos"), "=SUMPRODUCT(B5:B16,D5:D16)", NUM),
        (t("xlsx.plazas_media" if albergue else "xlsx.clientes_media"), f"=IF(B20>0,{u}{tot}/B20,0)", "#,##0.0"),
        (t("xlsx.plazas_equilibrio" if albergue else "xlsx.clientes_equilibrio"),
         f"=IF({ref['ticket_medio']}*(1-{ref['coste_variable_pct']})*B20>0,({pe}{tot}+{fi}{tot})/"
         f"({ref['ticket_medio']}*(1-{ref['coste_variable_pct']})*B20),0)", "#,##0.0"),
        (t("xlsx.recuperar"),
         f'=IF({re}{tot}>0,({inversion})/({re}{tot}/12),"{t("xlsx.no_recupera")}")', "#,##0"),
    ]
    for i, (etq, f, fmt) in enumerate(filas):
        an.cell(19 + i, 1, etq).font = NEGRO
        c = an.cell(19 + i, 2, f)
        c.number_format = fmt
        c.font = NEGRITA
    an.cell(19 + len(filas), 1, t("xlsx.recuperar.nota")).font = GRIS
    an.column_dimensions["A"].width = 52
    for i in range(2, len(cab) + 1):
        an.column_dimensions[get_column_letter(i)].width = 16
    an.freeze_panes = "B5"

    # ------------------------------------------------------------------ Escenarios y sensibilidad (valores de la web)
    es = wb.create_sheet(t("xlsx.hoja.escenarios"))
    es["A1"] = t("xlsx.esc.titulo", hoja=hoja_sup)
    es["A1"].font = NEGRITA
    _fila(es, 3, [t("pdf.escenario"), t("xlsx.esc.demanda"), t("xlsx.esc.ticket"), t("xlsx.esc.costes"), t("pdf.ventas"),
                  t("pdf.resultado"), t("xlsx.esc.meses")], NEGRITA)
    for i, k in enumerate(("pesimista", "base", "optimista")):
        e, r = a["escenarios"][k], a["resultados"][k]
        _fila(es, 4 + i, [t(f"esc.{k}"), e["demanda"], e["ticket"], e["costes"], r["ventas"], r["resultado"],
                          r["meses_recuperacion"] if r["meses_recuperacion"] is not None else t("comun.mas_de_10_anios")],
              formatos={5: EUR, 6: EUR})
    es.cell(8, 1, t("xlsx.sens.titulo", pct=f"{a['sensibilidad']['variacion']:.0%}")).font = NEGRITA
    _fila(es, 9, [t("pdf.variable"), t("xlsx.sens.bajo"), t("xlsx.sens.alto"), t("xlsx.sens.amplitud")], NEGRITA)
    for i, s in enumerate(a["sensibilidad"]["variables"]):
        _fila(es, 10 + i, [s["etiqueta"], s["resultado_bajo"], s["resultado_alto"], s["amplitud"]],
              formatos={2: EUR, 3: EUR, 4: EUR})
    es.cell(4, 1).comment = Comment(t("xlsx.redondeo"), "O camiño das oportunidades")
    es.column_dimensions["A"].width = 40
    for col in "BCDEFG":
        es.column_dimensions[col].width = 18

    # ------------------------------------------------------------------ Fuentes
    fu = wb.create_sheet(t("xlsx.hoja.fuentes"))
    _fila(fu, 1, [t("pdf.fuente"), t("xlsx.f.nombre"), t("xlsx.f.organismo"), t("xlsx.f.licencia"), t("xlsx.f.atribucion"),
                  t("pdf.datos_de"), t("xlsx.f.metodo"), t("xlsx.f.limitaciones"), "URL"], NEGRITA)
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
