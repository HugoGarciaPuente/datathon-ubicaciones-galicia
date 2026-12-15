-- Índices de rendimiento para búsqueda por prefijo, perfiles de ruta, finales de etapa y consultas espaciales.
-- Idempotente: seguro de ejecutar sobre cualquier base ya cargada.

CREATE INDEX IF NOT EXISTS tramo_lugar_lower_idx
    ON tramo (lower(lugar) text_pattern_ops)
    WHERE lugar IS NOT NULL;

CREATE INDEX IF NOT EXISTS municipio_nombre_lower_idx
    ON municipio (lower(nombre) text_pattern_ops);

CREATE INDEX IF NOT EXISTS tramo_fin_etapa_mun_idx
    ON tramo (municipio_ine)
    WHERE es_fin_etapa;

CREATE INDEX IF NOT EXISTS tramo_flujo_idx
    ON tramo (tramo_id)
    WHERE flujo_asignado AND peregrinos_anuales > 0;

CREATE INDEX IF NOT EXISTS tramo_ruta_eje_km_idx
    ON tramo_ruta (ruta_id, km_santiago)
    INCLUDE (tramo_id)
    WHERE en_eje;

CREATE INDEX IF NOT EXISTS negocio_albergue_geom_idx
    ON negocio USING gist (geom)
    WHERE sector = 'alojamiento' AND subtipo = 'albergue';

CREATE INDEX IF NOT EXISTS negocio_tramo_cov_idx
    ON negocio (tramo_id)
    INCLUDE (sector, subtipo, plazas)
    WHERE tramo_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS ruta_fuente_compostelas_idx
    ON ruta (fuente_compostelas);

CREATE INDEX IF NOT EXISTS supervivencia_cohorte_fuente_idx
    ON supervivencia_cohorte (fuente_id);

ANALYZE tramo;
ANALYZE tramo_ruta;
ANALYZE negocio;
ANALYZE municipio;
ANALYZE puntuacion;
ANALYZE etapa;
