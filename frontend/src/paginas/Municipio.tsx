import { Link, useParams } from "react-router-dom";
import { useFichaMunicipio } from "../api/cliente";
import { eur, km, num } from "../util/formato";

const NOMBRE_OFERTA: Record<string, string> = {
  bar: "Bares",
  restaurante: "Restaurantes",
  tienda: "Tiendas de alimentación",
  farmacia: "Farmacias",
  albergue: "Albergues (OSM)",
  "alojamiento:albergue": "Albergues (REAT)",
  "alojamiento:hotel": "Hoteles (REAT)",
  "alojamiento:pension": "Pensiones (REAT)",
  "alojamiento:rural": "Turismo rural (REAT)",
  "alojamiento:vivienda": "Viviendas de uso turístico (REAT)",
  "alojamiento:apartamento": "Apartamentos turísticos (REAT)",
};

export function Municipio() {
  const { ine } = useParams();
  const valido = !!ine && /^\d{5}$/.test(ine);
  const consulta = useFichaMunicipio(valido ? ine : undefined);
  if (!valido) return <div className="pagina"><p className="aviso error">Código de municipio no válido.</p></div>;
  if (consulta.isError) return <div className="pagina"><p className="aviso error">{consulta.error.message}</p></div>;
  const d = consulta.data;
  if (!d) return <div className="pagina"><p className="cargando">Cargando el municipio…</p></div>;
  const m = d.municipio;
  const ref = d.camino[0];

  return (
    <div className="pagina">
      <header>
        <p className="nota"><Link to="/">Mapa</Link> / Municipio</p>
        <h1>{m.nombre}</h1>
        <p>{m.provincia}. {d.camino.length ? `El Camino lo cruza por ${d.camino.map((c) => c.nombre).join(", ")}.` : "No lo cruza ninguna de las rutas con eje."}</p>
      </header>

      <dl className="cifras">
        <div>
          <dt>Habitantes ({m.poblacion_anio})</dt>
          <dd>{num(m.poblacion)}</dd>
          <dd className="fuente">Dato oficial: INE, padrón continuo (tabla 29005)</dd>
        </div>
        <div>
          <dt>Empresas ({m.empresas_anio})</dt>
          <dd>{num(m.empresas)}</dd>
          <dd className="fuente">Dato oficial: INE, DIRCE (tabla 4721)</dd>
        </div>
        <div>
          <dt>De comercio, transporte y hostelería</dt>
          <dd>{num(m.empresas_comercio_transporte_hosteleria)}</dd>
          <dd className="fuente">Dato oficial: INE, DIRCE (tabla 4721)</dd>
        </div>
        <div>
          <dt>Renta neta media por persona ({m.renta_anio})</dt>
          <dd>{eur(m.renta_persona_eur)}</dd>
          <dd className="fuente">Dato oficial: INE, Atlas de distribución de renta (tabla 30824)</dd>
        </div>
      </dl>

      {d.camino.length > 0 && (
        <section className="bloque" aria-labelledby="mc-t">
          <h2 id="mc-t">El Camino a su paso</h2>
          <div className="tabla-scroll">
            <table>
              <thead><tr><th>Ruta</th><th className="n">Km a Santiago</th><th className="n">Peregrinos al año, media</th><th className="n">En el punto de más paso</th><th>Analizar</th></tr></thead>
              <tbody>
                {d.camino.map((c) => (
                  <tr key={c.ruta_id}>
                    <td><Link to={`/perfil?ruta=${c.ruta_id}`}>{c.nombre}</Link></td>
                    <td className="n">{km(c.km_hasta)} a {km(c.km_desde)}</td>
                    <td className="n">{num(c.peregrinos)}</td>
                    <td className="n">{num(c.peregrinos_max)}</td>
                    <td><Link to={`/simulador?tramo=${c.tramo_referencia}`}>En el punto de más paso</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="nota">Peregrinos: estimación del modelo de flujo a partir de las compostelas de 2025 (Oficina del Peregrino).</p>
        </section>
      )}

      <section className="bloque" aria-labelledby="mo-t">
        <h2 id="mo-t">Oferta a 300 m o menos del Camino</h2>
        {d.oferta.length === 0 ? <p>No hay negocios registrados junto al Camino en este municipio.</p> : (
          <div className="tabla-scroll">
            <table>
              <thead><tr><th>Tipo</th><th className="n">Negocios</th><th className="n">Plazas</th></tr></thead>
              <tbody>
                {d.oferta.map((o) => (
                  <tr key={o.clave}>
                    <td>{NOMBRE_OFERTA[o.clave] ?? o.clave}</td>
                    <td className="n">{num(o.negocios)}</td>
                    <td className="n">{o.plazas ? num(o.plazas) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="nota">Negocios de OpenStreetMap (noviembre de 2026, ODbL) y alojamientos del REAT de la Xunta (noviembre de 2026, CC BY-SA 4.0).</p>
      </section>

      {ref && (
        <section className="bloque acciones">
          <Link className="boton" to={`/simulador?tramo=${ref.tramo_referencia}&sector=albergue`}>Analizar un albergue en {m.nombre}</Link>
          <Link className="boton secundario" to={`/simulador?tramo=${ref.tramo_referencia}&sector=bar`}>Analizar un bar</Link>
          <Link className="boton secundario" to={`/?tramo=${ref.tramo_referencia}`}>Ver en el mapa</Link>
        </section>
      )}
    </div>
  );
}
