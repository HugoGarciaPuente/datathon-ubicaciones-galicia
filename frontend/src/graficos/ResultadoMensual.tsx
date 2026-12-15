// Resultado de cada mes del año tipo (escenario base): columnas desde el cero, azul si gana, óxido si pierde.
// Un solo eje; la polaridad también va en el signo del número y en la tabla, no solo en el color.
import { scaleBand, scaleLinear } from "d3-scale";
import { useT } from "../i18n";
import { eur, eurCompacto, eurResultado } from "../util/formato";
import { useAncho } from "../util/useAncho";
import { barraV, TablaDatos, useTooltip } from "./comun";

interface Props {
  resultado: number[];
  ventas: number[];
  abiertos: boolean[];
}

export function ResultadoMensual({ resultado, ventas, abiertos }: Props) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const { mostrar, ocultar, nodo } = useTooltip();
  const tx = useT();
  const g = tx.graficoMensual;
  const MESES = tx.meses;
  const alto = 220;
  const m = { t: 12, r: 8, b: 26, l: 56 };
  const min = Math.min(0, ...resultado);
  const max = Math.max(0, ...resultado);
  const y = scaleLinear().domain([min, max === min ? 1 : max]).nice(4).range([alto - m.b, m.t]);
  const x = scaleBand<number>().domain(resultado.map((_, i) => i)).range([m.l, ancho - m.r]).padding(0.3);
  const w = Math.min(24, x.bandwidth());
  const total = resultado.reduce((a, b) => a + b, 0);

  return (
    <figure className="grafico" ref={ref} aria-labelledby="rm-titulo">
      <figcaption id="rm-titulo" className="grafico-titulo">
        {g.titulo} <span className="nota">{g.total(eurResultado(total, ventas.reduce((x, y) => x + y, 0)))}</span>
      </figcaption>
      <svg width={ancho} height={alto} role="img" aria-label={g.aria(eur(total))}>
        <g className="ejes">
          {y.ticks(4).map((t) => (
            <g key={t} transform={`translate(0,${y(t)})`}>
              <line x1={m.l} x2={ancho - m.r} stroke={t === 0 ? "var(--tinta-3)" : "var(--linea)"} />
              <text x={m.l - 6} dy="0.32em" textAnchor="end">{eurCompacto(t)}</text>
            </g>
          ))}
          {resultado.map((_, i) => (
            <text key={i} x={x(i)! + x.bandwidth() / 2} y={alto - 8} textAnchor="middle">{MESES[i]}</text>
          ))}
        </g>
        {resultado.map((v, i) => {
          const cx = x(i)! + (x.bandwidth() - w) / 2;
          return (
            <g key={i}>
              {abiertos[i] ? (
                <path d={barraV(cx, y(0), y(v), w)} fill={v >= 0 ? "var(--dato-gana)" : "var(--dato-pierde)"} />
              ) : (
                <text x={x(i)! + x.bandwidth() / 2} y={y(0) - 6} textAnchor="middle" className="nota-svg">{g.cerrado}</text>
              )}
              <rect
                x={x(i)}
                y={m.t}
                width={x.bandwidth()}
                height={alto - m.t - m.b}
                fill="transparent"
                onMouseEnter={() => mostrar({
                  x: x(i)! + x.bandwidth() / 2,
                  y: y(Math.max(v, 0)),
                  contenido: <>{MESES[i]}: {abiertos[i] ? g.tooltip(eur(v), eur(ventas[i])) : g.cerradoFijos}</>,
                })}
                onMouseLeave={ocultar}
              />
            </g>
          );
        })}
      </svg>
      {nodo}
      <TablaDatos resumen={g.verTabla}>
        <table>
          <thead>
            <tr><th scope="col">{g.mes}</th><th scope="col" className="n">{g.ventas}</th><th scope="col" className="n">{g.resultado}</th></tr>
          </thead>
          <tbody>
            {resultado.map((v, i) => (
              <tr key={i}>
                <td>{MESES[i]}{abiertos[i] ? "" : g.cerradoParen}</td>
                <td className="n">{eur(ventas[i])}</td>
                <td className="n">{eur(v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TablaDatos>
    </figure>
  );
}
