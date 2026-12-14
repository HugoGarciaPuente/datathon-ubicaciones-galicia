// Comparador: un rango por punto, del escenario pesimista al optimista, con el base marcado.
// La línea del cero (discontinua, con nombre) separa ganar de perder.
import { scaleBand, scaleLinear } from "d3-scale";
import type { Analisis } from "../api/tipos";
import { eur, eurCompacto } from "../util/formato";
import { useAncho } from "../util/useAncho";
import { useTooltip } from "./comun";

export function RangosComparar({ puntos, nombres }: { puntos: Analisis[]; nombres: string[] }) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const { mostrar, ocultar, nodo } = useTooltip();
  const etq = Math.min(160, ancho * 0.35);
  const m = { t: 24, r: 20, b: 24, l: etq };
  const alto = m.t + m.b + puntos.length * 46;
  const vals = puntos.flatMap((p) => [p.rango_resultado[0], p.rango_resultado[1], p.resultados.base.resultado]).concat(0);
  const x = scaleLinear().domain([Math.min(...vals), Math.max(...vals)]).nice(4).range([m.l, ancho - m.r]);
  const y = scaleBand<number>().domain(puntos.map((_, i) => i)).range([m.t, alto - m.b]).padding(0.4);

  return (
    <figure className="grafico" ref={ref} aria-labelledby="cmp-g">
      <figcaption id="cmp-g" className="grafico-titulo">Resultado anual por punto, del escenario pesimista al optimista</figcaption>
      <svg width={ancho} height={alto} role="img" aria-label="Rangos de resultado anual de cada punto comparado">
        <g className="ejes">
          {x.ticks(4).map((t) => (
            <g key={t} transform={`translate(${x(t)},0)`}>
              <line y1={m.t} y2={alto - m.b} stroke="var(--linea)" />
              <text y={alto - 6} textAnchor="middle">{eurCompacto(t)}</text>
            </g>
          ))}
        </g>
        <line x1={x(0)} x2={x(0)} y1={m.t - 6} y2={alto - m.b} stroke="var(--tinta)" strokeWidth={1.5} strokeDasharray="4 3" />
        <text x={x(0)} y={m.t - 10} textAnchor="middle" className="etiqueta-svg">0 €: ni gana ni pierde</text>
        {puntos.map((p, i) => {
          const [a, b] = p.rango_resultado;
          const cy = y(i)! + y.bandwidth() / 2;
          const base = p.resultados.base.resultado;
          return (
            <g key={p.tramo.tramo_id}
              onMouseMove={() => mostrar({ x: x(base), y: cy - 8, contenido: <>{nombres[i]}: {eur(a)} a {eur(b)}; base {eur(base)}</> })}
              onMouseLeave={ocultar}>
              <text x={m.l - 10} y={cy} dy="0.32em" textAnchor="end" className="etiqueta-svg">{nombres[i]}</text>
              <line x1={x(a)} x2={x(b)} y1={cy} y2={cy} stroke="var(--tinta-3)" strokeWidth={2} />
              <circle cx={x(a)} cy={cy} r={4.5} fill="var(--superficie)" stroke="var(--tinta)" strokeWidth={1.5} />
              <circle cx={x(b)} cy={cy} r={4.5} fill="var(--superficie)" stroke="var(--tinta)" strokeWidth={1.5} />
              <circle cx={x(base)} cy={cy} r={6} fill={base >= 0 ? "var(--cobalto)" : "var(--oxido)"} stroke="var(--superficie)" strokeWidth={2} />
              <rect x={m.l} y={y(i)} width={ancho - m.l - m.r} height={y.bandwidth()} fill="transparent" />
            </g>
          );
        })}
      </svg>
      {nodo}
      <p className="nota">Círculos huecos: escenarios pesimista y optimista. Círculo relleno: escenario base (azul si gana, óxido si pierde).</p>
    </figure>
  );
}
