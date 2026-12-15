"""Paso 4 del pipeline: carga de los artefactos en PostGIS.

Recrea el contenido de la base de datos en una sola transacción (si algo falla no queda una carga a medias):
fuentes, municipios, rutas con su eje, tramos, referenciación lineal (km a Santiago con ST_LineLocatePoint sobre
el eje de cada ruta), etapas, negocios, puntuaciones del modelo y series oficiales del simulador.

Uso:  DATABASE_URL=postgresql://camino:camino@localhost:5433/camino uv run python -m camino_etl.cargar
"""
import json
import os
from datetime import date

import geopandas as gpd
import numpy as np
import pandas as pd
import psycopg
import shapely

from camino_etl.comun import PROC as PROC_RAIZ
from camino_etl.comun import ROOT, SEMILLAS, log

PROC = PROC_RAIZ / "camino"
MIGRACIONES = ROOT / "db" / "migraciones"
TABLAS = ["supervivencia_cohorte", "precio_inmueble", "serie", "modelo_metrica", "puntuacion", "negocio", "etapa", "tramo_ruta", "tramo", "ruta", "municipio",
          "fuente", "metadatos"]
SECTOR_OSM = {"bar": "bar", "restaurante": "restaurante", "tienda": "tienda", "farmacia": "farmacia",
              "albergue_osm": "albergue"}
EN_EJE_M = 150          # un tramo a ≤ 150 m del eje se mide sobre el eje; si no, es una variante


def wkb(g) -> str:
    return shapely.to_wkb(g, hex=True)       # WKB hexadecimal: formato de texto que COPY acepta para geometry


def copiar(cur, tabla: str, columnas: list[str], filas) -> int:
    n = 0
    with cur.copy(f"COPY {tabla} ({', '.join(columnas)}) FROM STDIN") as cp:
        for fila in filas:
            cp.write_row(fila)
            n += 1
    log(f"  {tabla}: {n}")
    return n


def nulo(v):
    if v is None:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    return v


def entero(v):
    v = nulo(v)
    return None if v is None else round(v)


