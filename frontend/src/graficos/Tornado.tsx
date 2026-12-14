// Sensibilidad: cuánto cambia el resultado anual si cada supuesto se mueve ±X % y los demás se quedan quietos.
// Barras horizontales desde la línea del escenario base (discontinua, con nombre y valor).
import { scaleBand, scaleLinear } from "d3-scale";
import type { Analisis } from "../api/tipos";
import { eur, eurCompacto, eurResultado } from "../util/formato";
import { useAncho } from "../util/useAncho";
import { barraH, TablaDatos, useTooltip } from "./comun";

export function Tornado({ sensibilidad, base, ventas }: { sensibilidad: Analisis["sensibilidad"]; base: number; ventas: number }) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const { mostrar, ocultar, nodo } = useTooltip();
  const vars = sensibilidad.variables.slice(0, 7);
  const etiquetaAncho = Math.min(170, ancho * 0.38);
  const m = { t: 26, r: 16, b: 24, l: etiquetaAncho };
  const alto = m.t + m.b + vars.length * 34;
  const valores = vars.flatMap((v) => [v.resultado_bajo, v.resultado_alto]).concat(base);
  const x = scaleLinear().domain([Math.min(...valores), Math.max(...valores)]).nice(4).range([m.l, ancho - m.r]);
  const y = scaleBand<string>().domain(vars.map((v) => v.variable)).range([m.t, alto - m.b]).padding(0.35);
  const h = Math.min(20, y.bandwidth());
  const pct = Math.round(sensibilidad.variacion * 100);

  return (
    <figure className="grafico" ref={ref} aria-labelledby="tor-titulo">
      <figcaption id="tor-titulo" className="grafico-titulo">
        Qué supuesto pesa más: resultado anual si cada uno cambia un {pct} %
      </figcaption>
      <svg width={ancho} height={alto} role="img"
        aria-label={`Sensibilidad del resultado. El supuesto que más pesa es ${vars[0]?.etiqueta ?? "ninguno"}.`}>
        <g className="ejes">
          {x.ticks(4).map((t) => (
            <g key={t} transform={`translate(${x(t)},0)`}>
              <line y1={m.t} y2={alto - m.b} stroke="var(--linea)" />
              <text y={alto - 6} textAnchor="middle">{eurCompacto(t)}</text>
            </g>
          ))}
        </g>
        {vars.map((v) => {
          const y0 = y(v.variable)! + (y.bandwidth() - h) / 2;
          const bajo = Math.min(v.resultado_bajo, v.resultado_alto);
          const alto_ = Math.max(v.resultado_bajo, v.resultado_alto);
          return (
            <g key={v.variable}
              onMouseMove={() => mostrar({
                x: x((bajo + alto_) / 2),
                y: y0,
                contenido: <>{v.etiqueta}: de {eur(v.resultado_bajo)} (−{pct} %) a {eur(v.resultado_alto)} (+{pct} %)</>,
              })}
              onMouseLeave={ocultar}>
              <text x={m.l - 8} y={y0 + h / 2} dy="0.32em" textAnchor="end" className="etiqueta-svg">{v.etiqueta}</text>
              {bajo < base && <path d={barraH(x(base), x(bajo), y0, h)} fill="var(--oxido)" />}
              {alto_ > base && <path d={barraH(x(base), x(alto_), y0, h)} fill="var(--cobalto)" />}
              <rect x={m.l} y={y(v.variable)} width={ancho - m.l - m.r} height={y.bandwidth()} fill="transparent" />
            </g>
          );
        })}
        <line x1={x(base)} x2={x(base)} y1={m.t - 6} y2={alto - m.b} stroke="var(--tinta)" strokeWidth={1.5} strokeDasharray="4 3" />
        <text x={x(base)} y={m.t - 10} textAnchor={x(base) > ancho - 90 ? "end" : "middle"} className="etiqueta-svg">
          Base: {eurResultado(base, ventas)}
        </text>
      </svg>
      {nodo}
      <p className="nota">Azul: el resultado mejora; óxido: empeora. La barra más larga es el supuesto que más conviene afinar.</p>
      <TablaDatos resumen="Ver la sensibilidad en tabla">
        <table>
          <thead>
            <tr><th>Supuesto</th><th className="n">−{pct} %</th><th className="n">+{pct} %</th><th className="n">Amplitud</th></tr>
          </thead>
          <tbody>
            {sensibilidad.variables.map((v) => (
              <tr key={v.variable}>
                <td>{v.etiqueta}</td>
                <td className="n">{eur(v.resultado_bajo)}</td>
                <td className="n">{eur(v.resultado_alto)}</td>
                <td className="n">{eur(v.amplitud)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TablaDatos>
    </figure>
  );
}
