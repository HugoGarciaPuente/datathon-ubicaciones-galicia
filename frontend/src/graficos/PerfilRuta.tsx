// Perfil de una ruta a lo largo de su eje: la entrada en Galicia a la izquierda y Santiago (km 0) a la derecha.
// Dos gráficos con el mismo eje de km (nunca dos escalas en un mismo gráfico) y la cinta de etapas debajo.
import { scaleLinear, type ScaleLinear } from "d3-scale";
import type { Etapa, TramoPerfil } from "../api/tipos";
import { useT } from "../i18n";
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
  etapas: Etapa[];
  etapaSel: Etapa | null;
  /** Explica la línea del km 100 bajo el gráfico cuando no cabe junto a ella (solo en la primera fila). */
  notaLinea?: boolean;
  /** Km a Santiago del punto que se está analizando: una línea vertical lo sitúa en la ruta. */
  kmPunto?: number | null;
}

function FilaKm({ titulo, descripcion, tramos, valor, formato, x, ancho, color, etapas, etapaSel, notaLinea, kmPunto }: FilaProps) {
  const { mostrar, ocultar, nodo } = useTooltip();
  const tx = useT();
  const g = tx.graficoPerfil;
  const alto = 190;
  const vals = tramos.map(valor).filter((v): v is number => v != null);
  const y = scaleLinear().domain([0, Math.max(1, ...vals)]).nice(4).range([alto - M.b, M.t]);
  const paso = tramos[0] ? tramos[0].km_hasta - tramos[0].km_desde : 5;
  const w = Math.max(2, Math.min(24, Math.abs(x(0) - x(paso)) - 2));
  const k100 = x(100);
  const estrecho = ancho < 600;
  return (
    <div className="grafico">
      <p className="grafico-titulo">{titulo} <span className="nota">{descripcion}</span></p>
      <svg width={ancho} height={alto} role="img" aria-label={titulo}>
        {etapaSel && (
          <rect x={Math.min(x(etapaSel.km_inicio), x(etapaSel.km_fin))} y={M.t}
            width={Math.abs(x(etapaSel.km_inicio) - x(etapaSel.km_fin))} height={alto - M.t - M.b} fill="var(--resalte)" opacity={0.6} />
        )}
        {kmPunto != null && (
          <g aria-hidden="true">
            <line x1={x(kmPunto)} x2={x(kmPunto)} y1={M.t - 4} y2={alto - M.b} stroke="var(--tinta)" strokeWidth="1.5" strokeDasharray="3 2" />
            <text x={x(kmPunto)} y={M.t - 8} textAnchor="middle" className="etiqueta-svg">{g.aqui}</text>
          </g>
        )}
        <g className="ejes">
          {y.ticks(4).map((t) => (
            <g key={t} transform={`translate(0,${y(t)})`}>
              <line x1={M.l} x2={ancho - M.r} stroke={t === 0 ? "var(--tinta-3)" : "var(--linea)"} />
              <text x={M.l - 6} dy="0.32em" textAnchor="end">{formato(t)}</text>
            </g>
          ))}
          {x.ticks(Math.max(3, Math.floor(ancho / 90))).map((t) => (
            <text key={t} x={x(t)} y={alto - 6} textAnchor={t === 0 ? "end" : "middle"}>{t === 0 ? g.santiago : g.km(num(t))}</text>
          ))}
        </g>
        {tramos.map((t) => {
          const v = valor(t);
          if (v == null) return null;
          const cx = x((t.km_desde + t.km_hasta) / 2) - w / 2;
          return <path key={t.km_desde} d={barraV(cx, y(0), y(v), w, Math.min(4, w / 2))} fill={color} />;
        })}
        {etapas.map((e) => (
          <g key={`fin-${e.orden}`} aria-hidden="true">
            <line x1={x(e.km_fin)} x2={x(e.km_fin)} y1={M.t} y2={alto - M.b} stroke="var(--resalte-borde)" strokeWidth="1" strokeDasharray="2 3" opacity={0.7} />
            <circle cx={x(e.km_fin)} cy={alto - M.b} r={3.5} fill="var(--flecha)" stroke="var(--tinta)" strokeWidth="1" />
          </g>
        ))}
        {k100 > M.l && k100 < ancho - M.r && (
          <g>
            <line x1={k100} x2={k100} y1={M.t - 4} y2={alto - M.b} stroke="var(--tinta)" strokeWidth={1.5} strokeDasharray="4 3" />
            {/* en pantallas estrechas la frase no cabe junto a la línea: queda «100 km» y la frase va debajo del gráfico */}
            <text x={k100 + 4} y={M.t - 8} className="etiqueta-svg">{estrecho ? "100 km" : g.compostela}</text>
          </g>
        )}
        {tramos.map((t) => (
          <rect key={`h${t.km_desde}`} x={Math.min(x(t.km_desde), x(t.km_hasta))} y={M.t}
            width={Math.abs(x(t.km_desde) - x(t.km_hasta))} height={alto - M.t - M.b} fill="transparent"
            onMouseEnter={() => {
              const v = valor(t);
              mostrar({
                x: x((t.km_desde + t.km_hasta) / 2),
                y: y(v ?? 0),
                contenido: <>{g.tooltip(km(t.km_hasta), km(t.km_desde), v == null ? tx.comun.sinDatos : formato(v))}</>,
              });
            }}
            onMouseLeave={ocultar} />
        ))}
      </svg>
      {nodo}
      {estrecho && notaLinea && k100 > M.l && <p className="nota">- - - {g.compostela}</p>}
    </div>
  );
}

