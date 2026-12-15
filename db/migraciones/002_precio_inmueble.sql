-- Precio del inmueble por municipio: alquiler y compra estimados a partir de SERPAVI (MIVAU), fianzas de la Xunta,
-- valor tasado provincial (MIVAU) y la relación local/piso del Catastro. Lo calcula pipeline/camino_etl/costes.py.
CREATE TABLE IF NOT EXISTS precio_inmueble (
    municipio_ine        TEXT PRIMARY KEY REFERENCES municipio (municipio_ine) ON DELETE CASCADE,
    tramo_poblacion      TEXT NOT NULL,
    contratos            INTEGER,                       -- contratos de alquiler de vivienda colectiva (SERPAVI)
    sustituto            BOOLEAN NOT NULL,              -- sin dato propio: mediana de su provincia y tamaño
    alquiler_m2          DOUBLE PRECISION NOT NULL CHECK (alquiler_m2 > 0),   -- €/m²/mes, contrato nuevo de vivienda
    alquiler_p25         DOUBLE PRECISION NOT NULL,
    alquiler_p75         DOUBLE PRECISION NOT NULL,
    factor_nuevo         DOUBLE PRECISION NOT NULL,     -- contrato nuevo (fianzas) / todos los contratos (SERPAVI)
    relacion_local       DOUBLE PRECISION NOT NULL CHECK (relacion_local > 0), -- valor catastral m² local / piso
    relacion_local_dato  BOOLEAN NOT NULL,
    locales              INTEGER,                       -- locales comerciales en el Catastro
    compra_m2            DOUBLE PRECISION NOT NULL CHECK (compra_m2 > 0),     -- €/m² de vivienda libre
    compra_p25           DOUBLE PRECISION NOT NULL,
    compra_p75           DOUBLE PRECISION NOT NULL
);
