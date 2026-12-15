import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { useFuentes } from "../api/cliente";
import type { Fuentes as TFuentes, Metrica } from "../api/tipos";
import { LeyendaOrigen } from "../componentes/Origen";
import { useT } from "../i18n";
import { dec, fechaLarga, km, num, pct } from "../util/formato";

/** Las fechas ISO de consulta se muestran largas en el idioma; los periodos («2025», «nov. 2026») se dejan tal cual. */
const fecha = (iso: string) => (/^\d{4}-\d{2}-\d{2}$/.test(iso) ? fechaLarga(new Date(`${iso}T12:00:00`)) : iso);

export function Fuentes() {
  const consulta = useFuentes();
  const { hash } = useLocation();
  const tx = useT();
  const t = tx.fuentes;
  const d = consulta.data;
  useEffect(() => {
    if (d && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [d, hash]);

  return (
    <div className="pagina pagina-texto">
      <header>
        <h1>{t.h1}</h1>
        <p>{t.intro}</p>
      </header>

      <section className="bloque" aria-labelledby="tipos-t">
        <h2 id="tipos-t">{t.tiposH2}</h2>
        <LeyendaOrigen />
      </section>

      {consulta.isError && <p className="aviso error" role="alert">{consulta.error.message}</p>}
      {!d && consulta.isLoading && <p className="cargando">{tx.comun.calculando}</p>}
      {d && (
        <>
          <section className="bloque" aria-labelledby="f-t">
            <h2 id="f-t">{t.fuentesH2}</h2>
            <p className="nota">{t.cargados(fechaLarga(new Date(d.fecha_carga)))}</p>
            <div className="fuentes">
              {d.fuentes.map((f) => (
                <article key={f.fuente_id} id={`fuente-${f.fuente_id}`} className="fuente-ficha">
                  <h3>{f.nombre}</h3>
                  {/* en las estimaciones propias el organismo es el propio tipo: no se repite */}
                  <p className="nota">{t.tipos[f.tipo] === f.organismo ? `${f.organismo}.` : `${t.tipos[f.tipo]}. ${f.organismo}.`}</p>
                  <dl>
                    <dt>{t.licencia}</dt><dd>{f.licencia}</dd>
                    <dt>{t.datosDe}</dt><dd>{f.fecha_datos}</dd>
                    <dt>{t.consultado}</dt><dd>{fecha(f.fecha_consulta)}</dd>
                    <dt>{t.comoSeUsa}</dt><dd>{f.metodo}</dd>
                    <dt>{t.limites}</dt><dd>{f.limitaciones}</dd>
                    {f.atribucion && (<><dt>{t.atribucion}</dt><dd>{f.atribucion}</dd></>)}
                  </dl>
                  {f.url && /^https:\/\//.test(f.url) && <a href={f.url} rel="noopener noreferrer" target="_blank">{t.irFuente}<span className="visualmente-oculto">{t.otraPestana}</span></a>}
                </article>
              ))}
            </div>
          </section>

          <Flujo d={d} />
          <Modelo d={d} />
        </>
      )}

      <section className="bloque" aria-labelledby="viab-t">
        <h2 id="viab-t">{t.viab.h2}</h2>
        <ol className="pasos">
          {t.viab.pasos.map(([titulo, texto]) => (
            <li key={titulo}><strong>{titulo}</strong> {texto}</li>
          ))}
        </ol>
        <p className="aviso"><strong>{t.viab.aviso}</strong>{t.viab.avisoResto}</p>
      </section>

      <section className="bloque" aria-labelledby="lic-t">
        <h2 id="lic-t">{t.lic.h2}</h2>
        <ul className="lista">
          {t.lic.items.map(([titulo, texto]) => (
            <li key={titulo}><strong>{titulo}</strong> {texto}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Flujo({ d }: { d: TFuentes }) {
  const t = useT().fuentes.flujo;
  const filas = [...d.flujo].sort((a, b) => b.compostelas_2025 - a.compostelas_2025);
  return (
    <section className="bloque" aria-labelledby="flujo-t">
      <h2 id="flujo-t">{t.h2}</h2>
      <p>{t.p}</p>
      <p className="nota">{t.nota}</p>
      <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.caption}>
        <table>
          <caption className="visualmente-oculto">{t.caption}</caption>
          <thead><tr><th scope="col">{t.col.lugar}</th><th scope="col">{t.col.ruta}</th><th scope="col" className="n">{t.col.compostelas}</th><th scope="col" className="n">{t.col.km}</th></tr></thead>
          <tbody>
            {filas.map((f) => (
              <tr key={`${f.ruta_id}-${f.lugar}`}>
                <td>{f.lugar}</td><td>{f.ruta_id}</td><td className="n">{num(f.compostelas_2025)}</td><td className="n">{km(f.km_santiago)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Modelo({ d }: { d: TFuentes }) {
  const tx = useT();
  const t = tx.fuentes.modelo;
  const sectores = Object.entries(d.modelo);
  return (
    <section className="bloque" aria-labelledby="modelo-t" id="modelo">
      <h2 id="modelo-t">{t.h2}</h2>
      <p>{t.p}</p>
      <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.caption}>
        <table>
          <caption className="visualmente-oculto">{t.caption}</caption>
          <thead>
            <tr>
              <th scope="col">{t.col.tipo}</th><th scope="col" className="n">{t.col.aperturas}</th><th scope="col" className="n">{t.col.auc}</th><th scope="col" className="n">{t.col.ap}</th>
              <th scope="col" className="n">{t.col.azar}</th><th scope="col" className="n">{t.col.peregrinos}</th><th scope="col" className="n">{t.col.poblacion}</th>
              <th scope="col" className="n">{t.col.tiempo}</th>
            </tr>
          </thead>
          <tbody>
            {sectores.map(([k, m]) => {
              // claves internas del informe del modelo: la API no las traduce
              const s = m.val_camino["Score"] as Metrica | undefined;
              const per = m.val_camino["Solo peregrinos"] as Metrica | undefined;
              const pob = m.val_camino["Solo población a 2 km"] as Metrica | undefined;
              const tiempo = m.val_tiempo?.["Score"] as Metrica | undefined;
              return (
                <tr key={k}>
                  <td>{m.nombre}</td>
                  <td className="n">{num(m.aperturas)}</td>
                  <td className="n">{dec(s?.auc)} ({tx.comun.rango(dec(s?.auc_ic95?.[0]), dec(s?.auc_ic95?.[1]))})</td>
                  <td className="n">{dec(s?.ap)}</td>
                  <td className="n">{pct(s?.prevalencia, 1)}</td>
                  <td className="n">{dec(per?.auc)}</td>
                  <td className="n">{dec(pob?.auc)}</td>
                  <td className="n">{dec(tiempo?.auc)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="nota">{t.nota}</p>
      <p>
        <strong>{t.noDice}</strong>{t.noDiceResto}
      </p>
      {sectores.some(([, m]) => m.benchmark_etapa1) && (
        <details className="bloque plegable">
          <summary><h3>{t.tecnico.summary}</h3></summary>
          {sectores.map(([k, m]) => (
            <div key={k} className="ml-detalle-sector">
              <h4>{m.nombre}</h4>
              {m.benchmark_etapa1 && (
                <>
                  <p className="nota"><strong>{t.tecnico.etapa1H3}</strong></p>
                  <div tabIndex={0} role="region" aria-label={`${m.nombre} ${t.tecnico.etapa1H3}`} className="tabla-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th scope="col">{t.tecnico.colModelo}</th>
                          <th scope="col" className="n">{t.tecnico.colDev}</th>
                          <th scope="col" className="n">{t.tecnico.colMae}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(m.benchmark_etapa1).map(([mod, val]) => (
                          <tr key={mod} className={mod === m.ganador_etapa1 ? "fila-ganadora" : undefined}>
                            <th scope="row" translate="no">
                              {mod}
                              {mod === m.ganador_etapa1 && <span className="visualmente-oculto"> ★</span>}
                            </th>
                            <td className="n">{dec(val.devianza_poisson, 3)}</td>
                            <td className="n">{dec(val.mae, 3)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              {m.benchmark_etapa2 && (
                <>
                  <p className="nota"><strong>{t.tecnico.etapa2H3}</strong></p>
                  <div tabIndex={0} role="region" aria-label={`${m.nombre} ${t.tecnico.etapa2H3}`} className="tabla-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th scope="col">{t.tecnico.colModelo}</th>
                          <th scope="col" className="n">{t.col.auc}</th>
                          <th scope="col" className="n">{t.col.ap}</th>
                          <th scope="col" className="n">{t.tecnico.colBrier}</th>
                          <th scope="col" className="n">{t.tecnico.colEce}</th>
                          <th scope="col" className="n">{t.tecnico.colTop10}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(m.benchmark_etapa2).map(([mod, val]) => (
                          <tr key={mod} className={mod === m.ganador_etapa2 ? "fila-ganadora" : undefined}>
                            <th scope="row" translate="no">
                              {mod}
                              {mod === m.ganador_etapa2 && <span className="visualmente-oculto"> ★</span>}
                            </th>
                            <td className="n">{dec(val.auc, 3)}</td>
                            <td className="n">{dec(val.ap, 3)}</td>
                            <td className="n">{dec(val.brier ?? null, 4)}</td>
                            <td className="n">{dec(val.ece ?? null, 4)}</td>
                            <td className="n">{pct(val.top10)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              {m.ablacion && (
                <>
                  <p className="nota"><strong>{t.tecnico.ablacionH3}</strong></p>
                  <div tabIndex={0} role="region" aria-label={`${m.nombre} ${t.tecnico.ablacionH3}`} className="tabla-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th scope="col">{t.tecnico.colBloque}</th>
                          <th scope="col" className="n">{t.tecnico.colDev}</th>
                          <th scope="col" className="n">{t.col.auc}</th>
                          <th scope="col" className="n">{t.col.ap}</th>
                          <th scope="col" className="n">{t.tecnico.colBrier}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(m.ablacion).map(([bl, val]) => (
                          <tr key={bl}>
                            <th scope="row">{bl}</th>
                            <td className="n">{dec(val.devianza_lambda, 3)}</td>
                            <td className="n">{dec(val.auc, 3)}</td>
                            <td className="n">{dec(val.ap, 3)}</td>
                            <td className="n">{dec(val.brier, 4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              {m.val_slices && (
                <>
                  <p className="nota"><strong>{t.tecnico.slicesH3}</strong></p>
                  <div tabIndex={0} role="region" aria-label={`${m.nombre} ${t.tecnico.slicesH3}`} className="tabla-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th scope="col">{t.tecnico.colSlice}</th>
                          <th scope="col" className="n">{t.col.aperturas}</th>
                          <th scope="col" className="n">{t.col.auc}</th>
                          <th scope="col" className="n">{t.col.ap}</th>
                          <th scope="col" className="n">{t.tecnico.colTop10}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(m.val_slices).map(([sl, val]) => (
                          <tr key={sl}>
                            <th scope="row">{t.tecnico.slices[sl] ?? sl}</th>
                            <td className="n">{num(val.n)}</td>
                            <td className="n">{dec(val.auc, 3)}</td>
                            <td className="n">{dec(val.ap, 3)}</td>
                            <td className="n">{pct(val.top10)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
