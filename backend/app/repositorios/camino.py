"""Consultas a PostGIS. Solo lectura; todas parametrizadas.

Convenciones del esquema (db/migraciones): geometrías de cálculo en EPSG:3035 (metros), salida en EPSG:4326.
"""
from __future__ import annotations

import json
from typing import Any

from psycopg import Connection

Fila = dict[str, Any]

# Sector de la aplicación → sector y subtipo en la tabla negocio, y sector del modelo de aperturas
COMPETENCIA: dict[str, tuple[str, str | None]] = {
    "albergue": ("alojamiento", "albergue"),     # registro oficial (REAT), con plazas
    "bar": ("bar", None),
    "restaurante": ("restaurante", None),
    "tienda": ("tienda", None),
}
SECTOR_MODELO = {"albergue": "alojamiento", "bar": "bar", "restaurante": "restaurante", "tienda": "tienda"}


def salud(con: Connection) -> Fila:
    return con.execute("SELECT (SELECT valor FROM metadatos WHERE clave = 'fecha_carga') AS fecha_carga, "
                       "(SELECT count(*) FROM tramo) AS tramos").fetchone()


def rutas(con: Connection) -> list[Fila]:
    return con.execute("""
        SELECT r.ruta_id, r.nombre, r.orden, r.color, r.entrada, round(r.longitud_km::numeric, 1)::float AS longitud_km,
               r.compostelas, r.compostelas_anio, r.fuente_compostelas,
               (SELECT count(*) FROM etapa e WHERE e.ruta_id = r.ruta_id) AS etapas
        FROM ruta r ORDER BY r.orden""").fetchall()


def ruta(con: Connection, ruta_id: str) -> Fila | None:
    return con.execute("SELECT ruta_id, nombre, color, entrada, longitud_km, compostelas, compostelas_anio "
                       "FROM ruta WHERE ruta_id = %s", (ruta_id,)).fetchone()


def trazados_geojson(con: Connection) -> dict[str, Any]:
    filas = con.execute("""
        SELECT ruta_id, nombre, color, orden, ST_AsGeoJSON(trazado, 5)::json AS geom FROM ruta ORDER BY orden""").fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": f["ruta_id"], "geometry": f["geom"],
         "properties": {"ruta_id": f["ruta_id"], "nombre": f["nombre"], "color": f["color"], "orden": f["orden"]}}
        for f in filas]}


def etapas_geojson(con: Connection) -> dict[str, Any]:
    filas = con.execute("""
        SELECT e.ruta_id, e.orden, e.fin, round(e.km_fin::numeric, 1)::float AS km,
               (SELECT tr.tramo_id FROM tramo_ruta tr WHERE tr.ruta_id = e.ruta_id AND tr.en_eje
                ORDER BY abs(tr.km_santiago - e.km_fin) LIMIT 1) AS tramo_id,
               ST_AsGeoJSON(ST_Transform(e.geom_fin, 4326), 5)::json AS geom FROM etapa e ORDER BY e.ruta_id, e.orden""").fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": f["geom"],
         "properties": {"ruta_id": f["ruta_id"], "orden": f["orden"], "lugar": f["fin"],
                        "km": f["km"], "tramo_id": f["tramo_id"]}} for f in filas]}


def tramos_mapa(con: Connection) -> list[Fila]:
    """Una fila por tramo con lo que pinta el mapa: demanda, oferta a ≤ 300 m e índice del modelo por sector."""
    return con.execute("""
        WITH n AS (
            SELECT tramo_id,
                   count(*) FILTER (WHERE sector = 'bar') AS bar,
                   count(*) FILTER (WHERE sector = 'restaurante') AS restaurante,
                   count(*) FILTER (WHERE sector = 'tienda') AS tienda,
                   count(*) FILTER (WHERE sector = 'alojamiento' AND subtipo = 'albergue') AS albergue,
                   coalesce(sum(plazas) FILTER (WHERE sector = 'alojamiento' AND subtipo = 'albergue'), 0) AS plazas_albergue
            FROM negocio WHERE tramo_id IS NOT NULL GROUP BY tramo_id
        ), p AS (
            SELECT tramo_id, jsonb_object_agg(sector, round(indice)) AS indice FROM puntuacion GROUP BY tramo_id
        ), r AS (
            SELECT tramo_id, array_agg(ruta_id ORDER BY ruta_id) AS rutas, min(km_santiago) AS km FROM tramo_ruta GROUP BY tramo_id
        )
        SELECT t.tramo_id, round(t.lon::numeric, 5)::float AS lon, round(t.lat::numeric, 5)::float AS lat,
               round(t.peregrinos_anuales)::int AS peregrinos, t.flujo_asignado, t.ruta_principal, t.es_fin_etapa,
               coalesce(r.rutas, ARRAY[]::text[]) AS rutas, round(r.km::numeric, 1)::float AS km,
               coalesce(n.bar, 0) AS bar, coalesce(n.restaurante, 0) AS restaurante, coalesce(n.tienda, 0) AS tienda,
               coalesce(n.albergue, 0) AS albergue, coalesce(n.plazas_albergue, 0) AS plazas_albergue,
               coalesce(p.indice, '{}'::jsonb) AS indice
        FROM tramo t LEFT JOIN n USING (tramo_id) LEFT JOIN p USING (tramo_id) LEFT JOIN r USING (tramo_id)
        ORDER BY t.tramo_id""").fetchall()


