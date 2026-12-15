# Registro de skills

Resumen de las que más han ayudado: [`resumen-skills.md`](resumen-skills.md).

Criterio de instalación: ≥ 1.000 instalaciones **o** fuente reconocida (organización oficial del
proyecto, anthropics, vercel-labs, microsoft…) con repositorio de reputación contrastada. Todo lo que
se instala se revisa antes de usarlo (contenido del `SKILL.md`; ninguna trae scripts ejecutables
salvo que se indique).

| Fecha | Área | Búsquedas (`npx skills find …`) | Instalada | Descartadas y por qué |
|---|---|---|---|---|
| 2026-12-14 | Arquitectura | `fastapi architecture`, `backend architecture` | — (ya disponible: `architecture-patterns`, 26,9K inst., y `api-and-interface-design`, `fastapi`) | `rafaelkamimura/fastapi-clean-architecture` (63 inst.), `azzam-almatrafi/modular-monolith…` (17), varias publicadas desde dominios `trycloudflare.com` (4 inst., origen no fiable), `rknall/python-backend-architecture-review` (552, autor sin reputación contrastada) |
| 2026-12-14 | Base de datos espacial | `postgis`, `spatial database`, `geospatial` | **`postgis/postgis@postgis`** (373 inst., pero repositorio oficial de PostGIS, 2.280★). Revisado: guía breve de SQL, sin código | `timescale/pg-aiguide@design-postgis-tables` (438; solapa con la oficial), `troykelly/postgis` (60), `muend/postgis-spatial-sql` (112), `davila7/geopandas` (413), skills de `spatial-databases` con < 10 inst. |
| 2026-12-14 | Modelos de demanda | (sin búsqueda nueva: ya disponible) | — (`scikit-learn`, guía de validación por grupos y en el tiempo) | — |
| 2026-12-14 | Mapas | `maplibre` | **`maplibre/maplibre-agent-skills@maplibre-tile-sources`** (1,4K inst., organización oficial de MapLibre) y **`@maplibre-cartography`** (902 inst., misma organización oficial). Revisadas: solo documentación | `mapbox/…@mapbox-maplibre-migration` (1,5K; trata de migrar desde Mapbox, no aplica), `@maplibre-pmtiles-patterns` (1,1K; no servimos teselas propias) |
| 2026-12-14 | Diseño de frontend | `react vite`, `frontend design` | — (ya disponible: `frontend-design`, la misma que `anthropics/skills@frontend-design`, 1,3M inst.) | `google-labs-code/stitch-skills@react-vite-dashboard` (11,9K; plantilla de dashboard, contraria al encargo), `leonxlnx/taste-skill@design-taste-frontend` (900K; autor sin reputación contrastada), `asyrafhussin/…@react-vite-best-practices` (3,2K; autor desconocido) |
| 2026-12-14 | Visualización de datos | `data visualization d3` | — (ya disponible: `dataviz`, obligatoria antes de cada gráfico) | `openai/plugins@d3-data-visualization` (49), `openartifactsai/open-artifacts@dataviz` (875; duplica la propia) |
| 2026-12-14 | Infraestructura y CI | `github actions ci`, `web security headers`, `fastapi security` | **`github/awesome-copilot@github-actions-efficiency`** (3,5K inst., organización GitHub). Revisada: guía y referencias, sin scripts. Ya disponibles: `multi-stage-dockerfile` y `docker-compose-patterns` | `patricio0312rev/…@github-actions-pipeline-creator` (294), `hack23/…@github-actions-cicd` (142), `liarjsdev/…@fingerprint-ci-gate` (158K, pero es una puerta de CI de un producto concreto, no aplica), `samber/cc-skills@site-launch-checklist` (5,6K; autor sin reputación contrastada), `affaan-m/ecc@web-perimeter-owasp-2025-audit` (1,8K; ídem), skills de seguridad de FastAPI con < 200 inst. |
| 2026-12-14 | Idiomas (es/gl/en) | búsquedas de internacionalización | **`daymade/claude-code-skills@i18n-expert`** (2,9K inst.). Revisada: guía de configuración y auditoría de claves, sin scripts | — |
| 2026-12-14 | Modo oscuro | búsquedas de paletas de color | **`jezweb/claude-skills@color-palette`** (3,8K inst.). Revisada: guía de escalas, tokens semánticos y contraste, sin scripts | — |
| 2026-12-14 | Accesibilidad | `web accessibility wcag` | **`addyosmani/web-quality-skills@accessibility`** (81,1K inst., Addy Osmani). Revisada: guía WCAG 2.2, sin scripts | `bkjain655/…` (14), `vaquarkhan/…` (8), `mindrally/skills@accessibility-a11y` (2,9K; autor sin reputación contrastada). Ya disponible: `web-design-guidelines` (979K) |
| 2026-12-15 | Precios de inmuebles y costes | `real estate prices`, `open data statistics` | — (nada con ≥ 1K inst. ni fuente reconocida; se sigue con `python-testing-patterns`, `postgresql-table-design`, `anthropic-skills:xlsx` y `anthropic-skills:pdf`) | `kaneliu120/opendata-best-mcp@opendata-best` (1), `scrape-badger/agent-skills@scrapebadger` (1), `hologrow/…@apify-ecommerce` (1) |
| 2026-12-15 | Portada, ranking, estacionalidad y calidad de datos | `dashboard ranking`, `kpi dashboard`, `progressive disclosure ui`, `ux simplification`, `time series seasonality`, `data quality`, `pandera` | **`wshobson/agents@kpi-dashboard-design`** (19,4K inst.) y **`wshobson/agents@data-quality-frameworks`** (12,5K inst.). Revisadas: solo guía, sin scripts | Progressive disclosure y UX (< 400 inst.), series temporales (máx. 624), `pandera` (< 400). Conectores del registro MCP: solo meteorología (Xweather, AccuWeather, Tomorrow.io) y otros ajenos al tema; ninguno de peregrinos ni de turismo, no se conecta ninguno |
| 2026-12-15 | Auditoría de seguridad, diseño y optimización | `security audit`, `web design`, `performance optimization`, `vercel-react-best-practices`, `web-design-guidelines`, `web-quality-skills` | **`cloudflare/security-audit-skill@security-audit`** (152,8K inst., Cloudflare; usada en modo guía sin ejecutar scripts), **`addyosmani/agent-skills@security-and-hardening`** (104,4K inst., Addy Osmani; solo documentación), **`vercel-labs/agent-skills@web-design-guidelines`** (Vercel; solo documentación), **`vercel-labs/agent-skills@vercel-react-best-practices`** (990,5K inst., Vercel; solo documentación), **`addyosmani/web-quality-skills@performance`** (49,7K inst.), **`@core-web-vitals`** (40,7K inst.) y **`@best-practices`** (35,5K inst.). Todas revisadas antes de usar | `security-owasp-kit.surge.sh@security-audit` (18,3K; dominio `surge.sh` sin organización contrastada), `squirrelscan/skills@security-audit` (6K; solapa con Cloudflare y Addy Osmani), clones no oficiales de `vercel-react-best-practices` en dominios `surge.sh`/`loca.lt`/`trycloudflare.com` (origen no fiable) |

