// Mapa del Camino con MapLibre. Mapa base vectorial de OpenFreeMap (claro u oscuro, según el tema) y, encima, nuestras capas:
// los trazados, los puntos de control coloreados por la capa elegida y los finales de etapa.
// Las capas propias van por debajo de las etiquetas del mapa base (guía de cartografía de MapLibre).
import { GeolocateControl, Map as MLMap, NavigationControl, Popup, setWorkerUrl, type FilterSpecification, type GeoJSONSource } from "maplibre-gl";
// MapLibre 6 carga su worker como módulo aparte: Vite lo empaqueta y le da una URL con hash
import urlWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import type { TramosMapa } from "../api/tipos";
import type { Tema } from "../estado/tema";
import { textos } from "../i18n/estado";
import { km, num } from "../util/formato";
import type { DefCapa } from "./capas";

setWorkerUrl(urlWorker);

// Colores propios sobre cada mapa base. El mapa se vuelve a crear solo al cambiar de tema (key={tema} en el padre).
const TEMA_MAPA: Record<Tema, { estilo: string; trazado: string; fondo: string; seleccion: string; texto: string; halo: string; sinDato: string }> = {
  claro: {
    estilo: "https://tiles.openfreemap.org/styles/positron",
    trazado: "#6b7480", fondo: "#ffffff", seleccion: "#1c2430", texto: "#1c2430", halo: "rgba(255,255,255,0.85)", sinDato: "#b9bdb6",
  },
  oscuro: {
    estilo: "https://tiles.openfreemap.org/styles/dark",
    trazado: "#8e98a5", fondo: "#0c0c0c", seleccion: "#ffffff", texto: "#e6e9ed", halo: "rgba(12,12,12,0.85)", sinDato: "#5d636b",
  },
};
const GALICIA: [number, number, number, number] = [-9.35, 41.95, -6.75, 43.8];

interface Props {
  tramos: TramosMapa | undefined;
  trazados: GeoJSON.FeatureCollection | undefined;
  finales: GeoJSON.FeatureCollection | undefined;
  def: DefCapa | null;
  seleccionado: number | null;
  alElegir: (tramoId: number) => void;
  tema: Tema;
}

function puntos(d: TramosMapa, def: DefCapa, sinDato: string): GeoJSON.FeatureCollection {
  const c = d.campos;
  const features: GeoJSON.Feature[] = [];
  for (let i = 0; i < d.n; i++) {
    const k = def.clasificar(i);
    const clase = def.clases[k];
    features.push({
      type: "Feature",
      id: c.tramo_id[i],
      geometry: { type: "Point", coordinates: [c.lon[i]!, c.lat[i]!] },
      properties: {
        id: c.tramo_id[i],
        color: clase?.color ?? sinDato,
        hueco: clase?.hueco ? 1 : 0,
        orden: k,
        km: c.km[i],
        peregrinos: c.peregrinos[i],
        es_fin_etapa: c.es_fin_etapa?.[i] ? 1 : 0,
      },
    });
  }
  return { type: "FeatureCollection", features };
}

