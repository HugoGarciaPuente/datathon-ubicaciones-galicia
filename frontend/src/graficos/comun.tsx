// Piezas comunes de los gráficos (según la guía de visualización): barras finas con el extremo de datos
// redondeado a 4 px y anclado a la base, rejilla recesiva, tooltip al pasar y tabla siempre disponible.
import { useState, type ReactNode } from "react";

/** Barra vertical con solo el extremo de datos redondeado (arriba si es positiva, abajo si es negativa). */
export function barraV(x: number, base: number, fin: number, w: number, r = 4): string {
  const h = Math.abs(fin - base);
  const rr = Math.min(r, h, w / 2);
  if (fin <= base) {
    // crece hacia arriba
    return `M${x},${base}V${fin + rr}Q${x},${fin} ${x + rr},${fin}H${x + w - rr}Q${x + w},${fin} ${x + w},${fin + rr}V${base}Z`;
  }
  return `M${x},${base}V${fin - rr}Q${x},${fin} ${x + rr},${fin}H${x + w - rr}Q${x + w},${fin} ${x + w},${fin - rr}V${base}Z`;
}

/** Barra horizontal con el extremo de datos redondeado (a la derecha si crece hacia la derecha). */
export function barraH(base: number, fin: number, y: number, h: number, r = 4): string {
  const w = Math.abs(fin - base);
  const rr = Math.min(r, w, h / 2);
  if (fin >= base) {
    return `M${base},${y}H${fin - rr}Q${fin},${y} ${fin},${y + rr}V${y + h - rr}Q${fin},${y + h} ${fin - rr},${y + h}H${base}Z`;
  }
  return `M${base},${y}H${fin + rr}Q${fin},${y} ${fin},${y + rr}V${y + h - rr}Q${fin},${y + h} ${fin + rr},${y + h}H${base}Z`;
}

export interface Punta {
  x: number;
  y: number;
  contenido: ReactNode;
}

export function useTooltip() {
  const [punta, setPunta] = useState<Punta | null>(null);
  const nodo = punta ? (
    <div className="tooltip" style={{ left: punta.x, top: punta.y }} aria-hidden="true">
      {punta.contenido}
    </div>
  ) : null;
  return { mostrar: setPunta, ocultar: () => setPunta(null), nodo };
}

export function TablaDatos({ resumen, children }: { resumen: string; children: ReactNode }) {
  return (
    <details className="tabla-datos">
      <summary>{resumen}</summary>
      <div className="tabla-scroll">{children}</div>
    </details>
  );
}
