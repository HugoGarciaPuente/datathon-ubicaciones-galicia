import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useComparar } from "../api/cliente";
import type { Analisis } from "../api/tipos";
import { Buscador } from "../componentes/Buscador";
import { useEstadoUrl } from "../estado/url";
import { RangosComparar } from "../graficos/RangosComparar";
import { eur, km, num, pct, rangoEur, rangoMeses } from "../util/formato";
import { SelectorSector } from "./Simulador";

const MAX = 4;

function nombre(a: Analisis): string {
  const r = a.tramo.rutas[0];
  return `${a.tramo.lugar ?? a.tramo.municipio ?? "Punto"}${r ? ` (km ${km(r.km_santiago)})` : ""}`;
}

export function Comparar() {
  const { p, sector, supuestos, fijar } = useEstadoUrl();
  const tramos = useMemo(
    () => [...new Set((p.get("t") ?? "").split(",").filter((x) => /^\d{1,6}$/.test(x)).map(Number))].slice(0, MAX),
    [p],
  );
  const consulta = useComparar(tramos, sector, supuestos);
  const poner = (lista: number[]) => fijar({ t: lista.length ? lista.join(",") : null });
  const puntos = consulta.data?.puntos ?? [];

  return (
    <div className="pagina">
      <header>
        <h1>Comparar puntos</h1>
        <p>
          El mismo negocio con los mismos supuestos en hasta cuatro sitios. Cambia la demanda, la competencia y la estacionalidad
          de cada punto; tus supuestos de costes y precio se aplican a todos.
        </p>
      </header>

      <div className="controles">
        <SelectorSector sector={sector} alCambiar={(s) => fijar({ sector: s }, { reemplazar: true })} />
        {tramos.length < MAX && (
          <Buscador soloLugares etiqueta="Añadir un punto"
            alElegir={(r) => r.tramo_id != null && !tramos.includes(r.tramo_id) && poner([...tramos, r.tramo_id])} />
        )}
      </div>

      {tramos.length > 0 && (
        <ul className="chips" aria-label="Puntos en la comparación">
          {tramos.map((t) => {
            const a = puntos.find((x) => x.tramo.tramo_id === t);
            return (
              <li key={t}>
                {a ? nombre(a) : `Punto ${t}`}
                <button type="button" aria-label={`Quitar ${a ? nombre(a) : `el punto ${t}`}`} onClick={() => poner(tramos.filter((x) => x !== t))}>×</button>
              </li>
            );
          })}
        </ul>
      )}

      {tramos.length < 2 && (
        <p className="aviso">
          Añade al menos dos puntos con el buscador o desde la ficha de un punto en el <Link to="/">mapa</Link>.
        </p>
      )}
      {consulta.isError && <p className="aviso error" role="alert">{consulta.error.message}</p>}
      {tramos.length >= 2 && !consulta.data && consulta.isLoading && <p className="cargando">Calculando…</p>}

      {puntos.length >= 2 && (
        <div className={consulta.isFetching ? "actualizando" : undefined}>
          <section className="bloque">
            <RangosComparar puntos={puntos} nombres={puntos.map(nombre)} />
          </section>
          <section className="bloque" aria-labelledby="cmp-t">
            <h2 id="cmp-t">Punto a punto</h2>
            <div className="tabla-scroll">
              <table className="tabla-comparar">
                <thead>
                  <tr>
                    <th scope="col"><span className="visualmente-oculto">Concepto</span></th>
                    {puntos.map((a) => <th key={a.tramo.tramo_id} scope="col" className="n">{nombre(a)}</th>)}
                  </tr>
                </thead>
                <tbody>
                  <Fila t="Municipio" f={(a) => a.tramo.municipio ?? "—"} puntos={puntos} />
                  <Fila t="Ruta" f={(a) => a.tramo.rutas.map((r) => r.nombre).join(", ") || "—"} puntos={puntos} />
                  <Fila t="Peregrinos al año (estimación)" f={(a) => num(a.supuestos.find((s) => s.clave === "peregrinos_anuales")?.valor as number)} puntos={puntos} />
                  <Fila t="En un día de agosto" f={(a) => num(a.tramo.peregrinos_dia_pico)} puntos={puntos} />
                  <Fila t="Competidores a 300 m" f={(a) => num(a.competencia.a_300m)} puntos={puntos} />
                  <Fila t="Resultado anual (rango)" f={(a) => rangoEur(a.rango_resultado[0], a.rango_resultado[1])} puntos={puntos} fuerte />
                  <Fila t="Resultado en el escenario base" f={(a) => eur(a.resultados.base.resultado)} puntos={puntos} />
                  <Fila t="Ventas en el escenario base" f={(a) => eur(a.resultados.base.ventas)} puntos={puntos} />
                  <Fila t="Margen en el escenario base" f={(a) => (a.resultados.base.margen == null ? "—" : pct(a.resultados.base.margen))} puntos={puntos} />
                  <Fila t="Recuperar la inversión" f={(a) => (a.rango_recuperacion_meses.every((x) => x == null) ? "no se recupera" : rangoMeses(...a.rango_recuperacion_meses))} puntos={puntos} />
                  <tr>
                    <th scope="row">Detalle</th>
                    {puntos.map((a) => (
                      <td key={a.tramo.tramo_id} className="n">
                        <Link to={`/simulador?tramo=${a.tramo.tramo_id}&sector=${sector}`}>Abrir en el simulador</Link>
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="nota">Estimaciones con los valores de partida y tus cambios comunes. No es asesoramiento financiero.</p>
          </section>
        </div>
      )}
    </div>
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
