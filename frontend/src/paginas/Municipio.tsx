import { Link, useParams } from "react-router-dom";
import { useFichaMunicipio } from "../api/cliente";
import { useT } from "../i18n";
import { eur, km, num, variacion } from "../util/formato";

export function Municipio() {
  const { ine } = useParams();
  const valido = !!ine && /^\d{5}$/.test(ine);
  const consulta = useFichaMunicipio(valido ? ine : undefined);
  const tx = useT();
  const t = tx.municipio;
  if (!valido) return <div className="pagina"><h1>{t.migas}</h1><p className="aviso error" role="alert">{t.invalido}</p></div>;
  if (consulta.isError) return <div className="pagina"><h1>{t.migas}</h1><p className="aviso error" role="alert">{consulta.error.message}</p></div>;
  const d = consulta.data;
  if (!d) return <div className="pagina"><h1>{t.migas}</h1><p className="cargando">{t.cargando}</p></div>;
  const m = d.municipio;
  const ref = d.camino[0];

  return (
    <div className="pagina">
      <header>
        <p className="nota"><Link to="/mapa">{tx.app.nav.mapa}</Link> / {t.migas}</p>
        <div className="municipio-titulo-linea">
          <h1>{m.nombre}</h1>
          {m.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
        </div>
        <p>{m.provincia}. {d.camino.length ? t.cruza(d.camino.map((c) => c.nombre).join(", ")) : t.noCruza}</p>
      </header>

      <dl className="cifras">
        <div>
          <dt>{t.habitantes(m.poblacion_anio)}</dt>
          <dd>{num(m.poblacion)}</dd>
          <dd className="fuente">{t.fuentePadron}</dd>
        </div>
        <div>
          <dt>{t.empresas(m.empresas_anio)}</dt>
          <dd>{num(m.empresas)}</dd>
          <dd className="fuente">{t.fuenteDirce}</dd>
        </div>
        <div>
          <dt>{t.comercio}</dt>
          <dd>{num(m.empresas_comercio_transporte_hosteleria)}</dd>
          <dd className="fuente">{t.fuenteDirce}</dd>
        </div>
        <div>
          <dt>{t.renta(m.renta_anio)}</dt>
          <dd>{eur(m.renta_persona_eur)}</dd>
          <dd className="fuente">{t.fuenteRenta}</dd>
        </div>
        {m.plazas_turisticas != null && (
          <div>
            <dt>{t.plazasTuristicas}</dt>
            <dd>{num(m.plazas_turisticas)}</dd>
            <dd className="fuente">{t.fuenteVte}</dd>
          </div>
        )}
        {m.crecimiento_neto_emp != null && (
          <div>
            <dt>{t.dinamismoEmp}</dt>
            <dd>{variacion(m.crecimiento_neto_emp / 100)}</dd>
            <dd className="fuente">{t.fuenteCodem}</dd>
          </div>
        )}
        {m.saldo_migratorio != null && (
          <div>
            <dt>{t.saldoMig}</dt>
            <dd>{m.saldo_migratorio > 0 ? `+${num(m.saldo_migratorio)}` : num(m.saldo_migratorio)}</dd>
            <dd className="fuente">{t.fuenteEmcr}</dd>
          </div>
        )}
      </dl>

      {d.camino.length > 0 && (
        <section className="bloque" aria-labelledby="mc-t">
          <h2 id="mc-t">{t.caminoH2}</h2>
          <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.caminoH2}>
            <table>
              <thead><tr><th scope="col">{t.col.ruta}</th><th scope="col" className="n">{t.col.kmSantiago}</th><th scope="col" className="n">{t.col.media}</th><th scope="col" className="n">{t.col.masPaso}</th><th scope="col">{t.col.analizar}</th></tr></thead>
              <tbody>
                {d.camino.map((c) => (
                  <tr key={c.ruta_id}>
                    <td>
                      <Link to={`/analizar?vista=ruta&ruta=${c.ruta_id}`}>{c.nombre}</Link>
                      {c.es_fin_etapa && <> <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span></>}
                    </td>
                    <td className="n">{tx.comun.rango(km(c.km_hasta), km(c.km_desde))}</td>
                    <td className="n">{num(c.peregrinos)}</td>
                    <td className="n">{num(c.peregrinos_max)}</td>
                    <td><Link to={`/analizar?tramo=${c.tramo_referencia}`} aria-label={`${t.col.analizar} ${c.nombre}`}>{t.col.masPaso}</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="nota">{t.notaPeregrinos}</p>
        </section>
      )}

      <section className="bloque" aria-labelledby="mo-t">
        <h2 id="mo-t">{t.ofertaH2}</h2>
        {d.oferta.length === 0 ? <p>{t.sinOferta}</p> : (
          <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.ofertaH2}>
            <table>
              <thead><tr><th scope="col">{t.colOferta.tipo}</th><th scope="col" className="n">{t.colOferta.negocios}</th><th scope="col" className="n">{t.colOferta.plazas}</th></tr></thead>
              <tbody>
                {d.oferta.map((o) => (
                  <tr key={o.clave}>
                    <td>{t.oferta[o.clave] ?? o.clave}</td>
                    <td className="n">{num(o.negocios)}</td>
                    <td className="n">{o.plazas ? num(o.plazas) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="nota">{t.notaOferta}</p>
      </section>

      {ref && (
        <section className="bloque acciones">
          <Link className="boton" to={`/analizar?tramo=${ref.tramo_referencia}&sector=albergue`}>{t.analizarAlbergue(m.nombre)}</Link>
          <Link className="boton secundario" to={`/analizar?tramo=${ref.tramo_referencia}&sector=bar`}>{t.analizarBar}</Link>
          <Link className="boton secundario" to={`/mapa?tramo=${ref.tramo_referencia}`}>{tx.comun.verEnMapa}</Link>
        </section>
      )}
    </div>
  );
}
