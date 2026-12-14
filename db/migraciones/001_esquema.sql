-- Esquema de la plataforma de viabilidad del Camino de Santiago.
-- Geometrías de cálculo en EPSG:3035 (metros); salida al mapa en EPSG:4326.
-- Cada cifra que se muestra apunta a una fila de `fuente` (qué es, de quién, licencia, fecha y método).

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS fuente (
    fuente_id      TEXT PRIMARY KEY,
    nombre         TEXT NOT NULL,
    organismo      TEXT NOT NULL,
    url            TEXT NOT NULL,
    licencia       TEXT NOT NULL,
    atribucion     TEXT NOT NULL,
    tipo           TEXT NOT NULL CHECK (tipo IN ('oficial', 'registro', 'colaborativo', 'estimacion', 'referencia')),
    fecha_datos    TEXT NOT NULL,          -- periodo de referencia tal y como lo publica la fuente
    fecha_consulta DATE NOT NULL,
    metodo         TEXT NOT NULL,
    limitaciones   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS municipio (
    municipio_ine        TEXT PRIMARY KEY CHECK (municipio_ine ~ '^[0-9]{5}$'),
    nombre               TEXT NOT NULL,
    provincia            TEXT NOT NULL,
    geom                 GEOMETRY NOT NULL,  -- EPSG:4326, simplificada para el mapa
    poblacion            BIGINT,
    poblacion_anio       INTEGER,
    empresas             BIGINT,
    empresas_comercio_transporte_hosteleria BIGINT,
    empresas_anio        INTEGER,
    renta_persona_eur    DOUBLE PRECISION,
    renta_anio           INTEGER
);
CREATE INDEX IF NOT EXISTS municipio_geom_idx ON municipio USING gist (geom);

CREATE TABLE IF NOT EXISTS ruta (
    ruta_id              TEXT PRIMARY KEY CHECK (ruta_id ~ '^[a-z0-9-]+$'),
    nombre               TEXT NOT NULL,
    orden                INTEGER NOT NULL,
    color                TEXT NOT NULL CHECK (color ~ '^#[0-9a-f]{6}$'),
    entrada              TEXT NOT NULL,              -- dónde empieza el eje (entrada en Galicia o inicio)
    eje                  GEOMETRY NOT NULL,          -- LineString EPSG:3035 orientada hacia Santiago
    trazado              GEOMETRY NOT NULL,          -- MultiLineString EPSG:4326 con variantes, para el mapa
    longitud_km          DOUBLE PRECISION NOT NULL CHECK (longitud_km > 0),
    compostelas          INTEGER,                    -- dato oficial del último año completo
    compostelas_anio     INTEGER,
    fuente_compostelas   TEXT REFERENCES fuente (fuente_id)
);
CREATE INDEX IF NOT EXISTS ruta_eje_idx ON ruta USING gist (eje);

-- Punto de control cada 500 m del Camino: unidad de análisis de la demanda, la oferta y el modelo.
CREATE TABLE IF NOT EXISTS tramo (
    tramo_id             INTEGER PRIMARY KEY,
    geom                 GEOMETRY NOT NULL,          -- Point EPSG:3035
    lon                  DOUBLE PRECISION NOT NULL,
    lat                  DOUBLE PRECISION NOT NULL,
    municipio_ine        TEXT REFERENCES municipio (municipio_ine),
    lugar                TEXT,
    peregrinos_anuales   DOUBLE PRECISION NOT NULL CHECK (peregrinos_anuales >= 0),  -- estimación del modelo
    flujo_asignado       BOOLEAN NOT NULL,           -- false: variante sin flujo asignado (no es «cero peregrinos»)
    ruta_principal       TEXT NOT NULL,
    poblacion_2km        DOUBLE PRECISION,
    poblacion_5km        DOUBLE PRECISION,
    renta_persona_eur    DOUBLE PRECISION,
    edificios_300m       INTEGER,
    dist_pueblo_km       DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS tramo_geom_idx ON tramo USING gist (geom);
CREATE INDEX IF NOT EXISTS tramo_municipio_idx ON tramo (municipio_ine);
CREATE INDEX IF NOT EXISTS tramo_ruta_principal_idx ON tramo (ruta_principal);

-- Referenciación lineal: un tramo puede estar en varias rutas (p. ej. Primitivo y Francés desde Melide).
CREATE TABLE IF NOT EXISTS tramo_ruta (
    tramo_id             INTEGER NOT NULL REFERENCES tramo (tramo_id) ON DELETE CASCADE,
    ruta_id              TEXT NOT NULL REFERENCES ruta (ruta_id) ON DELETE CASCADE,
    km_santiago          DOUBLE PRECISION NOT NULL CHECK (km_santiago >= 0),
    en_eje               BOOLEAN NOT NULL,           -- false: variante; km medidos por la red, no sobre el eje
    PRIMARY KEY (ruta_id, tramo_id)
);
CREATE INDEX IF NOT EXISTS tramo_ruta_tramo_idx ON tramo_ruta (tramo_id);
CREATE INDEX IF NOT EXISTS tramo_ruta_km_idx ON tramo_ruta (ruta_id, km_santiago);

CREATE TABLE IF NOT EXISTS etapa (
    ruta_id              TEXT NOT NULL REFERENCES ruta (ruta_id) ON DELETE CASCADE,
    orden                INTEGER NOT NULL,
    inicio               TEXT NOT NULL,
    fin                  TEXT NOT NULL,
    km_inicio            DOUBLE PRECISION NOT NULL,  -- km a Santiago, medidos sobre el eje
    km_fin               DOUBLE PRECISION NOT NULL,
    geom_fin             GEOMETRY NOT NULL,          -- Point EPSG:3035 del final de etapa
    PRIMARY KEY (ruta_id, orden),
    CHECK (km_inicio <> km_fin)            -- Fisterra-Muxía se recorre en sentido contrario
);

CREATE TABLE IF NOT EXISTS negocio (
    negocio_id           TEXT PRIMARY KEY,           -- 'osm:n123', 'reat:H-LU-000123'
    sector               TEXT NOT NULL CHECK (sector IN ('albergue', 'alojamiento', 'bar', 'restaurante', 'tienda', 'farmacia')),
    subtipo              TEXT,
    nombre               TEXT,                       -- solo de OSM; del REAT no se publican nombres (minimización RGPD)
    plazas               INTEGER CHECK (plazas IS NULL OR plazas >= 0),
    geom                 GEOMETRY NOT NULL,          -- Point EPSG:3035
    lon                  DOUBLE PRECISION NOT NULL,
    lat                  DOUBLE PRECISION NOT NULL,
    tramo_id             INTEGER REFERENCES tramo (tramo_id) ON DELETE SET NULL,  -- tramo a ≤ 300 m
    dist_camino_m        DOUBLE PRECISION NOT NULL,
    fuente_id            TEXT NOT NULL REFERENCES fuente (fuente_id),
    fecha_datos          TEXT NOT NULL,
    es_apertura_reciente BOOLEAN NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS negocio_geom_idx ON negocio USING gist (geom);
CREATE INDEX IF NOT EXISTS negocio_tramo_sector_idx ON negocio (tramo_id, sector);
CREATE INDEX IF NOT EXISTS negocio_fuente_idx ON negocio (fuente_id);

-- Salida del modelo de oportunidad (estimación), validado fuera de muestra.
CREATE TABLE IF NOT EXISTS puntuacion (
    tramo_id             INTEGER NOT NULL REFERENCES tramo (tramo_id) ON DELETE CASCADE,
    sector               TEXT NOT NULL,
    indice               DOUBLE PRECISION NOT NULL CHECK (indice BETWEEN 0 AND 100),  -- percentil en el Camino
    oferta_esperada      DOUBLE PRECISION NOT NULL,
    negocios_300m        INTEGER NOT NULL,
    dist_mas_cercano_km  DOUBLE PRECISION,
    PRIMARY KEY (tramo_id, sector)
);
CREATE INDEX IF NOT EXISTS puntuacion_sector_idx ON puntuacion (sector, indice DESC);

CREATE TABLE IF NOT EXISTS modelo_metrica (
    sector               TEXT PRIMARY KEY,
    metricas             JSONB NOT NULL
);

-- Reparto mensual de la demanda (cuotas que suman 1) y otras series oficiales usadas por el simulador.
CREATE TABLE IF NOT EXISTS serie (
    serie_id             TEXT NOT NULL,              -- 'reparto_mensual_peregrinos', 'ocupacion_albergues_galicia'
    periodo              TEXT NOT NULL,              -- '01'..'12' para cuotas; 'AAAA-MNN' para series
    valor                DOUBLE PRECISION NOT NULL,
    unidad               TEXT NOT NULL,
    fuente_id            TEXT NOT NULL REFERENCES fuente (fuente_id),
    PRIMARY KEY (serie_id, periodo)
);
CREATE INDEX IF NOT EXISTS serie_fuente_idx ON serie (fuente_id);

CREATE TABLE IF NOT EXISTS metadatos (
    clave                TEXT PRIMARY KEY,
    valor                TEXT NOT NULL
);
