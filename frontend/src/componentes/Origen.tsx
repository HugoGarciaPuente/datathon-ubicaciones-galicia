import type { Origen as TipoOrigen } from "../api/tipos";
import { useT } from "../i18n";

const ORIGENES: TipoOrigen[] = ["oficial", "modelo", "supuesto", "usuario"];

export function Origen({ origen }: { origen: TipoOrigen }) {
  const t = useT().origen[origen];
  return (
    <span className={`origen ${origen}`} title={t.largo}>
      {t.corto}
      <span className="visualmente-oculto">: {t.largo}</span>
    </span>
  );
}

export function LeyendaOrigen() {
  const t = useT().origen;
  return (
    <ul className="leyenda-origen" aria-label={t.leyenda}>
      {ORIGENES.map((o) => (
        <li key={o}>
          <Origen origen={o} /> <span className="nota">{t[o].largo}</span>
        </li>
      ))}
    </ul>
  );
}