export const Mapa = memo(function Mapa({ tramos, trazados, finales, def, seleccionado, alElegir, tema }: Props) {
  const col = TEMA_MAPA[tema];
  const div = useRef<HTMLDivElement>(null);
  const mapa = useRef<MLMap | null>(null);
  const listo = useRef(false);
  const pendientes = useRef<(() => void)[]>([]);
  const [falloWebgl, setFalloWebgl] = useState(false);
  const cuandoListo = (f: () => void) => (listo.current ? f() : pendientes.current.push(f));
  const elegir = useRef(alElegir);
  useEffect(() => {
    elegir.current = alElegir;
  }, [alElegir]);

  const indicePorTramo = useMemo(() => {
    const idx = new Map<number, number>();
    if (tramos) {
      const ids = tramos.campos.tramo_id;
      for (let i = 0; i < ids.length; i++) idx.set(ids[i]!, i);
    }
    return idx;
  }, [tramos]);

  // Crear el mapa una sola vez (independiente de la carga de datos para evitar cascada)
  useEffect(() => {
    if (!div.current) return;
    let m: MLMap;
    try {
      m = new MLMap({
        container: div.current,
        style: col.estilo,
        bounds: GALICIA,
        // en escritorio la leyenda ocupa la esquina superior izquierda: se deja sitio para que no tape Santiago
        fitBoundsOptions: { padding: window.matchMedia("(min-width: 861px)").matches ? { top: 20, bottom: 20, right: 20, left: 300 } : 16 },
        attributionControl: { compact: true },
        dragRotate: false,
        locale: textos().mapa.locale,
        pitchWithRotate: false,
        cooperativeGestures: window.matchMedia("(pointer: coarse)").matches,
      });
    } catch {
      setFalloWebgl(true);
      return;
    }
    m.touchZoomRotate.disableRotation();
    m.addControl(new NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new GeolocateControl({ trackUserLocation: false }), "top-right");
    m.on("load", () => {
      const primeraEtiqueta = m.getStyle().layers.find((l: { type: string; id: string }) => l.type === "symbol")?.id;
      m.addSource("trazados", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addSource("puntos", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addSource("finales", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addLayer({
        id: "trazados", type: "line", source: "trazados",
        paint: { "line-color": col.trazado, "line-width": ["interpolate", ["linear"], ["zoom"], 7, 1.2, 12, 3], "line-opacity": 0.75 },
        layout: { "line-cap": "round", "line-join": "round" },
      }, primeraEtiqueta);
      m.addLayer({
        id: "puntos", type: "circle", source: "puntos",
        layout: { "circle-sort-key": ["get", "orden"] },
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 2.6, 10, 4.5, 13, 7],
          "circle-color": ["case", ["==", ["get", "hueco"], 1], col.fondo, ["get", "color"]],
          "circle-stroke-color": ["case", ["==", ["get", "hueco"], 1], ["get", "color"], col.fondo],
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"],
            7, ["case", ["==", ["get", "hueco"], 1], 1.2, 0.4],
            12, ["case", ["==", ["get", "hueco"], 1], 1.8, 1.2]],
        },
      });
      m.addLayer({
        id: "finales-marca", type: "circle", source: "finales",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 4.5, 10, 6.5, 13, 9],
          "circle-color": "#f2c230",
          "circle-stroke-color": col.texto,
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 7, 1.4, 12, 2],
        },
      });
      m.addLayer({
        id: "seleccion", type: "circle", source: "puntos", filter: ["==", ["get", "id"], -1],
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 8, 13, 12],
          "circle-color": "rgba(0,0,0,0)",
          "circle-stroke-color": col.seleccion,
          "circle-stroke-width": 5,
        },
      });
      m.addLayer({
        id: "seleccion-flecha", type: "circle", source: "puntos", filter: ["==", ["get", "id"], -1],
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 8, 13, 12],
          "circle-color": "rgba(0,0,0,0)",
          "circle-stroke-color": "#f2c230",
          "circle-stroke-width": 3,
        },
      });
      m.addLayer({
        id: "finales", type: "symbol", source: "finales", minzoom: 8,
        layout: {
          "text-field": ["concat", ["get", "lugar"], "\n", ["to-string", ["get", "km"]], " km"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 11,
          "text-line-height": 0.95,
          "text-offset": [0, 1.2],
          "text-anchor": "top",
          "text-optional": true,
        },
        paint: { "text-color": col.texto, "text-halo-color": col.halo, "text-halo-width": 1.4 },
      });

      const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10, className: "popup-mapa" });
      let ultimoHover = "";
      m.on("mousemove", "puntos", (e) => {
        const f = e.features?.[0];
        if (!f) return;
        m.getCanvas().style.cursor = "pointer";
        const p = f.properties as { id: number; km: number | null; peregrinos: number; es_fin_etapa?: number };
        const clave = `p:${p.id}`;
        if (ultimoHover !== clave) {
          ultimoHover = clave;
          const tx = textos();
          const base = tx.mapa.popup(p.km == null ? tx.mapa.variante : `km ${km(p.km)}`, num(p.peregrinos));
          popup.setText(p.es_fin_etapa ? `${base} · ${tx.mapa.finEtapa}` : base);
        }
        popup.setLngLat(e.lngLat).addTo(m);
      });
      m.on("mouseleave", "puntos", () => {
        ultimoHover = "";
        m.getCanvas().style.cursor = "";
        popup.remove();
      });
      m.on("click", "puntos", (e) => {
        const id = e.features?.[0]?.properties?.id;
        if (typeof id === "number") elegir.current(id);
      });
      m.on("mousemove", "finales-marca", (e) => {
        const f = e.features?.[0];
        if (!f) return;
        m.getCanvas().style.cursor = "pointer";
        const p = f.properties as { lugar: string; km: number; orden?: number };
        const clave = `f:${p.lugar}:${p.km}`;
        if (ultimoHover !== clave) {
          ultimoHover = clave;
          popup.setText(`${p.lugar} (km ${km(p.km)}) · ${textos().mapa.finEtapa}`);
        }
        popup.setLngLat(e.lngLat).addTo(m);
      });
      m.on("mouseleave", "finales-marca", () => {
        ultimoHover = "";
        m.getCanvas().style.cursor = "";
        popup.remove();
      });
      m.on("click", "finales-marca", (e) => {
        const id = e.features?.[0]?.properties?.tramo_id;
        if (typeof id === "number") elegir.current(id);
      });
      listo.current = true;
      pendientes.current.splice(0).forEach((f) => f());
    });
    mapa.current = m;
    return () => {
      listo.current = false;
      pendientes.current = [];
      m.remove();
      mapa.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- el mapa se crea una vez; el tema lo recrea con key
  }, []);

  // Capas separadas para que cambiar de capa/sector no re-envíe trazados ni finales al worker WebGL
  useEffect(() => {
    const m = mapa.current;
    if (!m || !tramos || !def) return;
    cuandoListo(() => {
      (m.getSource("puntos") as GeoJSONSource | undefined)?.setData(puntos(tramos, def, col.sinDato));
    });
  }, [tramos, def, col.sinDato]);

  useEffect(() => {
    const m = mapa.current;
    if (!m || !trazados) return;
    cuandoListo(() => {
      (m.getSource("trazados") as GeoJSONSource | undefined)?.setData(trazados);
    });
  }, [trazados]);

  useEffect(() => {
    const m = mapa.current;
    if (!m || !finales) return;
    cuandoListo(() => {
      (m.getSource("finales") as GeoJSONSource | undefined)?.setData(finales);
    });
  }, [finales]);

  // Selección
  useEffect(() => {
    const m = mapa.current;
    if (!m) return;
    const aplicar = () => {
      const f: FilterSpecification = ["==", ["get", "id"], seleccionado ?? -1];
      m.setFilter("seleccion", f);
      m.setFilter("seleccion-flecha", f);
      if (seleccionado != null && tramos) {
        const i = indicePorTramo.get(seleccionado);
        if (i != null) {
          const ll: [number, number] = [tramos.campos.lon[i]!, tramos.campos.lat[i]!];
          if (!m.getBounds().contains(ll) || m.getZoom() < 9) m.easeTo({ center: ll, zoom: Math.max(m.getZoom(), 11), duration: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 600 });
        }
      }
    };
    cuandoListo(aplicar);
  }, [seleccionado, tramos, indicePorTramo]);

  if (falloWebgl) {
    return <div className="mapa mapa-cargando" role="alert">{textos().explorador.errorDatos}</div>;
  }

  return (
    <div className="mapa" ref={div} role="region" aria-label={textos().mapa.aria} />
  );
});
