import { lazy, Suspense, useEffect, useRef } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Buscador } from "./componentes/Buscador";
import { Pie } from "./componentes/Pie";
import { Vieira } from "./componentes/Mojon";
import { Comparar } from "./paginas/Comparar";
import { Fuentes } from "./paginas/Fuentes";
import { Municipio } from "./paginas/Municipio";
import { NoEncontrada } from "./paginas/NoEncontrada";
import { Perfil } from "./paginas/Perfil";
import { Simulador } from "./paginas/Simulador";

// El mapa (MapLibre) es lo más pesado: se carga aparte para que el resto de pantallas abra rápido.
const Explorador = lazy(() => import("./paginas/Explorador"));

const TITULOS: Record<string, string> = {
  "/": "Mapa del Camino",
  "/perfil": "Perfil de la ruta",
  "/simulador": "Simulador de viabilidad",
  "/comparar": "Comparar puntos",
  "/fuentes": "Fuentes y método",
};

function useTituloYFoco() {
  const { pathname } = useLocation();
  const primera = useRef(true);
  useEffect(() => {
    // al cambiar de pantalla, el foco va al contenido para que el lector de pantalla no se quede en el menú
    if (primera.current) primera.current = false;
    else document.getElementById("contenido")?.focus({ preventScroll: false });
    const t = TITULOS[pathname] ?? (pathname.startsWith("/municipio") ? "Municipio" : "Página no encontrada");
    document.title = `${t} · Mojón`;
  }, [pathname]);
}

export function App() {
  useTituloYFoco();
  const { pathname } = useLocation();
  const esMapa = pathname === "/";
  return (
    <>
      <a className="saltar" href="#contenido">Saltar al contenido</a>
      <header className="cabecera">
        <Link to="/" className="marca" aria-label="Mojón, inicio">
          <Vieira tam={30} />
          <span translate="no">Mojón</span>
        </Link>
        <nav className="nav" aria-label="Secciones">
          <NavLink to="/" end>Mapa</NavLink>
          <NavLink to="/perfil">Perfil<span className="nav-larga"> de ruta</span></NavLink>
          <NavLink to="/simulador">Simulador</NavLink>
          <NavLink to="/comparar">Comparar</NavLink>
          <NavLink to="/fuentes">Fuentes<span className="nav-larga"> y método</span></NavLink>
        </nav>
        <Buscador />
      </header>
      <main id="contenido" tabIndex={-1} className={esMapa ? "main-mapa" : undefined}>
        <Suspense fallback={<p className="cargando pagina">Cargando el mapa…</p>}>
          <Routes>
            <Route path="/" element={<Explorador />} />
            <Route path="/perfil" element={<Perfil />} />
            <Route path="/simulador" element={<Simulador />} />
            <Route path="/comparar" element={<Comparar />} />
            <Route path="/municipio/:ine" element={<Municipio />} />
            <Route path="/fuentes" element={<Fuentes />} />
            <Route path="*" element={<NoEncontrada />} />
          </Routes>
        </Suspense>
      </main>
      {!esMapa && <Pie />}
    </>
  );
}
