import "@fontsource/barlow/latin-400.css";
import "@fontsource/barlow/latin-500.css";
import "@fontsource/barlow/latin-600.css";
import "@fontsource/barlow-condensed/latin-600.css";
import "@fontsource/barlow-condensed/latin-700.css";
import "./estilos/base.css";
import "./estilos/mojon.css";
import "./estilos/paginas.css";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { IdiomaProvider } from "./i18n";

const UNA_HORA = 60 * 60 * 1000;
const cliente = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, staleTime: UNA_HORA, gcTime: UNA_HORA } },
});

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <QueryClientProvider client={cliente}>
      <BrowserRouter>
        <IdiomaProvider>
          <App />
        </IdiomaProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