def perfil(con: Connection, ruta_id: str, paso_km: float) -> list[Fila]:
    """Intervalos de `paso_km` a lo largo del eje de la ruta (de la entrada a Santiago)."""
    return con.execute("""
        WITH tr AS (
            SELECT tr.tramo_id, tr.km_santiago, t.peregrinos_anuales
            FROM tramo_ruta tr JOIN tramo t USING (tramo_id) WHERE tr.ruta_id = %(r)s AND tr.en_eje
        ), n AS (
            SELECT n.tramo_id, n.sector, n.subtipo, n.plazas FROM negocio n JOIN tr USING (tramo_id)
        ), b AS (
            SELECT floor(km_santiago / %(p)s) AS i, tramo_id, peregrinos_anuales FROM tr
        )
        SELECT (b.i * %(p)s)::float AS km_desde, ((b.i + 1) * %(p)s)::float AS km_hasta,
               count(DISTINCT b.tramo_id) AS tramos,
               (array_agg(b.tramo_id ORDER BY b.peregrinos_anuales DESC, b.tramo_id))[1] AS tramo_id,
               round(avg(b.peregrinos_anuales))::int AS peregrinos,
               count(n.*) FILTER (WHERE n.sector = 'bar') AS bar,
               count(n.*) FILTER (WHERE n.sector = 'restaurante') AS restaurante,
               count(n.*) FILTER (WHERE n.sector = 'tienda') AS tienda,
               count(n.*) FILTER (WHERE n.sector = 'alojamiento' AND n.subtipo = 'albergue') AS albergue,
               coalesce(sum(n.plazas) FILTER (WHERE n.sector = 'alojamiento' AND n.subtipo = 'albergue'), 0)::int AS plazas_albergue,
               coalesce(sum(n.plazas) FILTER (WHERE n.sector = 'alojamiento'), 0)::int AS plazas_alojamiento
        FROM b LEFT JOIN n USING (tramo_id)
        GROUP BY b.i ORDER BY b.i DESC""", {"r": ruta_id, "p": paso_km}).fetchall()


