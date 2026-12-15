// Cómo se colorea cada capa del mapa. Rampas de un solo tono, de claro a oscuro, validadas con el script de
// la guía de visualización sobre cada mapa base (claro y oscuro). Lo que no tiene dato va en gris hueco, nunca en un tono.
import type { TramosMapa, Sector } from "../api/tipos";
import type { Capa } from "../estado/url";
import type { Tema } from "../estado/tema";
import { textos } from "../i18n/estado";
import { num } from "../util/formato";

export interface PaletaMapa {
  demanda: string[];
  presion: string[];
  sinDato: string;
  cero: string;
}

export const PALETAS: Record<Tema, PaletaMapa> = {
  claro: {
    demanda: ["#93addf", "#6189cf", "#3463b6", "#1e4793", "#132e63"],
    presion: ["#e39a8c", "#cf6d5c", "#b4473a", "#8c3024", "#5e1f17"],
    sinDato: "#b9bdb6",
    cero: "#ffffff",
  },
  // En oscuro la rampa se invierte (más cantidad, más luz) sobre el fondo #0c0c0c del mapa base oscuro;
  // validadas con --ordinal --mode dark --surface "#0c0c0c": tono único, luminosidad monótona, extremo visible
  oscuro: {
    demanda: ["#2c4f8f", "#3a68b8", "#5a87d0", "#8aaee3", "#c2d4f2"],
    presion: ["#7a3327", "#a3473a", "#c9634f", "#e08f7d", "#f2c2b6"],
    sinDato: "#5d636b",
    cero: "#0c0c0c",
  },
};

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

/** Etiquetas de clase a partir de los cortes: «menos de a», «a a b»…, «d o más». */
function tramos(cortes: number[]): string[] {
  const t = textos().capas;
  const r = textos().comun.rango;
  return [t.menosDe(num(cortes[0])), ...cortes.slice(1).map((c, k) => r(num(cortes[k]), num(c))), t.oMas(num(cortes.at(-1)))];
}

export function definirCapa(capa: Capa, sector: Sector, d: TramosMapa, pal: PaletaMapa = PALETAS.claro): DefCapa {
  const c = d.campos;
  const t = textos().capas;
  const { demanda: DEMANDA, presion: PRESION, sinDato: SIN_DATO, cero: CERO } = pal;
  if (capa === "demanda") {
    const cortes = [10000, 30000, 80000, 150000];
    const e = tramos(cortes);
    return {
      titulo: t.demanda.titulo,
      explicacion: t.demanda.explicacion,
      clases: [
        ...e.map((etiqueta, k) => ({ etiqueta, color: DEMANDA[k]! })),
        { etiqueta: t.demanda.sinFlujo, color: SIN_DATO, hueco: true },
      ],
      clasificar: (i) => (c.flujo_asignado[i] ? umbral(c.peregrinos[i]!, cortes) : 5),
    };
  }
  if (capa === "competencia") {
    const n = c[SECTOR_N[sector]] as number[];
    const cortes = [1, 2, 4, 8];
    return {
      titulo: t.competencia.titulo(t.competencia.plural[sector]),
      explicacion: sector === "albergue" ? t.competencia.explicacionAlbergue : t.competencia.explicacionOsm,
      clases: [
        { etiqueta: t.competencia.ninguno, color: CERO, hueco: true },
        { etiqueta: "1", color: PRESION[0]! },
        { etiqueta: t.competencia.dosTres, color: PRESION[1]! },
        { etiqueta: t.competencia.cuatroSiete, color: PRESION[2]! },
        { etiqueta: t.oMas(8), color: PRESION[4]! },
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
    const e = tramos(cortes);
    return {
      titulo: albergue ? t.saturacion.tituloAlbergue : t.saturacion.titulo(t.competencia.plural[sector]),
      explicacion: t.saturacion.explicacion,
      clases: [
        { etiqueta: t.saturacion.sinOferta, color: CERO, hueco: true },
        ...e.map((etiqueta, k) => ({ etiqueta, color: PRESION[k]! })),
        { etiqueta: t.saturacion.sinPeregrinos, color: SIN_DATO, hueco: true },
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
  const r = textos().comun.rango;
  return {
    titulo: t.indice.titulo,
    explicacion: t.indice.explicacion,
    clases: [
      ...[0, 20, 40, 60, 80].map((a, k) => ({ etiqueta: r(a, a + 20), color: DEMANDA[k]! })),
      { etiqueta: t.indice.sinIndice, color: SIN_DATO, hueco: true },
    ],
    clasificar: (i) => {
      const v = c.indice[i]?.[clave];
      return v == null ? 5 : Math.min(4, Math.floor(v / 20));
    },
  };
}
