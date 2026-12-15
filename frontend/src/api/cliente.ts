import { useQuery, keepPreviousData } from "@tanstack/react-query";
import type {
  Afluencia,
  Analisis,
  Escenario,
  FichaMunicipio,
  FichaTramo,
  Fuentes,
  NombreEscenario,
  Perfil,
  Ranking,
  ResultadoBusqueda,
  Ruta,
  Sector,
  TramosMapa,
} from "./tipos";

import { idioma, textos } from "../i18n/estado";

const BASE = "/api/v1";

/** Toda petición lleva el idioma de la interfaz: la API devuelve en él textos, avisos, errores e informes. */
function conIdioma(ruta: string): string {
  return `${ruta}${ruta.includes("?") ? "&" : "?"}lang=${idioma()}`;
}

export class ErrorApi extends Error {
  constructor(public codigo: number, mensaje: string) {
    super(mensaje);
  }
}

async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + conIdioma(ruta), { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) {
    let mensaje = textos().comun.errorApi(r.status);
    try {
      const cuerpo = await r.json();
      mensaje = cuerpo?.error?.mensaje ?? mensaje;
    } catch {
      /* respuesta sin cuerpo JSON */
    }
    throw new ErrorApi(r.status, mensaje);
  }
  return r.json() as Promise<T>;
}

const UNA_HORA = 60 * 60 * 1000;

export const useRutas = () => useQuery({ queryKey: [idioma(), "rutas"], queryFn: ({ signal }) => pedir<Ruta[]>("/rutas", { signal }), staleTime: UNA_HORA });
export const useTramosMapa = () =>
  useQuery({ queryKey: ["tramos"] /* solo cifras: no depende del idioma */, queryFn: ({ signal }) => pedir<TramosMapa>("/mapa/tramos", { signal }), staleTime: UNA_HORA });
export const useTrazados = () =>
  useQuery({ queryKey: [idioma(), "trazados"], queryFn: ({ signal }) => pedir<GeoJSON.FeatureCollection>("/mapa/rutas.geojson", { signal }), staleTime: UNA_HORA });
export const useFinalesEtapa = () =>
  useQuery({ queryKey: [idioma(), "etapas-geo"], queryFn: ({ signal }) => pedir<GeoJSON.FeatureCollection>("/mapa/etapas.geojson", { signal }), staleTime: UNA_HORA });

export const usePerfil = (ruta: string, paso: number) =>
  useQuery({
    queryKey: [idioma(), "perfil", ruta, paso],
    queryFn: ({ signal }) => pedir<Perfil>(`/rutas/${encodeURIComponent(ruta)}/perfil?paso_km=${paso}`, { signal }),
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
  });

export const useFichaTramo = (id: number | null) =>
  useQuery({
    queryKey: [idioma(), "tramo", id],
    queryFn: ({ signal }) => pedir<FichaTramo>(`/tramos/${id}`, { signal }),
    enabled: id != null,
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
  });

export const useFichaMunicipio = (ine: string | undefined) =>
  useQuery({
    queryKey: [idioma(), "municipio", ine],
    queryFn: ({ signal }) => pedir<FichaMunicipio>(`/municipios/${encodeURIComponent(ine!)}`, { signal }),
    enabled: !!ine,
    staleTime: UNA_HORA,
  });

export const useAfluencia = () =>
  useQuery({ queryKey: [idioma(), "afluencia"], queryFn: ({ signal }) => pedir<Afluencia>("/afluencia", { signal }), staleTime: UNA_HORA });

export const useRanking = (sector: Sector, ruta: string | null, n = 10) =>
  useQuery({
    queryKey: [idioma(), "ranking", sector, ruta, n],
    queryFn: ({ signal }) => pedir<Ranking>(`/ranking?sector=${sector}&n=${n}${ruta ? `&ruta=${encodeURIComponent(ruta)}` : ""}`, { signal }),
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
  });

export const useFuentes = () => useQuery({ queryKey: [idioma(), "fuentes"], queryFn: ({ signal }) => pedir<Fuentes>("/fuentes", { signal }), staleTime: UNA_HORA });

export const useBusqueda = (q: string) =>
  useQuery({
    queryKey: [idioma(), "buscar", q],
    queryFn: ({ signal }) => pedir<ResultadoBusqueda[]>(`/buscar?q=${encodeURIComponent(q)}`, { signal }),
    enabled: q.trim().length >= 2,
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
  });

export interface PeticionViabilidad {
  tramo_id: number;
  sector: Sector;
  supuestos: Record<string, unknown>;
  escenarios?: Record<NombreEscenario, Escenario>;
}

export const useViabilidad = (p: PeticionViabilidad | null) =>
  useQuery({
    queryKey: [idioma(), "viabilidad", p],
    queryFn: ({ signal }) => pedir<Analisis>("/viabilidad", { method: "POST", body: JSON.stringify(p), signal }),
    enabled: p != null,
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
    retry: (n, e) => !(e instanceof ErrorApi && e.codigo < 500) && n < 2,
  });

export const useComparar = (tramos: number[], sector: Sector, supuestos: Record<string, unknown>, escenarios?: Record<string, unknown>) =>
  useQuery({
    queryKey: [idioma(), "comparar", tramos, sector, supuestos, escenarios],
    queryFn: ({ signal }) =>
      pedir<{ puntos: Analisis[] }>("/comparar", {
        method: "POST",
        body: JSON.stringify({
          tramos,
          sector,
          supuestos,
          incluir_recomendacion: false,
          ...(escenarios ? { escenarios } : {}),
        }),
        signal,
      }),
    enabled: tramos.length >= 2,
    staleTime: UNA_HORA,
    placeholderData: keepPreviousData,
    retry: (n, e) => !(e instanceof ErrorApi && e.codigo < 500) && n < 2,
  });

export async function situar(lat: number, lon: number): Promise<{ tramo_id: number; distancia_m: number }> {
  return pedir(`/situar?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}`);
}

/** Descarga el informe (PDF o XLSX) del mismo análisis que se ve en pantalla. */
export async function descargarInforme(tipo: "pdf" | "xlsx", p: PeticionViabilidad): Promise<void> {
  const r = await fetch(BASE + conIdioma(`/informes/${tipo}`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(p),
  });
  if (!r.ok) throw new ErrorApi(r.status, textos().simulador.descargas.error);
  const bruto = /filename="([^"]+)"/.exec(r.headers.get("content-disposition") ?? "")?.[1] ?? `informe.${tipo}`;
  const nombre = bruto.replace(/[^a-zA-Z0-9._-]/g, "_") || `informe.${tipo}`;
  const url = URL.createObjectURL(await r.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
