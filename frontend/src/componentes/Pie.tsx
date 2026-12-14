import { Link } from "react-router-dom";

export function Pie() {
  return (
    <footer className="pie">
      <div>
        <p>
          <strong>Esto no es asesoramiento financiero.</strong> Las cifras son estimaciones con supuestos que puedes cambiar;
          antes de invertir, contrasta con un plan de empresa y con profesionales.
        </p>
        <p>
          Datos: Oficina del Peregrino (agregados citados, todos los derechos reservados), INE (CC BY 4.0), Xunta de Galicia, REAT
          (CC BY-SA 4.0), © colaboradores de OpenStreetMap (ODbL), mapa base OpenFreeMap / OpenMapTiles. Detalle en{" "}
          <Link to="/fuentes">Fuentes y método</Link>.
        </p>
      </div>
    </footer>
  );
}