## Skills propias usadas por fase

- Arquitectura y backend: `architecture-patterns`, `api-and-interface-design`, `fastapi`,
  `postgresql-table-design`, `postgis`.
- Investigación de fuentes y licencias: `anthropic-skills:deep-research`.
- Modelo: `scikit-learn` (validación por ruta y en el tiempo, AUC con intervalo bootstrap y comparación con alternativas simples).
- Informes: `anthropic-skills:pdf`, `anthropic-skills:xlsx` (fórmulas vivas verificadas con LibreOffice).
- Gráficos: `dataviz` (antes de cada gráfico del PDF y del frontend).
- Frontend: `frontend-design`, `maplibre-cartography`, `maplibre-tile-sources`, `accessibility`, `web-design-guidelines`.
- Idiomas y modo oscuro: `i18n-expert` (paridad de claves, formatos por idioma, errores de la API traducidos), `color-palette` y `dataviz` (rampas y marcas del tema oscuro validadas con `validate_palette.js --mode dark`).
- Contenedores y CI: `multi-stage-dockerfile`, `docker-compose-patterns` (validación con su `verify-compose.sh`), `github-actions-efficiency` (caché por lockfile, cancelación por concurrencia, sin filtros de rutas que oculten validaciones).
- Tests: `python-testing-patterns`.
- Portada y auditoría de datos: `kpi-dashboard-design` (cuatro cifras con su contexto, del resumen al detalle, sin
  saturar, pensando en el móvil), `data-quality-frameworks` (comprobaciones de coherencia: totales que cuadran, rangos
  plausibles por sector, series con cambios de cobertura) y `dataviz` (forma de «énfasis» para la estacionalidad).
