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
  prevalencia: number | null;
  top10: number | null;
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
    val_camino: Record<string, Metrica>;
    val_tiempo?: Record<string, Metrica | string | number>;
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
  };
  camino: { ruta_id: string; nombre: string; color: string; tramos: number; km_desde: number; km_hasta: number; peregrinos: number; peregrinos_max: number; tramo_referencia: number }[];
  oferta: { clave: string; negocios: number; plazas: number }[];
}

export interface ResultadoBusqueda {
  tipo: "lugar" | "municipio";
  nombre: string;
  municipio: string | null;
  tramo_id: number | null;
  municipio_ine: string | null;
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
