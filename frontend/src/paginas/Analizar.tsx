import { useCallback, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { descargarInforme, situar, useViabilidad, type PeticionViabilidad } from "../api/cliente";
import type { Analisis, Escenario, NombreEscenario, ResultadoEscenario, Sector } from "../api/tipos";
import { Buscador } from "../componentes/Buscador";
import { Mojon } from "../componentes/Mojon";
import { LeyendaOrigen } from "../componentes/Origen";
import { TablaSupuestos } from "../componentes/Supuestos";
import { useEstadoUrl } from "../estado/url";
import { SelectorSector } from "../componentes/SelectorSector";
import { ResultadoMensual } from "../graficos/ResultadoMensual";
import { VistaComparar } from "./Comparar";
import { VistaRuta } from "./Perfil";
import { Tornado } from "../graficos/Tornado";
import { useT } from "../i18n";
import type { Textos } from "../i18n/es";
import { articuloSector, eur, eurResultado, km, mayuscula, num, pct, rangoMeses } from "../util/formato";

const ESCENARIOS: NombreEscenario[] = ["pesimista", "base", "optimista"];


const SUGERENCIAS: { nombre: string; lat: number; lon: number }[] = [
  { nombre: "Sarria", lat: 42.7781, lon: -7.414 },
  { nombre: "Melide", lat: 42.914, lon: -8.015 },
  { nombre: "Arzúa", lat: 42.9268, lon: -8.1636 },
  { nombre: "O Cebreiro", lat: 42.7079, lon: -7.0433 },
  { nombre: "Tui", lat: 42.047, lon: -8.6445 },
  { nombre: "Ferrol", lat: 43.4837, lon: -8.2366 },
];

function ElegirPunto() {
  const navegar = useNavigate();
  const { p } = useEstadoUrl();
  const [error, setError] = useState<string | null>(null);
  const t = useT().simulador.sinPunto;
  const ir = (tramo: number) => {
    const q = new URLSearchParams(p);
    q.set("tramo", String(tramo));
    navegar(`/analizar?${q}`);
  };
  return (
    <div className="elegir-punto">
      <Buscador soloLugares etiqueta={t.buscar} alElegir={(r) => r.tramo_id != null && ir(r.tramo_id)} />
      <p className="nota">{t.oEmpieza}</p>
      <ul className="sugerencias">
        {SUGERENCIAS.map((s) => (
          <li key={s.nombre}>
            <button type="button" className="boton secundario"
              onClick={() => situar(s.lat, s.lon).then((r) => ir(r.tramo_id), () => setError(t.errorSituar))}>
              {s.nombre}
            </button>
          </li>
        ))}
      </ul>
      {error && <p className="aviso error" role="alert">{error}</p>}
      <p>{t.enMapa(<Link to="/mapa">{t.enMapaEnlace}</Link>)}</p>
    </div>
  );
}

const VISTAS = ["resultado", "ruta", "comparar"] as const;
type Vista = (typeof VISTAS)[number];

/** Pestañas de «Analizar»: lo esencial (el resultado) primero; la ruta y la comparación a un clic. */
function Vistas({ vista }: { vista: Vista }) {
  const { p } = useEstadoUrl();
  const t = useT().analizar;
  const destino = (v: Vista) => {
    const q = new URLSearchParams(p);
    if (v === "resultado") q.delete("vista");
    else q.set("vista", v);
    return `/analizar?${q}`;
  };
  return (
    <nav className="vistas" aria-label={t.vistasAria}>
      {VISTAS.map((v) => (
        <Link key={v} to={destino(v)} aria-current={v === vista ? "page" : undefined}>{t.vistas[v]}</Link>
      ))}
    </nav>
  );
}

/** Ruta, etapa y km a Santiago del punto en su ruta principal. */
function rutaDelPunto(a: Analisis | undefined) {
  const r = a?.tramo.rutas.find((x) => x.en_eje) ?? a?.tramo.rutas[0];
  return { rutaPunto: r?.ruta_id, etapaPunto: r?.etapa?.orden ?? null, kmPunto: r?.km_santiago ?? null };
}

export function Analizar() {
  const { p, tramo, sector, supuestos, escenarios, fijar, fijarSupuesto, limpiarSupuestos } = useEstadoUrl();
  const v = p.get("vista");
  const vista: Vista = v === "ruta" || v === "comparar" ? v : "resultado";
  const peticion = useMemo<PeticionViabilidad | null>(
    () => (tramo == null ? null : { tramo_id: tramo, sector, supuestos, ...(escenarios ? { escenarios } : {}) }),
    [tramo, sector, supuestos, escenarios],
  );
  const consulta = useViabilidad(peticion);
  const tx = useT();
  const t = tx.simulador;
  const alCambiar = useCallback((clave: string, v: number | boolean[] | null) => fijarSupuesto(clave, v), [fijarSupuesto]);
  const cambiarSector = (s: Sector) => {
    // los supuestos de un sector no valen para otro (un bar no tiene plazas): se empieza de cero
    const q: Record<string, string | null> = { sector: s };
    for (const k of p.keys()) if (k.startsWith("s.")) q[k] = null;
    fijar(q);
  };

  const ta = tx.analizar;
  if (tramo == null) {
    return (
      <div className="pagina">
        <header>
          <h1>{ta.h1}</h1>
          <p>{ta.intro}</p>
        </header>
        <Vistas vista={vista} />
        {vista === "resultado" && <ElegirPunto />}
        {vista === "ruta" && <VistaRuta />}
        {vista === "comparar" && <VistaComparar tramoBase={null} />}
      </div>
    );
  }
  const a = consulta.data;
  const cambiados = Object.keys(supuestos).length + (escenarios ? 1 : 0);

  return (
    <div className="pagina simulador">
      <h1 className="visualmente-oculto">{t.h1(a?.tramo.lugar)}</h1>
      <header className="sim-cabecera">
        {a ? <Punto a={a} /> : <div className="mojon-hueco" />}
        <div className="sim-controles">
          <SelectorSector sector={sector} alCambiar={cambiarSector} />
          <Buscador soloLugares etiqueta={t.cambiarPunto} />
        </div>
      </header>

      {consulta.isError && (
        <p className="aviso error" role="alert">
          {consulta.error.message} {cambiados > 0 && <button type="button" className="boton-texto" onClick={limpiarSupuestos}>{t.quitarCambios}</button>}
        </p>
      )}
      <Vistas vista={vista} />
      {!a && consulta.isLoading && <p className="cargando">{tx.comun.calculando}</p>}

      {a && vista === "ruta" && <VistaRuta {...rutaDelPunto(a)} />}
      {vista === "comparar" && <VistaComparar tramoBase={tramo} base={a} />}

      {a && vista === "resultado" && (
        <div className={consulta.isFetching ? "sim-cuerpo actualizando" : "sim-cuerpo"} aria-busy={consulta.isFetching}>
          <Veredicto a={a} />

          <div className="sim-columnas">
            <section aria-labelledby="sup-t" className="sim-supuestos">
              <div className="titulo-con-accion">
                <h2 id="sup-t">{t.supuestosH2}</h2>
                {cambiados > 0 && (
                  <button type="button" className="boton-texto" onClick={limpiarSupuestos}>{t.volverTodos}</button>
                )}
              </div>
              <details className="leyenda-detalles">
                <summary>{tx.origen.leyenda}</summary>
                <LeyendaOrigen />
              </details>
              <TablaSupuestos supuestos={a.supuestos} alCambiar={alCambiar} />
            </section>

            <div className="sim-resultados">
              <section aria-labelledby="esc-t">
                <h2 id="esc-t">{t.escenariosH2}</h2>
                <TablaEscenarios a={a} />
                <EditorEscenarios actuales={a.escenarios} alCambiar={(n, e) => fijar({ [`e.${n}`]: `${e.demanda},${e.ticket},${e.costes}` }, { reemplazar: true })} />
              </section>
              <section aria-labelledby="mes-t" className="bloque">
                <h2 id="mes-t">{t.anioTipoH2}</h2>
                <ResultadoMensual resultado={a.resultados.base.resultado_mes} ventas={a.resultados.base.ventas_mes}
                  abiertos={(a.supuestos.find((s) => s.clave === "meses_abiertos")?.valor as boolean[]) ?? Array(12).fill(true)} />
              </section>
              <p className="aviso aviso-legal"><strong>{a.aviso_legal}</strong></p>
              {a.avisos.length > 0 && (
                <Plegable id="av-t" titulo={t.plegado.avisos(a.avisos.length)}>
                  <ul className="avisos">
                    {a.avisos.map((av) => <li key={av}>{av}</li>)}
                  </ul>
                </Plegable>
              )}
              <Plegable id="sen-t" titulo={t.plegado.sensibilidad}>
                <Tornado sensibilidad={a.sensibilidad} base={a.resultados.base.resultado} ventas={a.resultados.base.ventas} />
              </Plegable>
              <Contexto a={a} />
              {peticion && <Descargas peticion={peticion} />}
              <p>
                <Link to={`/analizar?${(() => { const q = new URLSearchParams(p); q.set("vista", "comparar"); return q; })()}`}>
                  {t.compararCon}
                </Link>
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** Sección plegada: el título queda a la vista y el contenido a un clic. */
function Plegable({ id, titulo, clase, children }: { id: string; titulo: string; clase?: string; children: ReactNode }) {
  return (
    <details className={`bloque plegable${clase ? ` ${clase}` : ""}`}>
      <summary><h2 id={id}>{titulo}</h2></summary>
      {children}
    </details>
  );
}

function Punto({ a }: { a: Analisis }) {
  const r = a.tramo.rutas[0];
  const tx = useT();
  return (
    <div className="punto">
      <Mojon kmSantiago={r?.km_santiago ?? null} ruta={r?.nombre} lugar={a.tramo.lugar ?? tx.comun.puntoDelCamino} />
      <div className="punto-datos">
        <p>
          {a.tramo.municipio_ine ? <Link to={`/municipio/${a.tramo.municipio_ine}`}>{a.tramo.municipio}</Link> : a.tramo.municipio}
          {a.tramo.provincia && `, ${a.tramo.provincia}`}
        </p>
        {a.tramo.rutas.length > 1 && (
          <p className="nota">{tx.simulador.punto.tambien(a.tramo.rutas.slice(1).map((x) => `${x.nombre} (km ${km(x.km_santiago)})`).join(", "))}</p>
        )}
        {r?.etapa && <p className="nota">{tx.comun.etapa(r.etapa.orden, r.etapa.inicio, r.etapa.fin)}</p>}
        {!a.tramo.flujo_asignado && (
          <p className="aviso">{tx.simulador.punto.variante}</p>
        )}
        <p className="nota"><Link to={`/mapa?tramo=${a.tramo.tramo_id}&sector=${a.sector}`}>{tx.comun.verEnMapa}</Link></p>
      </div>
    </div>
  );
}

/** Un resultado menor que el 2 % de las ventas es equilibrio: dar «−22 €» sería una precisión falsa. */
function textoBase(r: ResultadoEscenario, v: Textos["simulador"]["veredicto"]): string {
  if (Math.abs(r.resultado) < 0.02 * r.ventas) return v.enEquilibrio;
  return r.resultado >= 0 ? v.gana1(eur(r.resultado)) : v.pierde1(eur(-r.resultado));
}

function Veredicto({ a }: { a: Analisis }) {
  const [bajo, alto] = a.rango_resultado;
  const base = a.resultados.base;
  const signo = bajo >= 0 ? "gana" : alto < 0 ? "pierde" : "mixto";
  const quien = mayuscula(articuloSector(a.sector));
  const [recA, recB] = a.rango_recuperacion_meses;
  const v = useT().simulador.veredicto;
  return (
    <section className={`veredicto ${signo}`} aria-labelledby="ver-t">
      <h2 id="ver-t" className="visualmente-oculto">{v.h2}</h2>
      <p className="veredicto-frase" aria-live="polite">
        {signo === "gana" && v.gana(quien, eur(bajo), eur(alto))}
        {signo === "pierde" && v.pierde(quien, eur(-alto), eur(-bajo))}
        {signo === "mixto" && v.mixto(quien, eur(-bajo), eur(alto))}
      </p>
      <p className="veredicto-sub">
        {v.sub(textoBase(base, v), eur(base.ventas))}
      </p>
      <dl className="veredicto-cifras">
        <div>
          <dt>{v.recuperar}</dt>
          <dd>{recA == null && recB == null ? v.noRecupera : rangoMeses(recA, recB)}</dd>
        </div>
        <div>
          <dt>{v.equilibrio}</dt>
          <dd>
            {a.sector === "albergue"
              ? base.equilibrio_ocupacion == null ? "—"
                : base.equilibrio_ocupacion > 1 ? v.noLleno
                : v.ocupacion(pct(base.equilibrio_ocupacion))
              : base.equilibrio_unidades_dia == null ? "—" : v.clientes(num(base.equilibrio_unidades_dia), num(base.unidades_dia_abierto))}
          </dd>
        </div>
        <div>
          <dt>{v.competidores}</dt>
          <dd>{num(a.competencia.a_1km)}{a.sector === "albergue" ? v.plazas1km(num(a.competencia.plazas_albergue_1km)) : ""}</dd>
        </div>
      </dl>
    </section>
  );
}

type Fila = { clave: keyof Textos["simulador"]["tabla"]; f: (r: ResultadoEscenario) => string };
const FILAS: Fila[] = [
  { clave: "ventas", f: (r) => eur(r.ventas) },
  { clave: "variables", f: (r) => eur(r.costes_variables) },
  { clave: "personal", f: (r) => eur(r.costes_personal) },
  { clave: "fijos", f: (r) => eur(r.costes_fijos) },
  { clave: "resultado", f: (r) => eurResultado(r.resultado, r.ventas) },
  { clave: "margen", f: (r) => (r.margen == null ? "—" : pct(r.margen)) },
  { clave: "recuperacion", f: (r) => rangoMeses(r.meses_recuperacion, r.meses_recuperacion) },
];

function TablaEscenarios({ a }: { a: Analisis }) {
  const tx = useT();
  const t = tx.simulador.tabla;
  return (
    <div className="tabla-scroll">
      <table className="tabla-esc">
        <caption className="visualmente-oculto">{t.caption}</caption>
        <thead>
          <tr>
            <th scope="col"><span className="visualmente-oculto">{t.concepto}</span></th>
            {ESCENARIOS.map((n) => <th key={n} scope="col" className="n">{tx.escenarios[n]}</th>)}
          </tr>
        </thead>
        <tbody>
          <tr className="fila-mult">
            <th scope="row">{t.multiplicadores}</th>
            {ESCENARIOS.map((n) => {
              const e = a.escenarios[n];
              return <td key={n} className="n">×{e.demanda} / ×{e.ticket} / ×{e.costes}</td>;
            })}
          </tr>
          {FILAS.map((fila) => (
            <tr key={fila.clave} className={fila.clave === "resultado" ? "fila-total" : undefined}>
              <th scope="row">{t[fila.clave]}</th>
              {ESCENARIOS.map((n) => <td key={n} className="n">{fila.f(a.resultados[n])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function EditorEscenarios({ actuales, alCambiar }: { actuales: Analisis["escenarios"]; alCambiar: (n: NombreEscenario, e: Escenario) => void }) {
  const tx = useT();
  const t = tx.simulador.editor;
  return (
    <details className="editor-esc">
      <summary>{t.summary}</summary>
      <p className="nota">{t.nota}</p>
      <div className="editor-esc-rejilla">
        {(["pesimista", "optimista"] as NombreEscenario[]).map((n) => (
          <fieldset key={n}>
            <legend>{tx.escenarios[n]}</legend>
            {(["demanda", "ticket", "costes"] as (keyof Escenario)[]).map((k) => (
              <label key={k} className="campo">
                {k === "ticket" ? t.precio : k === "demanda" ? t.demanda : t.costes} (×)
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
  const t = useT().simulador.contexto;
  const tPleg = useT().simulador.plegado;
  if (!("cnae" in ref)) return null;
  return (
    <Plegable id="ctx-t" titulo={tPleg.contexto}>
      <p>
        {t.texto({
          cnae: ref.cnae, periodo: ref.periodo, ebe: pct(ref.margen_ebe, 1), personal: pct(ref.personal_pct, 1),
          compras: pct(ref.compras_pct), margen: base.margen == null ? null : pct(base.margen, 1),
        })}
      </p>
      <p className="nota">{t.nota}</p>
    </Plegable>
  );
}

function Descargas({ peticion }: { peticion: PeticionViabilidad }) {
  const [estado, setEstado] = useState<string | null>(null);
  const t = useT().simulador.descargas;
  const tp = useT().simulador.plegado;
  const bajar = async (tipo: "pdf" | "xlsx") => {
    setEstado(t.preparando(tipo.toUpperCase()));
    try {
      await descargarInforme(tipo, peticion);
      setEstado(t.descargado(tipo.toUpperCase()));
    } catch (e) {
      setEstado(e instanceof Error ? e.message : t.error);
    }
  };
  return (
    <Plegable id="desc-t" titulo={tp.descargas} clase="descargas">
      <p>{t.texto}</p>
      <div className="acciones">
        <button type="button" className="boton" onClick={() => bajar("pdf")}>{t.pdf}</button>
        <button type="button" className="boton secundario" onClick={() => bajar("xlsx")}>{t.xlsx}</button>
      </div>
      <p className="nota" role="status" aria-live="polite">{estado}</p>
      <p className="nota">{t.nota}</p>
    </Plegable>
  );
}
