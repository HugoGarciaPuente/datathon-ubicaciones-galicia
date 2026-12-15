import { useLayoutEffect, useRef, useState } from "react";

/** Ancho del contenedor, para que los gráficos SVG se adapten al móvil sin escalar el texto. */
export function useAncho<T extends HTMLElement>(inicial = 640) {
  const ref = useRef<T>(null);
  const [ancho, setAncho] = useState(inicial);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (el.clientWidth > 0) setAncho(Math.max(280, Math.floor(el.clientWidth)));
    let raf = 0;
    const ro = new ResizeObserver(([e]) => {
      if (!e) return;
      const w = Math.max(280, Math.floor(e.contentRect.width));
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => setAncho((prev) => (prev === w ? prev : w)));
    });
    ro.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);
  return [ref, ancho] as const;
}
