import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useFichaTramo, useFinalesEtapa, useRutas, useTramosMapa, useTrazados, useViabilidad } from "../api/cliente";
import type { FichaTramo, Sector } from "../api/tipos";
import { definirCapa, type DefCapa } from "../componentes/capas";
import { Mapa } from "../componentes/Mapa";
import { Mojon } from "../componentes/Mojon";
import { Pie } from "../componentes/Pie";
import { CAPAS, type Capa, useEstadoUrl } from "../estado/url";
import { eur, km, NOMBRE_SECTOR, num, rangoEur, rangoMeses } from "../util/formato";
import { SelectorSector } from "./Simulador";

const NOMBRE_CAPA: Record<Capa, string> = {
  demanda: "Demanda",
  competencia: "Competencia",
  saturacion: "Saturación",
  indice: "Índice",
};

export default function Explorador() {
  const { tramo, sector, capa, fijar } = useEstadoUrl();
  const tramos = useTramosMapa();
  const trazados = useTrazados();
  const finales = useFinalesEtapa();
  const def = useMemo(() => (tramos.data ? definirCapa(capa, sector, tramos.data) : null), [capa, sector, tramos.data]);

  return (
    <div className="explorador">
      <h1 className="visualmente-oculto">Mapa del Camino de Santiago en Galicia</h1>
      <div className="explorador-mapa">
        {tramos.data && def ? (
          <Mapa tramos={tramos.data} trazados={trazados.data} finales={finales.data} def={def} seleccionado={tramo}
            alElegir={(id) => fijar({ tramo: id })} />
        ) : (
          <div className="mapa mapa-cargando">{tramos.isError ? "No se han podido cargar los datos del mapa." : "Cargando el Camino…"}</div>
        )}
        <div className="mapa-controles">
          <div className="segmentado" role="group" aria-label="Qué pinta el mapa">
            {CAPAS.map((c) => (
              <button key={c} type="button" aria-pressed={c === capa} onClick={() => fijar({ capa: c }, { reemplazar: true })}>
                {NOMBRE_CAPA[c]}
              </button>
            ))}
          </div>
          {def && <Leyenda def={def} />}
        </div>
      </div>
      <aside className="panel" aria-label={tramo == null ? "Rutas" : "Ficha del punto elegido"}>
        <div className="panel-sector">
          <span className="nota" id="sector-etq">Tipo de negocio</span>
          <SelectorSector sector={sector} alCambiar={(s) => fijar({ sector: s }, { reemplazar: true })} />
        </div>
        {tramo == null ? <SinSeleccion /> : <FichaPunto tramo={tramo} sector={sector} alCerrar={() => fijar({ tramo: null })} />}
        <div className="panel-pie"><Pie /></div>
      </aside>
    </div>
  );
}

function Leyenda({ def }: { def: DefCapa }) {
  // abierta en pantallas anchas; en el móvil se pliega para no tapar el mapa
  const [abierta] = useState(() => window.matchMedia("(min-width: 861px)").matches);
  return (
    <details className="leyenda" open={abierta}>
      <summary className="leyenda-titulo">{def.titulo}</summary>
      <ul>
        {def.clases.map((c) => (
          <li key={c.etiqueta}>
            <span className="leyenda-punto" style={c.hueco ? { borderColor: c.color, background: "#fff" } : { background: c.color, borderColor: c.color }} aria-hidden="true" />
            {c.etiqueta}
          </li>
        ))}
      </ul>
      <p className="nota">{def.explicacion}</p>
    </details>
  );
}

