import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useComparar } from "../api/cliente";
import type { Analisis } from "../api/tipos";
import { Buscador } from "../componentes/Buscador";
import { cambiosComunes, useEstadoUrl } from "../estado/url";
import { RangosComparar } from "../graficos/RangosComparar";
import { useT } from "../i18n";
import { textos } from "../i18n/estado";
import { eur, km, num, pct, rangoEur, rangoMeses } from "../util/formato";
import { SelectorSector } from "../componentes/SelectorSector";

const MAX = 4;

function nombre(a: Analisis): string {
  const r = a.tramo.rutas[0];
  return `${a.tramo.lugar ?? a.tramo.municipio ?? textos().comun.puntoDelCamino}${r ? ` (km ${km(r.km_santiago)})` : ""}`;
}

/** Comparación dentro de «Analizar»: el punto abierto (fijo) más los que añada el usuario (`t` en la URL). */
export function VistaComparar({ tramoBase, base }: { tramoBase: number | null; base?: Analisis }) {
  const { p, sector, supuestos, escenarios, fijar } = useEstadoUrl();
  const extra = useMemo(
    () => (p.get("t") ?? "").split(",").filter((x) => /^\d{1,6}$/.test(x)).map(Number),
    [p],
  );
  const tramos = useMemo(
    () => [...new Set(tramoBase == null ? extra : [tramoBase, ...extra])].slice(0, MAX),
    [tramoBase, extra],
  );
  const consulta = useComparar(tramos, sector, supuestos, escenarios);
  const comunes = cambiosComunes(p).toString();
  const nCambios = Object.keys(supuestos).length + (escenarios ? 1 : 0);
  const cambiarSector = (s: string) => {
    // los supuestos de un sector no valen para otro (un bar no tiene plazas)
    const q: Record<string, string | null> = { sector: s };
    for (const k of p.keys()) if (k.startsWith("s.")) q[k] = null;
    fijar(q, { reemplazar: true });
  };
  // el punto abierto no va en `t`: ya está en `tramo`
  const poner = (lista: number[]) => {
    const resto = lista.filter((x) => x !== tramoBase);
    fijar({ t: resto.length ? resto.join(",") : null }, { reemplazar: true });
  };
  const puntos = consulta.data?.puntos ?? [];
  const tx = useT();
  const t = tx.comparar;
  const fl = t.filas;

  return (
    <section aria-labelledby="comparar-t">
      <h2 id="comparar-t" className="visualmente-oculto">{t.h1}</h2>
      <p className="nota vista-intro">
        {t.intro}
        {nCambios > 0 ? t.conCambios : t.sinCambios}
      </p>

      <div className="controles">
        {tramoBase == null && <SelectorSector sector={sector} alCambiar={cambiarSector} />}
        {tramos.length < MAX && (
          <Buscador soloLugares etiqueta={t.anadir}
            alElegir={(r) => r.tramo_id != null && !tramos.includes(r.tramo_id) && poner([...tramos, r.tramo_id])} />
        )}
      </div>

      {tramos.length > 0 && (
        <ul className="chips" aria-label={t.chipsAria}>
          {tramos.map((id) => {
            // con un solo punto aún no hay comparación: el nombre del tuyo sale de su análisis
            const a = puntos.find((x) => x.tramo.tramo_id === id) ?? (id === tramoBase ? base : undefined);
            return (
              <li key={id}>
                <span>{a ? nombre(a) : tx.comun.punto(id)}</span>
                {a?.tramo.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
                {id === tramoBase ? <span className="chip-fijo">{t.tuPunto}</span> : (
                  <button type="button" aria-label={a ? t.quitar(nombre(a)) : t.quitarPunto(id)} onClick={() => poner(tramos.filter((x) => x !== id))}>×</button>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {tramos.length < 2 && (
        <p className="aviso">{tramoBase == null ? t.minimoDos(<Link to="/mapa">{t.mapa}</Link>) : t.otroMas}</p>
      )}
      {consulta.isError && <p className="aviso error" role="alert">{consulta.error.message}</p>}
      {tramos.length >= 2 && !consulta.data && consulta.isLoading && <p className="cargando">{tx.comun.calculando}</p>}

      {puntos.length >= 2 && (
        <div className={consulta.isFetching ? "actualizando" : undefined} aria-busy={consulta.isFetching}>
          <section className="bloque">
            <RangosComparar puntos={puntos} nombres={puntos.map(nombre)} />
          </section>
          <section className="bloque" aria-labelledby="cmp-t">
            <h2 id="cmp-t">{t.puntoAPunto}</h2>
            <div className="tabla-scroll" tabIndex={0} role="region" aria-label={t.puntoAPunto}>
              <table className="tabla-comparar">
                <thead>
                  <tr>
                    <th scope="col"><span className="visualmente-oculto">{t.concepto}</span></th>
                    {puntos.map((a) => (
                      <th key={a.tramo.tramo_id} scope="col" className="n">
                        <span className="tabla-comparar-th">
                          <span>{nombre(a)}</span>
                          {a.tramo.es_fin_etapa && <span className="etiqueta-etapa">{tx.simulador.punto.finEtapa}</span>}
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <Fila t={fl.municipio} f={(a) => a.tramo.municipio ?? "—"} puntos={puntos} />
                  <Fila t={fl.ruta} f={(a) => a.tramo.rutas.map((r) => r.nombre).join(", ") || "—"} puntos={puntos} />
                  <Fila t={fl.finEtapa} f={(a) => (a.tramo.es_fin_etapa ? t.siFinEtapa : a.tramo.dist_fin_etapa_km != null ? t.aKmEtapa(km(a.tramo.dist_fin_etapa_km)) : "—")} puntos={puntos} />
                  <Fila t={fl.peregrinos} f={(a) => num(a.supuestos.find((s) => s.clave === "peregrinos_anuales")?.valor as number)} puntos={puntos} />
                  <Fila t={fl.agosto} f={(a) => num(a.tramo.peregrinos_dia_pico)} puntos={puntos} />
                  <Fila t={fl.competidores} f={(a) => num(a.competencia.a_1km)} puntos={puntos} />
                  <Fila t={fl.rango} f={(a) => rangoEur(a.rango_resultado[0], a.rango_resultado[1])} puntos={puntos} fuerte />
                  <Fila t={fl.base} f={(a) => eur(a.resultados.base.resultado)} puntos={puntos} />
                  <Fila t={fl.ventas} f={(a) => eur(a.resultados.base.ventas)} puntos={puntos} />
                  <Fila t={fl.margen} f={(a) => (a.resultados.base.margen == null ? "—" : pct(a.resultados.base.margen))} puntos={puntos} />
                  <Fila t={fl.recuperar} f={(a) => (a.rango_recuperacion_meses.every((x) => x == null) ? tx.comun.noSeRecupera : rangoMeses(...a.rango_recuperacion_meses))} puntos={puntos} />
                  <tr>
                    <th scope="row">{fl.detalle}</th>
                    {puntos.map((a) => (
                      <td key={a.tramo.tramo_id} className="n">
                        {a.tramo.tramo_id === tramoBase ? <span className="nota">{t.tuPunto}</span> : (
                          <Link to={`/analizar?tramo=${a.tramo.tramo_id}&sector=${sector}${comunes ? `&${comunes}` : ""}`}>{tx.comun.abrirSimulador}</Link>
                        )}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="nota">{t.notaFinal(nCambios > 0)}</p>
          </section>
        </div>
      )}
    </section>
  );
}

function Fila({ t, f, puntos, fuerte }: { t: string; f: (a: Analisis) => string; puntos: Analisis[]; fuerte?: boolean }) {
  return (
    <tr className={fuerte ? "fila-total" : undefined}>
      <th scope="row">{t}</th>
      {puntos.map((a) => <td key={a.tramo.tramo_id} className="n">{f(a)}</td>)}
    </tr>
  );
}
