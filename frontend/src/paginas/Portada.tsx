// Portada: lo esencial a primera vista. Cuatro cifras de la afluencia (cuántos, hacia dónde va, cuándo), los
// mejores concellos para el negocio elegido y, debajo, la evolución por camino y la temporada. El detalle (mapa,
// simulador, fuentes) queda a un clic.
import { Link, Navigate } from "react-router-dom";
import { useAfluencia, useRanking, useRutas } from "../api/cliente";
import type { Afluencia, LugarRanking, Sector } from "../api/tipos";
import { useEstadoUrl } from "../estado/url";
import { Estacionalidad } from "../graficos/Estacionalidad";
import { useT } from "../i18n";
import { articuloSector, eur, eurResultado, km, num, pct, variacion } from "../util/formato";
import { SelectorSector } from "../componentes/SelectorSector";

export function Portada() {
  const { p, sector, ruta, fijar } = useEstadoUrl();
  const af = useAfluencia();
  const rk = useRanking(sector, ruta);
  const tx = useT();
  const t = tx.portada;
  // los enlaces antiguos al mapa (/?tramo=…) siguen funcionando
  if (p.has("tramo") || p.has("capa")) return <Navigate to={`/mapa?${p}`} replace />;

  return (
    <div className="pagina portada">
      <header className="portada-cabecera">
        <h1>{t.h1}</h1>
        <p className="entrada">{t.entrada}</p>
      </header>

      {af.isError && <p className="aviso error" role="alert">{af.error.message}</p>}
      {!af.data && af.isLoading && <p className="cargando">{tx.comun.calculando}</p>}
      {af.data && <Cifras a={af.data} />}

      <section aria-labelledby="rk-t" className="bloque ranking">
        <div className="titulo-con-accion">
          <h2 id="rk-t">{t.ranking.h2}</h2>
          <Link to={`/mapa?sector=${sector}&capa=indice`}>{t.ranking.verMapa}</Link>
        </div>
        <div className="ranking-controles">
          <SelectorSector sector={sector} alCambiar={(s) => fijar({ sector: s }, { reemplazar: true })} />
          <FiltroRuta ruta={ruta} alCambiar={(r) => fijar({ ruta: r }, { reemplazar: true })} />
        </div>
        {rk.isError && <p className="aviso error" role="alert">{rk.error.message}</p>}
        {!rk.data && rk.isLoading && <p className="cargando">{tx.comun.calculando}</p>}
        {rk.data && (
          <div className={rk.isFetching ? "actualizando" : undefined} aria-busy={rk.isFetching}>
            <p className="ranking-resumen" aria-live="polite">
              {rk.data.positivos > 0
                ? t.ranking.resumen(num(rk.data.positivos), num(rk.data.lugares), articuloSector(sector))
                : t.ranking.ninguno(num(rk.data.lugares), articuloSector(sector))}
            </p>
            <ListaRanking lugares={rk.data.mejores} sector={sector} />
            <p className="nota">{t.ranking.nota}</p>
          </div>
        )}
      </section>

      {af.data && (
        <div className="portada-columnas">
          <section aria-labelledby="rutas-t" className="bloque">
            <h2 id="rutas-t">{t.rutas.h2(af.data.anios[0]!, af.data.anios.at(-1)!)}</h2>
            <TablaRutas a={af.data} />
          </section>
          <section aria-labelledby="est-t" className="bloque">
            <h2 id="est-t">{t.estacional.h2}</h2>
            <Estacionalidad meses={af.data.meses} anios={af.data.anios} />
          </section>
        </div>
      )}
      <p className="nota">{t.fuente} <Link to="/fuentes">{t.verFuentes}</Link></p>
      <p className="aviso"><strong>{tx.comun.noAsesoramiento}</strong> {t.avisoRangos}</p>
    </div>
  );
}

function Cifras({ a }: { a: Afluencia }) {
  const t = useT().portada.cifras;
  const MESES = useT().meses;
  const [primero, ultimo] = [a.anios[0]!, a.anios.at(-1)!];
  const crece = [...a.rutas].filter((r) => r.variacion != null && (r.anios[ultimo] ?? 0) >= 5000)
    .sort((x, y) => y.variacion! - x.variacion!)[0];
  const e = a.estacionalidad;
  return (
    <dl className="cifras">
      <div>
        <dt>{t.total(ultimo)}</dt>
        <dd className="cifra">{num(a.total[ultimo])}</dd>
        <dd className="cifra-delta">{t.desde(variacion(a.variacion_total), primero)}</dd>
      </div>
      {crece && (
        <div>
          <dt>{t.crece}</dt>
          <dd className="cifra cifra-texto">{crece.nombre}</dd>
          <dd className="cifra-delta">{t.desde(variacion(crece.variacion), primero)}</dd>
        </div>
      )}
      <div>
        <dt>{t.temporada}</dt>
        <dd className="cifra">{pct(e.cuota_temporada)}</dd>
        <dd className="cifra-delta">{t.temporadaMeses(e.meses_temporada.map((m) => MESES[m - 1]).join(", "))}</dd>
      </div>
      <div>
        <dt>{t.invierno}</dt>
        <dd className="cifra">{pct(e.cuota_nov_feb)}</dd>
        <dd className="cifra-delta">{t.pico(MESES[e.mes_pico - 1]!, e.pico_sobre_valle == null ? "—" : num(e.pico_sobre_valle), MESES[e.mes_valle - 1]!)}</dd>
      </div>
    </dl>
  );
}

