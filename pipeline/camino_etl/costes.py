"""Precios de alquiler y compra de inmuebles por municipio gallego, para el coste del local de cada negocio.

Fuentes (todas oficiales y descargadas tal cual en data/raw/costes/, con la fecha de consulta):
- SERPAVI, Sistema Estatal de Referencia del Precio del Alquiler de Vivienda (Ministerio de Vivienda y Agenda
  Urbana, CC BY 4.0): renta mensual y superficie de los contratos de alquiler de vivienda declarados a la Agencia
  Tributaria, por municipio y tipo (colectiva, unifamiliar), con mediana y percentiles 25 y 75. Fichero VDP001_01.
- Valor tasado de la vivienda libre (MIVAU, CC BY 4.0): €/m² por provincia y trimestre. Fichero VDP006_01.
- Estadística catastral urbana anual por distrito censal y uso (Dirección General del Catastro, reproducción
  autorizada citando la fuente): número de inmuebles, superficie media y valor catastral medio (€/m²) de vivienda
  colectiva, unifamiliar y uso comercial.

Método (lo que sale de aquí son estimaciones; los datos de partida se guardan aparte para poder citarlos):
- Alquiler de vivienda €/m²/mes del municipio = renta mediana / superficie mediana de SERPAVI (último año), con
  percentiles 25 y 75 como horquilla. Unifamiliar para un albergue (una casa entera), colectiva para el centro urbano.
- Relación local/vivienda del municipio = valor catastral €/m² del uso comercial / el de la vivienda colectiva. Las
  dos salen de la misma ponencia de valores del municipio, así que el cociente no arrastra la antigüedad de la
  ponencia: dice cuánto más (o menos) vale un local que un piso en ese municipio.
- Precio de compra de vivienda €/m² del municipio = valor tasado de la provincia × (valor catastral €/m² de la
  vivienda del municipio / el medio de la provincia, ponderado por superficie). El Catastro reparte el nivel
  provincial entre municipios; ponencias de años distintos añaden ruido, por eso se recorta a [0,35; 1,6].
- Municipios sin dato SERPAVI (menos de unos diez contratos): mediana de los municipios de su provincia y del
  mismo tamaño de población. Se marca como sustituto.
Salida: datos/costes/precios_inmuebles.csv (313 municipios, unas decenas de KB) y su ficha de procedencia.
"""
from __future__ import annotations

import csv
import io
import json
import re
import statistics
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote_plus

import httpx

from camino_etl.comun import RAW, SEMILLAS, log

GALICIA = ("15", "27", "32", "36")
CDN = "https://cdn.mivau.gob.es/portal-web-mivau/Datos_MIVAU/CSV/{f}.csv"
JAXI = "https://www.catastro.hacienda.gob.es/jaxi/tabla.do"
ANIO_CATASTRO = 2026
# tablas del Catastro: 1 inmuebles, 2 superficie media (m²), 3 valor catastral medio (€/m²)
TABLAS_CATASTRO = {1: "inmuebles", 2: "superficie_media", 3: "valor_medio"}
USOS = {"Vivienda Colectiva": "colectiva", "Vivienda Unifamiliar": "unifamiliar", "Comercial": "comercial"}
# Municipios fusionados que el Catastro aún publica por separado → código INE actual
FUSIONES = {"15026": "15902", "15063": "15902", "36011": "36902", "36012": "36902"}
DIR = RAW / "costes"
SALIDA = SEMILLAS / "costes" / "precios_inmuebles.csv"


# ------------------------------------------------------------------ descargas
def _descargar(url: str, destino: Path, **kw) -> Path:
    if destino.exists():
        return destino
    log("descarga", url)
    r = httpx.request(kw.pop("method", "GET"), url, timeout=300, follow_redirects=True, **kw)
    r.raise_for_status()
    destino.write_bytes(r.content)
    return destino


def mivau(fichero: str) -> list[dict]:
    p = _descargar(CDN.format(f=fichero), DIR / f"{fichero}.csv")
    texto = p.read_bytes().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto), delimiter=";"))


