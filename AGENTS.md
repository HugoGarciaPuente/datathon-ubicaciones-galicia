# AGENTS.md: guía para quien trabaje en este repositorio (personas o agentes)

## Qué es

O camiño das oportunidades: viabilidad de negocios (albergue, bar, restaurante, tienda) en cada punto de la parte gallega del Camino
de Santiago. Pipeline Python → PostGIS → API FastAPI → SPA React servida por la propia API. Ver `README.md`.

## Reglas del proyecto (no negociables)

1. **Ninguna cifra sin fuente.**
   - Un dato oficial lleva su operación, tabla, filtros y periodo; las series del INE están en `datos/ine/` tal como las devolvió la API.
   - Si un dato no existe, la interfaz lo dice: no se rellena.
2. **Separar siempre el origen.** Cada valor que llega al usuario tiene un `origen`:
   - `oficial`: dato publicado por un organismo;
   - `modelo`: estimación propia;
   - `supuesto`: valor de partida editable;
   - `usuario`: valor que ha cambiado el usuario.
   Se pinta con el componente `Origen` y nunca se mezclan dos orígenes en una misma cifra.
3. **Rangos, no precisión falsa.**
   - Las cifras económicas se redondean a dos cifras significativas (`significativo`).
   - Un resultado por debajo del 2 % de las ventas se muestra como «≈ 0 € (equilibrio)» (`eurResultado`).
   - El veredicto siempre va de pesimista a optimista.
4. **El Camino es una línea.** Las posiciones se expresan en km a Santiago sobre el eje de cada ruta (`ST_LineLocatePoint`). Los últimos 100 km (Sarria en el Francés) son un mercado aparte.
5. **Aviso legal visible:** no es asesoramiento financiero (pie de página, simulador e informes).
6. **Fuera de git:** `.env`, `data/` (crudos y procesados), volcados (`*.dump`, `*.sql.gz`) y credenciales.

## Mapa del código

| Ruta | Qué hay |
|---|---|
| `pipeline/camino_etl/` | `base_celdas` → `tramos` (paso 1) → `municipios` (2) → `modelo` (3) → `cargar` (4) |
| `db/migraciones/` | Esquema SQL (`001_esquema.sql`, `002_precio_inmueble.sql`, `003_modelo_avanzado.sql`; lo aplica `cargar`) |
| `datos/` | Semillas pequeñas y versionadas: INE (incluye supervivencia CODEM `82129`), Oficina del Peregrino, etapas, `fuentes.json` |
| `backend/app/dominio/` | Motor de viabilidad (`viabilidad.py`), supuestos acoplados al ML (`supuestos.py`), Monte Carlo correlacionado (`montecarlo.py`) y optimizador estacional (`optimizador.py`): Python puro, sin E/S |
| `backend/app/servicios/` | Casos de uso: combinan repositorio y dominio |
| `backend/app/repositorios/` | SQL contra PostGIS (psycopg 3, pool) |
| `backend/app/api/` | Rutas `/api/v1/*`; errores con formato `{"error": {"codigo", "mensaje"}}` |
| `backend/app/informes/` | PDF (reportlab) y XLSX (openpyxl, con fórmulas vivas) |
| `frontend/src/estado/url.ts` | **Todo el estado de la interfaz vive en la URL** (`tramo`, `sector`, `capa`, `s.<supuesto>`, `e.<escenario>`, `t`) |
| `frontend/src/componentes/capas.ts` | Clasificación de las capas del mapa (cortes y etiquetas) |
| `frontend/src/graficos/` | Gráficos SVG propios con tooltip y tabla `<details>` |

## Comandos

```powershell
# backend
cd backend; uv run ruff check .; uv run pytest -q            # los tests "db" piden PostGIS cargado (5433)
uv run fastapi run --port 8000 --host 127.0.0.1               # sin --reload, ver problemas
# pipeline
cd pipeline; uv run ruff check camino_etl; uv run pytest -q
uv run python -m camino_etl.costes; uv run python -m camino_etl.cargar   # precios de inmuebles y recarga
# frontend
cd frontend; npx tsc -b; npx eslint .; npx vitest run; npm run build; npm run dev
# todo junto, en contenedores
docker compose up -d --build db api; docker compose --profile carga run --rm carga
```

## Convenciones

