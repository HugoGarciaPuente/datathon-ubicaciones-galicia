// Mapa del Camino con MapLibre. Mapa base vectorial de OpenFreeMap (claro) y, encima, nuestras capas:
// los trazados, los puntos de control coloreados por la capa elegida y los finales de etapa.
// Las capas propias van por debajo de las etiquetas del mapa base (guía de cartografía de MapLibre).
import { GeolocateControl, Map as MLMap, NavigationControl, Popup, setWorkerUrl, type FilterSpecification, type GeoJSONSource } from "maplibre-gl";
// MapLibre 6 carga su worker como módulo aparte: Vite lo empaqueta y le da una URL con hash
import urlWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef } from "react";
import type { TramosMapa } from "../api/tipos";
import { km, num } from "../util/formato";
import type { DefCapa } from "./capas";

setWorkerUrl(urlWorker);

const ESTILO = "https://tiles.openfreemap.org/styles/positron";
const GALICIA: [number, number, number, number] = [-9.35, 41.95, -6.75, 43.8];

interface Props {
  tramos: TramosMapa;
  trazados: GeoJSON.FeatureCollection | undefined;
  finales: GeoJSON.FeatureCollection | undefined;
  def: DefCapa;
  seleccionado: number | null;
  alElegir: (tramoId: number) => void;
}

function puntos(d: TramosMapa, def: DefCapa): GeoJSON.FeatureCollection {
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
        color: clase?.color ?? "#b9bdb6",
        hueco: clase?.hueco ? 1 : 0,
        orden: k,
        km: c.km[i],
        peregrinos: c.peregrinos[i],
      },
    });
  }
  return { type: "FeatureCollection", features };
}

export function Mapa({ tramos, trazados, finales, def, seleccionado, alElegir }: Props) {
  const div = useRef<HTMLDivElement>(null);
  const mapa = useRef<MLMap | null>(null);
  const listo = useRef(false);
  const pendientes = useRef<(() => void)[]>([]);
  const cuandoListo = (f: () => void) => (listo.current ? f() : pendientes.current.push(f));
  const elegir = useRef(alElegir);
  useEffect(() => {
    elegir.current = alElegir;
  }, [alElegir]);

  // Crear el mapa una sola vez
  useEffect(() => {
    if (!div.current) return;
    const m = new MLMap({
      container: div.current,
      style: ESTILO,
      bounds: GALICIA,
      // en escritorio la leyenda ocupa la esquina superior izquierda: se deja sitio para que no tape Santiago
      fitBoundsOptions: { padding: window.matchMedia("(min-width: 861px)").matches ? { top: 20, bottom: 20, right: 20, left: 300 } : 16 },
      attributionControl: { compact: true },
      dragRotate: false,
      locale: {
        "NavigationControl.ZoomIn": "Acercar",
        "NavigationControl.ZoomOut": "Alejar",
        "GeolocateControl.FindMyLocation": "Ir a mi ubicación",
        "GeolocateControl.LocationNotAvailable": "Ubicación no disponible",
        "AttributionControl.ToggleAttribution": "Mostrar u ocultar la atribución",
        "AttributionControl.MoreOptions": "Más opciones",
        "CooperativeGesturesHandler.WindowsHelpText": "Usa Ctrl + rueda para acercar o alejar el mapa",
        "CooperativeGesturesHandler.MacHelpText": "Usa ⌘ + rueda para acercar o alejar el mapa",
        "CooperativeGesturesHandler.MobileHelpText": "Usa dos dedos para mover el mapa",
        "Map.Title": "Mapa",
      },
      pitchWithRotate: false,
      cooperativeGestures: window.matchMedia("(pointer: coarse)").matches,
    });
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
        paint: { "line-color": "#6b7480", "line-width": ["interpolate", ["linear"], ["zoom"], 7, 1.2, 12, 3], "line-opacity": 0.75 },
        layout: { "line-cap": "round", "line-join": "round" },
      }, primeraEtiqueta);
      m.addLayer({
        id: "puntos", type: "circle", source: "puntos",
        layout: { "circle-sort-key": ["get", "orden"] },
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 2.6, 10, 4.5, 13, 7],
          "circle-color": ["case", ["==", ["get", "hueco"], 1], "#ffffff", ["get", "color"]],
          "circle-stroke-color": ["case", ["==", ["get", "hueco"], 1], ["get", "color"], "#ffffff"],
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"],
            7, ["case", ["==", ["get", "hueco"], 1], 1.2, 0.4],
            12, ["case", ["==", ["get", "hueco"], 1], 1.8, 1.2]],
        },
      });
      m.addLayer({
        id: "seleccion", type: "circle", source: "puntos", filter: ["==", ["get", "id"], -1],
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, 8, 13, 12],
          "circle-color": "rgba(0,0,0,0)",
          "circle-stroke-color": "#1c2430",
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
        id: "finales", type: "symbol", source: "finales", minzoom: 9,
        layout: {
          "text-field": ["concat", ["get", "lugar"], "\n", ["to-string", ["get", "km"]], " km"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 11,
          "text-line-height": 0.95,
          "text-offset": [0, 1.1],
          "text-anchor": "top",
          "text-optional": true,
        },
        paint: { "text-color": "#1c2430", "text-halo-color": "rgba(255,255,255,0.85)", "text-halo-width": 1.2 },
      });

      const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10, className: "popup-mapa" });
      m.on("mousemove", "puntos", (e) => {
        const f = e.features?.[0];
        if (!f) return;
        m.getCanvas().style.cursor = "pointer";
        const p = f.properties as { km: number | null; peregrinos: number };
        popup.setLngLat(e.lngLat)
          .setText(`${p.km == null ? "Variante" : `km ${km(p.km)}`}: ${num(p.peregrinos)} peregrinos al año`)
          .addTo(m);
      });
      m.on("mouseleave", "puntos", () => {
        m.getCanvas().style.cursor = "";
        popup.remove();
      });
      m.on("click", "puntos", (e) => {
        const id = e.features?.[0]?.properties?.id;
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
  }, []);

  // Datos y capa elegida
  useEffect(() => {
    const m = mapa.current;
    if (!m) return;
    const aplicar = () => {
      (m.getSource("puntos") as GeoJSONSource | undefined)?.setData(puntos(tramos, def));
      if (trazados) (m.getSource("trazados") as GeoJSONSource | undefined)?.setData(trazados);
      if (finales) (m.getSource("finales") as GeoJSONSource | undefined)?.setData(finales);
    };
    cuandoListo(aplicar);
  }, [tramos, trazados, finales, def]);

  // Selección
  useEffect(() => {
    const m = mapa.current;
    if (!m) return;
    const aplicar = () => {
      const f: FilterSpecification = ["==", ["get", "id"], seleccionado ?? -1];
      m.setFilter("seleccion", f);
      m.setFilter("seleccion-flecha", f);
      if (seleccionado != null) {
        const i = tramos.campos.tramo_id.indexOf(seleccionado);
        if (i >= 0) {
          const ll: [number, number] = [tramos.campos.lon[i]!, tramos.campos.lat[i]!];
          if (!m.getBounds().contains(ll) || m.getZoom() < 9) m.easeTo({ center: ll, zoom: Math.max(m.getZoom(), 11), duration: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 600 });
        }
      }
    };
    cuandoListo(aplicar);
  }, [seleccionado, tramos]);

  return (
    <div className="mapa" ref={div} role="region"
      aria-label="Mapa de las rutas del Camino en Galicia. Cada punto es un tramo de unos 300 m; elige uno para ver su ficha. Hay una alternativa en texto en el buscador y en Perfil de ruta." />
  );
}