class _Formulario(HTMLParser):
    """Campos del formulario «tabla» de JAXI (el visor estadístico que usa el Catastro)."""

    def __init__(self) -> None:
        super().__init__()
        self.dentro, self.select, self.campos = False, None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form" and a.get("name") == "tabla":
            self.dentro = True
        if not self.dentro:
            return
        if tag == "input" and a.get("name") and a.get("type") not in ("text", "image"):
            self.campos.append([a["name"], a.get("value") or ""])
        elif tag == "select":
            self.select = a.get("name")
        elif tag == "option" and self.select:
            self.campos.append([self.select, a.get("value") or ""])

    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None
        elif tag == "form":
            self.dentro = False


class _Celdas(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.celdas: list[str] = []
        self._en = False
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        if tag in ("td", "th"):
            self._en, self._buf = True, ""

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._en:
            self.celdas.append(" ".join(self._buf.split()))
            self._en = False

    def handle_data(self, data):
        if self._en:
            self._buf += data


def catastro(tabla: int, prov: str) -> dict[str, dict[str, float | None]]:
    """Distrito censal (6 cifras) → uso → valor, de la tabla del año ANIO_CATASTRO."""
    destino = DIR / f"catastro_{ANIO_CATASTRO}_{tabla}_{prov}.html"
    if not destino.exists():
        q = f"path=/est{ANIO_CATASTRO}/catastro/distrito/&file=ANU{ANIO_CATASTRO}_{tabla}_{prov}.px&type=pcaxis&L=0"
        with httpx.Client(timeout=300, follow_redirects=True) as c:
            r = c.get(f"{JAXI}?{q}")
            r.raise_for_status()
            f = _Formulario()
            f.feed(r.text)
            campos = f.campos
            n = {k: sum(1 for c_, _ in campos if c_ == k) for k in ("cri1", "cri2")}
            campos = [[k, str(n["cri" + k[-1]]) if k in ("sel_1", "sel_2") else v] for k, v in campos]
            campos.append(["NumCeldas", str(n["cri1"] * n["cri2"])])
            log("descarga catastro", tabla, prov)
            cuerpo = "&".join(f"{quote_plus(k)}={quote_plus(v)}" for k, v in campos)
            r = c.post(JAXI, content=cuerpo, headers={"content-type": "application/x-www-form-urlencoded"})
            r.raise_for_status()
            destino.write_bytes(r.content)
    html = destino.read_bytes().decode("cp1252")
    p = _Celdas()
    p.feed(html)
    celdas = p.celdas
    i_usos = celdas.index("Vivienda Colectiva")
    usos = celdas[i_usos:i_usos + 7]
    out = {}
    for i, c in enumerate(celdas):
        m = re.fullmatch(r"(\d{6}) - .*", c)
        if m and i + 7 < len(celdas):
            vals = celdas[i + 1:i + 8]
            out[m.group(1)] = {usos[j]: (None if v in ("..", ".", "") else float(v.replace(".", "").replace(",", ".")))
                               for j, v in enumerate(vals)}
    if not out:
        raise RuntimeError(f"la tabla {tabla} de la provincia {prov} del Catastro viene vacía")
    return out


# ------------------------------------------------------------------ cálculo
def serpavi() -> tuple[dict[str, dict], int]:
    filas = mivau("VDP001_01")
    anio_col = next(k for k in filas[0] if k.startswith("A"))
    anio = max(int(f[anio_col]) for f in filas if f["COD_PROVINCIA"] in GALICIA)
    d: dict[str, dict] = {}
    for f in filas:
        if f["COD_PROVINCIA"] not in GALICIA or int(f[anio_col]) != anio or not f["VALOR"]:
            continue
        m = d.setdefault(f["COD_POSTAL"], {"nombre": f["NOMBRE_MUNICIPIO"]})
        m[(f["ELEMENTO"], f["TIPO_VIVIENDA"], f["TIPO_MEDIDA"])] = float(f["VALOR"])
    return d, anio


def valor_tasado_provincial() -> tuple[dict[str, float], str]:
    filas = [f for f in mivau("VDP006_01") if f.get("Régimen", f.get("Régimen")) == "Libre"]
    claves = list(filas[0])
    anio, trim, valor, cpro = claves[0], claves[1], claves[2], claves[4]
    gal = [f for f in filas if f[cpro] and f[cpro].zfill(2) in GALICIA and f[valor]]
    ultimo = max((int(f[anio]), int(f[trim])) for f in gal)
    out = {f[cpro].zfill(2): float(f[valor].replace(",", ".")) for f in gal
           if (int(f[anio]), int(f[trim])) == ultimo}
    return out, f"{ultimo[0]}T{ultimo[1]}"


def catastro_municipios() -> dict[str, dict[str, dict[str, float]]]:
    """Municipio → uso → {n, superficie total, valor €/m² ponderado por superficie}."""
    mun: dict[str, dict] = {}
    for prov in GALICIA:
        n, s, v = (catastro(t, prov) for t in (1, 2, 3))
        for dist, usos in n.items():
            cod = FUSIONES.get(dist[:5], dist[:5])
            m = mun.setdefault(cod, {u: {"n": 0.0, "sup": 0.0, "val": 0.0, "supv": 0.0} for u in USOS.values()})
            for nombre_uso, u in USOS.items():
                nn, ss, vv = usos.get(nombre_uso), s.get(dist, {}).get(nombre_uso), v.get(dist, {}).get(nombre_uso)
                if not nn:
                    continue
                m[u]["n"] += nn
                if ss is not None:
                    m[u]["sup"] += nn * ss
                    if vv is not None:
                        m[u]["val"] += nn * ss * vv
                        m[u]["supv"] += nn * ss
    return {c: {u: {"n": x["n"], "sup": x["sup"], "valor_m2": x["val"] / x["supv"] if x["supv"] else None}
                for u, x in m.items()} for c, m in mun.items()}


TRAMOS = ("<5000", "5000-20000", "20000-50000", "50000+")  # los de la estadística de fianzas de la Xunta


def tramo(p: float | None) -> str:
    if p is None or p < 5000:
        return TRAMOS[0]
    return TRAMOS[1] if p < 20000 else TRAMOS[2] if p < 50000 else TRAMOS[3]


def alquiler_m2(m: dict) -> tuple[float, float, float] | None:
    """€/m²/mes de la vivienda colectiva: renta mediana, P25 y P75 entre la superficie mediana."""
    try:
        sup = m[("SUPERFICIE", "COLECTIVA", "MEDIANA")]
        return tuple(m[("PRECIO", "COLECTIVA", q)] / sup for q in ("MEDIANA", "PERCENT25", "PERCENT75"))  # type: ignore[return-value]
    except (KeyError, ZeroDivisionError):
        return None


def _media(pares: list[tuple[float, float]]) -> float:
    return sum(v * w for v, w in pares) / sum(w for _, w in pares)


def calcular(poblacion: dict[str, float]) -> tuple[list[dict], dict]:
    serp, anio_serp = serpavi()
    tasado, trimestre = valor_tasado_provincial()
    cat = catastro_municipios()
    with (SEMILLAS / "costes" / "fianzas_xunta_2024.csv").open(encoding="utf-8") as fh:
        fianzas = {(f["ambito"], f["codigo"]): float(f["renta_m2_eur"]) for f in csv.DictReader(fh)}

    filas = []
    for cod in sorted(poblacion):
        s = serp.get(cod, {})
        a = alquiler_m2(s) if s else None
        c = cat.get(cod)
        piso, local = (c["colectiva"]["valor_m2"], c["comercial"]["valor_m2"]) if c else (None, None)
        filas.append({
            "municipio_ine": cod, "provincia": cod[:2], "tramo": tramo(poblacion.get(cod)),
            "contratos": s.get(("VIVIENDA", "COLECTIVA", "RECUENTO")),
            "serpavi_m2": a[0] if a else None, "serpavi_p25": a[1] if a else None, "serpavi_p75": a[2] if a else None,
            # mismo municipio, misma ponencia de valores: cuánto vale el m² de un local frente al de un piso.
            # Con menos de 4 locales el Catastro no publica el dato y se toma 1 (local = piso).
            "relacion_local": min(2.5, max(0.6, local / piso)) if piso and local else 1.0,
            "relacion_local_dato": bool(piso and local),
            "locales": c["comercial"]["n"] if c else None,
        })

    # Municipios sin dato SERPAVI: mediana de los de su provincia y tramo de población
    grupos: dict[tuple[str, str], list[dict]] = {}
    for f in filas:
        if f["serpavi_m2"]:
            grupos.setdefault((f["provincia"], f["tramo"]), []).append(f)
    for f in filas:
        f["sustituto"] = not f["serpavi_m2"]
        if f["sustituto"]:
            g = grupos.get((f["provincia"], f["tramo"])) or [x for k, v in grupos.items() if k[0] == f["provincia"] for x in v]
            for q in ("m2", "p25", "p75"):
                f[f"serpavi_{q}"] = statistics.median(x[f"serpavi_{q}"] for x in g)

    # SERPAVI recoge todos los contratos vivos declarados; quien abre un negocio firma uno nuevo. Las fianzas
    # depositadas en la Xunta en 2024 dan el €/m² de los contratos nuevos por tamaño de concello (y en las 7
    # ciudades): su cociente con SERPAVI en el mismo grupo pasa de un precio a otro.
    factor_tramo = {}
    for t in TRAMOS:
        g = [(f["serpavi_m2"], f["contratos"]) for f in filas if f["tramo"] == t and not f["sustituto"] and f["contratos"]]
        factor_tramo[t] = fianzas[("tamano", t)] / _media(g)
    for f in filas:
        propio = fianzas.get(("concello", f["municipio_ine"]))
        factor = propio / f["serpavi_m2"] if propio and not f["sustituto"] else factor_tramo[f["tramo"]]
        f["factor_nuevo"] = min(1.5, max(0.8, factor))
        for q in ("m2", "p25", "p75"):
            f[f"alquiler_{q}"] = f[f"serpavi_{q}"] * f["factor_nuevo"]

    # Compra: valor tasado de la provincia repartido por el alquiler relativo del municipio (el alquiler sí es
    # comparable entre municipios; el valor catastral no, porque cada ponencia es de un año distinto)
    media_prov = {p: _media([(f["serpavi_m2"], f["contratos"]) for f in filas
                             if f["provincia"] == p and not f["sustituto"] and f["contratos"]]) for p in GALICIA}
    for f in filas:
        base = tasado[f["provincia"]] / media_prov[f["provincia"]]
        for q in ("m2", "p25", "p75"):
            f[f"compra_{q}"] = base * f[f"serpavi_{q}"]

    meta = {"serpavi_anio": anio_serp, "valor_tasado_trimestre": trimestre, "valor_tasado_provincia": tasado,
            "catastro_anio": ANIO_CATASTRO, "fianzas_anio": 2024,
            "factor_nuevo_por_tramo": {k: round(v, 3) for k, v in factor_tramo.items()},
            "alquiler_medio_provincia": {k: round(v, 3) for k, v in media_prov.items()},
            "consultado": date.today().isoformat()}
    return filas, meta


COLUMNAS = ["municipio_ine", "tramo", "contratos", "sustituto", "alquiler_m2", "alquiler_p25", "alquiler_p75",
            "factor_nuevo", "relacion_local", "relacion_local_dato", "locales", "compra_m2", "compra_p25", "compra_p75"]


def main() -> None:
    import pandas as pd

    from camino_etl.comun import PROC
    mun = pd.read_parquet(PROC / "camino" / "municipios.parquet")
    filas, meta = calcular(dict(zip(mun.ine, mun.poblacion, strict=True)))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with SALIDA.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for f in filas:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()})
    SALIDA.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log("precios de inmuebles:", len(filas), "municipios en", SALIDA)


if __name__ == "__main__":
    main()
