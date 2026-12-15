// Formato de cifras en el idioma de la interfaz (es-ES, gl-ES o en-GB). Las estimaciones se muestran como rangos
// y con pocas cifras significativas.
import { idioma, locale, textos, type Idioma } from "../i18n/estado";

const cache = new Map<string, Intl.NumberFormat>();
function nf(opciones: Intl.NumberFormatOptions): Intl.NumberFormat {
  const clave = `${locale()}|${JSON.stringify(opciones)}`;
  let f = cache.get(clave);
  if (!f) {
    f = new Intl.NumberFormat(locale(), opciones);
    cache.set(clave, f);
  }
  return f;
}

const ENTERO = { maximumFractionDigits: 0 } as const;
const UN_DECIMAL = { maximumFractionDigits: 1, minimumFractionDigits: 1 } as const;

export function num(x: number | null | undefined): string {
  return x == null || !Number.isFinite(x) ? "—" : nf(ENTERO).format(x);
}

export function km(x: number | null | undefined): string {
  return x == null ? "—" : nf(UN_DECIMAL).format(x);
}

export function dec(x: number | null | undefined, d = 2): string {
  return x == null ? "—" : nf({ minimumFractionDigits: d, maximumFractionDigits: d }).format(x);
}

/** Euros sin decimales: «-1.234 €» en español y gallego, «-€1,234» en inglés. */
export function eur(x: number | null | undefined): string {
  if (x == null || !Number.isFinite(x)) return "—";
  return idioma() === "en" ? `${x < 0 ? "-" : ""}€${nf(ENTERO).format(Math.abs(x))}` : `${nf(ENTERO).format(x)} €`;
}

/** Resultado frente a las ventas: por debajo del 2 % es equilibrio (dar «−22 €» sería una precisión falsa). */
export function eurResultado(resultado: number, ventas: number): string {
  return Math.abs(resultado) < 0.02 * Math.abs(ventas) ? textos().formato.equilibrio(eur(0)) : eur(resultado);
}

export function eurCompacto(x: number): string {
  const c = nf({ notation: "compact", maximumFractionDigits: 1 });
  return idioma() === "en" ? `${x < 0 ? "-" : ""}€${c.format(Math.abs(x))}` : `${c.format(x)} €`;
}

/** Número abreviado para los ejes: «80 mil», «80K». */
export function numCompacto(x: number): string {
  return nf({ notation: "compact", maximumFractionDigits: 0 }).format(x);
}

/** Variación con signo: «+20 %», «−4 %». */
export function variacion(x: number | null | undefined): string {
  if (x == null) return "—";
  return `${x > 0 ? "+" : x < 0 ? "−" : ""}${pct(Math.abs(x))}`;
}

/** Porcentaje: «25 %» en español y gallego (con espacio, como manda la norma), «25%» en inglés. */
export function pct(x: number | null | undefined, decimales = 0): string {
  if (x == null) return "—";
  const v = nf({ maximumFractionDigits: decimales }).format(x * 100);
  return idioma() === "en" ? `${v}%` : `${v} %`;
}

/** Redondea a `cifras` cifras significativas (una estimación no merece más). */
export function significativo(x: number, cifras = 2): number {
  if (x === 0 || !Number.isFinite(x)) return x;
  const d = Math.ceil(Math.log10(Math.abs(x)));
  const f = 10 ** (cifras - d);
  return Math.round(x * f) / f;
}

/** «−21.000 € a 27.000 €», o una sola cifra si los extremos coinciden. */
export function rangoEur(a: number | null, b: number | null): string {
  if (a == null || b == null) return "—";
  return a === b ? eur(a) : textos().comun.rango(eur(a), eur(b));
}

export function meses(m: number | null | undefined): string {
  const f = textos().formato;
  if (m == null) return f.masDe10;
  if (m < 24) return f.meses(nf(ENTERO).format(m));
  return f.anios(nf(UN_DECIMAL).format(m / 12));
}

export function rangoMeses(a: number | null, b: number | null): string {
  if (a === b) return meses(a);
  if (a == null && b == null) return textos().formato.masDe10;
  return textos().comun.rango(meses(a), meses(b));
}

export const nombreSector = (s: string): string => textos().sectores[s as keyof ReturnType<typeof textos>["sectores"]] ?? s;
export const articuloSector = (s: string): string => textos().articulo[s as keyof ReturnType<typeof textos>["articulo"]] ?? s;
export const mesesCortos = (): string[] => textos().meses;

/** Primera letra en mayúscula respetando el idioma («una tienda» → «Una tienda»). */
export const mayuscula = (s: string, i: Idioma = idioma()): string =>
  s.charAt(0).toLocaleUpperCase(i) + s.slice(1);

/** Fecha larga («14 de diciembre de 2026», «14 December 2026»). */
export function fechaLarga(d: Date): string {
  return new Intl.DateTimeFormat(locale(), { dateStyle: "long" }).format(d);
}
