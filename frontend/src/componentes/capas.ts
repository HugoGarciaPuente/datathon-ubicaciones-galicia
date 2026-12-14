// Cómo se colorea cada capa del mapa. Rampas de un solo tono, de claro a oscuro, validadas con el script de
// la guía de visualización sobre el mapa base claro. Lo que no tiene dato va en gris hueco, nunca en un tono.
import type { TramosMapa, Sector } from "../api/tipos";
import type { Capa } from "../estado/url";

export const DEMANDA = ["#93addf", "#6189cf", "#3463b6", "#1e4793", "#132e63"];
export const PRESION = ["#e39a8c", "#cf6d5c", "#b4473a", "#8c3024", "#5e1f17"];
export const SIN_DATO = "#b9bdb6";
export const CERO = "#ffffff";

export interface Clase {
  etiqueta: string;
  color: string;
  hueco?: boolean;
}

export interface DefCapa {
  titulo: string;
  explicacion: string;
  clases: Clase[];
  /** Índice de clase de cada tramo (o −1 si no tiene dato). */
  clasificar: (i: number) => number;
}

const SECTOR_N: Record<Sector, keyof TramosMapa["campos"]> = {
  albergue: "albergue",
  bar: "bar",
  restaurante: "restaurante",
  tienda: "tienda",
};
const SECTOR_IDX: Record<Sector, string> = { albergue: "alojamiento", bar: "bar", restaurante: "restaurante", tienda: "tienda" };

function umbral(v: number, cortes: number[]): number {
  let k = 0;
  while (k < cortes.length && v >= cortes[k]!) k++;
  return k;
}

export function definirCapa(capa: Capa, sector: Sector, d: TramosMapa): DefCapa {
  const c = d.campos;
  if (capa === "demanda") {
    const cortes = [10000, 30000, 80000, 150000];
    return {
      titulo: "Peregrinos que pasan al año",
      explicacion: "Estimación a partir de las compostelas de 2025 por punto de inicio. Gris: variante sin flujo oficial asignado.",
      clases: [
        { etiqueta: "menos de 10.000", color: DEMANDA[0]! },
        { etiqueta: "10.000 a 30.000", color: DEMANDA[1]! },
        { etiqueta: "30.000 a 80.000", color: DEMANDA[2]! },
        { etiqueta: "80.000 a 150.000", color: DEMANDA[3]! },
        { etiqueta: "150.000 o más", color: DEMANDA[4]! },
        { etiqueta: "sin flujo asignado", color: SIN_DATO, hueco: true },
      ],
      clasificar: (i) => (c.flujo_asignado[i] ? umbral(c.peregrinos[i]!, cortes) : 5),
    };
  }
  if (capa === "competencia") {
    const n = c[SECTOR_N[sector]] as number[];
    const cortes = [1, 2, 4, 8];
    const nombre = sector === "albergue" ? "albergues (REAT)" : sector === "bar" ? "bares" : sector === "restaurante" ? "restaurantes" : "tiendas";
    return {
      titulo: `Competencia: ${nombre} a 300 m o menos`,
      explicacion: sector === "albergue" ? "Registro de Empresas y Actividades Turísticas de la Xunta (noviembre de 2026)." : "OpenStreetMap (noviembre de 2026). Lo que nadie ha mapeado no aparece.",
      clases: [
        { etiqueta: "ninguno", color: CERO, hueco: true },
        { etiqueta: "1", color: PRESION[0]! },
        { etiqueta: "2 o 3", color: PRESION[1]! },
        { etiqueta: "4 a 7", color: PRESION[2]! },
        { etiqueta: "8 o más", color: PRESION[4]! },
      ],
      clasificar: (i) => umbral(n[i]!, cortes),
    };
  }
  if (capa === "saturacion") {
    // Oferta por demanda en el día punta (agosto): plazas por 100 peregrinos en albergues,
    // negocios por cada 1.000 peregrinos en el resto
    const albergue = sector === "albergue";
    const cortes = albergue ? [5, 15, 40, 100] : [1, 3, 8, 20];
    const n = c[albergue ? "plazas_albergue" : SECTOR_N[sector]] as number[];
    const por = albergue ? 100 : 1000;
    return {
      titulo: albergue ? "Saturación: plazas de albergue por cada 100 peregrinos del día punta" : `Saturación: ${sector === "bar" ? "bares" : sector === "restaurante" ? "restaurantes" : "tiendas"} por cada 1.000 peregrinos del día punta`,
      explicacion: "Oferta a 300 m o menos frente a los peregrinos que pasan en un día de agosto. Más oscuro, más saturado. Hueco blanco: sin oferta. Gris: sin peregrinos.",
      clases: [
        { etiqueta: "sin oferta", color: CERO, hueco: true },
        { etiqueta: `menos de ${cortes[0]}`, color: PRESION[0]! },
        { etiqueta: `${cortes[0]} a ${cortes[1]}`, color: PRESION[1]! },
        { etiqueta: `${cortes[1]} a ${cortes[2]}`, color: PRESION[2]! },
        { etiqueta: `${cortes[2]} a ${cortes[3]}`, color: PRESION[3]! },
        { etiqueta: `${cortes[3]} o más`, color: PRESION[4]! },
        { etiqueta: "sin peregrinos", color: SIN_DATO, hueco: true },
      ],
      clasificar: (i) => {
        const pico = c.peregrinos_dia_pico[i]!;
        if (pico <= 0) return 6;
        if (n[i]! === 0) return 0;
        return 1 + umbral((n[i]! / pico) * por, cortes);
      },
    };
  }
  const clave = SECTOR_IDX[sector];
  return {
    titulo: "Índice de oportunidad (percentil 0 a 100)",
    explicacion: "Dónde suelen abrirse negocios de este tipo según el modelo validado. Mide afinidad, no rentabilidad.",
    clases: [
      { etiqueta: "0 a 20", color: DEMANDA[0]! },
      { etiqueta: "20 a 40", color: DEMANDA[1]! },
      { etiqueta: "40 a 60", color: DEMANDA[2]! },
      { etiqueta: "60 a 80", color: DEMANDA[3]! },
      { etiqueta: "80 a 100", color: DEMANDA[4]! },
      { etiqueta: "sin índice", color: SIN_DATO, hueco: true },
    ],
    clasificar: (i) => {
      const v = c.indice[i]?.[clave];
      return v == null ? 5 : Math.min(4, Math.floor(v / 20));
    },
  };
}