def etapas(con: Connection, ruta_id: str) -> list[Fila]:
    """Etapas de referencia con la demanda y la oferta de los tramos que recorren."""
    return con.execute("""
        WITH e AS (
            SELECT ruta_id, orden, inicio, fin, km_inicio, km_fin,
                   least(km_inicio, km_fin) AS km_a, greatest(km_inicio, km_fin) AS km_b FROM etapa WHERE ruta_id = %(r)s
        ), tr AS (
            SELECT e.orden, tr.tramo_id, t.peregrinos_anuales, t.municipio_ine
            FROM e JOIN tramo_ruta tr ON tr.ruta_id = e.ruta_id AND tr.km_santiago >= e.km_a AND tr.km_santiago < e.km_b
                   AND tr.en_eje
            JOIN tramo t USING (tramo_id)
        ), tr_agg AS (
            SELECT tr.orden, round(avg(tr.peregrinos_anuales))::int AS peregrinos,
                   array_agg(DISTINCT m.nombre) FILTER (WHERE m.nombre IS NOT NULL) AS municipios
            FROM tr LEFT JOIN municipio m USING (municipio_ine)
            GROUP BY tr.orden
        ), n_agg AS (
            SELECT tr.orden,
                   count(*) FILTER (WHERE n.sector = 'bar') AS bar,
                   count(*) FILTER (WHERE n.sector = 'restaurante') AS restaurante,
                   count(*) FILTER (WHERE n.sector = 'tienda') AS tienda
            FROM tr JOIN negocio n USING (tramo_id)
            GROUP BY tr.orden
        ), fin AS (  -- plazas de albergue a ≤ 2 km del final de etapa: donde se duerme
            SELECT e.orden, coalesce(sum(n.plazas), 0)::int AS plazas, count(n.*) AS albergues
            FROM etapa e LEFT JOIN negocio n ON n.sector = 'alojamiento' AND n.subtipo = 'albergue'
                 AND ST_DWithin(n.geom, e.geom_fin, 2000)
            WHERE e.ruta_id = %(r)s GROUP BY e.orden
        ), tf AS (  -- tramo de la ruta más cercano al final de etapa: el punto que abre el simulador
            SELECT e.orden, x.tramo_id
            FROM etapa e CROSS JOIN LATERAL (
                SELECT t.tramo_id FROM tramo_ruta tr JOIN tramo t USING (tramo_id)
                WHERE tr.ruta_id = e.ruta_id ORDER BY t.geom <-> e.geom_fin LIMIT 1) x
            WHERE e.ruta_id = %(r)s
        )
        SELECT e.orden, tf.tramo_id AS tramo_fin, e.inicio, e.fin, round(e.km_inicio::numeric, 1)::float AS km_inicio,
               round(e.km_fin::numeric, 1)::float AS km_fin, round(abs(e.km_inicio - e.km_fin)::numeric, 1)::float AS longitud_km,
               tr_agg.peregrinos, tr_agg.municipios,
               coalesce(n_agg.bar, 0) AS bar, coalesce(n_agg.restaurante, 0) AS restaurante,
               coalesce(n_agg.tienda, 0) AS tienda,
               fin.albergues AS albergues_fin, fin.plazas AS plazas_albergue_fin
        FROM e JOIN fin USING (orden) LEFT JOIN tf USING (orden)
             LEFT JOIN tr_agg USING (orden) LEFT JOIN n_agg USING (orden)
        ORDER BY e.orden""", {"r": ruta_id}).fetchall()


def situar(con: Connection, lon: float, lat: float) -> Fila | None:
    return con.execute("""
        WITH p AS (SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3035) AS g)
        SELECT t.tramo_id, ST_Distance(t.geom, p.g) AS distancia_m FROM tramo t, p ORDER BY t.geom <-> p.g LIMIT 1""",
                       (lon, lat)).fetchone()


def tramo(con: Connection, tramo_id: int, *, incluir_modelo: bool = True) -> Fila | None:
    return con.execute("""
        SELECT t.tramo_id, t.lon, t.lat, t.lugar, t.peregrinos_anuales, t.flujo_asignado, t.ruta_principal,
               t.poblacion_2km, t.poblacion_5km, t.renta_persona_eur, t.edificios_300m, t.dist_pueblo_km,
               t.dist_fin_etapa_km, t.es_fin_etapa, t.pos_en_etapa, t.en_ultimos_100km, t.completitud_osm,
               m.municipio_ine, m.nombre AS municipio, m.provincia, m.poblacion, m.poblacion_anio, m.empresas,
               m.empresas_comercio_transporte_hosteleria, m.empresas_anio, m.renta_persona_eur AS renta_municipio,
               m.renta_anio, m.viviendas_turisticas, m.plazas_turisticas, m.crecimiento_neto_emp,
               m.crecimiento_neto_aut, m.saldo_migratorio, m.saldo_migratorio_rel,
               CASE WHEN pi.municipio_ine IS NOT NULL THEN json_build_object(
                   'alquiler_m2', pi.alquiler_m2, 'alquiler_p25', pi.alquiler_p25, 'alquiler_p75', pi.alquiler_p75,
                   'sustituto', pi.sustituto, 'relacion_local', pi.relacion_local, 'compra_m2', pi.compra_m2,
                   'compra_p25', pi.compra_p25, 'compra_p75', pi.compra_p75, 'contratos', pi.contratos) END AS precio_inmueble,
               CASE WHEN %s THEN (SELECT jsonb_object_agg(p.sector, jsonb_build_object(
                   'indice', round(p.indice)::int, 'oferta_esperada', p.oferta_esperada,
                   'prob_apertura', p.prob_apertura, 'cuota_huff', p.cuota_huff,
                   'comp_efectiva_eb', p.comp_efectiva_eb, 'demanda_local_est', p.demanda_local_est,
                   'factor_etapa', p.factor_etapa, 'factores', p.factores, 'gemelos', p.gemelos))
                   FROM puntuacion p WHERE p.tramo_id = t.tramo_id) END AS modelo_tramo
        FROM tramo t LEFT JOIN municipio m USING (municipio_ine) LEFT JOIN precio_inmueble pi USING (municipio_ine)
        WHERE t.tramo_id = %s""", (incluir_modelo, tramo_id)).fetchone()


