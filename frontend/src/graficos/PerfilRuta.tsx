// Perfil de una ruta a lo largo de su eje: la entrada en Galicia a la izquierda y Santiago (km 0) a la derecha.
// Dos gráficos con el mismo eje de km (nunca dos escalas en un mismo gráfico) y la cinta de etapas debajo.
import { scaleLinear, type ScaleLinear } from "d3-scale";
import type { Etapa, TramoPerfil } from "../api/tipos";
import { km, num } from "../util/formato";
import { useAncho } from "../util/useAncho";
import { barraV, useTooltip } from "./comun";

const M = { t: 22, r: 14, b: 24, l: 58 };

interface FilaProps {
  titulo: string;
  descripcion: string;
  tramos: TramoPerfil[];
  valor: (t: TramoPerfil) => number | null;
  formato: (v: number) => string;
  x: ScaleLinear<number, number>;
  ancho: number;
  color: string;
  etapaSel: Etapa | null;
}

function FilaKm({ titulo, descripcion, tramos, valor, formato, x, ancho, color, etapaSel }: FilaProps) {
  const { mostrar, ocultar, nodo } = useTooltip();
  const alto = 190;
  const vals = tramos.map(valor).filter((v): v is number => v != null);
  const y = scaleLinear().domain([0, Math.max(1, ...vals)]).nice(4).range([alto - M.b, M.t]);
  const paso = tramos[0] ? tramos[0].km_hasta - tramos[0].km_desde : 5;
  const w = Math.max(2, Math.min(24, Math.abs(x(0) - x(paso)) - 2));
  const k100 = x(100);
  return (
    <div className="grafico">
      <p className="grafico-titulo">{titulo} <span className="nota">{descripcion}</span></p>
      <svg width={ancho} height={alto} role="img" aria-label={titulo}>
        {etapaSel && (
          <rect x={Math.min(x(etapaSel.km_inicio), x(etapaSel.km_fin))} y={M.t}
            width={Math.abs(x(etapaSel.km_inicio) - x(etapaSel.km_fin))} height={alto - M.t - M.b} fill="#fbecc0" opacity={0.6} />
        )}
        <g className="ejes">
          {y.ticks(4).map((t) => (
            <g key={t} transform={`translate(0,${y(t)})`}>
              <line x1={M.l} x2={ancho - M.r} stroke={t === 0 ? "var(--tinta-3)" : "var(--linea)"} />
              <text x={M.l - 6} dy="0.32em" textAnchor="end">{formato(t)}</text>
            </g>
          ))}
          {x.ticks(Math.max(3, Math.floor(ancho / 90))).map((t) => (
            <text key={t} x={x(t)} y={alto - 6} textAnchor={t === 0 ? "end" : "middle"}>{t === 0 ? "Santiago" : `km ${t}`}</text>
          ))}
        </g>
        {tramos.map((t) => {
          const v = valor(t);
          if (v == null) return null;
          const cx = x((t.km_desde + t.km_hasta) / 2) - w / 2;
          return <path key={t.km_desde} d={barraV(cx, y(0), y(v), w, Math.min(4, w / 2))} fill={color} />;
        })}
        {k100 > M.l && k100 < ancho - M.r && (
          <g>
            <line x1={k100} x2={k100} y1={M.t - 4} y2={alto - M.b} stroke="var(--tinta)" strokeWidth={1.5} strokeDasharray="4 3" />
            <text x={k100 + 4} y={M.t - 8} className="etiqueta-svg">100 km: desde aquí se gana la compostela</text>
          </g>
        )}
        {tramos.map((t) => (
          <rect key={`h${t.km_desde}`} x={Math.min(x(t.km_desde), x(t.km_hasta))} y={M.t}
            width={Math.abs(x(t.km_desde) - x(t.km_hasta))} height={alto - M.t - M.b} fill="transparent"
            onMouseMove={() => {
              const v = valor(t);
              mostrar({
                x: x((t.km_desde + t.km_hasta) / 2),
                y: y(v ?? 0),
                contenido: <>km {km(t.km_hasta)} a {km(t.km_desde)}: {v == null ? "sin datos" : formato(v)}</>,
              });
            }}
            onMouseLeave={ocultar} />
        ))}
      </svg>
      {nodo}
    </div>
  );
}

interface Props {
  tramos: TramoPerfil[];
  etapas: Etapa[];
  longitud: number;
  etapaSel: number | null;
  alElegirEtapa: (orden: number) => void;
}

export function PerfilRuta({ tramos, etapas, longitud, etapaSel, alElegirEtapa }: Props) {
  const [ref, ancho] = useAncho<HTMLDivElement>(900);
  const kmMax = Math.max(longitud, ...etapas.map((e) => Math.max(e.km_inicio, e.km_fin)));
  const x = scaleLinear().domain([Math.ceil(kmMax / 10) * 10, 0]).range([M.l, ancho - M.r]);
  const sel = etapas.find((e) => e.orden === etapaSel) ?? null;
  return (
    <div ref={ref} className="perfil">
      <FilaKm titulo="Peregrinos que pasan al año" descripcion="(estimación a partir de las compostelas de 2025)"
        tramos={tramos} valor={(t) => t.peregrinos} formato={(v) => num(v)} x={x} ancho={ancho} color="var(--cobalto)" etapaSel={sel} />
      <ol className="cinta-etapas" aria-label="Etapas de referencia" style={{ paddingLeft: M.l, paddingRight: M.r }}>
        {etapas.map((e) => {
          const a = x(Math.max(e.km_inicio, e.km_fin));
          const b = x(Math.min(e.km_inicio, e.km_fin));
          return (
            <li key={e.orden} style={{ left: a, width: Math.max(4, b - a) }}>
              <button type="button" aria-pressed={e.orden === etapaSel} onClick={() => alElegirEtapa(e.orden)}
                title={`Etapa ${e.orden}: ${e.inicio} a ${e.fin}, ${km(e.longitud_km)} km`}>
                <span className="cinta-num">{e.orden}</span>
                <span className="cinta-nombre">{e.fin}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <FilaKm titulo="Plazas de albergue por cada 100 peregrinos del día punta"
        descripcion="(albergues del REAT a 300 m o menos del Camino en ese tramo de km)"
        tramos={tramos} valor={(t) => t.plazas_por_100_peregrinos_pico} formato={(v) => num(v)} x={x} ancho={ancho}
        color="var(--presion-3)" etapaSel={sel} />
    </div>
  );
}
