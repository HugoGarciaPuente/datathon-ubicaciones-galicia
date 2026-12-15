import { useCallback, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { descargarInforme, situar, useViabilidad, type PeticionViabilidad } from "../api/cliente";
import type { Analisis, Escenario, NombreEscenario, ResultadoEscenario, Sector } from "../api/tipos";
import { Buscador } from "../componentes/Buscador";
import { Mojon } from "../componentes/Mojon";
import { LeyendaOrigen } from "../componentes/Origen";
import { SupuestoAsignado } from "../componentes/SupuestoAsignado";
import { TablaSupuestos } from "../componentes/Supuestos";
import { useEstadoUrl } from "../estado/url";
import { SelectorSector } from "../componentes/SelectorSector";
import { ResultadoMensual } from "../graficos/ResultadoMensual";
import { VistaComparar } from "./Comparar";
import { VistaRuta } from "./Perfil";
import { Tornado } from "../graficos/Tornado";
import { useT } from "../i18n";
import { idioma } from "../i18n/estado";
import type { Textos } from "../i18n/es";
import { articuloSector, dec, eur, eurResultado, km, mayuscula, meses, num, pct, rangoMeses } from "../util/formato";

const ESCENARIOS: NombreEscenario[] = ["pesimista", "base", "optimista"];
const TODOS_ABIERTOS: boolean[] = Array(12).fill(true);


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
        {a ? <Punto a={a} /> : <div className="mojon-hueco" aria-hidden="true" />}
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
          <Recomendacion a={a} alAplicar={(cambios) => {
            const q: Record<string, string | null> = {};
            for (const [k, val] of Object.entries(cambios)) {
              q[`s.${k}`] = Array.isArray(val) ? val.map((b) => (b ? "1" : "0")).join("") : String(val);
            }
            fijar(q);
          }} />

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
                  abiertos={(a.supuestos.find((s) => s.clave === "meses_abiertos")?.valor as boolean[]) ?? TODOS_ABIERTOS} />
              </section>
              <FactoresLocales a={a} />
              <LugaresParecidos a={a} search={p} />
              <p className="aviso aviso-legal"><strong>{a.aviso_legal}</strong></p>
              {a.avisos.length > 0 && (
                <Plegable id="av-t" titulo={t.plegado.avisos(a.avisos.length)}>
                  <ul className="avisos">
                    {a.avisos.map((av) => <li key={av}>{av}</li>)}
                  </ul>
                </Plegable>
              )}
              <Plegable id="sen-t" titulo={t.plegado.sensibilidad}>
                <SensibilidadGlobalResumen a={a} />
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

/** Sección plegada: el título queda a la vista y el contenido se monta al abrir por primera vez. */
function Plegable({ id, titulo, clase, children }: { id: string; titulo: string; clase?: string; children: ReactNode }) {
  const [montado, setMontado] = useState(false);
  return (
    <details
      className={`bloque plegable${clase ? ` ${clase}` : ""}`}
      onToggle={(e) => {
        if (e.currentTarget.open && !montado) setMontado(true);
      }}
    >
      <summary><h2 id={id}>{titulo}</h2></summary>
      {montado && children}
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
        <p className="punto-cabeza-meta">
          <span>
            {a.tramo.municipio_ine ? <Link to={`/municipio/${a.tramo.municipio_ine}`}>{a.tramo.municipio}</Link> : a.tramo.municipio}
            {a.tramo.provincia && `, ${a.tramo.provincia}`}
          </span>
          {a.tramo.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
        </p>
        {!a.tramo.es_fin_etapa && a.tramo.dist_fin_etapa_km != null && (
          <p className="nota">{tx.simulador.punto.aKmFinEtapa(km(a.tramo.dist_fin_etapa_km))}</p>
        )}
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
  const prob = a.probabilistico;
  const signo = prob
    ? (prob.probabilidad_rentable >= 0.7 ? "gana" : prob.probabilidad_rentable <= 0.3 ? "pierde" : "mixto")
    : (bajo >= 0 ? "gana" : alto < 0 ? "pierde" : "mixto");
  const quien = mayuscula(articuloSector(a.sector));
  const [recA, recB] = a.rango_recuperacion_meses;
  const v = useT().simulador.veredicto;
  const pr = prob?.percentiles_resultado;
  const de10 = prob ? Math.round(prob.probabilidad_rentable * 10) : null;
  const surv = a.supervivencia_sector;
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
      <SupuestoAsignado a={a} />
      {prob && pr && de10 != null && (
        <div className="veredicto-confianza">
          <div className="confianza-bloque">
            <div className="confianza-cabeza">
              <span className="confianza-titulo">{v.probTitulo}</span>
              <strong>{pct(prob.probabilidad_rentable)}</strong>
            </div>
            <div className="barra-prob" role="img" aria-label={v.probFrase(de10, pct(prob.probabilidad_rentable))}>
              <span style={{ width: `${Math.round(prob.probabilidad_rentable * 100)}%` }} />
            </div>
            <p className="nota">{v.probFrase(de10, pct(prob.probabilidad_rentable))}</p>
            <p className="nota">{v.bandaHabitual(eur(pr.p10), eur(pr.p50), eur(pr.p90))}</p>
          </div>
          <div className="confianza-bloque">
            <span className="confianza-titulo">{v.colchonTitulo}</span>
            <p className="colchon-cifra">{prob.colchon_caja_p95 > 0 ? eur(prob.colchon_caja_p95) : v.colchonSin}</p>
            {prob.colchon_caja_p95 > 0 && <p className="nota">{v.colchonNota}</p>}
            {surv?.jovenes_3t != null && (
              <p className="nota">{v.supervivencia(surv.provincia, pct(surv.jovenes_3t), surv.periodo)}</p>
            )}
          </div>
        </div>
      )}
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

function eurTicket(x: number): string {
  if (Math.abs(x - Math.round(x)) < 0.01) return eur(x);
  const d = dec(x, 2);
  return idioma() === "en" ? `€${d}` : `${d} €`;
}

/** Tarjeta prescriptiva: propone un supuesto personalizado más favorable a la inversión en este punto con 1 clic. */
function Recomendacion({ a, alAplicar }: { a: Analisis; alAplicar: (c: Record<string, number | boolean[]>) => void }) {
  const rec = a.recomendacion;
  const t = useT().simulador.recomendacion;
  if (!rec || !rec.hay_mejora) return null;
  const cal = t.calendarios[rec.calendario_id] ?? rec.calendario_id;
  const cambios = rec.cambios_aplicables;
  const tieneCambios = Object.keys(cambios).length > 0;

  const etiquetasPalancas: string[] = [];
  for (const p of rec.palancas ?? []) {
    if (p === "calendario") {
      etiquetasPalancas.push(t.palancas.calendario(cal));
    } else if (p === "refuerzo" && rec.empleados_temporada_alta != null) {
      etiquetasPalancas.push(t.palancas.refuerzo(num(rec.empleados_base), num(rec.empleados_temporada_alta)));
    } else if (p === "equipo") {
      const emp = typeof cambios.empleados === "number" ? cambios.empleados : rec.empleados_base;
      etiquetasPalancas.push(t.palancas.equipo(Math.abs(emp - Math.round(emp)) < 0.05 ? num(emp) : dec(emp, 1)));
    } else if (p === "mas_plazas" && typeof cambios.plazas === "number") {
      etiquetasPalancas.push(t.palancas.mas_plazas(num(cambios.plazas)));
    } else if (p === "local_compacto") {
      if (typeof cambios.plazas === "number") etiquetasPalancas.push(t.palancas.local_compacto_plazas(num(cambios.plazas)));
      else if (typeof cambios.superficie_m2 === "number") etiquetasPalancas.push(t.palancas.local_compacto_m2(num(cambios.superficie_m2)));
    } else if (p === "inversion_ajustada") {
      etiquetasPalancas.push(t.palancas.inversion_ajustada(eur(rec.inversion_recomendada)));
    } else if (p === "ticket_servicios") {
      const tk = typeof cambios.ticket_medio === "number" ? cambios.ticket_medio : null;
      if (tk != null) etiquetasPalancas.push(t.palancas.ticket_servicios(eurTicket(tk)));
    } else if (p === "alquiler_vs_compra") {
      etiquetasPalancas.push(t.palancas.alquiler_vs_compra);
    }
  }
  const invAct = rec.inversion_actual ?? null;
  const invRec = rec.inversion_recomendada ?? null;
  const cambiaInversion = invAct != null && invRec != null && Math.abs(invRec - invAct) >= 1000;

  return (
    <section className="tarjeta-idea" aria-labelledby="idea-t">
      <div className="tarjeta-idea-cabeza">
        <div className="tarjeta-idea-texto">
          <h2 id="idea-t">{t.h2}</h2>
          <p className="nota">{t.sub}</p>
        </div>
        {tieneCambios && (
          <button type="button" className="boton" onClick={() => alAplicar(cambios)}>
            {t.probar}
          </button>
        )}
      </div>

      {etiquetasPalancas.length > 0 && (
        <ul className="idea-palancas">
          {etiquetasPalancas.map((txt) => <li key={txt}>{txt}</li>)}
        </ul>
      )}

      <dl className="idea-metricas">
        <div>
          <dt>{t.metResultado}</dt>
          <dd>
            {eur(rec.resultado_p50_actual)} → <strong>{eur(rec.resultado_p50_recomendado)}</strong>
            {rec.mejora_eur > 0 && <span className="idea-delta"> (+{eur(rec.mejora_eur)})</span>}
          </dd>
        </div>
        <div>
          <dt>{t.metProb}</dt>
          <dd>{pct(rec.probabilidad_actual)} → <strong>{pct(rec.probabilidad_recomendada)}</strong></dd>
        </div>
        <div>
          <dt>{t.metPayback}</dt>
          <dd>{meses(rec.meses_recuperacion_actual)} → <strong>{meses(rec.meses_recuperacion_recomendado)}</strong></dd>
        </div>
        {invAct != null && (
          <div>
            <dt>{t.metInversion}</dt>
            <dd>
              {cambiaInversion
                ? <>{eur(invAct)} → <strong>{eur(invRec)}</strong></>
                : eur(invAct)}
            </dd>
          </div>
        )}
      </dl>

      <div className="idea-pie">
        {rec.ahorro_colchon_eur > 0 && <p className="nota">{t.ahorroColchon(eur(rec.ahorro_colchon_eur))}</p>}
        <p className="nota">{t.nota}</p>
      </div>
    </section>
  );
}

/** Traducción llana de los factores locales (TreeSHAP) sin jerga técnica. */
function FactoresLocales({ a }: { a: Analisis }) {
  const factores = a.modelo_punto?.factores ?? [];
  const t = useT().simulador.factores;
  if (factores.length === 0) return null;
  const max = Math.max(0.1, ...factores.map((f) => Math.abs(f.impacto)));
  return (
    <section className="bloque" aria-labelledby="fac-t">
      <h2 id="fac-t">{t.h2}</h2>
      <p className="nota">{t.intro}</p>
      <ul className="factores-lista">
        {factores.slice(0, 5).map((f) => {
          const pos = f.impacto >= 0;
          const ancho = Math.max(6, Math.round((Math.abs(f.impacto) / max) * 100));
          const nombre = t.nombres[f.factor] ?? f.factor;
          return (
            <li key={f.factor}>
              <span className="fac-nombre">{nombre}</span>
              <span className="fac-pista" aria-hidden="true">
                <span className={pos ? "fac-barra gana" : "fac-barra pierde"} style={{ width: `${ancho}%` }} />
              </span>
              <span className={pos ? "fac-signo gana" : "fac-signo pierde"}>{pos ? t.aFavor : t.enContra}</span>
            </li>
          );
        })}
      </ul>
      <details className="tabla-datos">
        <summary>{t.verTabla}</summary>
        <table>
          <tbody>
            {factores.map((f) => (
              <tr key={f.factor}>
                <th scope="row">{t.nombres[f.factor] ?? f.factor}</th>
                <td>{f.impacto >= 0 ? t.aFavor : t.enContra}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}

/** Tramos gemelos en otros municipios con perfil parecido para contrastar con la realidad. */
function LugaresParecidos({ a, search }: { a: Analisis; search: URLSearchParams }) {
  const gemelos = a.modelo_punto?.gemelos ?? [];
  const tx = useT();
  const t = tx.simulador.gemelos;
  if (gemelos.length === 0) return null;
  const enlaceComparar = (id: number) => {
    const q = new URLSearchParams(search);
    q.set("tramo", String(a.tramo.tramo_id));
    q.set("t", String(id));
    q.set("vista", "comparar");
    return `/analizar?${q}`;
  };
  return (
    <section className="bloque" aria-labelledby="gem-t">
      <h2 id="gem-t">{t.h2}</h2>
      <p className="nota">{t.intro}</p>
      <ul className="gemelos-lista">
        {gemelos.map((g) => (
          <li key={g.tramo_id} className="gemelo-tarjeta">
            <div className="gemelo-cabeza">
              <strong>{g.lugar || g.municipio}</strong>
              <span className="nota">{t.parecido(`${Math.round(g.similitud_pct)} %`)}</span>
            </div>
            <p className="nota punto-cabeza-meta">
              <span>{g.municipio}</span>
              {g.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
            </p>
            <p className="nota">
              {t.negociosHoy(num(g.negocios_hoy))}
              {g.hubo_apertura ? ` · ${t.aperturaReciente}` : ""}
            </p>
            <div className="gemelo-acciones">
              <Link to={enlaceComparar(g.tramo_id)} aria-label={`${t.comparar}: ${g.lugar || g.municipio}`}>{t.comparar}</Link>
              <Link to={`/analizar?tramo=${g.tramo_id}&sector=${a.sector}`} aria-label={`${t.ver}: ${g.lugar || g.municipio}`}>{t.ver}</Link>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Resumen llano de la sensibilidad global (PRCC) sobre las 2.500 trayectorias. */
function SensibilidadGlobalResumen({ a }: { a: Analisis }) {
  const prob = a.probabilistico;
  const t = useT().simulador.sensGlobal;
  if (!prob || prob.sensibilidad_global.length === 0) return null;
  return (
    <div className="sens-global">
      <h3 className="sub-plegable">{t.titulo}</h3>
      <p className="nota">{t.nota}</p>
      <ul className="sens-global-lista">
        {prob.sensibilidad_global.slice(0, 4).map((g) => (
          <li key={g.variable}>
            <span>{g.etiqueta}</span>
            <strong>{pct(g.peso_pct)}</strong>
          </li>
        ))}
      </ul>
      {prob.variables_fijadas.length > 0 && (
        <p className="nota">{t.fijadas(num(prob.variables_fijadas.length))}</p>
      )}
    </div>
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
    <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.caption}>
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
  const [error, setError] = useState<string | null>(null);
  const aplicar = (n: NombreEscenario, k: keyof Escenario, bruto: string) => {
    const v = Number(bruto.replace(",", "."));
    if (!Number.isFinite(v) || v < 0.1 || v > 5) {
      setError(t.nota);
      return;
    }
    setError(null);
    if (v !== actuales[n][k]) alCambiar(n, { ...actuales[n], [k]: v });
  };
  return (
    <details className="editor-esc">
      <summary>{t.summary}</summary>
      <p className="nota">{t.nota}</p>
      {error && <p className="campo-error" role="alert">{error}</p>}
      <div className="editor-esc-rejilla">
        {(["pesimista", "optimista"] as NombreEscenario[]).map((n) => (
          <fieldset key={n}>
            <legend>{tx.escenarios[n]}</legend>
            {(["demanda", "ticket", "costes"] as (keyof Escenario)[]).map((k) => (
              <label key={`${n}-${k}-${actuales[n][k]}`} className="campo">
                {k === "ticket" ? t.precio : k === "demanda" ? t.demanda : t.costes} (×)
                <input
                  type="number"
                  inputMode="decimal"
                  name={`${n}_${k}`}
                  autoComplete="off"
                  step="0.05"
                  min="0.1"
                  max="5"
                  defaultValue={actuales[n][k]}
                  onBlur={(ev) => aplicar(n, k, ev.target.value)}
                  onKeyDown={(ev) => {
                    if (ev.key === "Enter") {
                      ev.preventDefault();
                      aplicar(n, k, ev.currentTarget.value);
                    }
                  }}
                />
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
  const [esError, setEsError] = useState(false);
  const [cargando, setCargando] = useState<"pdf" | "xlsx" | null>(null);
  const t = useT().simulador.descargas;
  const tp = useT().simulador.plegado;
  const bajar = async (tipo: "pdf" | "xlsx") => {
    if (cargando) return;
    setCargando(tipo);
    setEsError(false);
    setEstado(t.preparando(tipo.toUpperCase()));
    try {
      await descargarInforme(tipo, peticion);
      setEstado(t.descargado(tipo.toUpperCase()));
    } catch (e) {
      setEsError(true);
      setEstado(e instanceof Error ? e.message : t.error);
    } finally {
      setCargando(null);
    }
  };
  return (
    <Plegable id="desc-t" titulo={tp.descargas} clase="descargas">
      <p>{t.texto}</p>
      <div className="acciones">
        <button type="button" className="boton" disabled={cargando != null} onClick={() => bajar("pdf")}>{t.pdf}</button>
        <button type="button" className="boton secundario" disabled={cargando != null} onClick={() => bajar("xlsx")}>{t.xlsx}</button>
      </div>
      <p className={esError ? "aviso error" : "nota"} role={esError ? "alert" : "status"} aria-live="polite">{estado}</p>
      <p className="nota">{t.nota}</p>
    </Plegable>
  );
}
