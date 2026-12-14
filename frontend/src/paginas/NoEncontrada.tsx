import { Link } from "react-router-dom";

export function NoEncontrada() {
  return (
    <div className="pagina">
      <header>
        <h1>Esta página no existe</h1>
        <p>Puede que el enlace esté mal copiado. Vuelve al mapa y elige un punto del Camino.</p>
      </header>
      <Link className="boton" to="/">Ir al mapa</Link>
    </div>
  );
}
