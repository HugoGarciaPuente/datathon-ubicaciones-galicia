// Fija el tema antes de pintar para que no haya un destello claro en modo oscuro.
// Va aparte (no en línea) porque la política de seguridad solo permite scripts propios.
(function () {
  var guardado = null;
  try { guardado = localStorage.getItem("camino.tema"); } catch (e) { /* almacenamiento bloqueado */ }
  var oscuro = guardado ? guardado === "oscuro" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.tema = oscuro ? "oscuro" : "claro";
  var meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", oscuro ? "#0b0e12" : "#1c2430");
})();
