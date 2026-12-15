import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import type { Textos } from "./es";
import { esIdioma, fijarIdioma, idiomaNavegador, textos, type Idioma } from "./estado";

export { IDIOMAS, NOMBRE_IDIOMA, idioma as idiomaActual, locale, textos, type Idioma } from "./estado";

const CLAVE = "camino.idioma";

interface Ctx {
  idioma: Idioma;
  t: Textos;
  cambiar: (i: Idioma) => void;
}

const Contexto = createContext<Ctx | null>(null);

function leerGuardado(): Idioma | null {
  try {
    const v = localStorage.getItem(CLAVE);
    return esIdioma(v) ? v : null;
  } catch {
    return null;
  }
}

function guardar(i: Idioma) {
  try {
    localStorage.setItem(CLAVE, i);
  } catch {
    /* almacenamiento bloqueado: el idioma sigue en la URL */
  }
}

/** Idioma de la interfaz. Va en la URL (?lang=) para que un enlace compartido se abra en el mismo idioma. */
export function IdiomaProvider({ children }: { children: ReactNode }) {
  const { pathname, search, hash } = useLocation();
  const navigate = useNavigate();
  const enUrl = new URLSearchParams(search).get("lang");
  const [idioma, setIdioma] = useState<Idioma>(() => (esIdioma(enUrl) ? enUrl : (leerGuardado() ?? idiomaNavegador())));

  // Un enlace con otro ?lang= manda sobre lo guardado (ajuste durante el render, sin efecto encadenado)
  const efectivo: Idioma = esIdioma(enUrl) ? enUrl : idioma;
  if (efectivo !== idioma) setIdioma(efectivo);
  fijarIdioma(efectivo);

  useEffect(() => {
    guardar(efectivo);
  }, [efectivo]);

  // Los enlaces internos no llevan ?lang=: se repone sin crear otra entrada en el historial
  useEffect(() => {
    if (enUrl === efectivo) return;
    const p = new URLSearchParams(search);
    p.set("lang", efectivo);
    navigate({ pathname, search: `?${p}`, hash }, { replace: true, preventScrollReset: true });
  }, [enUrl, efectivo, pathname, search, hash, navigate]);

  useEffect(() => {
    document.documentElement.lang = efectivo;
  }, [efectivo]);

  const locRef = useRef({ pathname, search, hash });
  useEffect(() => {
    locRef.current = { pathname, search, hash };
  }, [pathname, search, hash]);

  const cambiar = useCallback(
    (i: Idioma) => {
      // la URL manda: el estado se pone al día en el efecto de arriba cuando cambia ?lang=
      guardar(i);
      const { pathname: pth, search: src, hash: hsh } = locRef.current;
      const p = new URLSearchParams(src);
      p.set("lang", i);
      navigate({ pathname: pth, search: `?${p}`, hash: hsh }, { replace: true, preventScrollReset: true });
    },
    [navigate],
  );

  const valor = useMemo(() => ({ idioma: efectivo, t: textos(efectivo), cambiar }), [efectivo, cambiar]);
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

function useCtx(): Ctx {
  const c = useContext(Contexto);
  if (!c) throw new Error("Falta IdiomaProvider");
  return c;
}

export const useT = (): Textos => useCtx().t;
export const useIdioma = (): [Idioma, (i: Idioma) => void] => {
  const c = useCtx();
  return [c.idioma, c.cambiar];
};
