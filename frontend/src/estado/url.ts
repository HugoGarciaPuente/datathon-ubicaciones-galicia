// Estado en la URL: cualquier análisis se puede compartir con el enlace.
//   ?tramo=1955&sector=bar&capa=demanda&ruta=frances
//   &s.ticket_medio=7&s.meses_abiertos=001111111100   (supuestos cambiados por el usuario)
//   &e.pesimista=0.75,0.95,1.1                          (escenarios cambiados)
import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import type { Escenario, NombreEscenario, Sector } from "../api/tipos";

export const SECTORES: Sector[] = ["albergue", "bar", "restaurante", "tienda"];
export const CAPAS = ["demanda", "competencia", "saturacion", "indice"] as const;
export type Capa = (typeof CAPAS)[number];

/** Supuestos que dependen del punto: no se llevan de un punto a otro (igual que en la API). */
export const SUPUESTOS_DEL_PUNTO = ["peregrinos_anuales", "captura_pct", "precio_alquiler_m2", "precio_compra_m2"];

/** Los cambios del usuario (`s.*` y `e.*`) que valen para cualquier punto, para llevarlos a otra pantalla. */
export function cambiosComunes(p: URLSearchParams): URLSearchParams {
  const q = new URLSearchParams();
  for (const [k, v] of p) {
    if (k.startsWith("e.") || (k.startsWith("s.") && !SUPUESTOS_DEL_PUNTO.includes(k.slice(2)))) q.set(k, v);
  }
  return q;
}

const CLAVES_PROHIBIDAS = new Set(["__proto__", "constructor", "prototype"]);

export function leerSupuestos(p: URLSearchParams): Record<string, number | boolean[]> {
  const out: Record<string, number | boolean[]> = Object.create(null);
  for (const [k, v] of p) {
    if (!k.startsWith("s.")) continue;
    const clave = k.slice(2);
    if (CLAVES_PROHIBIDAS.has(clave) || !/^[a-z][a-z0-9_]{1,39}$/.test(clave)) continue;
    if (clave === "meses_abiertos") {
      if (/^[01]{12}$/.test(v)) out[clave] = [...v].map((c) => c === "1");
    } else {
      const n = Number(v);
      if (v !== "" && Number.isFinite(n)) out[clave] = n;
    }
  }
  return out;
}

export function escribirSupuesto(p: URLSearchParams, clave: string, valor: number | boolean[] | null): URLSearchParams {
  const q = new URLSearchParams(p);
  if (valor == null) q.delete(`s.${clave}`);
  else q.set(`s.${clave}`, Array.isArray(valor) ? valor.map((b) => (b ? "1" : "0")).join("") : String(valor));
  return q;
}

const NOMBRES: NombreEscenario[] = ["pesimista", "base", "optimista"];

export function leerEscenarios(p: URLSearchParams): Record<NombreEscenario, Escenario> | undefined {
  const out: Partial<Record<NombreEscenario, Escenario>> = {};
  let alguno = false;
  for (const n of NOMBRES) {
    const v = p.get(`e.${n}`);
    const partes = v?.split(",").map(Number);
    if (partes && partes.length === 3 && partes.every((x) => Number.isFinite(x) && x >= 0.1 && x <= 5)) {
      out[n] = { demanda: partes[0]!, ticket: partes[1]!, costes: partes[2]! };
      alguno = true;
    }
  }
  if (!alguno) return undefined;
  const defecto: Record<NombreEscenario, Escenario> = {
    pesimista: { demanda: 0.75, ticket: 0.95, costes: 1.1 },
    base: { demanda: 1, ticket: 1, costes: 1 },
    optimista: { demanda: 1.2, ticket: 1.05, costes: 0.95 },
  };
  return { ...defecto, ...out } as Record<NombreEscenario, Escenario>;
}

export function useEstadoUrl() {
  const [p, setP] = useSearchParams();
  const tramoTxt = p.get("tramo");
  const tramo = tramoTxt != null && /^\d{1,6}$/.test(tramoTxt) ? Number(tramoTxt) : null;
  const sectorTxt = p.get("sector");
  const sector: Sector = SECTORES.includes(sectorTxt as Sector) ? (sectorTxt as Sector) : "bar";
  const capaTxt = p.get("capa");
  const capa: Capa = CAPAS.includes(capaTxt as Capa) ? (capaTxt as Capa) : "demanda";
  const ruta = p.get("ruta") && /^[a-z-]{2,30}$/.test(p.get("ruta")!) ? p.get("ruta")! : null;
  const supuestos = useMemo(() => leerSupuestos(p), [p]);
  const escenarios = useMemo(() => leerEscenarios(p), [p]);

  const fijar = useCallback(
    (cambios: Record<string, string | number | null>, opciones?: { reemplazar?: boolean }) => {
      setP(
        (prev) => {
          const q = new URLSearchParams(prev);
          for (const [k, v] of Object.entries(cambios)) {
            if (v == null) q.delete(k);
            else q.set(k, String(v));
          }
          return q;
        },
        { replace: opciones?.reemplazar ?? false },
      );
    },
    [setP],
  );

  const fijarSupuesto = useCallback(
    (clave: string, valor: number | boolean[] | null) => setP((prev) => escribirSupuesto(prev, clave, valor), { replace: true }),
    [setP],
  );

  const limpiarSupuestos = useCallback(
    () =>
      setP(
        (prev) => {
          const q = new URLSearchParams();
          for (const [k, v] of prev) if (!k.startsWith("s.") && !k.startsWith("e.")) q.set(k, v);
          return q;
        },
        { replace: false },
      ),
    [setP],
  );

  return { p, tramo, sector, capa, ruta, supuestos, escenarios, fijar, fijarSupuesto, limpiarSupuestos };
}
