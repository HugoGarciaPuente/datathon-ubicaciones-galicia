// El mojón: la piedra kilométrica del Camino en Galicia (azulejo azul con la vieira amarilla y placa con los km
// a Santiago). Es el único elemento llamativo de la interfaz: dice dónde estás en la línea del Camino.
import { useT } from "../i18n";
import { km } from "../util/formato";

export function Vieira({ tam = 28 }: { tam?: number }) {
  // Vieira esquemática: los radios convergen hacia la izquierda, como en los mojones gallegos
  const radios = [-58, -38, -19, 0, 19, 38, 58];
  return (
    <svg width={tam} height={tam} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="3" fill="var(--azulejo)" />
      {radios.map((a) => {
        const r = (a * Math.PI) / 180;
        return (
          <line key={a} x1="7" y1="16" x2={7 + 20 * Math.cos(r)} y2={16 + 20 * Math.sin(r) * 0.62}
            stroke="var(--flecha)" strokeWidth="2.4" strokeLinecap="round" />
        );
      })}
    </svg>
  );
}

interface Props {
  kmSantiago: number | null;
  ruta?: string;
  lugar?: string | null;
  compacto?: boolean;
}

export function Mojon({ kmSantiago, ruta, lugar, compacto }: Props) {
  const t = useT().mojon;
  const etiqueta = kmSantiago == null ? t.fuera : t.aSantiago(km(kmSantiago), ruta);
  return (
    <figure className={compacto ? "mojon compacto" : "mojon"} aria-label={etiqueta}>
      <div className="mojon-azulejo"><Vieira tam={compacto ? 30 : 46} /></div>
      <div className="mojon-placa" aria-hidden="true">
        <span className="mojon-k" translate="no">K.</span>
        <span className="mojon-cifra">{kmSantiago == null ? "—" : km(kmSantiago)}</span>
      </div>
      {!compacto && (ruta || lugar) && (
        <figcaption>
          {lugar && <strong>{lugar}</strong>}
          {ruta && <span>{ruta}</span>}
        </figcaption>
      )}
    </figure>
  );
}
