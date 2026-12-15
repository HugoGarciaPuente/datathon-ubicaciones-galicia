import { Link } from "react-router-dom";
import { useT } from "../i18n";

export function NoEncontrada() {
  const t = useT().noEncontrada;
  return (
    <div className="pagina">
      <header>
        <h1>{t.h1}</h1>
        <p>{t.texto}</p>
      </header>
      <Link className="boton" to="/mapa">{t.ir}</Link>
    </div>
  );
}
