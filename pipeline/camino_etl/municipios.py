"""Paso 2 del pipeline: municipios de Galicia con su contexto oficial (INE, CC BY 4.0).

- Geometría: secciones censales 2021 del INE disueltas por municipio.
- Población: padrón municipal (operación 22, tabla 29005), los dos últimos años publicados.
- Empresas: DIRCE (operación 52, tabla 4721), total y la rama «comercio, transporte y hostelería» (KAI).
- Renta neta media por persona: Atlas de Distribución de Renta de los Hogares (tabla 30824), último año.
- Viviendas turísticas y plazas: VTE (operación 410, tabla 39363), último mes publicado.
- Dinamismo empresarial (empresas y autónomos): CODEM (operación 426, tablas 82132 y 82139), media trimestral del último año.
- Saldo migratorio municipal: EMCR (operación 455, tabla 69767), último año publicado.
- Supervivencia por cohortes (provincial × CNAE 47/55/56): CODEM (operación 426, tabla 82129), guardado en datos/ine/.

Cada respuesta o CSV del INE se guarda en data/raw/ine/ para poder reproducir y citar la cifra.
Salida: data/processed/camino/municipios.parquet, municipios_fuentes.json y datos/ine/codem_supervivencia_galicia.json
"""
import json
import re
from datetime import date

import httpx
import pandas as pd
import pyogrio

from camino_etl.comun import PROC, RAW, SEMILLAS, log

API = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{tabla}?{q}"
CSV_INE = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/{tabla}.csv"
GALICIA = {"15", "27", "32", "36"}
PROV_NOMBRE = {"15": "A Coruña", "27": "Lugo", "32": "Ourense", "36": "Pontevedra"}


def ine(tabla: str, q: str) -> list[dict]:
    url = API.format(tabla=tabla, q=q)
    f = RAW / "ine" / f"api_{tabla}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["url"] == url:
            return d["series"]
    log("INE", url)
    r = httpx.get(url, timeout=180)
    r.raise_for_status()
    series = r.json()
    f.write_text(json.dumps({"url": url, "consultado": date.today().isoformat(), "series": series}, ensure_ascii=False),
                 encoding="utf-8")
    return series


def ine_csv(tabla: str) -> pd.DataFrame:
    """Descarga y cachea una tabla oficial del INE en formato CSV separado por punto y coma."""
    f = RAW / "ine" / f"ine_{tabla}.csv"
    if not f.exists():
        url = CSV_INE.format(tabla=tabla)
        log("INE CSV", url)
        with httpx.Client(timeout=180, follow_redirects=True) as cli, cli.stream("GET", url) as r:
            r.raise_for_status()
            with f.open("wb") as out:
                for chunk in r.iter_bytes(65536):
                    out.write(chunk)
    return pd.read_csv(f, sep=";", dtype=str, encoding="utf-8-sig")