function SinSeleccion() {
  const rutas = useRutas();
  return (
    <div className="panel-cuerpo">
      <h2 className="panel-titulo">¿Dónde abrir en el Camino?</h2>
      <p>
        Cada punto del mapa es un tramo de unos 300 m del Camino en Galicia. Elige uno para ver cuántos peregrinos pasan, qué
        competencia hay y un primer rango de resultados para el negocio que elijas.
      </p>
      <h2 className="panel-sub">Las rutas en Galicia</h2>
      <table className="tabla-rutas">
        <thead>
          <tr><th>Ruta</th><th className="n">Km</th><th className="n">Compostelas 2025</th></tr>
        </thead>
        <tbody>
          {(rutas.data ?? []).map((r) => (
            <tr key={r.ruta_id}>
              <td><Link to={`/perfil?ruta=${r.ruta_id}`}>{r.nombre}</Link></td>
              <td className="n">{km(r.longitud_km)}</td>
              <td className="n">{num(r.compostelas)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="nota">
        Compostelas por ruta elegida: dato oficial de la Oficina del Peregrino. Los km son los del trazado en Galicia, de la
        entrada a la Catedral.
      </p>
    </div>
  );
}

function FichaPunto({ tramo, sector, alCerrar }: { tramo: number; sector: Sector; alCerrar: () => void }) {
  const ficha = useFichaTramo(tramo);
  const peticion = useMemo(() => ({ tramo_id: tramo, sector, supuestos: {} }), [tramo, sector]);
  const v = useViabilidad(peticion);
  const f = ficha.data;
  if (ficha.isError) return <div className="panel-cuerpo"><p className="aviso error">{ficha.error.message}</p></div>;
  if (!f) return <div className="panel-cuerpo"><p className="cargando">Cargando el punto…</p></div>;
  const r = f.rutas[0];
  const t = f.tramo;
  return (
    <div className="panel-cuerpo" aria-busy={ficha.isFetching}>
      <div className="panel-cabeza">
        <Mojon kmSantiago={r?.km_santiago ?? null} ruta={r?.nombre} lugar={t.lugar ?? "Punto del Camino"} />
        <button type="button" className="boton-texto" onClick={alCerrar}>Cerrar</button>
      </div>
      <p className="secundario">
        {t.municipio_ine ? <Link to={`/municipio/${t.municipio_ine}`}>{t.municipio}</Link> : t.municipio}
        {t.provincia ? `, ${t.provincia}` : ""}
        {r?.etapa ? `. Etapa ${r.etapa.orden}: ${r.etapa.inicio} a ${r.etapa.fin}.` : ""}
      </p>
      {f.rutas.length > 1 && <p className="nota">También en {f.rutas.slice(1).map((x) => x.nombre).join(", ")}.</p>}

      <dl className="cifras cifras-panel">
        <div>
          <dt>Peregrinos que pasan al año</dt>
          <dd>{t.flujo_asignado ? num(t.peregrinos_anuales) : "sin flujo asignado"}</dd>
          <dd className="fuente">Estimación del modelo de flujo</dd>
        </div>
        <div>
          <dt>En un día de agosto</dt>
          <dd>{num(f.peregrinos_dia_pico)}</dd>
          <dd className="fuente">Estimación con el reparto mensual oficial</dd>
        </div>
        <div>
          <dt>Habitantes a 2 km</dt>
          <dd>{num(t.poblacion_2km)}</dd>
          <dd className="fuente">Dato oficial: INE, censo 2021 por rejilla</dd>
        </div>
      </dl>

      <Competencia f={f} sector={sector} />

      <section className="panel-viab" aria-labelledby="pv-t">
        <h2 id="pv-t" className="panel-sub">{NOMBRE_SECTOR[sector]}: primer rango</h2>
        {v.data ? (
          <>
            <p className="panel-rango" aria-live="polite"><strong>{rangoEur(v.data.rango_resultado[0], v.data.rango_resultado[1])}</strong> al año</p>
            <p className="nota">
              Con los valores de partida, del escenario pesimista al optimista (base: {eur(v.data.resultados.base.resultado)}).
              Recuperar la inversión: {v.data.rango_recuperacion_meses.every((x) => x == null) ? "no se recupera" : rangoMeses(...v.data.rango_recuperacion_meses)}.
            </p>
          </>
        ) : v.isError ? <p className="aviso error">{v.error.message}</p> : <p className="cargando">Calculando…</p>}
        <div className="acciones">
          <Link className="boton" to={`/simulador?tramo=${tramo}&sector=${sector}`}>Ajustar los supuestos</Link>
          <Link className="boton secundario" to={`/comparar?t=${tramo}&sector=${sector}`}>Comparar con otro punto</Link>
        </div>
      </section>
    </div>
  );
}

const CLAVE_COMP: Record<Sector, string> = { albergue: "alojamiento:albergue", bar: "bar", restaurante: "restaurante", tienda: "tienda" };

function Competencia({ f, sector }: { f: FichaTramo; sector: Sector }) {
  const c = f.competencia.find((x) => x.clave === CLAVE_COMP[sector]);
  const idx = f.indices.find((x) => x.sector === (sector === "albergue" ? "alojamiento" : sector));
  return (
    <section aria-labelledby="comp-t">
      <h2 id="comp-t" className="panel-sub">Competencia</h2>
      {c ? (
        <table className="tabla-comp">
          <thead><tr><th>Distancia</th><th className="n">{sector === "albergue" ? "Albergues" : NOMBRE_SECTOR[sector]}</th>{sector === "albergue" && <th className="n">Plazas</th>}</tr></thead>
          <tbody>
            <tr><td>300 m</td><td className="n">{c.a_300m}</td>{sector === "albergue" && <td className="n">—</td>}</tr>
            <tr><td>1 km</td><td className="n">{c.a_1km}</td>{sector === "albergue" && <td className="n">{num(c.plazas_1km)}</td>}</tr>
            <tr><td>5 km</td><td className="n">{c.a_5km}</td>{sector === "albergue" && <td className="n">{num(c.plazas_5km)}</td>}</tr>
          </tbody>
        </table>
      ) : <p className="nota">Ninguno a 5 km o menos.</p>}
      {c && <p className="nota">El más cercano, a {num(c.mas_cercano_m)} m. Altas recientes a 5 km: {c.altas_recientes_5km}. Fuente: {sector === "albergue" ? "REAT (Xunta)" : "OpenStreetMap"}.</p>}
      {idx && (
        <p className="nota">
          Índice de oportunidad del modelo: <strong>{Math.round(idx.indice)}</strong> sobre 100 (percentil). Mide dónde suelen
          abrirse negocios así, no si son rentables. <Link to="/fuentes#modelo">Cómo se valida</Link>.
        </p>
      )}
    </section>
  );
}