- Código, commits y documentación **en español** (sin anglicismos innecesarios).
- La interfaz está en **español, gallego e inglés**:
  - Frontend: diccionarios tipados en `frontend/src/i18n/` (`es.tsx` es la referencia; `gl.tsx` y `en.tsx` se tipan con `Textos`, así que tsc obliga a tener las mismas claves). Nada de texto visible fuera de ellos.
  - El idioma va en la URL (`?lang=es|gl|en`) y en localStorage; por defecto, el del navegador. Cifras con `Intl` (es-ES, gl-ES, en-GB) en `util/formato.ts`.
  - API: `?lang=` en cada petición; textos en `backend/app/i18n/` (gallego según la norma de la RAG, inglés británico). `unidad` es un código estable en español y lo que se enseña es `unidad_texto`. Las atribuciones exigidas por licencia no se traducen.
  - Nombre: «O camiño das oportunidades», siempre en gallego y con `translate="no"`.
- Sin dependencias nuevas sin motivo; las de Python, con `uv` y lockfile; las del frontend, con `npm ci`.
- Diseño (`frontend/src/estilos/base.css`), con el mojón (la piedra kilométrica) como elemento propio:
  - Colores: piedra `#f1f2ee`, tinta `#1c2430`, cobalto `#1e4fa3`, flecha `#f2c230` y óxido `#a63a2b`. La flecha solo marca la selección y la ruta; nunca es color de texto.
  - Rampas: demanda en azul y presión en óxido, validadas con el validador de la skill `dataviz` (`--mode light --ordinal`).
  - Nada de verde/rojo: falla la prueba de deuteranopía.
  - Modo oscuro opcional (botón de la cabecera; sin elegir, sigue al sistema): `data-tema` en `<html>`, fijado antes de pintar por `public/tema.js` (la CSP no admite scripts en línea). Tiene tonos propios, no una inversión: marcas de gráfico `--dato-gana`/`--dato-pierde` y rampas del mapa sobre el mapa base oscuro de OpenFreeMap validadas con `--mode dark`; textos AA comprobados. Ningún color fijo en componentes: todo por variables.
- Gráficos:
  - Un solo eje.
  - Barras de 24 px como máximo, con 4 px de radio en el extremo.
  - Líneas de referencia discontinuas, con nombre y valor.
  - Siempre tooltip y tabla.
- Accesibilidad:
  - Cada pantalla tiene un `h1`, aunque sea oculto.
  - Al navegar, el foco va a `#contenido`.
  - Regiones vivas solo en el veredicto, el rango y el estado de las descargas.
  - Los controles del mapa están traducidos (`locale` en `Mapa.tsx`).

## Problemas encontrados (y cómo se resolvieron)

