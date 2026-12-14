import type { Origen as TipoOrigen } from "../api/tipos";

const TEXTO: Record<TipoOrigen, { corto: string; largo: string }> = {
  oficial: { corto: "Dato oficial", largo: "Dato oficial publicado por un organismo (INE, Xunta, Oficina del Peregrino). No se puede editar." },
  modelo: { corto: "Estimación", largo: "Estimación del modelo a partir de datos oficiales. Puedes sustituirla por tu propia cifra." },
  supuesto: { corto: "Supuesto", largo: "Valor de partida razonable, sin fuente específica para este punto. Cámbialo por el de tu proyecto." },
  usuario: { corto: "Tuyo", largo: "Valor que has introducido tú." },
};

export function Origen({ origen }: { origen: TipoOrigen }) {
  const t = TEXTO[origen];
  return (
    <span className={`origen ${origen}`} title={t.largo}>
      {t.corto}
      <span className="visualmente-oculto">: {t.largo}</span>
    </span>
  );
}

export function LeyendaOrigen() {
  return (
    <ul className="leyenda-origen" aria-label="Qué significa cada etiqueta">
      {(Object.keys(TEXTO) as TipoOrigen[]).map((o) => (
        <li key={o}>
          <Origen origen={o} /> <span className="nota">{TEXTO[o].largo}</span>
        </li>
      ))}
    </ul>
  );
}
