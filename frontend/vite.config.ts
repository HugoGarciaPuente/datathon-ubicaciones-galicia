import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo la API (FastAPI) corre en :8000 y Vite la sirve por proxy; en producción, mismo origen.
export default defineConfig({
  plugins: [react()],
  worker: { format: "es" },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  build: {
    target: "es2022",
    sourcemap: false,
    // nombres con hash de contenido: la API los sirve con caché de un año (immutable)
    assetsDir: "assets",
    // MapLibre (~1 MB) va en su propio fragmento y solo lo descarga la pantalla del mapa
    chunkSizeWarningLimit: 1200,
    rollupOptions: { output: { manualChunks: (id) => (id.includes("maplibre-gl") ? "mapa" : undefined) } },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.ts", "src/**/*.test.tsx"] },
});
