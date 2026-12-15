import { useCallback, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useFichaTramo, useFinalesEtapa, useRutas, useTramosMapa, useTrazados, useViabilidad } from "../api/cliente";
import type { FichaTramo, Sector } from "../api/tipos";
import { definirCapa, PALETAS, type DefCapa } from "../componentes/capas";
import { Mapa } from "../componentes/Mapa";
import { Mojon } from "../componentes/Mojon";
import { Pie } from "../componentes/Pie";
import { SupuestoAsignado } from "../componentes/SupuestoAsignado";
import { useTema } from "../estado/tema";
import { CAPAS, useEstadoUrl } from "../estado/url";
import { useIdioma, useT } from "../i18n";
import { eur, km, nombreSector, num, pct, rangoEur, rangoMeses } from "../util/formato";
import { SelectorSector } from "../componentes/SelectorSector";

export default function Explorador() {
  const { tramo, sector, capa, fijar } = useEstadoUrl();
  const tramos = useTramosMapa();
  const trazados = useTrazados();
  const finales = useFinalesEtapa();
  const [tema] = useTema();
  const [idioma] = useIdioma();
  const tx = useT();
  const t = tx.explorador;
  // el idioma entra en las dependencias porque las etiquetas de la leyenda salen del diccionario
  const def = useMemo(
    () => (tramos.data ? definirCapa(capa, sector, tramos.data, PALETAS[tema]) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- idioma: ver arriba
    [capa, sector, tramos.data, tema, idioma],
  );

  const elegirTramo = useCallback((id: number) => fijar({ tramo: id }), [fijar]);

  return (
    <div className="explorador">
      <h1 className="visualmente-oculto">{t.h1}</h1>
      <div className="explorador-mapa">
        {tramos.isError ? (
          <div className="mapa mapa-cargando" role="alert">{t.errorDatos}</div>
        ) : (
          <Mapa key={tema} tema={tema} tramos={tramos.data} trazados={trazados.data} finales={finales.data} def={def} seleccionado={tramo}
            alElegir={elegirTramo} />
        )}
        <div className="mapa-controles">
          <div className="segmentado" role="group" aria-label={t.quePinta}>
            {CAPAS.map((c) => (
              <button key={c} type="button" aria-pressed={c === capa} onClick={() => fijar({ capa: c }, { reemplazar: true })}>
                {tx.capas.nombres[c]}
              </button>
            ))}
          </div>
          {def && <Leyenda def={def} />}
        </div>
      </div>
      <section className="panel" aria-label={tramo == null ? t.asideRutas : t.asideFicha}>
        <div className="panel-sector">
          <span className="nota" id="sector-etq">{t.tipoNegocio}</span>
          <SelectorSector sector={sector} alCambiar={(s) => fijar({ sector: s }, { reemplazar: true })} />
        </div>
        {tramo == null ? <SinSeleccion /> : <FichaPunto tramo={tramo} sector={sector} alCerrar={() => fijar({ tramo: null })} />}
        <div className="panel-pie"><Pie /></div>
      </section>
    </div>
  );
}

function Leyenda({ def }: { def: DefCapa }) {
  // abierta en pantallas anchas; en el móvil se pliega para no tapar el mapa
  const [abierta, setAbierta] = useState(() => window.matchMedia("(min-width: 861px)").matches);
  const finEtapa = useT().mapa.finEtapa;
  return (
    <details className="leyenda" open={abierta} onToggle={(e) => setAbierta(e.currentTarget.open)}>
      <summary className="leyenda-titulo">{def.titulo}</summary>
      <ul>
        {def.clases.map((c) => (
          <li key={c.etiqueta}>
            <span className="leyenda-punto" style={c.hueco ? { borderColor: c.color, background: "var(--superficie)" } : { background: c.color, borderColor: c.color }} aria-hidden="true" />
            {c.etiqueta}
          </li>
        ))}
        <li className="leyenda-fin-etapa">
          <span className="leyenda-punto" style={{ background: "var(--flecha)", borderColor: "var(--tinta)" }} aria-hidden="true" />
          {finEtapa}
        </li>
      </ul>
      <p className="nota">{def.explicacion}</p>
    </details>
  );
}

function SinSeleccion() {
  const rutas = useRutas();
  const tx = useT().explorador;
  const t = tx.sinSel;
  return (
    <div className="panel-cuerpo">
      <h2 className="panel-titulo">{t.titulo}</h2>
      <p>{t.texto}</p>
      <h2 className="panel-sub">{t.rutas}</h2>
      {rutas.isError && <p className="aviso error" role="alert">{rutas.error.message}</p>}
      {rutas.isLoading ? <p className="cargando">{tx.cargando}</p> : (
        <table className="tabla-rutas">
          <thead>
            <tr><th scope="col">{t.ruta}</th><th scope="col" className="n">{t.km}</th><th scope="col" className="n">{t.compostelas}</th></tr>
          </thead>
          <tbody>
            {(rutas.data ?? []).map((r) => (
              <tr key={r.ruta_id}>
                <td><Link to={`/analizar?vista=ruta&ruta=${r.ruta_id}`}>{r.nombre}</Link></td>
                <td className="n">{km(r.longitud_km)}</td>
                <td className="n">{num(r.compostelas)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="nota">{t.nota}</p>
    </div>
  );
}

function FichaPunto({ tramo, sector, alCerrar }: { tramo: number; sector: Sector; alCerrar: () => void }) {
  const ficha = useFichaTramo(tramo);
  const peticion = useMemo(() => ({ tramo_id: tramo, sector, supuestos: {} }), [tramo, sector]);
  const v = useViabilidad(peticion);
  const tx = useT();
  const fx = tx.explorador.ficha;
  const f = ficha.data;
  if (ficha.isError) return <div className="panel-cuerpo"><p className="aviso error" role="alert">{ficha.error.message}</p></div>;
  if (!f) return <div className="panel-cuerpo"><p className="cargando">{fx.cargando}</p></div>;
  const r = f.rutas[0];
  const t = f.tramo;
  return (
    <div className="panel-cuerpo" aria-busy={ficha.isFetching}>
      <div className="panel-cabeza">
        <Mojon kmSantiago={r?.km_santiago ?? null} ruta={r?.nombre} lugar={t.lugar ?? tx.comun.puntoDelCamino} />
        <button type="button" className="boton-texto" onClick={alCerrar}>{tx.comun.cerrar}</button>
      </div>
      <p className="secundario punto-cabeza-meta">
        <span>
          {t.municipio_ine ? <Link to={`/municipio/${t.municipio_ine}`}>{t.municipio}</Link> : t.municipio}
          {t.provincia ? `, ${t.provincia}` : ""}
          {r?.etapa ? `. ${tx.comun.etapa(r.etapa.orden, r.etapa.inicio, r.etapa.fin)}.` : ""}
        </span>
        {t.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
      </p>
      {f.rutas.length > 1 && <p className="nota">{fx.tambien(f.rutas.slice(1).map((x) => x.nombre).join(", "))}</p>}

      <dl className="cifras cifras-panel">
        <div>
          <dt>{fx.peregrinos}</dt>
          <dd>{t.flujo_asignado ? num(t.peregrinos_anuales) : fx.sinFlujo}</dd>
          <dd className="fuente">{fx.estFlujo}</dd>
        </div>
        <div>
          <dt>{fx.agosto}</dt>
          <dd>{num(f.peregrinos_dia_pico)}</dd>
          <dd className="fuente">{fx.estReparto}</dd>
        </div>
        <div>
          <dt>{fx.habitantes}</dt>
          <dd>{num(t.poblacion_2km)}</dd>
          <dd className="fuente">{fx.fuenteHabitantes}</dd>
        </div>
      </dl>

      <Competencia f={f} sector={sector} />

      <section className="panel-viab" aria-labelledby="pv-t">
        <h2 id="pv-t" className="panel-sub">{fx.primerRango(nombreSector(sector))}</h2>
        {v.data ? (
          <>
            <p className="panel-rango" aria-live="polite"><strong>{rangoEur(v.data.rango_resultado[0], v.data.rango_resultado[1])}</strong> {fx.alAnio}</p>
            <p className="nota">
              {fx.notaRango(
                eur(v.data.resultados.base.resultado),
                v.data.rango_recuperacion_meses.every((x) => x == null) ? tx.comun.noSeRecupera : rangoMeses(...v.data.rango_recuperacion_meses),
              )}
            </p>
            <SupuestoAsignado a={v.data} compacto />
            {v.data.recomendacion?.hay_mejora && (
              <p className="panel-idea-resumen">
                <strong>{tx.simulador.recomendacion.h2}:</strong>{" "}
                {v.data.recomendacion.mejora_eur > 0 && <>+{eur(v.data.recomendacion.mejora_eur)} {fx.alAnio} · </>}
                {tx.simulador.recomendacion.metProb}: {pct(v.data.recomendacion.probabilidad_actual)} → {pct(v.data.recomendacion.probabilidad_recomendada)}
              </p>
            )}
          </>
        ) : v.isError ? <p className="aviso error" role="alert">{v.error.message}</p> : <p className="cargando">{tx.comun.calculando}</p>}
        <div className="acciones">
          <Link className="boton" to={`/analizar?tramo=${tramo}&sector=${sector}`}>{fx.ajustar}</Link>
          <Link className="boton secundario" to={`/analizar?vista=comparar&tramo=${tramo}&sector=${sector}`}>{fx.comparar}</Link>
        </div>
      </section>
    </div>
  );
}

const CLAVE_COMP: Record<Sector, string> = { albergue: "alojamiento:albergue", bar: "bar", restaurante: "restaurante", tienda: "tienda" };

function Competencia({ f, sector }: { f: FichaTramo; sector: Sector }) {
  const c = f.competencia.find((x) => x.clave === CLAVE_COMP[sector]);
  const idx = f.indices.find((x) => x.sector === (sector === "albergue" ? "alojamiento" : sector));
  const t = useT().explorador.competencia;
  return (
    <section aria-labelledby="comp-t">
      <h2 id="comp-t" className="panel-sub">{t.titulo}</h2>
      {c ? (
        <table className="tabla-comp">
          <thead><tr><th scope="col">{t.distancia}</th><th scope="col" className="n">{sector === "albergue" ? t.albergues : nombreSector(sector)}</th>{sector === "albergue" && <th scope="col" className="n">{t.plazas}</th>}</tr></thead>
          <tbody>
            <tr><td>300 m</td><td className="n">{c.a_300m}</td>{sector === "albergue" && <td className="n">—</td>}</tr>
            <tr><td>1 km</td><td className="n">{c.a_1km}</td>{sector === "albergue" && <td className="n">{num(c.plazas_1km)}</td>}</tr>
            <tr><td>5 km</td><td className="n">{c.a_5km}</td>{sector === "albergue" && <td className="n">{num(c.plazas_5km)}</td>}</tr>
          </tbody>
        </table>
      ) : <p className="nota">{t.ninguno}</p>}
      {c && <p className="nota">{t.nota(num(c.mas_cercano_m), c.altas_recientes_5km, sector === "albergue" ? "REAT (Xunta)" : "OpenStreetMap")}</p>}
      {idx && (
        <p className="nota">{t.indice(Math.round(idx.indice), <Link to="/fuentes#modelo">{t.comoValida}</Link>)}</p>
      )}
    </section>
  );
}
