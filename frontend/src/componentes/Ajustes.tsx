import { IDIOMAS, NOMBRE_IDIOMA, useIdioma, useT } from "../i18n";
import { useTema } from "../estado/tema";

/** Idioma y tema, en la cabecera. Cada idioma se nombra en su propia lengua. */
export function Ajustes() {
  const t = useT();
  const [idioma, cambiar] = useIdioma();
  const [tema, alternar] = useTema();
  return (
    <div className="ajustes">
      <div className="idiomas" role="group" aria-label={t.app.idioma}>
        {IDIOMAS.map((i) => (
          <button
            key={i}
            type="button"
            lang={i}
            translate="no"
            aria-pressed={i === idioma}
            aria-label={NOMBRE_IDIOMA[i]}
            title={NOMBRE_IDIOMA[i]}
            onClick={() => cambiar(i)}
          >
            {i.toUpperCase()}
          </button>
        ))}
      </div>
      <button type="button" className="tema" aria-pressed={tema === "oscuro"} aria-label={t.app.temaOscuro} title={`${t.app.temaOscuro}. ${t.app.temaOscuroNota}`} onClick={alternar}>
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
          {tema === "oscuro" ? (
            <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" fill="currentColor" />
          ) : (
            <g fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
            </g>
          )}
        </svg>
      </button>
    </div>
  );
}
