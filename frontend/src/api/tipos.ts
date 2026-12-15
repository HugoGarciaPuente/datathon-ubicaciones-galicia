// Tipos de las respuestas de la API (/api/v1). Deben seguir a backend/app/api.

export type Sector = "albergue" | "bar" | "restaurante" | "tienda";
export type Origen = "oficial" | "modelo" | "supuesto" | "usuario";

export interface Ruta {
  ruta_id: string;
  nombre: string;
  orden: number;
  color: string;
  entrada: string;
  longitud_km: number;
  compostelas: number;
  compostelas_anio: number;
  etapas: number;
}

export interface TramosMapa {
  n: number;
  campos: {
    tramo_id: number[];
    lon: number[];
    lat: number[];
    peregrinos: number[];
    peregrinos_dia_pico: number[];
    flujo_asignado: boolean[];
    ruta_principal: string[];
    es_fin_etapa?: boolean[];
    rutas: string[][];
    km: (number | null)[];
    bar: number[];
    restaurante: number[];
    tienda: number[];
    albergue: number[];
    plazas_albergue: number[];
    indice: Record<string, number>[];
  };
}

export interface TramoPerfil {
  km_desde: number;
  km_hasta: number;
  tramos: number;
  tramo_id: number;
  peregrinos: number;
  peregrinos_dia_pico: number;
  bar: number;
  restaurante: number;
  tienda: number;
  albergue: number;
  plazas_albergue: number;
  plazas_alojamiento: number;
  plazas_por_100_peregrinos_pico: number | null;
}

export interface Etapa {
  orden: number;
  tramo_fin: number | null;
  inicio: string;
  fin: string;
  km_inicio: number;
  km_fin: number;
  longitud_km: number;
  peregrinos: number | null;
  municipios: string[] | null;
  bar: number;
  restaurante: number;
  tienda: number;
  albergues_fin: number;
  plazas_albergue_fin: number;
}

export interface Perfil {
  ruta: Pick<Ruta, "ruta_id" | "nombre" | "color" | "entrada" | "longitud_km" | "compostelas" | "compostelas_anio">;
  paso_km: number;
  tramos: TramoPerfil[];
  etapas: Etapa[];
}

export interface RutaDeTramo {
  ruta_id: string;
  nombre: string;
  color: string;
  km_santiago: number;
  en_eje: boolean;
  etapa: { orden: number; inicio: string; fin: string } | null;
}

export interface Competencia {
  clave: string;
  a_300m: number;
  a_1km: number;
  a_5km: number;
  mas_cercano_m: number;
  plazas_1km: number;
  plazas_5km: number;
  altas_recientes_5km: number;
}

export interface Negocio {
  negocio_id: string;
  sector: string;
  subtipo: string | null;
  nombre: string | null;
  plazas: number | null;
  lon: number;
  lat: number;
  distancia_m: number;
  fuente_id: string;
  es_apertura_reciente: boolean;
}

export interface FichaTramo {
  tramo: {
    tramo_id: number;
    lon: number;
    lat: number;
    lugar: string | null;
    peregrinos_anuales: number;
    flujo_asignado: boolean;
    ruta_principal: string;
    es_fin_etapa?: boolean;
    dist_fin_etapa_km?: number | null;
    poblacion_2km: number | null;
    poblacion_5km: number | null;
    renta_persona_eur: number | null;
    municipio_ine: string | null;
    municipio: string | null;
    provincia: string | null;
    poblacion: number | null;
    poblacion_anio: number | null;
    empresas: number | null;
    empresas_comercio_transporte_hosteleria: number | null;
    empresas_anio: number | null;
    renta_municipio: number | null;
    renta_anio: number | null;
  };
  peregrinos_dia_pico: number;
  peregrinos_mes: number[];
  rutas: RutaDeTramo[];
  competencia: Competencia[];
  negocios: Negocio[];
  indices: { sector: string; indice: number; oferta_esperada: number; negocios_300m: number; dist_mas_cercano_km: number }[];
}

export interface Supuesto {
  clave: string;
  etiqueta: string;
  valor: number | boolean[] | number[];
  /** Código estable (en español) para la lógica de la interfaz */
  unidad: string;
  /** La unidad para mostrar, en el idioma pedido */
  unidad_texto?: string;
  origen: Origen;
  fuente_id: string | null;
  nota: string;
  editable: boolean;
  minimo: number | null;
  maximo: number | null;
  referencias: string[];
}

