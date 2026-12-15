// Tema claro u oscuro. Sin elección guardada sigue al sistema; si el usuario elige lo mismo que el sistema,
// se borra la elección para que vuelva a seguirlo. public/tema.js aplica lo mismo antes del primer pintado.
import { useCallback, useSyncExternalStore } from "react";

export type Tema = "claro" | "oscuro";
const CLAVE = "camino.tema";
const consulta = () => window.matchMedia("(prefers-color-scheme: dark)");
const oyentes = new Set<() => void>();
let enMemoria: Tema | null = null; // si el navegador bloquea el almacenamiento, la elección dura hasta recargar

function guardado(): Tema | null {
  try {
    const v = localStorage.getItem(CLAVE);
    return v === "claro" || v === "oscuro" ? v : null;
  } catch {
    return enMemoria;
  }
}

const delSistema = (): Tema => (consulta().matches ? "oscuro" : "claro");
export const temaActual = (): Tema => guardado() ?? delSistema();

function aplicar() {
  const t = temaActual();
  document.documentElement.dataset.tema = t;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", t === "oscuro" ? "#0b0e12" : "#1c2430");
  oyentes.forEach((f) => f());
}

function suscribir(f: () => void) {
  oyentes.add(f);
  const mq = consulta();
  mq.addEventListener("change", aplicar);
  return () => {
    oyentes.delete(f);
    mq.removeEventListener("change", aplicar);
  };
}

export function useTema(): [Tema, () => void] {
  const tema = useSyncExternalStore(suscribir, temaActual, () => "claro" as Tema);
  const alternar = useCallback(() => {
    const nuevo: Tema = temaActual() === "oscuro" ? "claro" : "oscuro";
    enMemoria = nuevo === delSistema() ? null : nuevo;
    try {
      if (enMemoria) localStorage.setItem(CLAVE, enMemoria);
      else localStorage.removeItem(CLAVE);
    } catch {
      /* queda en memoria */
    }
    aplicar();
  }, []);
  return [tema, alternar];
}
