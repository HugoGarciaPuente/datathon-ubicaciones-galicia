import { lazy, Suspense, useEffect, useRef } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Buscador } from "./componentes/Buscador";
import { Pie } from "./componentes/Pie";
import { Vieira } from "./componentes/Mojon";
import { Analizar } from "./paginas/Analizar";
import { Fuentes } from "./paginas/Fuentes";
import { Municipio } from "./paginas/Municipio";
import { NoEncontrada } from "./paginas/NoEncontrada";
import { Portada } from "./paginas/Portada";
import { Ajustes } from "./componentes/Ajustes";
import { useT } from "./i18n";

// El mapa (MapLibre) es lo más pesado: se carga aparte para que el resto de pantallas abra rápido.
const Explorador = lazy(() => import("./paginas/Explorador"));

function useTituloYFoco() {
  const { pathname } = useLocation();
  const tx = useT();
  const primera = useRef(true);
  useEffect(() => {
    // al cambiar de pantalla, el foco va al contenido para que el lector de pantalla no se quede en el menú
    if (primera.current) primera.current = false;
    else document.getElementById("contenido")?.focus({ preventScroll: false });
  }, [pathname]);
  useEffect(() => {
    const a = tx.app;
    const t = a.titulos[pathname] ?? (pathname.startsWith("/municipio") ? a.tituloMunicipio : a.tituloNoEncontrada);
    document.title = `${t} · ${tx.marca}`;
  }, [pathname, tx]);
}

/** Los enlaces antiguos a /simulador, /perfil y /comparar siguen funcionando: abren la vista que toca de «Analizar». */
function Antigua({ vista }: { vista?: "ruta" | "comparar" }) {
  const { search } = useLocation();
  const q = new URLSearchParams(search);
  if (vista) q.set("vista", vista);
  if (vista === "comparar" && !q.has("tramo")) {
    const [primero, ...resto] = (q.get("t") ?? "").split(",").filter(Boolean);
    if (primero) q.set("tramo", primero);
    if (resto.length) q.set("t", resto.join(","));
    else q.delete("t");
  }
  return <Navigate to={`/analizar?${q}`} replace />;
}

export function App() {
  useTituloYFoco();
  const t = useT();
  const n = t.app.nav;
  const { pathname } = useLocation();
  const esMapa = pathname === "/mapa";
  return (
    <>
      <a className="saltar" href="#contenido">{t.app.saltar}</a>
      <header className="cabecera">
        <Link to="/" className="marca" aria-label={`${t.marca}, ${t.app.inicio}`}>
          <Vieira tam={30} />
          <span translate="no" lang="gl" aria-hidden="true">O camiño<br />das oportunidades</span>
        </Link>
        <nav className="nav" aria-label={t.app.secciones}>
          <NavLink to="/" end>{n.inicio}</NavLink>
          <NavLink to="/mapa">{n.mapa}</NavLink>
          <NavLink to="/analizar">{n.analizar}<span className="nav-larga">{n.analizarResto}</span></NavLink>
          <NavLink to="/fuentes">{n.fuentes}<span className="nav-larga">{n.fuentesResto}</span></NavLink>
        </nav>
        <Buscador />
        <Ajustes />
      </header>
      <main id="contenido" tabIndex={-1} className={esMapa ? "main-mapa" : undefined}>
        <Suspense fallback={<p className="cargando pagina">{t.app.cargandoMapa}</p>}>
          <Routes>
            <Route path="/" element={<Portada />} />
            <Route path="/mapa" element={<Explorador />} />
            <Route path="/analizar" element={<Analizar />} />
            <Route path="/simulador" element={<Antigua />} />
            <Route path="/perfil" element={<Antigua vista="ruta" />} />
            <Route path="/comparar" element={<Antigua vista="comparar" />} />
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