| Problema | Causa | Solución |
|---|---|---|
| `fastapi dev` en Windows no recargaba los cambios | El vigilante de ficheros de uvicorn no detectaba ediciones en esta máquina | Usar `fastapi run` y reiniciar a mano; el `launch.json` ya lo hace así |
| «Worker failed to load» en MapLibre con Vite | MapLibre 6 crea su worker desde una URL que Vite no resolvía | `setWorkerUrl(urlWorker)` con `import urlWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url"` y `worker.format: "es"` en `vite.config.ts` |
| El mapa medía 0 px de alto | La hoja de MapLibre se carga después y su `.maplibregl-map { position: relative }` ganaba | Mayor especificidad: `.explorador-mapa .mapa { position: absolute; inset: 0 }` |
| Expresión inválida en `circle-stroke-width` | `zoom` dentro de un `case` | `interpolate` sobre `zoom` en el primer nivel, con el `case` dentro de cada parada |
| `map.fire()` no admite eventos propios en MapLibre 6 | API más estricta | Cola `pendientes` que se vacía en `load` |
| ESLint `react-hooks` 7: ref asignado en el render; `setState` en un efecto | Reglas nuevas del compilador de React | El ref se actualiza en un `useEffect`; la sincronización con props usa el patrón de «estado previo» |
| Rutas inexistentes devolvían `{"detail": …}` | El manejador estaba registrado sobre la `HTTPException` de FastAPI, no la de Starlette | Registrarlo sobre `starlette.exceptions.HTTPException` |
| `curl /analizar` daba 404 en producción | `app.frontend()` solo devuelve `index.html` a peticiones de navegación (`Accept: text/html`) | Correcto por diseño: los navegadores sí reciben la SPA. Para probarlo con curl hay que enviar `-H "Accept: text/html"` |
| El panel de vista previa no pintaba el mapa en capturas | El panel estaba oculto: sin animación, WebGL no dibuja | Mostrar el panel antes de capturar |
| Botón de etapa seleccionado con texto blanco sobre fondo claro | Un `nth-child` ganaba en especificidad | Igualar la especificidad de `[aria-pressed="true"]` |
| `recalc.py` de la skill xlsx fallaba en Windows | Usa sockets `AF_UNIX` para hablar con LibreOffice | Recalcular con `soffice --headless --calc --convert-to xlsx` y leer con `openpyxl` (`data_only=True`): 0 errores y valores iguales a los de la API |
| `COPY` a PostGIS: «invalid geometry» | Se enviaba WKB en bytes | WKB en hexadecimal como texto (`wkb()` en `cargar.py`) |
| Error de tipo bigint con «5721.0» | Enteros que llegaban como `float` desde pandas | `entero()` redondea antes de copiar |
| `uv` no encontraba Python 3.13 | No había intérprete gestionado | `uv python install 3.13` (el proyecto exige `>=3.13`) |
| Fin de línea mezclado (CRLF/LF) entre Windows y la CI | Editor y Git en Windows | `.gitattributes` con `* text=auto eol=lf` (salvo `*.ps1`) |
| `.gitignore` listaba `uv.lock` pero los lockfiles estaban versionados | Restos de la versión 1 | Se quitan del `.gitignore`: los lockfiles deben estar en git para `uv sync --locked` |
| `httpx` no enviaba el formulario del Catastro (JAXI) | Campos repetidos con el mismo nombre | Cuerpo `application/x-www-form-urlencoded` construido a mano con `quote_plus` (`_Formulario` en `costes.py`) |
| Rango P25–P75 del alquiler por m² no ordenado | Se dividía cada percentil de renta por el mismo percentil de superficie | Dividir las tres rentas por la superficie mediana |
| Precio de compra por municipio con el índice catastral daba saltos absurdos | Las ponencias de valores son de años distintos en cada municipio | El catastral solo se usa como cociente dentro del municipio (local/piso); la compra se reparte con el alquiler de SERPAVI |
| Idealista devolvía 403 a la descarga | Bloquea clientes automáticos | Solo fuentes oficiales con descarga abierta: SERPAVI, MIVAU, Catastro, Observatorio da Vivenda |
| El albergue daba el mismo resultado en todos los puntos (siempre en pérdidas) | La ocupación era la media gallega del INE en todas partes | `factor_ocupacion` pasa a modelo: peregrinos por plaza a 5 km frente a la mediana gallega (serie `peregrinos_por_plaza_albergue`), raíz cuadrada, entre 0,5 y 1,6 |
| Bares con 390 clientes al día atendidos por 2 personas | No había tope de capacidad | `capacidad_persona_dia` (bar 60, restaurante 25, tienda 70) y equipo por defecto dimensionado a la demanda media (`equipo_para`); fórmula `MIN` en el XLSX |
| Con el tope de capacidad los mejores puntos empataban | Todos topaban con el mismo equipo de 2 personas | Equipo por defecto según la demanda del punto (origen «modelo», editable), en medias jornadas y hasta 8 |
| La serie del INE de viajeros en albergues bajaba mientras las compostelas subían | Cambio de cobertura de la EOA (2019 casi vacía) | No se usa para tendencias; la afluencia sale de las compostelas por camino y mes 2023–2025 |
| Tras cambiar la forma de `/afluencia`, la portada se quedaba en blanco | El navegador servía la respuesta antigua de su caché (1 h) | Campos nuevos opcionales en el frontend y `max-age=600` en `/ranking` y `/afluencia` |
| Los tests de API no pueden ir en la CI | Necesitan los artefactos del pipeline, que no están en git | La CI ejecuta `pytest -m "not db"`; los de API, en local tras la carga |

## Antes de dar algo por terminado

1. Lint, tipos y tests de las tres partes en verde.
2. `npm run build` sin errores.
3. **Verlo en el navegador**, en escritorio y a 375 px, con la consola limpia. Una pantalla no está bien hasta que se ha visto.
4. Si cambia un dato o un supuesto, revisar `/fuentes` y la fuente en `datos/fuentes.json`.
