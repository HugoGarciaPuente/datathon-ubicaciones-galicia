-- Enriquecimiento oficial (INE VTE, CODEM, EMCR), geometría de etapas y salidas del modelo espacial/ML
-- (probabilidad calibrada, Huff, Empirical Bayes, contrafactual local, TreeSHAP y tramos gemelos).

ALTER TABLE municipio
    ADD COLUMN IF NOT EXISTS viviendas_turisticas INTEGER,
    ADD COLUMN IF NOT EXISTS plazas_turisticas INTEGER,
    ADD COLUMN IF NOT EXISTS tasa_altas_emp DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS tasa_bajas_emp DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS crecimiento_neto_emp DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS crecimiento_neto_aut DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS saldo_migratorio INTEGER,
    ADD COLUMN IF NOT EXISTS saldo_migratorio_rel DOUBLE PRECISION;

CREATE TABLE IF NOT EXISTS supervivencia_cohorte (
    provincia_cod TEXT NOT NULL,
    provincia     TEXT NOT NULL,
    cnae          TEXT NOT NULL,
    antiguedad    TEXT NOT NULL CHECK (antiguedad IN ('jovenes_5_o_menos', 'todas')),
    cohorte       TEXT NOT NULL,
    periodo       TEXT NOT NULL,
    tasa_1t       DOUBLE PRECISION,
    tasa_2t       DOUBLE PRECISION,
    tasa_3t       DOUBLE PRECISION,
    tasa_4t       DOUBLE PRECISION,
    fuente_id     TEXT NOT NULL REFERENCES fuente (fuente_id),
    PRIMARY KEY (provincia_cod, cnae, antiguedad)
);

ALTER TABLE tramo
    ADD COLUMN IF NOT EXISTS dist_fin_etapa_km DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS es_fin_etapa BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS pos_en_etapa DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS en_ultimos_100km BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS completitud_osm DOUBLE PRECISION;

ALTER TABLE puntuacion
    ADD COLUMN IF NOT EXISTS prob_apertura DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS cuota_huff DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS comp_efectiva_eb DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS demanda_local_est DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS factor_etapa DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS factores JSONB,
    ADD COLUMN IF NOT EXISTS gemelos JSONB;