def tramo_rutas(con: Connection, tramo_id: int) -> list[Fila]:
    return con.execute("""
        SELECT tr.ruta_id, r.nombre, r.color, round(tr.km_santiago::numeric, 1)::float AS km_santiago, tr.en_eje,
               (SELECT json_build_object('orden', e.orden, 'inicio', e.inicio, 'fin', e.fin)
                FROM etapa e WHERE e.ruta_id = tr.ruta_id
                  AND tr.km_santiago BETWEEN least(e.km_inicio, e.km_fin) AND greatest(e.km_inicio, e.km_fin)
                ORDER BY e.orden LIMIT 1) AS etapa
        FROM tramo_ruta tr JOIN ruta r USING (ruta_id) WHERE tr.tramo_id = %s ORDER BY r.orden""", (tramo_id,)).fetchall()


def competencia(con: Connection, tramo_id: int) -> list[Fila]:
    """Oferta alrededor del tramo por sector: a 300 m, 1 km y 5 km, el más cercano y las altas recientes."""
    return con.execute("""
        WITH t AS (SELECT geom FROM tramo WHERE tramo_id = %s),
        n AS (
            SELECT CASE WHEN sector = 'alojamiento' THEN 'alojamiento:' || coalesce(subtipo, '?') ELSE sector END AS clave,
                   ST_Distance(n.geom, t.geom) AS d, plazas, es_apertura_reciente
            FROM negocio n, t WHERE ST_DWithin(n.geom, t.geom, 5000)
        )
        SELECT clave, count(*) FILTER (WHERE d <= 300) AS a_300m, count(*) FILTER (WHERE d <= 1000) AS a_1km,
               count(*) AS a_5km, round(min(d))::int AS mas_cercano_m,
               coalesce(sum(plazas) FILTER (WHERE d <= 1000), 0)::int AS plazas_1km,
               coalesce(sum(plazas), 0)::int AS plazas_5km,
               count(*) FILTER (WHERE es_apertura_reciente) AS altas_recientes_5km
        FROM n GROUP BY clave ORDER BY clave""", (tramo_id,)).fetchall()


def negocios_cerca(con: Connection, tramo_id: int, radio_m: int) -> list[Fila]:
    return con.execute("""
        SELECT n.negocio_id, n.sector, n.subtipo, n.nombre, n.plazas, round(n.lon::numeric, 5)::float AS lon,
               round(n.lat::numeric, 5)::float AS lat, round(ST_Distance(n.geom, t.geom))::int AS distancia_m,
               n.fuente_id, n.es_apertura_reciente
        FROM negocio n, tramo t WHERE t.tramo_id = %s AND ST_DWithin(n.geom, t.geom, %s)
        ORDER BY n.geom <-> t.geom LIMIT 400""", (tramo_id, radio_m)).fetchall()


def puntuaciones(con: Connection, tramo_id: int) -> list[Fila]:
    return con.execute("""
        SELECT sector, round(indice)::int AS indice, oferta_esperada, negocios_300m, dist_mas_cercano_km,
               prob_apertura, cuota_huff, comp_efectiva_eb, demanda_local_est, factor_etapa, factores, gemelos
        FROM puntuacion WHERE tramo_id = %s ORDER BY sector""", (tramo_id,)).fetchall()


def supervivencia(con: Connection, provincia_cod: str, cnae: str) -> list[Fila]:
    return con.execute("""
        SELECT provincia_cod, provincia, cnae, antiguedad, cohorte, periodo,
               tasa_1t, tasa_2t, tasa_3t, tasa_4t, fuente_id
        FROM supervivencia_cohorte
        WHERE provincia_cod = %s AND cnae = %s
        ORDER BY antiguedad""", (provincia_cod, cnae)).fetchall()


