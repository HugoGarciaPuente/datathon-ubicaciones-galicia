import { useCallback, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { descargarInforme, situar, useViabilidad, type PeticionViabilidad } from "../api/cliente";
import type { Analisis, Escenario, NombreEscenario, ResultadoEscenario, Sector } from "../api/tipos";
import { Buscador } from "../componentes/Buscador";
import { Mojon } from "../componentes/Mojon";
import { LeyendaOrigen } from "../componentes/Origen";
import { TablaSupuestos } from "../componentes/Supuestos";
import { cambiosComunes, SECTORES, useEstadoUrl } from "../estado/url";
import { ResultadoMensual } from "../graficos/ResultadoMensual";
import { Tornado } from "../graficos/Tornado";
import { ARTICULO_SECTOR, eur, eurResultado, km, NOMBRE_SECTOR, num, pct, rangoMeses } from "../util/formato";

const ESCENARIOS: NombreEscenario[] = ["pesimista", "base", "optimista"];
const NOMBRE_ESC: Record<NombreEscenario, string> = { pesimista: "Pesimista", base: "Base", optimista: "Optimista" };

export function SelectorSector({ sector, alCambiar }: { sector: Sector; alCambiar: (s: Sector) => void }) {
  return (
    <div className="segmentado" role="group" aria-label="Tipo de negocio">
      {SECTORES.map((s) => (
        <button key={s} type="button" aria-pressed={s === sector} onClick={() => alCambiar(s)}>
          {NOMBRE_SECTOR[s]}
        </button>
      ))}
    </div>
  );
}

const SUGERENCIAS: { nombre: string; lat: number; lon: number }[] = [
  { nombre: "Sarria", lat: 42.7781, lon: -7.414 },
  { nombre: "Melide", lat: 42.914, lon: -8.015 },
  { nombre: "Arzúa", lat: 42.9268, lon: -8.1636 },
  { nombre: "O Cebreiro", lat: 42.7079, lon: -7.0433 },
  { nombre: "Tui", lat: 42.047, lon: -8.6445 },
  { nombre: "Ferrol", lat: 43.4837, lon: -8.2366 },
];

function SinPunto() {
  const navegar = useNavigate();
  const { p } = useEstadoUrl();
  const [error, setError] = useState<string | null>(null);
  const ir = (tramo: number) => {
    const q = new URLSearchParams(p);
    q.set("tramo", String(tramo));
    navegar(`/simulador?${q}`);
  };
  return (
    <div className="pagina">
      <header>
        <h1>¿Es viable abrir aquí?</h1>
        <p>
          Elige un punto del Camino y un tipo de negocio. Verás un rango de resultados con tres escenarios, de dónde sale cada
          cifra y qué supuesto conviene afinar primero.
        </p>
      </header>
      <div className="elegir-punto">
        <Buscador soloLugares etiqueta="Busca un lugar del Camino" alElegir={(r) => r.tramo_id != null && ir(r.tramo_id)} />
        <p className="nota">O empieza por uno de estos:</p>
        <ul className="sugerencias">
          {SUGERENCIAS.map((s) => (
            <li key={s.nombre}>
              <button type="button" className="boton secundario"
                onClick={() => situar(s.lat, s.lon).then((r) => ir(r.tramo_id), () => setError("No se ha podido situar ese lugar."))}>
                {s.nombre}
              </button>
            </li>
          ))}
        </ul>
        {error && <p className="aviso error" role="alert">{error}</p>}
        <p>También puedes <Link to="/">elegirlo en el mapa</Link>.</p>
      </div>
    </div>
  );
}

export function Simulador() {
  const { p, tramo, sector, supuestos, escenarios, fijar, fijarSupuesto, limpiarSupuestos } = useEstadoUrl();
  const peticion = useMemo<PeticionViabilidad | null>(
    () => (tramo == null ? null : { tramo_id: tramo, sector, supuestos, ...(escenarios ? { escenarios } : {}) }),
    [tramo, sector, supuestos, escenarios],
  );
  const consulta = useViabilidad(peticion);
  const alCambiar = useCallback((clave: string, v: number | boolean[] | null) => fijarSupuesto(clave, v), [fijarSupuesto]);
  const cambiarSector = (s: Sector) => {
    // los supuestos de un sector no valen para otro (un bar no tiene plazas): se empieza de cero
    const q: Record<string, string | null> = { sector: s };
    for (const k of p.keys()) if (k.startsWith("s.")) q[k] = null;
    fijar(q);
  };

  if (tramo == null) return <SinPunto />;
  const a = consulta.data;
  const cambiados = Object.keys(supuestos).length + (escenarios ? 1 : 0);

  return (
    <div className="pagina simulador">
      <h1 className="visualmente-oculto">Simulador de viabilidad{a?.tramo.lugar ? `: ${a.tramo.lugar}` : ""}</h1>
      <header className="sim-cabecera">
        {a ? <Punto a={a} /> : <div className="mojon-hueco" />}
        <div className="sim-controles">
          <SelectorSector sector={sector} alCambiar={cambiarSector} />
          <Buscador soloLugares etiqueta="Cambiar de punto" />
        </div>
      </header>

      {consulta.isError && (
        <p className="aviso error" role="alert">
          {consulta.error.message} {cambiados > 0 && <button type="button" className="boton-texto" onClick={limpiarSupuestos}>Quitar mis cambios</button>}
        </p>
      )}
      {!a && consulta.isLoading && <p className="cargando">Calculando…</p>}

      {a && (
        <div className={consulta.isFetching ? "sim-cuerpo actualizando" : "sim-cuerpo"} aria-busy={consulta.isFetching}>
          <Veredicto a={a} />

          <div className="sim-columnas">
            <section aria-labelledby="sup-t" className="sim-supuestos">
              <div className="titulo-con-accion">
                <h2 id="sup-t">Supuestos</h2>
                {cambiados > 0 && (
                  <button type="button" className="boton-texto" onClick={limpiarSupuestos}>Volver a todos los valores de partida</button>
                )}
              </div>
              <details className="leyenda-detalles">
                <summary>Qué significa cada etiqueta</summary>
                <LeyendaOrigen />
              </details>
              <TablaSupuestos supuestos={a.supuestos} alCambiar={alCambiar} />
            </section>

            <div className="sim-resultados">
              <section aria-labelledby="esc-t">
                <h2 id="esc-t">Tres escenarios</h2>
                <TablaEscenarios a={a} />
                <EditorEscenarios actuales={a.escenarios} alCambiar={(n, e) => fijar({ [`e.${n}`]: `${e.demanda},${e.ticket},${e.costes}` }, { reemplazar: true })} />
              </section>
              <section aria-labelledby="mes-t" className="bloque">
                <h2 id="mes-t">El año tipo</h2>
                <ResultadoMensual resultado={a.resultados.base.resultado_mes} ventas={a.resultados.base.ventas_mes}
                  abiertos={(a.supuestos.find((s) => s.clave === "meses_abiertos")?.valor as boolean[]) ?? Array(12).fill(true)} />
              </section>
              <section aria-labelledby="sen-t" className="bloque">
                <h2 id="sen-t">Sensibilidad</h2>
                <Tornado sensibilidad={a.sensibilidad} base={a.resultados.base.resultado} ventas={a.resultados.base.ventas} />
              </section>
              <Contexto a={a} />
              <section aria-labelledby="av-t" className="bloque">
                <h2 id="av-t">Ten en cuenta</h2>
                <ul className="avisos">
                  {a.avisos.map((t) => <li key={t}>{t}</li>)}
                </ul>
                <p className="aviso"><strong>{a.aviso_legal}</strong></p>
              </section>
              {peticion && <Descargas peticion={peticion} />}
              <p>
                <Link to={`/comparar?t=${a.tramo.tramo_id}&sector=${a.sector}${cambiosComunes(p).size ? `&${cambiosComunes(p)}` : ""}`}>
                  Comparar con otros puntos usando estos supuestos
                </Link>
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Punto({ a }: { a: Analisis }) {
  const r = a.tramo.rutas[0];
  return (
    <div className="punto">
      <Mojon kmSantiago={r?.km_santiago ?? null} ruta={r?.nombre} lugar={a.tramo.lugar ?? "Punto del Camino"} />
      <div className="punto-datos">
        <p>
          {a.tramo.municipio_ine ? <Link to={`/municipio/${a.tramo.municipio_ine}`}>{a.tramo.municipio}</Link> : a.tramo.municipio}
          {a.tramo.provincia && `, ${a.tramo.provincia}`}
        </p>
        {a.tramo.rutas.length > 1 && (
          <p className="nota">También en: {a.tramo.rutas.slice(1).map((x) => `${x.nombre} (km ${km(x.km_santiago)})`).join(", ")}</p>
        )}
        {r?.etapa && <p className="nota">Etapa {r.etapa.orden}: {r.etapa.inicio} a {r.etapa.fin}</p>}
        {!a.tramo.flujo_asignado && (
          <p className="aviso">Este punto está en una variante sin flujo oficial asignado: la demanda de peregrinos es cero salvo que la cambies.</p>
        )}
        <p className="nota"><Link to={`/?tramo=${a.tramo.tramo_id}&sector=${a.sector}`}>Ver en el mapa</Link></p>
      </div>
    </div>
  );
}

/** Un resultado menor que el 2 % de las ventas es equilibrio: dar «−22 €» sería una precisión falsa. */
function textoBase(r: ResultadoEscenario): string {
  if (Math.abs(r.resultado) < 0.02 * r.ventas) return "queda prácticamente en equilibrio";
  return r.resultado >= 0 ? `gana ${eur(r.resultado)}` : `pierde ${eur(-r.resultado)}`;
}

function Veredicto({ a }: { a: Analisis }) {
  const [bajo, alto] = a.rango_resultado;
  const base = a.resultados.base;
  const signo = bajo >= 0 ? "gana" : alto < 0 ? "pierde" : "mixto";
  const quien = ARTICULO_SECTOR[a.sector]?.replace(/^./, (c) => c.toUpperCase());
  const [recA, recB] = a.rango_recuperacion_meses;
  return (
    <section className={`veredicto ${signo}`} aria-labelledby="ver-t">
      <h2 id="ver-t" className="visualmente-oculto">Resultado</h2>
      <p className="veredicto-frase" aria-live="polite">
        {signo === "gana" && <>{quien} aquí ganaría entre <strong>{eur(bajo)}</strong> y <strong>{eur(alto)}</strong> al año</>}
        {signo === "pierde" && <>{quien} aquí perdería entre <strong>{eur(-alto)}</strong> y <strong>{eur(-bajo)}</strong> al año</>}
        {signo === "mixto" && <>{quien} aquí iría de perder <strong>{eur(-bajo)}</strong> a ganar <strong>{eur(alto)}</strong> al año</>}
      </p>
      <p className="veredicto-sub">
        Antes de impuestos, del escenario pesimista al optimista. En el base, {textoBase(base)} con unas ventas de {eur(base.ventas)}.
      </p>
      <dl className="veredicto-cifras">
        <div>
          <dt>Recuperar la inversión</dt>
          <dd>{recA == null && recB == null ? "No se recupera en ningún escenario" : rangoMeses(recA, recB)}</dd>
        </div>
        <div>
          <dt>Punto de equilibrio</dt>
          <dd>
            {a.sector === "albergue"
              ? base.equilibrio_ocupacion == null ? "—"
                : base.equilibrio_ocupacion > 1 ? "No se alcanza ni con el albergue lleno"
                : `${pct(base.equilibrio_ocupacion)} de ocupación los meses abiertos`
              : base.equilibrio_unidades_dia == null ? "—" : `${num(base.equilibrio_unidades_dia)} clientes al día (con tus supuestos, ${num(base.unidades_dia_abierto)})`}
          </dd>
        </div>
        <div>
          <dt>Competidores a 300 m</dt>
          <dd>{num(a.competencia.a_300m)}{a.sector === "albergue" ? `, ${num(a.competencia.plazas_albergue_1km)} plazas de albergue a 1 km` : ""}</dd>
        </div>
      </dl>
    </section>
  );
}

const FILAS: { etiqueta: string; f: (r: ResultadoEscenario, a: Analisis) => string }[] = [
  { etiqueta: "Ventas", f: (r) => eur(r.ventas) },
  { etiqueta: "Costes variables", f: (r) => eur(r.costes_variables) },
  { etiqueta: "Personal", f: (r) => eur(r.costes_personal) },
  { etiqueta: "Alquiler y otros fijos", f: (r) => eur(r.costes_fijos) },
  { etiqueta: "Resultado", f: (r) => eurResultado(r.resultado, r.ventas) },
  { etiqueta: "Margen sobre ventas", f: (r) => (r.margen == null ? "—" : pct(r.margen)) },
  { etiqueta: "Recuperación", f: (r) => rangoMeses(r.meses_recuperacion, r.meses_recuperacion) },
];

function TablaEscenarios({ a }: { a: Analisis }) {
  return (
    <div className="tabla-scroll">
      <table className="tabla-esc">
        <caption className="visualmente-oculto">Resultados por escenario</caption>
        <thead>
          <tr>
            <th scope="col"><span className="visualmente-oculto">Concepto</span></th>
            {ESCENARIOS.map((n) => <th key={n} scope="col" className="n">{NOMBRE_ESC[n]}</th>)}
          </tr>
        </thead>
        <tbody>
          <tr className="fila-mult">
            <th scope="row">Demanda, precio y costes</th>
            {ESCENARIOS.map((n) => {
              const e = a.escenarios[n];
              return <td key={n} className="n">×{e.demanda} / ×{e.ticket} / ×{e.costes}</td>;
            })}
          </tr>
          {FILAS.map((fila) => (
            <tr key={fila.etiqueta} className={fila.etiqueta === "Resultado" ? "fila-total" : undefined}>
              <th scope="row">{fila.etiqueta}</th>
              {ESCENARIOS.map((n) => <td key={n} className="n">{fila.f(a.resultados[n], a)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function EditorEscenarios({ actuales, alCambiar }: { actuales: Analisis["escenarios"]; alCambiar: (n: NombreEscenario, e: Escenario) => void }) {
  return (
    <details className="editor-esc">
      <summary>Cambiar los multiplicadores de los escenarios</summary>
      <p className="nota">Cada escenario multiplica la demanda, el precio y los costes del caso base. Valores entre 0,1 y 5.</p>
      <div className="editor-esc-rejilla">
        {(["pesimista", "optimista"] as NombreEscenario[]).map((n) => (
          <fieldset key={n}>
            <legend>{NOMBRE_ESC[n]}</legend>
            {(["demanda", "ticket", "costes"] as (keyof Escenario)[]).map((k) => (
              <label key={k} className="campo">
                {k === "ticket" ? "Precio" : k === "demanda" ? "Demanda" : "Costes"} (×)
                <input type="number" step="0.05" min="0.1" max="5" defaultValue={actuales[n][k]}
                  onBlur={(ev) => {
                    const v = Number(ev.target.value);
                    if (Number.isFinite(v) && v >= 0.1 && v <= 5 && v !== actuales[n][k]) alCambiar(n, { ...actuales[n], [k]: v });
                  }} />
              </label>
            ))}
          </fieldset>
        ))}
      </div>
    </details>
  );
}

function Contexto({ a }: { a: Analisis }) {
  const ref = a.referencia_sector;
  const base = a.resultados.base;
  if (!("cnae" in ref)) return null;
  return (
    <section aria-labelledby="ctx-t" className="bloque">
      <h2 id="ctx-t">Comparado con el sector</h2>
      <p>
        Las empresas españolas del sector (CNAE {ref.cnae}) tuvieron en {ref.periodo} un margen bruto de explotación del{" "}
        <strong>{pct(ref.margen_ebe, 1)}</strong> de sus ventas; el personal se llevó el {pct(ref.personal_pct, 1)} y las compras el{" "}
        {pct(ref.compras_pct)}. {base.margen != null && <>Tu escenario base da un margen del <strong>{pct(base.margen, 1)}</strong>.</>}
      </p>
      <p className="nota">Dato oficial: INE, Estadística Estructural de Empresas del sector servicios. Es la media nacional de empresas de todo tamaño, no un objetivo.</p>
    </section>
  );
}

function Descargas({ peticion }: { peticion: PeticionViabilidad }) {
  const [estado, setEstado] = useState<string | null>(null);
  const bajar = async (tipo: "pdf" | "xlsx") => {
    setEstado(`Preparando el ${tipo.toUpperCase()}…`);
    try {
      await descargarInforme(tipo, peticion);
      setEstado(`Informe ${tipo.toUpperCase()} descargado.`);
    } catch (e) {
      setEstado(e instanceof Error ? e.message : "No se ha podido generar el informe.");
    }
  };
  return (
    <section aria-labelledby="desc-t" className="bloque descargas">
      <h2 id="desc-t">Llévatelo</h2>
      <p>El informe recoge este mismo análisis con tus cambios, los supuestos con su origen y las fuentes.</p>
      <div className="acciones">
        <button type="button" className="boton" onClick={() => bajar("pdf")}>Descargar informe PDF</button>
        <button type="button" className="boton secundario" onClick={() => bajar("xlsx")}>Descargar hoja de cálculo (XLSX)</button>
      </div>
      <p className="nota" role="status" aria-live="polite">{estado}</p>
      <p className="nota">La hoja de cálculo trae fórmulas vivas: cambia los supuestos en ella y recalcula el año tipo.</p>
    </section>
  );
}
