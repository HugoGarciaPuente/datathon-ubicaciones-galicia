// Compostelas de cada mes, un año por línea. La forma es «énfasis» (guía de visualización): el último año en el
// azul de los datos y los anteriores en gris, para leer la temporada y cómo cambia sin pintar tres categorías.
// Un solo eje, línea de 2 px, puntos de 8 px en el año destacado, cruz y tooltip al pasar, tabla siempre disponible.
import { scaleLinear, scalePoint } from "d3-scale";
import { line } from "d3-shape";
import { useState } from "react";
import { useT } from "../i18n";
import { num, numCompacto } from "../util/formato";
import { useAncho } from "../util/useAncho";
import { TablaDatos } from "./comun";

interface Props {
  meses: Record<string, number[]>;
  anios: string[];
}

const ESTILO: Record<number, { color: string; ancho: number; trazo?: string }> = {
  0: { color: "var(--dato-gana)", ancho: 2.5 },
  1: { color: "var(--tinta-3)", ancho: 1.5 },
  2: { color: "var(--linea-fuerte)", ancho: 1.5, trazo: "4 3" },
};

export function Estacionalidad({ meses, anios }: Props) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const [foco, setFoco] = useState<number | null>(null);
  const tx = useT();
  const g = tx.portada.estacional;
  const MESES = tx.meses;
  const orden = [...anios].reverse(); // el más reciente primero: es el destacado
  const alto = 220;
  const m = { t: 12, r: 12, b: 26, l: 48 };
  const max = Math.max(...anios.flatMap((a) => meses[a] ?? []));
  const y = scaleLinear().domain([0, max]).nice(4).range([alto - m.b, m.t]);
  const x = scalePoint<number>().domain([...Array(12).keys()]).range([m.l, ancho - m.r]).padding(0.3);
  const trazo = line<number>().x((_, i) => x(i)!).y((v) => y(v));
  const paso = x.step();

  return (
    <figure className="grafico" ref={ref} aria-labelledby="est-titulo">
      <figcaption id="est-titulo" className="grafico-titulo">{g.titulo}</figcaption>
      <ul className="leyenda-linea" aria-hidden="true">
        {orden.map((a, i) => (
          <li key={a}>
            <svg width="22" height="8"><line x1="1" x2="21" y1="4" y2="4" stroke={ESTILO[i]!.color} strokeWidth={ESTILO[i]!.ancho} strokeDasharray={ESTILO[i]!.trazo} /></svg>
            {a}
          </li>
        ))}
      </ul>
      <svg width={ancho} height={alto} role="img" aria-label={g.aria(orden[0]!)}>
        <g className="ejes">
          {y.ticks(4).map((t) => (
            <g key={t} transform={`translate(0,${y(t)})`}>
              <line x1={m.l} x2={ancho - m.r} stroke={t === 0 ? "var(--tinta-3)" : "var(--linea)"} />
              <text x={m.l - 6} dy="0.32em" textAnchor="end">{numCompacto(t)}</text>
            </g>
          ))}
          {MESES.map((n, i) => (
            <text key={n} x={x(i)} y={alto - 8} textAnchor="middle">{ancho < 420 ? n.slice(0, 1) : n}</text>
          ))}
        </g>
        {foco != null && <line x1={x(foco)} x2={x(foco)} y1={m.t} y2={alto - m.b} stroke="var(--tinta-3)" strokeDasharray="2 3" />}
        {/* los años anteriores debajo; el destacado encima, con un anillo del color de la superficie en los puntos */}
        {[...orden].reverse().map((a) => {
          const i = orden.indexOf(a);
          const e = ESTILO[i] ?? ESTILO[2]!;
          return (
            <path key={a} d={trazo(meses[a] ?? []) ?? ""} fill="none" stroke={e.color} strokeWidth={e.ancho}
              strokeDasharray={e.trazo} strokeLinejoin="round" strokeLinecap="round" />
          );
        })}
        {(meses[orden[0]!] ?? []).map((v, i) => (
          <circle key={i} cx={x(i)} cy={y(v)} r={foco === i ? 5 : 3.5} fill="var(--dato-gana)" stroke="var(--superficie)" strokeWidth="2" />
        ))}
        {[...Array(12).keys()].map((i) => (
          <rect key={i} x={x(i)! - paso / 2} y={m.t} width={paso} height={alto - m.t - m.b} fill="transparent"
            onMouseEnter={() => setFoco(i)} onMouseLeave={() => setFoco(null)} />
        ))}
      </svg>
      {foco != null && (
        <div
          className="tooltip"
          style={{
            left: `clamp(72px, ${Math.round(x(foco) ?? 0)}px, calc(100% - 72px))`,
            top: Math.round(y(Math.max(...orden.map((a) => meses[a]?.[foco] ?? 0)))),
          }}
          aria-hidden="true"
        >
          <strong>{MESES[foco]}</strong>
          {orden.map((a) => <div key={a}>{a}: {num(meses[a]?.[foco])}</div>)}
        </div>
      )}
      <TablaDatos resumen={g.verTabla}>
        <table>
          <thead>
            <tr><th scope="col">{g.mes}</th>{anios.map((a) => <th key={a} scope="col" className="n">{a}</th>)}</tr>
          </thead>
          <tbody>
            {MESES.map((n, i) => (
              <tr key={n}><td>{n}</td>{anios.map((a) => <td key={a} className="n">{num(meses[a]?.[i])}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </TablaDatos>
    </figure>
  );
}
