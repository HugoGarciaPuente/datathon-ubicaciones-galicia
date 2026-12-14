// Formato de cifras en español. Las estimaciones se muestran como rangos y con pocas cifras significativas.

const entero = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0 });
const unDecimal = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const compacto = new Intl.NumberFormat("es-ES", { notation: "compact", maximumFractionDigits: 1 });

export function num(x: number | null | undefined): string {
  return x == null || !Number.isFinite(x) ? "—" : entero.format(x);
}

export function km(x: number | null | undefined): string {
  return x == null ? "—" : unDecimal.format(x);
}

export function eur(x: number | null | undefined): string {
  return x == null || !Number.isFinite(x) ? "—" : `${entero.format(x)} €`;
}

/** Resultado frente a las ventas: por debajo del 2 % es equilibrio (dar «−22 €» sería una precisión falsa). */
export function eurResultado(resultado: number, ventas: number): string {
  return Math.abs(resultado) < 0.02 * Math.abs(ventas) ? "≈ 0 € (equilibrio)" : eur(resultado);
}

export function eurCompacto(x: number): string {
  return `${compacto.format(x)} €`;
}

export function pct(x: number | null | undefined, decimales = 0): string {
  return x == null ? "—" : `${new Intl.NumberFormat("es-ES", { maximumFractionDigits: decimales }).format(x * 100)} %`;
}

/** Redondea a `cifras` cifras significativas (una estimación no merece más). */
export function significativo(x: number, cifras = 2): number {
  if (x === 0 || !Number.isFinite(x)) return x;
  const d = Math.ceil(Math.log10(Math.abs(x)));
  const f = 10 ** (cifras - d);
  return Math.round(x * f) / f;
}

/** «entre −21.000 € y 27.000 €», o una sola cifra si los extremos coinciden. */
export function rangoEur(a: number | null, b: number | null): string {
  if (a == null || b == null) return "—";
  return a === b ? eur(a) : `${eur(a)} a ${eur(b)}`;
}

export function meses(m: number | null | undefined): string {
  if (m == null) return "más de 10 años";
  if (m < 24) return `${m} meses`;
  return `${unDecimal.format(m / 12)} años`;
}

export function rangoMeses(a: number | null, b: number | null): string {
  if (a === b) return meses(a);
  if (a == null && b == null) return "más de 10 años";
  return `${meses(a)} a ${meses(b)}`;
}

export const NOMBRE_SECTOR: Record<string, string> = {
  albergue: "Albergue",
  bar: "Bar o cafetería",
  restaurante: "Restaurante",
  tienda: "Tienda de alimentación",
};

export const ARTICULO_SECTOR: Record<string, string> = {
  albergue: "un albergue",
  bar: "un bar",
  restaurante: "un restaurante",
  tienda: "una tienda de alimentación",
};

export const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