export interface ResultadoEscenario {
  ventas: number;
  costes_variables: number;
  costes_personal: number;
  costes_fijos: number;
  resultado: number;
  margen: number | null;
  unidades_dia_abierto: number;
  equilibrio_unidades_dia: number | null;
  equilibrio_ocupacion: number | null;
  meses_recuperacion: number | null;
  pernoctan_pct_de_los_que_pasan: number | null;
  limitado_por_demanda: boolean;
  ventas_mes: number[];
  resultado_mes: number[];
  unidades_mes: number[];
}

export type NombreEscenario = "pesimista" | "base" | "optimista";
export interface Escenario {
  demanda: number;
  ticket: number;
  costes: number;
}

export interface SensibilidadGlobal {
  variable: string;
  etiqueta: string;
  prcc: number;
  peso_pct: number;
}

export interface Probabilistico {
  n_simulaciones: number;
  probabilidad_rentable: number;
  probabilidad_recuperacion_5a: number;
  percentiles_resultado: { p10: number; p25: number; p50: number; p75: number; p90: number };
  percentiles_ventas: { p10: number; p50: number; p90: number };
  cvar_5_resultado: number;
  colchon_caja_p50: number;
  colchon_caja_p95: number;
  meses_recuperacion: { p10: number | null; p50: number | null; p90: number | null };
  resultado_mes_p10: number[];
  resultado_mes_p50: number[];
  resultado_mes_p90: number[];
  sensibilidad_global: SensibilidadGlobal[];
  variables_fijadas: string[];
}

export interface RecomendacionOperativa {
  hay_mejora: boolean;
  calendario_id: string;
  meses_abiertos: boolean[];
  empleados_base: number;
  empleados_temporada_alta: number | null;
  usa_refuerzo: boolean;
  palancas?: string[];
  resultado_p50_actual?: number;
  resultado_p50_recomendado?: number;
  mejora_eur: number;
  probabilidad_actual: number;
  probabilidad_recomendada: number;
  meses_recuperacion_actual?: number | null;
  meses_recuperacion_recomendado?: number | null;
  inversion_actual?: number;
  inversion_recomendada?: number;
  colchon_actual?: number;
  colchon_recomendado?: number;
  ahorro_colchon_eur: number;
  cambios_aplicables: Record<string, number | boolean[]>;
}

export interface FactorExplicacion {
  factor: "peregrinos" | "etapa" | "mercado_local" | "dinamismo" | "servicios" | "competencia" | string;
  impacto: number;
}

export interface TramoGemelo {
  tramo_id: number;
  lugar: string;
  municipio: string;
  ruta_id: string;
  similitud_pct: number;
  negocios_hoy: number;
  negocios_antes: number;
  hubo_apertura: boolean;
  permanencia_pct: number | null;
  es_fin_etapa?: boolean;
}

export interface ModeloPunto {
  indice: number | null;
  prob_apertura: number | null;
  cuota_huff: number | null;
  comp_efectiva_eb: number | null;
  demanda_local_est: number | null;
  factor_etapa: number | null;
  factores: FactorExplicacion[];
  gemelos: TramoGemelo[];
}

export interface SupervivenciaSector {
  provincia: string;
  cnae: string;
  cohorte: string;
  periodo: string;
  jovenes_3t: number | null;
  todas_3t: number | null;
  fuente_id: string;
}

export interface Analisis {
  tramo: {
    tramo_id: number;
    lugar: string | null;
    municipio: string | null;
    municipio_ine: string | null;
    provincia: string | null;
    lon: number;
    lat: number;
    flujo_asignado: boolean;
    rutas: RutaDeTramo[];
    es_fin_etapa?: boolean;
    dist_fin_etapa_km?: number | null;
    completitud_osm?: number | null;
    peregrinos_dia_pico: number;
  };
  sector: Sector;
  supuestos: Supuesto[];
  escenarios: Record<NombreEscenario, Escenario>;
  resultados: Record<NombreEscenario, ResultadoEscenario>;
  rango_resultado: [number, number];
  rango_recuperacion_meses: [number | null, number | null];
  sensibilidad: {
    variacion: number;
    variables: { variable: string; etiqueta: string; resultado_bajo: number; resultado_alto: number; amplitud: number }[];
  };
  probabilistico?: Probabilistico;
  recomendacion?: RecomendacionOperativa;
  modelo_punto?: ModeloPunto;
  supervivencia_sector?: SupervivenciaSector | null;
  competencia: { a_1km: number; plazas_albergue_1km: number };
  referencia_sector: { cnae: string; margen_ebe: number; personal_pct: number; compras_pct: number; periodo: string } | Record<string, never>;
  avisos: string[];
  aviso_legal: string;
}

