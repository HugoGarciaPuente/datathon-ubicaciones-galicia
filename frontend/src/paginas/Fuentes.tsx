import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { useFuentes } from "../api/cliente";
import type { Fuente, Fuentes as TFuentes, Metrica } from "../api/tipos";
import { LeyendaOrigen } from "../componentes/Origen";
import { km, num, pct } from "../util/formato";

const TIPO: Record<Fuente["tipo"], string> = {
  oficial: "Estadística oficial",
  registro: "Registro administrativo",
  colaborativo: "Datos colaborativos",
  estimacion: "Estimación propia",
  referencia: "Referencia publicada",
};

const dec = (x: number | null | undefined, d = 2) =>
  x == null ? "—" : new Intl.NumberFormat("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d }).format(x);

const FECHA = new Intl.DateTimeFormat("es-ES", { dateStyle: "long" });
const fecha = (iso: string) => (/^\d{4}-\d{2}-\d{2}$/.test(iso) ? FECHA.format(new Date(`${iso}T12:00:00`)) : iso);

export function Fuentes() {
  const consulta = useFuentes();
  const { hash } = useLocation();
  const d = consulta.data;
  useEffect(() => {
    if (d && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [d, hash]);

  return (
    <div className="pagina pagina-texto">
      <header>
        <h1>Fuentes y método</h1>
        <p>
          Cada cifra de esta web dice de dónde sale. Aquí está la lista completa, con su licencia, su fecha y sus límites, y cómo se
          calculan las estimaciones.
        </p>
      </header>

      <section className="bloque" aria-labelledby="tipos-t">
        <h2 id="tipos-t">Tres tipos de cifra, siempre separados</h2>
        <LeyendaOrigen />
      </section>

      {consulta.isError && <p className="aviso error">{consulta.error.message}</p>}
      {d && (
        <>
          <section className="bloque" aria-labelledby="f-t">
            <h2 id="f-t">Fuentes</h2>
            <p className="nota">Datos cargados el {FECHA.format(new Date(d.fecha_carga))}.</p>
            <div className="fuentes">
              {d.fuentes.map((f) => (
                <article key={f.fuente_id} id={`fuente-${f.fuente_id}`} className="fuente-ficha">
                  <h3>{f.nombre}</h3>
                  <p className="nota">{TIPO[f.tipo]}. {f.organismo}.</p>
                  <dl>
                    <dt>Licencia</dt><dd>{f.licencia}</dd>
                    <dt>Datos de</dt><dd>{f.fecha_datos}</dd>
                    <dt>Consultado</dt><dd>{fecha(f.fecha_consulta)}</dd>
                    <dt>Cómo se usa</dt><dd>{f.metodo}</dd>
                    <dt>Límites</dt><dd>{f.limitaciones}</dd>
                    {f.atribucion && (<><dt>Atribución</dt><dd>{f.atribucion}</dd></>)}
                  </dl>
                  {f.url && /^https:\/\//.test(f.url) && <a href={f.url} rel="noopener noreferrer" target="_blank">Ir a la fuente<span className="visualmente-oculto"> (se abre en otra pestaña)</span></a>}
                </article>
              ))}
            </div>
          </section>

          <Flujo d={d} />
          <Modelo d={d} />
        </>
      )}

      <section className="bloque" aria-labelledby="viab-t">
        <h2 id="viab-t">Cómo se calcula la viabilidad</h2>
        <ol className="pasos">
          <li><strong>Clientes peregrinos.</strong> Peregrinos que pasan al año × reparto mensual oficial × parte que entra (la captura del sector) ÷ (competidores a 300 m + 1). En un albergue, en cambio, se parte de la ocupación media de los albergues de Galicia de cada mes (INE, EOA).</li>
          <li><strong>Clientes locales.</strong> Un supuesto por día abierto, que puedes cambiar.</li>
          <li><strong>Ventas.</strong> Clientes × precio o ticket medio, solo los meses abiertos.</li>
          <li><strong>Costes.</strong> Coste variable sobre ventas, personal (coste laboral oficial del sector, INE ETCL) todo el año, alquiler y otros fijos.</li>
          <li><strong>Escenarios.</strong> El pesimista y el optimista multiplican demanda, precio y costes. Por eso el resultado es un rango, no una cifra.</li>
          <li><strong>Redondeo.</strong> Las cifras estimadas van a dos cifras significativas: más decimales darían una precisión falsa.</li>
          <li><strong>Sensibilidad.</strong> Cada supuesto se mueve un 20 % arriba y abajo con el resto quieto; la barra más larga es lo primero que hay que afinar.</li>
        </ol>
        <p className="aviso"><strong>No es asesoramiento financiero.</strong> Es una primera criba para decidir dónde merece la pena hacer un plan de empresa de verdad.</p>
      </section>

      <section className="bloque" aria-labelledby="lic-t">
        <h2 id="lic-t">Licencias y uso de los datos</h2>
        <ul className="lista">
          <li><strong>Oficina del Peregrino.</strong> Su web reserva todos los derechos. Usamos solo cifras agregadas, citadas, para calcular el flujo; no redistribuimos su base de datos. Uso pendiente de autorización expresa.</li>
          <li><strong>INE.</strong> Reutilización libre citando la fuente (CC BY 4.0).</li>
          <li><strong>REAT, Xunta de Galicia.</strong> CC BY-SA 4.0. Mostramos tipo, plazas y fecha de alta; no mostramos el nombre del titular, que puede ser una persona física.</li>
          <li><strong>OpenStreetMap.</strong> © colaboradores de OpenStreetMap, ODbL 1.0. Las tablas derivadas que publiquemos con datos de OSM se ofrecerán con la misma licencia y por separado de los datos del REAT.</li>
          <li><strong>Mapa base.</strong> OpenFreeMap con datos de OpenMapTiles y OpenStreetMap. Servicio gratuito sin garantía de disponibilidad.</li>
        </ul>
      </section>
    </div>
  );
}

function Flujo({ d }: { d: TFuentes }) {
  const filas = [...d.flujo].sort((a, b) => b.compostelas_2025 - a.compostelas_2025);
  return (
    <section className="bloque" aria-labelledby="flujo-t">
      <h2 id="flujo-t">Cómo se estima cuántos peregrinos pasan por cada punto</h2>
      <p>
        La Oficina del Peregrino publica las compostelas por ruta y por lugar de inicio. Cada peregrino recorre su ruta desde donde
        empezó hasta Santiago: un punto suma a todos los que empezaron aguas arriba. Quien entra en Galicia desde fuera se cuenta
        desde la frontera. Donde dos rutas se juntan, sus flujos se suman.
      </p>
      <p className="nota">
        Es un mínimo: no cuenta a quien no pide la compostela ni a quien hace solo un trozo sin llegar a Santiago. Las variantes sin
        flujo asignado salen en gris en el mapa.
      </p>
      <div className="tabla-scroll">
        <table>
          <caption className="visualmente-oculto">Inicios oficiales de 2025 dentro de Galicia y entradas desde fuera</caption>
          <thead><tr><th>Lugar de inicio o entrada</th><th>Ruta</th><th className="n">Compostelas 2025</th><th className="n">Km a Santiago</th></tr></thead>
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
  const sectores = Object.entries(d.modelo);
  return (
    <section className="bloque" aria-labelledby="modelo" id="modelo">
      <h2>El índice de oportunidad y cómo se ha validado</h2>
      <p>
        Un modelo (gradient boosting de Poisson) aprende cuántos negocios de cada tipo «caben» en cada punto según la población,
        los peregrinos, los edificios y la oferta cercana. Después se comprueba si anticipa dónde abrieron negocios nuevos.
        Se valida fuera de muestra: entrenado sin la ruta que se evalúa, y entrenado con el pasado para predecir aperturas
        posteriores.
      </p>
      <div className="tabla-scroll">
        <table>
          <caption className="visualmente-oculto">Capacidad del índice para anticipar aperturas frente a alternativas simples</caption>
          <thead>
            <tr>
              <th>Tipo</th><th className="n">Aperturas</th><th className="n">AUC (IC 95 %)</th><th className="n">Precisión media</th>
              <th className="n">Si se abriera al azar</th><th className="n">Solo peregrinos (AUC)</th><th className="n">Solo población (AUC)</th>
              <th className="n">Prueba en el tiempo (AUC)</th>
            </tr>
          </thead>
          <tbody>
            {sectores.map(([k, m]) => {
              const s = m.val_camino["Score"] as Metrica | undefined;
              const per = m.val_camino["Solo peregrinos"] as Metrica | undefined;
              const pob = m.val_camino["Solo población a 2 km"] as Metrica | undefined;
              const t = m.val_tiempo?.["Score"] as Metrica | undefined;
              return (
                <tr key={k}>
                  <td>{m.nombre}</td>
                  <td className="n">{num(m.aperturas)}</td>
                  <td className="n">{dec(s?.auc)} ({dec(s?.auc_ic95?.[0])} a {dec(s?.auc_ic95?.[1])})</td>
                  <td className="n">{dec(s?.ap)}</td>
                  <td className="n">{pct(s?.prevalencia, 1)}</td>
                  <td className="n">{dec(per?.auc)}</td>
                  <td className="n">{dec(pob?.auc)}</td>
                  <td className="n">{dec(t?.auc)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="nota">
        AUC: probabilidad de que un punto donde se abrió un negocio puntúe más que uno donde no (0,5 es azar, 1 es perfecto).
        Precisión media: compárala con la tasa de aperturas al azar de la columna siguiente. Aperturas: altas en OSM entre extractos
        (bares, restaurantes, tiendas) o en el REAT (alojamientos), por lo que una alta puede ser un negocio antiguo mapeado tarde.
      </p>
      <p>
        <strong>Lo que el índice no dice.</strong> Mide dónde suelen abrirse negocios, no si ganan dinero: no hay datos públicos de
        cierres ni de cuentas por local. Por eso la viabilidad se calcula aparte, con escenarios y supuestos visibles.
      </p>
    </section>
  );
}
