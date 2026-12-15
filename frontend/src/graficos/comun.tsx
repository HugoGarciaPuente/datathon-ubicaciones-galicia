// Piezas comunes de los gráficos (según la guía de visualización): barras finas con el extremo de datos
// redondeado a 4 px y anclado a la base, rejilla recesiva, tooltip al pasar y tabla siempre disponible.
import { useState, type ReactNode } from "react";

const r1 = (n: number) => Math.round(n * 10) / 10;

/** Barra vertical con solo el extremo de datos redondeado (arriba si es positiva, abajo si es negativa). */
export function barraV(x: number, base: number, fin: number, w: number, r = 4): string {
  const h = Math.abs(fin - base);
  const rr = Math.min(r, h, w / 2);
  const x0 = r1(x), x1 = r1(x + w), b = r1(base), f = r1(fin);
  if (fin <= base) {
    return `M${x0},${b}V${r1(fin + rr)}Q${x0},${f} ${r1(x + rr)},${f}H${r1(x + w - rr)}Q${x1},${f} ${x1},${r1(fin + rr)}V${b}Z`;
  }
  return `M${x0},${b}V${r1(fin - rr)}Q${x0},${f} ${r1(x + rr)},${f}H${r1(x + w - rr)}Q${x1},${f} ${x1},${r1(fin - rr)}V${b}Z`;
}

/** Barra horizontal con el extremo de datos redondeado (a la derecha si crece hacia la derecha). */
export function barraH(base: number, fin: number, y: number, h: number, r = 4): string {
  const w = Math.abs(fin - base);
  const rr = Math.min(r, w, h / 2);
  const b = r1(base), f = r1(fin), y0 = r1(y), y1 = r1(y + h);
  if (fin >= base) {
    return `M${b},${y0}H${r1(fin - rr)}Q${f},${y0} ${f},${r1(y + rr)}V${r1(y + h - rr)}Q${f},${y1} ${r1(fin - rr)},${y1}H${b}Z`;
  }
  return `M${b},${y0}H${r1(fin + rr)}Q${f},${y0} ${f},${r1(y + rr)}V${r1(y + h - rr)}Q${f},${y1} ${r1(fin + rr)},${y1}H${b}Z`;
}

/** Acorta una etiqueta SVG en pantallas estrechas preservando la versión completa en tooltip y tabla. */
export function truncarEtq(txt: string, anchoPx: number): string {
  const max = Math.max(10, Math.floor((anchoPx - 14) / 6.5));
  return txt.length > max ? `${txt.slice(0, max - 1).trimEnd()}…` : txt;
}

export interface Punta {
  x: number;
  y: number;
  contenido: ReactNode;
}

export function useTooltip() {
  const [punta, setPunta] = useState<Punta | null>(null);
  const nodo = punta ? (
    <div
      className="tooltip"
      style={{ left: `clamp(72px, ${Math.round(punta.x)}px, calc(100% - 72px))`, top: Math.round(punta.y) }}
      aria-hidden="true"
    >
      {punta.contenido}
    </div>
  ) : null;
  return { mostrar: setPunta, ocultar: () => setPunta(null), nodo };
}

export function TablaDatos({ resumen, children }: { resumen: string; children: ReactNode }) {
  return (
    <details className="tabla-datos">
      <summary>{resumen}</summary>
      <div className="tabla-scroll" tabIndex={0} role="region" aria-label={resumen}>{children}</div>
    </details>
  );
}
