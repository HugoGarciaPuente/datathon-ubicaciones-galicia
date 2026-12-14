import { Link } from "react-router-dom";
import { useT } from "../i18n";

export function Pie() {
  const t = useT().pie;
  return (
    <footer className="pie">
      <div>
        <p>
          <strong>{t.aviso}</strong>{t.avisoResto}
        </p>
        <p>
          {t.datos}
          <Link to="/fuentes">{t.enlace}</Link>.
        </p>
      </div>
    </footer>
  );
}
