"""Paso 2 del pipeline: municipios de Galicia con su contexto oficial (INE, CC BY 4.0).

- Geometría: secciones censales 2021 del INE disueltas por municipio.
- Población: padrón municipal (operación 22, tabla 29005), los dos últimos años publicados.
- Empresas: DIRCE (operación 52, tabla 4721), total y la rama «comercio, transporte y hostelería» (KAI).
- Renta neta media por persona: Atlas de Distribución de Renta de los Hogares (tabla 30824), último año.

Cada respuesta de la API del INE se guarda en data/raw/ine/api_*.json, con la URL y la fecha de consulta, para poder
reproducir y citar la cifra. Salida: data/processed/camino/municipios.parquet y municipios_fuentes.json
"""
import json
import re
from datetime import date

import httpx
import pandas as pd
import pyogrio

from camino_etl.comun import PROC, RAW, log

API = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{tabla}?{q}"
GALICIA = {"15", "27", "32", "36"}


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

    mun = mun.rename(columns={"CUMUN": "ine", "NMUN": "nombre", "NPRO": "provincia"})
    mun[["ine", "nombre", "provincia", "poblacion", "poblacion_anterior", "empresas", "empresas_comercio_hosteleria",
         "renta_persona", "geometry"]].to_parquet(PROC / "camino" / "municipios.parquet")
    fuentes = {
        "poblacion": {"operacion": "22 Cifras oficiales de población (padrón)", "tabla": "29005", "periodo": ult,
                      "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=29005", "filtros": "Sexo: Total (18:451)"},
        "empresas": {"operacion": "52 Directorio Central de Empresas (DIRCE)", "tabla": "4721", "periodo": anio_dirce,
                     "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=4721",
                     "filtros": "Total CNAE (AAA) y Comercio, transporte y hostelería (KAI)"},
        "renta": {"operacion": "Atlas de Distribución de Renta de los Hogares", "tabla": "30824", "periodo": anio_renta,
                  "url": "https://www.ine.es/jaxiT3/Tabla.htm?t=30824", "filtros": "Renta neta media por persona"},
    }
    (PROC / "camino" / "municipios_fuentes.json").write_text(json.dumps(fuentes, ensure_ascii=False, indent=1),
                                                             encoding="utf-8")
    log("guardado municipios.parquet")


if __name__ == "__main__":
    main()