export interface Fuente {
  fuente_id: string;
  nombre: string;
  organismo: string;
  url: string;
  licencia: string;
  atribucion: string;
  tipo: "oficial" | "registro" | "colaborativo" | "estimacion" | "referencia";
  fecha_datos: string;
  fecha_consulta: string;
  metodo: string;
  limitaciones: string;
}

export interface Metrica {
  auc: number | null;
  auc_ic95?: [number, number];
  ap: number | null;
  brier?: number | null;
  ece?: number | null;
  prevalencia: number | null;
  top10: number | null;
  top20?: number | null;
  n: number;
}

export interface Fuentes {
  fuentes: Fuente[];
  modelo: Record<string, {
    nombre: string;
    fuente: string;
    t0: string;
    t1: string;
    aperturas: number;
    ganador_etapa1?: string;
    ganador_etapa2?: string;
    benchmark_etapa1?: Record<string, { devianza_poisson: number; mae: number }>;
    benchmark_etapa2?: Record<string, Metrica>;
    ablacion?: Record<string, { devianza_lambda: number; auc: number | null; ap: number | null; brier: number | null; top10: number | null }>;
    val_slices?: Record<string, Metrica>;
    val_camino: Record<string, Metrica>;
    val_tiempo?: Record<string, Metrica | string | number | Record<string, Metrica>>;
    importancias: [string, number][];
  }>;
  flujo: { ruta_id: string; lugar: string; compostelas_2025: number; km_santiago: number; tramos: number }[];
  fecha_carga: string;
}

export interface FichaMunicipio {
  municipio: {
    municipio_ine: string;
    nombre: string;
    provincia: string;
    poblacion: number | null;
    poblacion_anio: number;
    empresas: number | null;
    empresas_comercio_transporte_hosteleria: number | null;
    empresas_anio: number;
    renta_persona_eur: number | null;
    renta_anio: number;
    viviendas_turisticas?: number | null;
    plazas_turisticas?: number | null;
    crecimiento_neto_emp?: number | null;
    crecimiento_neto_aut?: number | null;
    saldo_migratorio?: number | null;
    saldo_migratorio_rel?: number | null;
    es_fin_etapa?: boolean;
  };
  camino: { ruta_id: string; nombre: string; color: string; tramos: number; km_desde: number; km_hasta: number; peregrinos: number; peregrinos_max: number; tramo_referencia: number; es_fin_etapa?: boolean }[];
  oferta: { clave: string; negocios: number; plazas: number }[];
}

export interface ResultadoBusqueda {
  tipo: "lugar" | "municipio";
  nombre: string;
  municipio: string | null;
  tramo_id: number | null;
  municipio_ine: string | null;
  es_fin_etapa?: boolean;
}

/** Un concello del ranking de la portada: su mejor punto con los supuestos de partida (escenario base). */
export interface LugarRanking {
  tramo_id: number;
  lugar: string;
  municipio: string | null;
  provincia: string | null;
  ruta_id: string;
  ruta: string;
  km_santiago: number | null;
  peregrinos: number;
  variacion_ruta: number | null;
  competidores_1km: number;
  plazas_albergue_5km: number;
  indice: number;
  resultado: number;
  resultado_p50?: number;
  resultado_p10?: number;
  resultado_p90?: number;
  probabilidad_rentable?: number;
  colchon_caja_p95?: number;
  es_fin_etapa?: boolean;
  ventas: number;
  meses_recuperacion: number | null;
  resultado_mes: number[];
  ventas_mes: number[];
  meses_cubren: number;
  meses_abiertos: boolean[];
  factor_ocupacion: number | null;
  limitado_capacidad: boolean;
}

export interface Ranking {
  sector: Sector;
  lugares: number;
  positivos: number;
  mejores: LugarRanking[];
}

export interface Afluencia {
  anios: string[];
  total: Record<string, number>;
  variacion_total: number;
  /** Suma de los caminos de la tabla (algo menor que el total oficial, que incluye otros caminos) */
  total_rutas?: Record<string, number>;
  variacion_rutas?: number;
  rutas: { ruta_id: string; nombre: string; color: string; anios: Record<string, number | null>; variacion: number | null }[];
  meses: Record<string, number[]>;
  estacionalidad: {
    mes_pico: number;
    mes_valle: number;
    pico_sobre_valle: number | null;
    cuota_temporada: number;
    meses_temporada: number[];
    cuota_nov_feb: number;
  };
  fuente_id: string;
}