interface Props {
  kmPunto?: number | null;
  tramos: TramoPerfil[];
  etapas: Etapa[];
  longitud: number;
  etapaSel: number | null;
  alElegirEtapa: (orden: number) => void;
}

export function PerfilRuta({ tramos, etapas, longitud, etapaSel, alElegirEtapa, kmPunto }: Props) {
  const [ref, ancho] = useAncho<HTMLDivElement>(900);
  const kmMax = Math.max(longitud, ...etapas.map((e) => Math.max(e.km_inicio, e.km_fin)));
  const x = scaleLinear().domain([Math.ceil(kmMax / 10) * 10, 0]).range([M.l, ancho - M.r]);
  const sel = etapas.find((e) => e.orden === etapaSel) ?? null;
  const g = useT().graficoPerfil;
  return (
    <div ref={ref} className="perfil">
      <FilaKm titulo={g.peregrinos} descripcion={g.peregrinosDesc}
        tramos={tramos} valor={(t) => t.peregrinos} formato={(v) => num(v)} x={x} ancho={ancho} color="var(--dato-gana)" etapas={etapas} etapaSel={sel} notaLinea kmPunto={kmPunto} />
      <ol className="cinta-etapas" aria-label={g.etapasAria} style={{ paddingLeft: M.l, paddingRight: M.r }}>
        {etapas.map((e) => {
          const a = x(Math.max(e.km_inicio, e.km_fin));
          const b = x(Math.min(e.km_inicio, e.km_fin));
          return (
            <li key={e.orden} style={{ left: a, width: Math.max(4, b - a) }}>
              <button type="button" aria-pressed={e.orden === etapaSel} onClick={() => alElegirEtapa(e.orden)}
                title={g.etapaTitle(e.orden, e.inicio, e.fin, km(e.longitud_km))}>
                <span className="cinta-num">{e.orden}</span>
                <span className="cinta-nombre">{e.fin}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <FilaKm titulo={g.plazas} descripcion={g.plazasDesc}
        tramos={tramos} valor={(t) => t.plazas_por_100_peregrinos_pico} formato={(v) => num(v)} x={x} ancho={ancho}
        color="var(--presion-3)" etapas={etapas} etapaSel={sel} kmPunto={kmPunto} />
    </div>
  );
}
