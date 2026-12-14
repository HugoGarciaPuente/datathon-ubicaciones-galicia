import { Link } from "react-router-dom";
import { usePerfil, useRutas } from "../api/cliente";
import type { Etapa, Perfil as TPerfil } from "../api/tipos";
import { Mojon } from "../componentes/Mojon";
import { TablaDatos } from "../graficos/comun";
import { PerfilRuta } from "../graficos/PerfilRuta";
import { useEstadoUrl } from "../estado/url";
import { km, num } from "../util/formato";

const PASOS = [5, 10] as const;

export function Perfil() {
  const { p, fijar } = useEstadoUrl();
  const rutas = useRutas();
  const ruta = p.get("ruta") ?? "frances";
  const paso = Number(p.get("paso")) === 10 ? 10 : 5;
  const etapaTxt = p.get("etapa");
  const etapaSel = etapaTxt && /^\d{1,2}$/.test(etapaTxt) ? Number(etapaTxt) : null;
  const perfil = usePerfil(ruta, paso);
  const d = perfil.data;
  const etapa = d?.etapas.find((e) => e.orden === etapaSel) ?? null;

  return (
    <div className="pagina">
      <header>
        <h1>Perfil de la ruta, etapa a etapa</h1>
        <p>
          El Camino es una línea: aquí se lee de la entrada en Galicia a Santiago. Arriba, cuánta gente pasa; abajo, cuántas
          camas hay para ella en el día de más afluencia. Donde la demanda crece y las camas no, hay hueco.
        </p>
      </header>

      <div className="controles" role="group" aria-label="Ruta y resolución">
        <label className="campo">
          Ruta
          <select value={ruta} onChange={(e) => fijar({ ruta: e.target.value, etapa: null })}>
            {(rutas.data ?? []).map((r) => (
              <option key={r.ruta_id} value={r.ruta_id}>{r.nombre} ({km(r.longitud_km)} km en Galicia)</option>
            ))}
          </select>
        </label>
        <div className="campo">
          <span id="paso-etq">Agrupar cada</span>
          <div className="segmentado" role="group" aria-labelledby="paso-etq">
            {PASOS.map((k) => (
              <button key={k} type="button" aria-pressed={paso === k} onClick={() => fijar({ paso: k }, { reemplazar: true })}>
                {k} km
              </button>
            ))}
          </div>
        </div>
      </div>

      {perfil.isError && <p className="aviso error">No se ha podido cargar el perfil: {perfil.error.message}</p>}
      {!d && perfil.isLoading && <p className="cargando">Cargando el perfil…</p>}
      {d && (
        <>
          <Resumen d={d} />
          <section className="bloque" aria-labelledby="perfil-graf">
            <h2 id="perfil-graf" className="visualmente-oculto">Demanda y plazas por kilómetro</h2>
            <PerfilRuta tramos={d.tramos} etapas={d.etapas} longitud={d.ruta.longitud_km} etapaSel={etapaSel}
              alElegirEtapa={(o) => fijar({ etapa: o === etapaSel ? null : o }, { reemplazar: true })} />
            <TablaDatos resumen="Ver los datos por kilómetro en tabla">
              <table>
                <thead>
                  <tr>
                    <th>Km a Santiago</th><th className="n">Peregrinos al año</th><th className="n">Día punta</th>
                    <th className="n">Bares</th><th className="n">Restaurantes</th><th className="n">Tiendas</th>
                    <th className="n">Plazas de albergue</th><th className="n">Plazas por 100 en día punta</th>
                  </tr>
                </thead>
                <tbody>
                  {d.tramos.map((t) => (
                    <tr key={t.km_desde}>
                      <td>{km(t.km_hasta)} a {km(t.km_desde)}</td>
                      <td className="n">{num(t.peregrinos)}</td>
                      <td className="n">{num(t.peregrinos_dia_pico)}</td>
                      <td className="n">{t.bar}</td><td className="n">{t.restaurante}</td><td className="n">{t.tienda}</td>
                      <td className="n">{num(t.plazas_albergue)}</td>
                      <td className="n">{t.plazas_por_100_peregrinos_pico == null ? "—" : num(t.plazas_por_100_peregrinos_pico)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TablaDatos>
          </section>

          {etapa && <FichaEtapa etapa={etapa} ruta={d.ruta.nombre} />}

          <section className="bloque" aria-labelledby="etapas-t">
            <h2 id="etapas-t">Etapas de referencia</h2>
            <p className="nota">
              Etapas habituales de las guías (FEAACS). Los km salen de proyectar cada final sobre el eje de la ruta. Elige una
              para ver su ficha.
            </p>
            <div className="tabla-scroll">
              <table className="tabla-etapas">
                <thead>
                  <tr>
                    <th>Etapa</th><th className="n">Km</th><th className="n">Peregrinos al año</th>
                    <th className="n">Bares</th><th className="n">Restaurantes</th><th className="n">Tiendas</th>
                    <th className="n">Plazas de albergue al final</th>
                  </tr>
                </thead>
                <tbody>
                  {d.etapas.map((e) => (
                    <tr key={e.orden} aria-current={e.orden === etapaSel ? "true" : undefined}>
                      <td>
                        <button type="button" className="boton-texto" onClick={() => fijar({ etapa: e.orden }, { reemplazar: true })}>
                          {e.orden}. {e.inicio} a {e.fin}
                        </button>
                      </td>
                      <td className="n">{km(e.longitud_km)}</td>
                      <td className="n">{num(e.peregrinos)}</td>
                      <td className="n">{e.bar}</td><td className="n">{e.restaurante}</td><td className="n">{e.tienda}</td>
                      <td className="n">{num(e.plazas_albergue_fin)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function Resumen({ d }: { d: TPerfil }) {
  const ultimo = d.tramos.find((t) => t.km_desde === 0);
  const primero = d.tramos[0];
  return (
    <dl className="cifras">
      <div>
        <dt>Compostelas de quien eligió esta ruta ({d.ruta.compostelas_anio})</dt>
        <dd>{num(d.ruta.compostelas)}</dd>
        <dd className="fuente">Dato oficial: Oficina del Peregrino</dd>
      </div>
      <div>
        <dt>Pasan al entrar en Galicia ({d.ruta.entrada})</dt>
        <dd>{num(primero?.peregrinos)}</dd>
        <dd className="fuente">Estimación del modelo de flujo</dd>
      </div>
      <div>
        <dt>Pasan en los últimos km, con las rutas que se unen</dt>
        <dd>{num(ultimo?.peregrinos)}</dd>
        <dd className="fuente">Estimación del modelo de flujo</dd>
      </div>
      <div>
        <dt>Kilómetros en Galicia</dt>
        <dd>{km(d.ruta.longitud_km)}</dd>
        <dd className="fuente">Eje de la ruta en OpenStreetMap</dd>
      </div>
    </dl>
  );
}

function FichaEtapa({ etapa, ruta }: { etapa: Etapa; ruta: string }) {
  const q = (sector: string) => `/simulador?tramo=${etapa.tramo_fin}&sector=${sector}`;
  return (
    <section className="bloque ficha-etapa" aria-labelledby="ficha-etapa-t">
      <Mojon kmSantiago={etapa.km_fin} ruta={ruta} lugar={etapa.fin} />
      <div>
        <h2 id="ficha-etapa-t">Etapa {etapa.orden}: {etapa.inicio} a {etapa.fin}</h2>
        <p className="secundario">
          {km(etapa.longitud_km)} km por {etapa.municipios?.join(", ") ?? "—"}. De media pasan {num(etapa.peregrinos)} peregrinos
          al año (estimación). A 2 km o menos del final hay {etapa.albergues_fin} albergues con {num(etapa.plazas_albergue_fin)}{" "}
          plazas (REAT); por el camino, {etapa.bar} bares, {etapa.restaurante} restaurantes y {etapa.tienda} tiendas (OSM, a 300 m
          o menos).
        </p>
        {etapa.tramo_fin != null && (
          <div className="acciones">
            <Link className="boton" to={q("albergue")}>Analizar un albergue al final de la etapa</Link>
            <Link className="boton secundario" to={q("bar")}>Analizar un bar allí</Link>
            <Link className="boton secundario" to={`/?tramo=${etapa.tramo_fin}`}>Ver en el mapa</Link>
          </div>
        )}
      </div>
    </section>
  );
}
