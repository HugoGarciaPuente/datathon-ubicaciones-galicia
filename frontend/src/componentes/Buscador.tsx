// Buscador de lugares del Camino y municipios (patrón combobox de la APG: flechas, Intro y Escape).
import { useEffect, useId, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useBusqueda } from "../api/cliente";
import type { ResultadoBusqueda } from "../api/tipos";
import { SUPUESTOS_DEL_PUNTO } from "../estado/url";
import { useT } from "../i18n";

interface Props {
  /** Si se indica, elegir un lugar llama aquí en vez de navegar. */
  alElegir?: (r: ResultadoBusqueda) => void;
  etiqueta?: string;
  soloLugares?: boolean;
}

export function Buscador({ alElegir, etiqueta: etiquetaProp, soloLugares }: Props) {
  const tAll = useT();
  const tx = tAll.buscador;
  const etiqueta = etiquetaProp ?? tx.etiqueta;
  const [texto, setTexto] = useState("");
  const [diferido, setDiferido] = useState("");
  const [abierto, setAbierto] = useState(false);
  const [activo, setActivo] = useState(-1);
  const id = useId();
  const navegar = useNavigate();
  const { pathname, search } = useLocation();

  useEffect(() => {
    const t = setTimeout(() => setDiferido(texto), 200);
    return () => clearTimeout(t);
  }, [texto]);

  const { data, isFetching } = useBusqueda(diferido);
  const resultados = (data ?? []).filter((r) => !soloLugares || r.tramo_id != null).slice(0, 8);

  function elegir(r: ResultadoBusqueda) {
    setAbierto(false);
    setTexto("");
    if (alElegir) return alElegir(r);
    if (r.tipo === "municipio" && r.municipio_ine) return navegar(`/municipio/${r.municipio_ine}`);
    if (r.tramo_id != null) {
      // En «Analizar» se cambia el punto sin salir de la pantalla (y de la pestaña)
      const destino = pathname === "/analizar" ? "/analizar" : "/mapa";
      const q = new URLSearchParams(pathname === destino ? search : "");
      q.set("tramo", String(r.tramo_id));
      // la ruta y la etapa vistas eran las del punto anterior
      q.delete("ruta");
      q.delete("etapa");
      // los peregrinos y la captura que el usuario fijó eran de otro punto
      for (const k of SUPUESTOS_DEL_PUNTO) q.delete(`s.${k}`);
      navegar(`${destino}?${q}`);
    }
  }

  function teclas(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAbierto(true);
      setActivo((a) => Math.min(a + 1, resultados.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActivo((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && abierto && resultados[activo]) {
      e.preventDefault();
      elegir(resultados[activo]);
    } else if (e.key === "Escape") {
      setAbierto(false);
    }
  }

  const mostrar = abierto && diferido.trim().length >= 2;
  return (
    <div className="buscador">
      <label htmlFor={`${id}-q`} className="visualmente-oculto">{etiqueta}</label>
      <input
        id={`${id}-q`}
        type="search"
        role="combobox"
        aria-expanded={mostrar}
        aria-controls={`${id}-lista`}
        aria-autocomplete="list"
        aria-activedescendant={mostrar && activo >= 0 ? `${id}-${activo}` : undefined}
        placeholder={`${etiqueta}…`}
        spellCheck={false}
        autoComplete="off"
        value={texto}
        onChange={(e) => {
          setTexto(e.target.value);
          setAbierto(true);
          setActivo(-1);
        }}
        onKeyDown={teclas}
        onBlur={() => setTimeout(() => setAbierto(false), 150)}
        onFocus={() => setAbierto(true)}
      />
      {mostrar && (
        <ul id={`${id}-lista`} role="listbox" className="buscador-lista" aria-label={tx.resultados}>
          {resultados.length === 0 && (
            <li className="buscador-vacio" role="presentation">
              {isFetching ? tx.buscando : tx.nada}
            </li>
          )}
          {resultados.map((r, i) => (
            <li
              key={`${r.tipo}-${r.tramo_id ?? r.municipio_ine}-${i}`}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === activo}
              onMouseDown={(e) => {
                e.preventDefault();
                elegir(r);
              }}
            >
              <span className="buscador-item-cabeza">
                <span>{r.nombre}</span>
                {r.es_fin_etapa && <span className="etiqueta-etapa">{tAll.mapa.finEtapa}</span>}
              </span>
              <span className="nota">{r.tipo === "municipio" ? tx.municipioDe(r.municipio ?? "") : r.municipio}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