function FiltroRuta({ ruta, alCambiar }: { ruta: string | null; alCambiar: (r: string | null) => void }) {
  const rutas = useRutas();
  const t = useT().portada.ranking;
  return (
    <label className="campo campo-linea">
      {t.camino}
      <select name="ruta" value={ruta ?? ""} onChange={(e) => alCambiar(e.target.value || null)}>
        <option value="">{t.todos}</option>
        {(rutas.data ?? []).map((r) => <option key={r.ruta_id} value={r.ruta_id}>{r.nombre}</option>)}
      </select>
    </label>
  );
}

function ListaRanking({ lugares, sector }: { lugares: LugarRanking[]; sector: Sector }) {
  const tx = useT();
  const t = tx.portada.ranking;
  const escala = Math.max(1, ...lugares.flatMap((l) => l.resultado_mes.map(Math.abs)));
  return (
    <ol className="ranking-lista">
      {lugares.map((l, i) => (
        <li key={`${l.municipio}-${l.ruta_id}`}>
          <span className="rk-pos" aria-hidden="true">{i + 1}</span>
          <div className="rk-lugar">
            <span className="rk-lugar-cabeza">
              <strong>{l.municipio ?? l.lugar}</strong>
              {l.es_fin_etapa && <span className="etiqueta-etapa">{t.finalEtapa}</span>}
            </span>
            <span className="nota">{t.donde(l.lugar, l.ruta, km(l.km_santiago))}</span>
          </div>
          <div className="rk-res">
            <span className={l.resultado >= 0 ? "rk-cifra gana" : "rk-cifra pierde"}>{eurResultado(l.resultado, l.ventas)}</span>
            <span className="nota">
              {l.probabilidad_rentable != null ? t.probBeneficio(pct(l.probabilidad_rentable)) : t.alAnio}
            </span>
          </div>
          <div className="rk-meses">
            <MiniMeses l={l} escala={escala} />
            <span className="nota">{t.mesesCubren(l.meses_cubren, l.meses_abiertos.filter(Boolean).length)}</span>
          </div>
          <div className="rk-extra nota">
            {sector === "albergue" ? t.plazas5km(num(l.plazas_albergue_5km)) : t.competidores(num(l.competidores_1km))}
            {", "}{t.peregrinos(num(l.peregrinos))}
            {l.limitado_capacidad && <>{", "}{t.tope}</>}
          </div>
          <Link className="boton secundario rk-ir" to={`/analizar?tramo=${l.tramo_id}&sector=${sector}`}
            aria-label={t.simularAria(l.municipio ?? l.lugar)}>{t.simular}</Link>
        </li>
      ))}
    </ol>
  );
}

/** Doce barras finas del resultado de cada mes (azul gana, óxido pierde), con la misma escala en toda la lista. */
function MiniMeses({ l, escala }: { l: LugarRanking; escala: number }) {
  const tx = useT();
  const MESES = tx.meses;
  const w = 7, gap = 2, alto = 32, medio = alto / 2;
  const ancho = 12 * (w + gap) - gap;
  const pierde = l.resultado_mes.map((v, i) => (l.meses_abiertos[i] && v < 0 ? MESES[i] : null)).filter(Boolean);
  return (
    <svg width={ancho} height={alto} role="img" className="mini-meses"
      aria-label={tx.portada.ranking.miniAria(l.meses_cubren, pierde.join(", "))}>
      <line x1="0" x2={ancho} y1={medio} y2={medio} stroke="var(--linea-fuerte)" />
      {l.resultado_mes.map((v, i) => {
        const x = i * (w + gap);
        if (!l.meses_abiertos[i]) return <rect key={i} x={x} y={medio - 1} width={w} height="2" fill="var(--linea-fuerte)"><title>{MESES[i]}: {tx.graficoMensual.cerrado}</title></rect>;
        const h = Math.max(1.5, (Math.abs(v) / escala) * (medio - 1));
        return (
          <rect key={i} x={x} y={v >= 0 ? medio - h : medio} width={w} height={h} rx="1.5"
            fill={v >= 0 ? "var(--dato-gana)" : "var(--dato-pierde)"}>
            <title>{MESES[i]}: {eur(v)}</title>
          </rect>
        );
      })}
    </svg>
  );
}

function TablaRutas({ a }: { a: Afluencia }) {
  const t = useT().portada.rutas;
  const [primero, ultimo] = [a.anios[0]!, a.anios.at(-1)!];
  const max = Math.max(...a.rutas.map((r) => r.anios[ultimo] ?? 0));
  return (
    <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.caption(primero, ultimo)}>
      <table className="tabla-rutas-af">
        <caption className="visualmente-oculto">{t.caption(primero, ultimo)}</caption>
        <thead>
          <tr>
            <th scope="col">{t.camino}</th>
            <th scope="col" className="n">{ultimo}</th>
            <th scope="col"><span className="visualmente-oculto">{t.barra}</span></th>
            <th scope="col" className="n">{t.cambio(primero)}</th>
          </tr>
        </thead>
        <tbody>
          {a.rutas.map((r) => (
            <tr key={r.ruta_id}>
              <th scope="row"><Link to={`/analizar?vista=ruta&ruta=${r.ruta_id}`}>{r.nombre}</Link></th>
              <td className="n">{num(r.anios[ultimo])}</td>
              <td className="celda-barra" aria-hidden="true">
                <span style={{ width: `${((r.anios[ultimo] ?? 0) / max) * 100}%` }} />
              </td>
              <td className="n">{variacion(r.variacion)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">{t.total}</th>
            <td className="n">{num(a.total_rutas?.[ultimo])}</td>
            <td />
            <td className="n">{variacion(a.variacion_rutas)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
