// Idioma actual a nivel de módulo. El provider lo fija antes de pintar, así que las funciones de formato y el
// cliente de la API (que no son componentes) leen siempre el mismo idioma que la interfaz.
import { en } from "./en";
import { es, type Textos } from "./es";
import { gl } from "./gl";

export type Idioma = "es" | "gl" | "en";
export const IDIOMAS: Idioma[] = ["es", "gl", "en"];
export const NOMBRE_IDIOMA: Record<Idioma, string> = { es: "Español", gl: "Galego", en: "English" };
export const LOCALE: Record<Idioma, string> = { es: "es-ES", gl: "gl-ES", en: "en-GB" };
const DICCIONARIOS: Record<Idioma, Textos> = { es, gl, en };

let actual: Idioma = "es";

export const esIdioma = (x: unknown): x is Idioma => typeof x === "string" && (IDIOMAS as string[]).includes(x);
export const idioma = (): Idioma => actual;
export const textos = (i: Idioma = actual): Textos => DICCIONARIOS[i];
export const locale = (): string => LOCALE[actual];

export function fijarIdioma(i: Idioma): void {
  actual = i;
}

/** Idioma preferido del navegador: gallego o inglés si van antes que el español; si no, español. */
export function idiomaNavegador(langs: readonly string[] = typeof navigator === "undefined" ? [] : navigator.languages): Idioma {
  for (const l of langs) {
    const base = l.toLowerCase().split("-")[0];
    if (base === "gl" || base === "en" || base === "es") return base;
  }
  return "es";
}