def municipio(con: Connection, ine: str) -> Fila | None:
    return con.execute("""
        SELECT municipio_ine, nombre, provincia, poblacion, poblacion_anio, empresas,
               empresas_comercio_transporte_hosteleria, empresas_anio, renta_persona_eur, renta_anio,
               viviendas_turisticas, plazas_turisticas, tasa_altas_emp, tasa_bajas_emp,
               crecimiento_neto_emp, crecimiento_neto_aut, saldo_migratorio, saldo_migratorio_rel,
               EXISTS (SELECT 1 FROM tramo t WHERE t.municipio_ine = municipio.municipio_ine AND t.es_fin_etapa) AS es_fin_etapa,
               ST_AsGeoJSON(geom, 5)::json AS geometria
        FROM municipio WHERE municipio_ine = %s""", (ine,)).fetchone()


def municipio_camino(con: Connection, ine: str) -> list[Fila]:
    """Rutas que cruzan el municipio, con sus km de entrada y salida y la demanda media y máxima."""
    return con.execute("""
        SELECT tr.ruta_id, r.nombre, r.color, count(*) AS tramos,
               round(max(tr.km_santiago)::numeric, 1)::float AS km_desde, round(min(tr.km_santiago)::numeric, 1)::float AS km_hasta,
               round(avg(t.peregrinos_anuales))::int AS peregrinos, round(max(t.peregrinos_anuales))::int AS peregrinos_max,
               bool_or(t.es_fin_etapa) AS es_fin_etapa,
               (array_agg(t.tramo_id ORDER BY t.peregrinos_anuales DESC, t.edificios_300m DESC))[1] AS tramo_referencia
        FROM tramo t JOIN tramo_ruta tr USING (tramo_id) JOIN ruta r USING (ruta_id)
        WHERE t.municipio_ine = %s GROUP BY tr.ruta_id, r.nombre, r.color, r.orden ORDER BY r.orden""", (ine,)).fetchall()


def municipio_oferta(con: Connection, ine: str) -> list[Fila]:
    return con.execute("""
        SELECT CASE WHEN n.sector = 'alojamiento' THEN 'alojamiento:' || coalesce(n.subtipo, '?') ELSE n.sector END AS clave,
               count(*) AS negocios, coalesce(sum(n.plazas), 0)::int AS plazas
        FROM negocio n JOIN tramo t USING (tramo_id) WHERE t.municipio_ine = %s GROUP BY 1 ORDER BY 1""", (ine,)).fetchall()


def tramos_fin_etapa(con: Connection, ids: list[int]) -> set[int]:
    if not ids:
        return set()
    filas = con.execute("SELECT tramo_id FROM tramo WHERE tramo_id = ANY(%s) AND es_fin_etapa", (ids,)).fetchall()
    return {int(f["tramo_id"]) for f in filas}


def buscar(con: Connection, texto: str, limite: int = 8) -> list[Fila]:
    """Lugares del Camino (tramos con nombre de lugar) y municipios, por prefijo sin distinguir mayúsculas."""
    limpio = texto.strip()
    if len(limpio) < 2:
        return []
    patron = limpio.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return con.execute("""
        WITH mun_camino AS (
            SELECT municipio_ine, bool_or(es_fin_etapa) AS es_fin_etapa
            FROM tramo WHERE municipio_ine IS NOT NULL GROUP BY municipio_ine
        )
        (SELECT DISTINCT ON (t.lugar) 'lugar' AS tipo, t.lugar AS nombre, m.nombre AS municipio, t.tramo_id, NULL AS municipio_ine,
                t.es_fin_etapa, t.peregrinos_anuales AS orden
         FROM tramo t LEFT JOIN municipio m USING (municipio_ine)
         WHERE t.lugar IS NOT NULL AND lower(t.lugar) LIKE %(p)s ESCAPE '\\'
         ORDER BY t.lugar, t.es_fin_etapa DESC, t.peregrinos_anuales DESC, t.edificios_300m DESC)
        UNION ALL
        (SELECT 'municipio', m.nombre, m.provincia, NULL, m.municipio_ine,
                mc.es_fin_etapa, m.poblacion
         FROM municipio m JOIN mun_camino mc USING (municipio_ine)
         WHERE lower(m.nombre) LIKE %(p)s ESCAPE '\\')
        ORDER BY orden DESC NULLS LAST LIMIT %(l)s""", {"p": patron, "l": limite}).fetchall()


def fuentes(con: Connection) -> list[Fila]:
    return con.execute("SELECT * FROM fuente ORDER BY tipo, fuente_id").fetchall()


