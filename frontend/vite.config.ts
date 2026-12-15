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
    // MapLibre (~1 MB) va en su propio fragmento y solo lo descarga la pantalla del mapa;
    // las dependencias estables se separan para aprovechar la caché a largo plazo.
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("maplibre-gl")) return "mapa";
          if (id.includes("node_modules/react") || id.includes("node_modules/scheduler")) return "vendor-react";
          if (id.includes("node_modules/@tanstack")) return "vendor-query";
          if (id.includes("node_modules/d3-")) return "vendor-d3";
          return undefined;
        },
      },
    },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.ts", "src/**/*.test.tsx"] },
});
