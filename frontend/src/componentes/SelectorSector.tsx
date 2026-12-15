import type { Sector } from "../api/tipos";
import { SECTORES } from "../estado/url";
import { useT } from "../i18n";
import { nombreSector } from "../util/formato";

export function SelectorSector({ sector, alCambiar }: { sector: Sector; alCambiar: (s: Sector) => void }) {
  const t = useT();
  return (
    <div className="segmentado" role="group" aria-label={t.simulador.tipoNegocio}>
      {SECTORES.map((s) => (
        <button key={s} type="button" aria-pressed={s === sector} onClick={() => alCambiar(s)}>
          {nombreSector(s)}
        </button>
      ))}
    </div>
  );
}