def metricas_modelo(con: Connection) -> dict[str, Any]:
    return {f["sector"]: f["metricas"] for f in con.execute("SELECT sector, metricas FROM modelo_metrica").fetchall()}


def metadatos(con: Connection) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f in con.execute("SELECT clave, valor FROM metadatos").fetchall():
        try:
            out[f["clave"]] = json.loads(f["valor"]) if f["valor"][:1] in "[{" else f["valor"]
        except ValueError:
            out[f["clave"]] = f["valor"]
    return out


def series(con: Connection) -> dict[str, list[Fila]]:
    out: dict[str, list[Fila]] = {}
    for f in con.execute("SELECT serie_id, periodo, valor, unidad, fuente_id FROM serie ORDER BY serie_id, periodo"):
        out.setdefault(f["serie_id"], []).append(f)
    return out


def tramos_con_flujo(con: Connection) -> list[Fila]:
    """Todos los puntos con peregrinos asignados, con lo mismo que `tramo` más su ruta principal, km y salidas del ML."""
    return con.execute("""
        WITH p AS (
            SELECT tramo_id,
                   jsonb_object_agg(sector, indice) AS indice,
                   jsonb_object_agg(sector, jsonb_build_object(
                       'indice', indice, 'prob_apertura', prob_apertura, 'cuota_huff', cuota_huff,
                       'comp_efectiva_eb', comp_efectiva_eb, 'demanda_local_est', demanda_local_est,
                       'factor_etapa', factor_etapa)) AS modelo_tramo
            FROM puntuacion GROUP BY tramo_id
        )
        SELECT t.tramo_id, t.lon, t.lat, t.lugar, t.peregrinos_anuales, t.flujo_asignado, t.ruta_principal,
               t.dist_fin_etapa_km, t.es_fin_etapa, t.completitud_osm,
               m.municipio_ine, m.nombre AS municipio, m.provincia,
               r.nombre AS ruta_nombre, round(tr.km_santiago::numeric, 1)::float AS km_santiago,
               CASE WHEN pi.municipio_ine IS NOT NULL THEN json_build_object(
                   'alquiler_m2', pi.alquiler_m2, 'alquiler_p25', pi.alquiler_p25, 'alquiler_p75', pi.alquiler_p75,
                   'sustituto', pi.sustituto, 'relacion_local', pi.relacion_local, 'compra_m2', pi.compra_m2,
                   'compra_p25', pi.compra_p25, 'compra_p75', pi.compra_p75, 'contratos', pi.contratos) END AS precio_inmueble,
               p.indice, p.modelo_tramo
        FROM tramo t LEFT JOIN municipio m USING (municipio_ine) LEFT JOIN precio_inmueble pi USING (municipio_ine)
             LEFT JOIN ruta r ON r.ruta_id = t.ruta_principal
             LEFT JOIN tramo_ruta tr ON tr.tramo_id = t.tramo_id AND tr.ruta_id = t.ruta_principal
             LEFT JOIN p ON p.tramo_id = t.tramo_id
        WHERE t.flujo_asignado AND t.peregrinos_anuales > 0
        ORDER BY t.tramo_id""").fetchall()


def competencia_todos(con: Connection) -> list[Fila]:
    """Oferta de los cuatro sectores alrededor de cada punto con flujo (lo que usa el simulador)."""
    return con.execute("""
        WITH n AS (
            SELECT t.tramo_id,
                   CASE WHEN n.sector = 'alojamiento' THEN 'alojamiento:albergue' ELSE n.sector END AS clave,
                   ST_Distance(n.geom, t.geom) AS d, n.plazas
            FROM tramo t JOIN negocio n ON ST_DWithin(n.geom, t.geom, 5000)
            WHERE t.flujo_asignado AND t.peregrinos_anuales > 0
              AND (n.sector IN ('bar', 'restaurante', 'tienda') OR (n.sector = 'alojamiento' AND n.subtipo = 'albergue'))
        )
        SELECT tramo_id, clave, count(*) FILTER (WHERE d <= 1000) AS a_1km,
               coalesce(sum(plazas) FILTER (WHERE d <= 1000), 0)::int AS plazas_1km,
               coalesce(sum(plazas), 0)::int AS plazas_5km
        FROM n GROUP BY tramo_id, clave""").fetchall()


def fecha_carga(con: Connection) -> str:
    fila = con.execute("SELECT valor FROM metadatos WHERE clave = 'fecha_carga'").fetchone()
    return fila["valor"] if fila else ""