def num_es(serie: pd.Series) -> pd.Series:
    """Convierte números con formato español (miles con punto, decimales con coma) a float."""
    s = serie.astype(str).str.strip()
    s = s.where(~s.isin(["", "..", ".", "nan", "None", '""']))
    return pd.to_numeric(s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce")


def por_municipio(series, filtro) -> dict[str, dict[int, float]]:
    out = {}
    for s in series:
        meta = s["MetaData"]
        cod = meta[0]["Codigo"]
        if len(cod) == 5 and cod[:2] in GALICIA and filtro(meta):
            datos = {v["Anyo"]: v["Valor"] for v in s["Data"] if v.get("Valor") is not None}
            if datos:
                out[cod] = datos
    return out


def cargar_vte() -> tuple[dict[str, float], dict[str, float], str]:
    df = ine_csv("39363")
    g = df[df["Municipios"].notna() & df["Municipios"].str[:2].isin(GALICIA)].copy()
    ult = str(g["Periodo"].max())
    g = g[g["Periodo"] == ult].copy()
    g["ine"] = g["Municipios"].str[:5]
    g["val"] = num_es(g["Total"])
    viv = g[g["Viviendas y plazas"] == "Viviendas turísticas"].set_index("ine")["val"].dropna().to_dict()
    plz = g[g["Viviendas y plazas"] == "Plazas"].set_index("ine")["val"].dropna().to_dict()
    return viv, plz, ult


def cargar_codem_municipal(tabla: str) -> tuple[dict[str, float], dict[str, float], dict[str, float], str]:
    df = ine_csv(tabla)
    g = df[df["Municipios"].notna() & df["Municipios"].str[:2].isin(GALICIA)].copy()
    periodos = sorted(g["Periodo"].dropna().unique())
    ult_anio = periodos[-1][:4]
    p_anio = [p for p in periodos if p.startswith(ult_anio)]
    g = g[g["Periodo"].isin(p_anio)].copy()
    g["ine"] = g["Municipios"].str[:5]
    g["val"] = num_es(g["Total"])
    # Media de los trimestres disponibles del último año para suavizar ruido estacional
    piv = g.groupby(["ine", "Indicadores"])["val"].mean().unstack()
    altas = piv.get("Tasa de Altas", pd.Series(dtype=float)).dropna().to_dict()
    bajas = piv.get("Tasa de Bajas", pd.Series(dtype=float)).dropna().to_dict()
    neto = piv.get("Tasa Neta de Crecimiento", pd.Series(dtype=float)).dropna().to_dict()
    etiqueta = f"{p_anio[0]}–{p_anio[-1]}" if len(p_anio) > 1 else p_anio[0]
    return altas, bajas, neto, etiqueta


def cargar_emcr() -> tuple[dict[str, float], str]:
    df = ine_csv("69767")
    g = df[
        df["Municipios"].notna()
        & df["Municipios"].str[:2].isin(GALICIA)
        & (df["Sexo"] == "Ambos sexos")
        & (df["Tipo de saldo"] == "Saldo total")
    ].copy()
    ult = str(g["Periodo"].max())
    g = g[g["Periodo"] == ult].copy()
    g["ine"] = g["Municipios"].str[:5]
    g["val"] = num_es(g["Total"])
    return g.set_index("ine")["val"].dropna().to_dict(), ult


def exportar_supervivencia_codem() -> str:
    """Extrae la supervivencia trimestral por provincia gallega y división CNAE (47, 55, 56) de la tabla 82129."""
    df = ine_csv("82129")
    g = df[
        df["Provincias"].str[:2].isin(GALICIA)
        & df["Divisiones CNAE"].str[:2].isin(["47", "55", "56"])
        & (df["Cohortes"] == "Cohorte 1 de enero")
        & df["Antigüedad"].isin(["Todas las edades", "5 y menos años"])
        & df["Conceptos demográficos"].str.startswith("Porcentaje de supervivencias")
    ].copy()
    g["val"] = num_es(g["Total"])
    g = g[g["val"].notna()].copy()
    g["prov"] = g["Provincias"].str[:2]
    g["cnae"] = g["Divisiones CNAE"].str[:2]
    mapa_t = {
        "Porcentaje de supervivencias en el primer trimestre": "t1",
        "Porcentaje de supervivencias en el segundo trimestre": "t2",
        "Porcentaje de supervivencias en el tercer trimestre": "t3",
        "Porcentaje de supervivencias en el cuarto trimestre": "t4",
    }
    g["clave"] = g["Conceptos demográficos"].map(mapa_t)
    periodos = sorted(g["Periodo"].unique())
    etiqueta = f"{periodos[0]}–{periodos[-1]}" if len(periodos) > 1 else periodos[0]
    filas = []
    for (prov, cnae, ant), sub in g.groupby(["prov", "cnae", "Antigüedad"]):
        tasas = {r.clave: round(float(r.val) / 100.0, 4) for r in sub.itertuples() if r.clave}
        if not tasas:
            continue
        filas.append({
            "provincia_cod": prov,
            "provincia": PROV_NOMBRE[prov],
            "cnae": cnae,
            "antiguedad": "jovenes_5_o_menos" if ant == "5 y menos años" else "todas",
            "cohorte": "Cohorte 1 de enero 2026",
            "periodo": etiqueta,
            "tasa_1t": tasas.get("t1"),
            "tasa_2t": tasas.get("t2"),
            "tasa_3t": tasas.get("t3"),
            "tasa_4t": tasas.get("t4"),
            "fuente_id": "ine-codem-supervivencia",
        })
    out = SEMILLAS / "ine" / "codem_supervivencia_galicia.json"
    out.write_text(json.dumps({"tabla": "82129", "operacion": "426", "consultado": date.today().isoformat(),
                               "periodo": etiqueta, "filas": filas}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    log(f"CODEM supervivencia {etiqueta}: {len(filas)} registros guardados en {out.name}")
    return etiqueta


def main():
    secc = pyogrio.read_dataframe(RAW / "cartografia/secc_x/Seccionado_2021/SECC_CE_20210101.shp",
                                  columns=["CUMUN", "CPRO", "NMUN", "NPRO"])
    secc = secc[secc.CPRO.isin(GALICIA)]
    mun = secc.dissolve(by="CUMUN", as_index=False, aggfunc="first").to_crs(4326)
    mun["geometry"] = mun.geometry.simplify(0.0005)          # ~50 m: suficiente para el mapa
    log("municipios de Galicia:", len(mun))

    pad = por_municipio(ine("29005", "nult=2&tv=18:451&tip=AM"),
                        lambda m: m[1]["Nombre"] == "Total" and m[2]["Nombre"] == "Total habitantes")
    ult = max(max(v) for v in pad.values())
    mun["poblacion"] = mun.CUMUN.map(lambda c: pad.get(c, {}).get(ult))
    mun["poblacion_anterior"] = mun.CUMUN.map(lambda c: pad.get(c, {}).get(ult - 1))
    log(f"padrón {ult}: {mun.poblacion.notna().sum()} municipios, {int(mun.poblacion.sum()):,} habitantes")

    dirce = ine("4721", "nult=1&tip=AM")
    tot = por_municipio(dirce, lambda m: m[3]["Codigo"] == "AAA")
    kai = por_municipio(dirce, lambda m: m[3]["Codigo"] == "KAI")
    anio_dirce = max(max(v) for v in tot.values())
    mun["empresas"] = mun.CUMUN.map(lambda c: tot.get(c, {}).get(anio_dirce))
    mun["empresas_comercio_hosteleria"] = mun.CUMUN.map(lambda c: kai.get(c, {}).get(anio_dirce))
    log(f"DIRCE {anio_dirce}: {mun.empresas.notna().sum()} municipios con empresas")

    renta, anio_renta = {}, 0
    pat = re.compile(r"^(\d{5}) [^;]*;;;Renta neta media por persona;(\d{4});(\d[\d.]*)")
    with open(RAW / "ine" / "adrh_30824.csv", encoding="utf-8-sig") as fh:
        for line in fh:
            m = pat.match(line)
            if m and m.group(1)[:2] in GALICIA:
                y = int(m.group(2))
                renta.setdefault(m.group(1), {})[y] = float(m.group(3).replace(".", ""))
                anio_renta = max(anio_renta, y)
    mun["renta_persona"] = mun.CUMUN.map(lambda c: renta.get(c, {}).get(anio_renta))
    log(f"renta {anio_renta}: {mun.renta_persona.notna().sum()} municipios")

    # Nuevas fuentes oficiales del INE: VTE (39363), CODEM municipal (82132/82139), EMCR (69767) y supervivencia (82129)
    viv, plz, per_vte = cargar_vte()
    mun["viviendas_turisticas"] = mun.CUMUN.map(viv)
    mun["plazas_turisticas"] = mun.CUMUN.map(plz)
    log(f"VTE {per_vte}: {mun.viviendas_turisticas.notna().sum()} municipios, {int(mun.plazas_turisticas.sum()):,} plazas")

    altas_e, bajas_e, neto_e, per_emp = cargar_codem_municipal("82132")
    _, _, neto_a, per_aut = cargar_codem_municipal("82139")
    mun["tasa_altas_emp"] = mun.CUMUN.map(altas_e)
    mun["tasa_bajas_emp"] = mun.CUMUN.map(bajas_e)
    mun["crecimiento_neto_emp"] = mun.CUMUN.map(neto_e)
    mun["crecimiento_neto_aut"] = mun.CUMUN.map(neto_a)
    log(f"CODEM {per_emp}: {mun.crecimiento_neto_emp.notna().sum()} municipios (emp), {mun.crecimiento_neto_aut.notna().sum()} (aut)")

    mig, per_mig = cargar_emcr()
    mun["saldo_migratorio"] = mun.CUMUN.map(mig)
    mun["saldo_migratorio_rel"] = (mun["saldo_migratorio"] / mun["poblacion"] * 1000.0).where(mun["poblacion"] > 0)
    log(f"EMCR {per_mig}: {mun.saldo_migratorio.notna().sum()} municipios con saldo migratorio")

    per_sup = exportar_supervivencia_codem()

    mun = mun.rename(columns={"CUMUN": "ine", "NMUN": "nombre", "NPRO": "provincia"})
    cols = [
        "ine", "nombre", "provincia", "poblacion", "poblacion_anterior",
        "empresas", "empresas_comercio_hosteleria", "renta_persona",
        "viviendas_turisticas", "plazas_turisticas",
        "tasa_altas_emp", "tasa_bajas_emp", "crecimiento_neto_emp", "crecimiento_neto_aut",
        "saldo_migratorio", "saldo_migratorio_rel", "geometry",
    ]
    mun[cols].to_parquet(PROC / "camino" / "municipios.parquet")
    fuentes = {
        "poblacion": {"operacion": "22 Cifras oficiales de población (padrón)", "tabla": "29005", "periodo": ult,
                      "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=29005", "filtros": "Sexo: Total (18:451)"},
        "empresas": {"operacion": "52 Directorio Central de Empresas (DIRCE)", "tabla": "4721", "periodo": anio_dirce,
                     "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=4721",
                     "filtros": "Total CNAE (AAA) y Comercio, transporte y hostelería (KAI)"},
        "renta": {"operacion": "Atlas de Distribución de Renta de los Hogares", "tabla": "30824", "periodo": anio_renta,
                  "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=30824", "filtros": "Renta neta media por persona"},
        "vte": {"operacion": "410 Medición del número de viviendas turísticas (VTE)", "tabla": "39363", "periodo": per_vte,
                "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=39363", "filtros": "Viviendas turísticas y plazas por municipio"},
        "codem_dinamismo": {"operacion": "426 Coyuntura Demográfica de Empresas (CODEM)", "tabla": "82132/82139",
                            "periodo": per_emp, "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=82132",
                            "filtros": f"Tasas medias trimestrales de empresas ({per_emp}) y autónomos ({per_aut})"},
        "codem_supervivencia": {"operacion": "426 Coyuntura Demográfica de Empresas (CODEM)", "tabla": "82129",
                                "periodo": per_sup, "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=82129",
                                "filtros": "Galicia, CNAE 47/55/56, Cohorte 1 de enero, ≤5 años y todas las edades"},
        "emcr": {"operacion": "455 Estadística de Migraciones y Cambios de Residencia (EMCR)", "tabla": "69767",
                 "periodo": per_mig, "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=69767",
                 "filtros": "Ambos sexos, saldo migratorio total por municipio"},
    }
    (PROC / "camino" / "municipios_fuentes.json").write_text(json.dumps(fuentes, ensure_ascii=False, indent=1),
                                                             encoding="utf-8")
    log("guardado municipios.parquet")


if __name__ == "__main__":
    main()