def main():
    url = os.environ.get("DATABASE_URL", "postgresql://camino:camino@localhost:5433/camino")
    fuentes = json.loads((SEMILLAS / "fuentes.json").read_text(encoding="utf-8"))
    mun = gpd.read_parquet(PROC / "municipios.parquet")
    mun_fuentes = json.loads((PROC / "municipios_fuentes.json").read_text(encoding="utf-8"))
    P = pd.read_parquet(PROC / "puntos.parquet")
    P = P[~P.control].copy()
    N = pd.read_parquet(PROC / "negocios.parquet")
    ejes = gpd.read_parquet(PROC / "ejes.parquet")
    trazados = gpd.read_parquet(PROC / "rutas.parquet")
    etapas = gpd.read_parquet(PROC / "etapas.parquet")
    km_red = pd.read_parquet(PROC / "km_red.parquet")
    scores = pd.read_parquet(PROC / "modelo" / "scores.parquet")
    metricas = json.loads((PROC / "modelo" / "metricas.json").read_text(encoding="utf-8"))
    aperturas = json.loads((PROC / "modelo" / "aperturas.json").read_text(encoding="utf-8"))
    rutas_csv = pd.read_csv(SEMILLAS / "peregrinos" / "rutas.csv").set_index("ruta_id")
    meses = pd.read_csv(SEMILLAS / "peregrinos" / "meses.csv")
    flujo = json.loads((PROC / "fuentes_flujo.json").read_text(encoding="utf-8"))

    with psycopg.connect(url) as con, con.cursor() as cur:
        for f in sorted(MIGRACIONES.glob("*.sql")):
            cur.execute(f.read_text(encoding="utf-8"))
        cur.execute("TRUNCATE " + ", ".join(TABLAS) + " CASCADE")
        log("cargando en", url.rsplit("@", 1)[-1])

        copiar(cur, "fuente", ["fuente_id", "nombre", "organismo", "url", "licencia", "atribucion", "tipo", "fecha_datos",
                               "fecha_consulta", "metodo", "limitaciones"],
               ([f[k] for k in ("fuente_id", "nombre", "organismo", "url", "licencia", "atribucion", "tipo", "fecha_datos",
                                "fecha_consulta", "metodo", "limitaciones")] for f in fuentes))

        copiar(cur, "municipio", ["municipio_ine", "nombre", "provincia", "geom", "poblacion", "poblacion_anio", "empresas",
                                  "empresas_comercio_transporte_hosteleria", "empresas_anio", "renta_persona_eur",
                                  "renta_anio", "viviendas_turisticas", "plazas_turisticas", "tasa_altas_emp",
                                  "tasa_bajas_emp", "crecimiento_neto_emp", "crecimiento_neto_aut", "saldo_migratorio",
                                  "saldo_migratorio_rel"],
               ((r.ine, r.nombre, r.provincia, wkb(r.geometry), entero(r.poblacion), mun_fuentes["poblacion"]["periodo"],
                 entero(r.empresas), entero(r.empresas_comercio_hosteleria), mun_fuentes["empresas"]["periodo"],
                 nulo(r.renta_persona), mun_fuentes["renta"]["periodo"],
                 entero(getattr(r, "viviendas_turisticas", None)), entero(getattr(r, "plazas_turisticas", None)),
                 nulo(getattr(r, "tasa_altas_emp", None)), nulo(getattr(r, "tasa_bajas_emp", None)),
                 nulo(getattr(r, "crecimiento_neto_emp", None)), nulo(getattr(r, "crecimiento_neto_aut", None)),
                 entero(getattr(r, "saldo_migratorio", None)), nulo(getattr(r, "saldo_migratorio_rel", None)))
                for r in mun.itertuples()))
        cur.execute("UPDATE municipio SET geom = ST_SetSRID(geom, 4326)")

        sup_f = SEMILLAS / "ine" / "codem_supervivencia_galicia.json"
        if sup_f.exists():
            sup_data = json.loads(sup_f.read_text(encoding="utf-8"))
            copiar(cur, "supervivencia_cohorte",
                   ["provincia_cod", "provincia", "cnae", "antiguedad", "cohorte", "periodo",
                    "tasa_1t", "tasa_2t", "tasa_3t", "tasa_4t", "fuente_id"],
                   ((f["provincia_cod"], f["provincia"], f["cnae"], f["antiguedad"], f["cohorte"], f["periodo"],
                     nulo(f.get("tasa_1t")), nulo(f.get("tasa_2t")), nulo(f.get("tasa_3t")), nulo(f.get("tasa_4t")),
                     f["fuente_id"]) for f in sup_data["filas"]))

        # ------------------------------------------------------------ rutas: eje (3035) y trazado (4326)
        tz = trazados.set_index("ruta_id")
        tree_lugar = P[P.lugar.notna()]
        filas = []
        for e in ejes.itertuples():
            ini = shapely.Point(e.geometry.coords[0])
            d = np.hypot(tree_lugar.x - ini.x, tree_lugar.y - ini.y)
            entrada = tree_lugar.lugar.values[int(np.argmin(d))] if len(d) and d.min() < 3000 else "Entrada en Galicia"
            rc = rutas_csv.loc[e.ruta_id]
            filas.append((e.ruta_id, tz.loc[e.ruta_id, "nombre"], int(tz.loc[e.ruta_id, "orden"]), tz.loc[e.ruta_id, "color"],
                          entrada, wkb(e.geometry), wkb(tz.loc[e.ruta_id, "geometry"]), float(e.longitud_km),
                          int(rc.compostelas_2025), 2025, "oficina-peregrino"))
        copiar(cur, "ruta", ["ruta_id", "nombre", "orden", "color", "entrada", "eje", "trazado", "longitud_km", "compostelas",
                             "compostelas_anio", "fuente_compostelas"], filas)
        cur.execute("UPDATE ruta SET eje = ST_SetSRID(eje, 3035), trazado = ST_SetSRID(trazado, 4326)")

        # ------------------------------------------------------------ tramos
        mun_ok = set(mun.ine)
        sc_idx = scores.set_index("punto") if "dist_fin_etapa_km" in scores.columns else None
        def sc_val(pid, col, default=None):
            if sc_idx is None or pid not in sc_idx.index:
                return default
            return nulo(sc_idx.at[pid, col])

        copiar(cur, "tramo", ["tramo_id", "geom", "lon", "lat", "municipio_ine", "lugar", "peregrinos_anuales",
                              "flujo_asignado", "ruta_principal", "poblacion_2km", "poblacion_5km", "renta_persona_eur",
                              "edificios_300m", "dist_pueblo_km", "dist_fin_etapa_km", "es_fin_etapa", "pos_en_etapa",
                              "en_ultimos_100km", "completitud_osm"],
               ((int(r.punto), wkb(shapely.Point(r.x, r.y)), float(r.lon), float(r.lat),
                 r.CUMUN if r.CUMUN in mun_ok else None, nulo(r.lugar), float(r.peregrinos), bool(r.peregrinos > 0),
                 r.grupo, nulo(r.pob_2km), nulo(r.pob_5km), nulo(r.renta), int(r.edificios_300m), float(r.dist_pueblo_km),
                 sc_val(int(r.punto), "dist_fin_etapa_km"), bool(sc_val(int(r.punto), "es_fin_etapa", False)),
                 sc_val(int(r.punto), "pos_en_etapa"), bool(sc_val(int(r.punto), "en_ultimos_100km", False)),
                 sc_val(int(r.punto), "completitud_osm"))
                for r in P.itertuples()))
        cur.execute("UPDATE tramo SET geom = ST_SetSRID(geom, 3035)")

        # ------------------------------------------------------------ referenciación lineal
        cur.execute("CREATE TEMP TABLE km_red (tramo_id INTEGER, ruta_id TEXT, km_red DOUBLE PRECISION) ON COMMIT DROP")
        copiar(cur, "km_red", ["tramo_id", "ruta_id", "km_red"],
               ((int(r.punto), r.ruta_id, float(r.km_red)) for r in km_red.itertuples()))
        cur.execute(f"""
            INSERT INTO tramo_ruta (tramo_id, ruta_id, km_santiago, en_eje)
            SELECT k.tramo_id, k.ruta_id,
                   CASE WHEN ST_DWithin(t.geom, r.eje, {EN_EJE_M})
                        THEN (1 - ST_LineLocatePoint(r.eje, t.geom)) * ST_Length(r.eje) / 1000
                        ELSE k.km_red END,
                   ST_DWithin(t.geom, r.eje, {EN_EJE_M})
            FROM km_red k JOIN tramo t USING (tramo_id) JOIN ruta r USING (ruta_id)""")
        log(f"  tramo_ruta: {cur.rowcount} (km sobre el eje con ST_LineLocatePoint)")

        # ------------------------------------------------------------ etapas: km del final sobre el eje
        cur.execute("CREATE TEMP TABLE fin_etapa (ruta_id TEXT, orden INTEGER, lugar TEXT, geom GEOMETRY) ON COMMIT DROP")
        copiar(cur, "fin_etapa", ["ruta_id", "orden", "lugar", "geom"],
               ((r.ruta_id, int(r.orden), r.lugar, wkb(r.geometry)) for r in etapas.itertuples()))
        cur.execute("""
            WITH f AS (SELECT ruta_id, orden, lugar, ST_SetSRID(geom, 3035) AS geom FROM fin_etapa),
            pos AS (
                -- junto al eje: ST_LineLocatePoint; en una rama que no es el eje (Fisterra frente a Muxía): km por la
                -- red del tramo de esa ruta más cercano
                SELECT f.ruta_id, f.orden, f.lugar, f.geom,
                       CASE WHEN ST_DWithin(f.geom, r.eje, 1000)
                            THEN (1 - ST_LineLocatePoint(r.eje, f.geom)) * ST_Length(r.eje) / 1000
                            ELSE (SELECT tr.km_santiago FROM tramo_ruta tr JOIN tramo t USING (tramo_id)
                                  WHERE tr.ruta_id = f.ruta_id ORDER BY t.geom <-> f.geom LIMIT 1) END AS km
                FROM f JOIN ruta r USING (ruta_id)
            ), pares AS (
                SELECT ruta_id, row_number() OVER w AS orden,
                       lag(lugar) OVER w AS inicio, lugar AS fin, lag(km) OVER w AS km_inicio, km AS km_fin, geom
                FROM pos WINDOW w AS (PARTITION BY ruta_id ORDER BY orden)
            )
            INSERT INTO etapa (ruta_id, orden, inicio, fin, km_inicio, km_fin, geom_fin)
            SELECT ruta_id, orden - 1, inicio, fin, km_inicio, km_fin, geom FROM pares
            WHERE inicio IS NOT NULL AND abs(km_inicio - km_fin) > 0.5""")
        log(f"  etapa: {cur.rowcount}")

        # ------------------------------------------------------------ negocios (último extracto de cada fuente)
        recientes = {i for ids in aperturas.values() for i in ids}
        tramos = set(P.punto.astype(int))
        osm = N[(N.fuente == "OSM") & (N.fecha == "2026-11")]
        reat = N[(N.fuente == "REAT") & (N.fecha == "2026-11")]

        def filas_neg():
            for r in osm.itertuples():
                tid = int(r.punto) if r.punto in tramos else None
                yield (f"osm:{r.id}", SECTOR_OSM[r.sector], None, nulo(r.name), None, wkb(shapely.Point(r.x, r.y)),
                       float(r.lon), float(r.lat), tid, float(r.dist_camino_m), "osm", "2026-11-29", r.id in recientes)
            for r in reat.itertuples():
                tid = int(r.punto) if r.punto in tramos else None
                plazas = None if pd.isna(r.plazas) else int(r.plazas)
                yield (f"reat:{r.id}", "alojamiento", r.tipo_aloj, None, plazas, wkb(shapely.Point(r.x, r.y)),
                       float(r.lon), float(r.lat), tid, float(r.dist_camino_m), "reat", "2026-11-01", r.id in recientes)
        copiar(cur, "negocio", ["negocio_id", "sector", "subtipo", "nombre", "plazas", "geom", "lon", "lat", "tramo_id",
                                "dist_camino_m", "fuente_id", "fecha_datos", "es_apertura_reciente"], filas_neg())
        cur.execute("UPDATE negocio SET geom = ST_SetSRID(geom, 3035)")

        # ------------------------------------------------------------ modelo
        sectores = [c[:-len("_indice")] for c in scores.columns if c.endswith("_indice")]
        copiar(cur, "puntuacion", ["tramo_id", "sector", "indice", "oferta_esperada", "negocios_300m", "dist_mas_cercano_km",
                                   "prob_apertura", "cuota_huff", "comp_efectiva_eb", "demanda_local_est", "factor_etapa",
                                   "factores", "gemelos"],
               ((int(r["punto"]), s, float(r[f"{s}_indice"]), float(r[f"{s}_lambda"]), int(r[f"{s}_n"]),
                 float(r[f"{s}_dist_km"]),
                 nulo(r.get(f"{s}_prob_apertura")), nulo(r.get(f"{s}_cuota_huff")), nulo(r.get(f"{s}_comp_eb")),
                 nulo(r.get(f"{s}_demanda_local")), nulo(r.get(f"{s}_factor_etapa")),
                 r.get(f"{s}_factores"), r.get(f"{s}_gemelos"))
                for _, r in scores.iterrows() for s in sectores if int(r["punto"]) in tramos))
        copiar(cur, "modelo_metrica", ["sector", "metricas"],
               ((s, json.dumps(m, ensure_ascii=False)) for s, m in metricas.items()))

        # ------------------------------------------------------------ series del simulador
        series = []
        for c in [c for c in meses.columns if c.startswith("compostelas_")]:
            anio = c.split("_")[1]
            for r in meses.itertuples():
                series.append((f"compostelas_mes_{anio}", f"{r.mes:02d}", float(getattr(r, c)), "compostelas",
                               "oficina-peregrino"))
        # compostelas de cada camino por año: la evolución de la afluencia
        for ruta_id, r in rutas_csv.iterrows():
            for c in [c for c in rutas_csv.columns if c.startswith("compostelas_")]:
                series.append((f"compostelas_ruta_{ruta_id}", c.split("_")[1], float(r[c]), "compostelas",
                               "oficina-peregrino"))
        eoa = json.loads((SEMILLAS / "ine" / "tabla_9667.json").read_text(encoding="utf-8"))
        gal = next(s for s in eoa["series"] if s["cod"] == "EOT24415")
        for d in gal["datos"]:
            series.append(("ocupacion_albergues_galicia", d["periodo"], d["valor"] / 100, "proporción de plazas", "ine-eoa"))
        etcl = json.loads((SEMILLAS / "ine" / "tabla_6033.json").read_text(encoding="utf-8"))
        for s in etcl["series"]:
            for d in s["datos"]:
                series.append((f"coste_laboral_{s['cod'].lower()}", d["periodo"], d["valor"], "€/trabajador y mes", "ine-etcl"))
        eee = json.loads((SEMILLAS / "ine" / "tabla_36179.json").read_text(encoding="utf-8"))
        for cnae, m in eee["magnitudes"].items():
            series.append((f"margen_ebe_{cnae}", "2024", m["excedente_bruto_explotacion_keur"] / m["cifra_negocios_keur"],
                           "proporción de la cifra de negocios", "ine-eee"))
            series.append((f"personal_pct_{cnae}", "2024", m["gastos_personal_keur"] / m["cifra_negocios_keur"],
                           "proporción de la cifra de negocios", "ine-eee"))
            series.append((f"compras_pct_{cnae}", "2024", m["compras_bienes_servicios_keur"] / m["cifra_negocios_keur"],
                           "proporción de la cifra de negocios", "ine-eee"))
        gastos = json.loads((SEMILLAS / "ine" / "eee_gastos_2024.json").read_text(encoding="utf-8"))
        for cnae, m in gastos["magnitudes"].items():
            cifra = m["cifra_negocios_keur"]
            for clave, valor in (("consumos_pct", m["compras_bienes_servicios_keur"] - m["servicios_exteriores_keur"]),
                                 ("arrendamientos_pct", m["arrendamientos_keur"]),
                                 ("serv_ext_sin_alquiler_pct", m["servicios_exteriores_keur"] - m["arrendamientos_keur"]),
                                 ("suministros_pct", m["suministros_keur"])):
                series.append((f"{clave}_{cnae}", "2024", valor / cifra, "proporción de la cifra de negocios", "ine-eee"))
        copiar(cur, "serie", ["serie_id", "periodo", "valor", "unidad", "fuente_id"], series)
        # referencia de la ocupación del albergue: mediana gallega de peregrinos al año por plaza de albergue a ≤ 5 km
        cur.execute("""
            INSERT INTO serie (serie_id, periodo, valor, unidad, fuente_id)
            SELECT 'peregrinos_por_plaza_albergue', '2025',
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY t.peregrinos_anuales / p.plazas),
                   'peregrinos al año por plaza a 5 km', 'modelo-flujo'
            FROM tramo t CROSS JOIN LATERAL (
                SELECT sum(n.plazas) AS plazas FROM negocio n
                WHERE n.sector = 'alojamiento' AND n.subtipo = 'albergue' AND ST_DWithin(n.geom, t.geom, 5000)) p
            WHERE t.flujo_asignado AND t.peregrinos_anuales > 0 AND p.plazas > 0""")

        precios = pd.read_csv(SEMILLAS / "costes" / "precios_inmuebles.csv", dtype={"municipio_ine": str})
        cols = ["municipio_ine", "tramo", "contratos", "sustituto", "alquiler_m2", "alquiler_p25", "alquiler_p75",
                "factor_nuevo", "relacion_local", "relacion_local_dato", "locales", "compra_m2", "compra_p25", "compra_p75"]
        n = copiar(cur, "precio_inmueble", ["tramo_poblacion" if c == "tramo" else c for c in cols],
                   ([entero(v) if c in ("contratos", "locales") else nulo(v) for c, v in zip(cols, f, strict=True)]
                    for f in precios[cols].itertuples(index=False)))
        log("precios de inmuebles:", n)

        meta = {"fecha_carga": date.today().isoformat(), "fuentes_flujo": json.dumps(flujo, ensure_ascii=False),
                "municipios_fuentes": json.dumps(mun_fuentes, ensure_ascii=False), "en_eje_m": str(EN_EJE_M)}
        copiar(cur, "metadatos", ["clave", "valor"], meta.items())
        cur.execute("ANALYZE")
    log("carga completada")


if __name__ == "__main__":
    main()
