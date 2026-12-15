# Auditoría del repositorio (Fase 0)

*Fecha: 14-12-2026 · Rama de trabajo: `release/2.0` · Estado auditado: commit `f0293e4` de `main`.*

## 1. Qué había

El repositorio `datathon-ubicaciones-galicia` contenía **dos proyectos de datatón** sin relación de código entre sí:

| Proyecto | Ficheros | Producto | Estado |
|---|---|---|---|
| Gasolineras y cargadores eléctricos (España) | `src/`, `ejecutar.ps1`, `README_gasolineras.md`, `docs/gasolineras/` | Mapa HTML estático con score por celda de 1 km² | Ajeno al Camino; solo se reaprovecha `src/base.py` (rejilla de población) |
| Camino de Santiago (Galicia) | `camino/datos.py`, `camino/modelo.py`, `camino/mapa.py`, `camino/plantilla.html` | Un único `docs/index.html` (1,1 MB, datos incrustados) publicado en GitHub Pages | Base de la plataforma |

### Arquitectura actual (Camino)

Tres scripts que se ejecutan en cadena (`ejecutar_camino.ps1`) y escriben ficheros:

1. **`datos.py`** — lee las relaciones OSM del Camino de un extracto Geofabrik de Galicia, genera un punto cada 500 m
   (2.364 en el Camino + 3.000 pueblos de control fuera de él), reparte peregrinos por grafo (Dijkstra hacia la
   Catedral), y cruza negocios (OSM 2023-01, 2024-01, 2026-11; REAT 2025-03 y 2026-11) y contexto (población, renta,
   tráfico, edificios).
2. **`modelo.py`** — por sector: oferta esperada λ (gradient boosting Poisson, fuera de muestra por Camino) y una
   logística de apertura con 4 términos. Valida por Camino no visto y en el tiempo (2023→2024 entrena, 2024→2026 prueba).
3. **`mapa.py`** — vuelca todo a JSON dentro de una plantilla HTML con Leaflet y teselas de satélite de Esri.

No hay backend, base de datos, API, tests, CI, Docker ni control de dependencias reproducible (solo un
`requirements.txt` con versiones fijadas para Python 3.14).

## 2. Datos: de dónde salen y qué fiabilidad tienen

| Dato | Origen | Fiabilidad | Observaciones |
|---|---|---|---|
| Trazado de los Caminos | Relaciones OSM (Geofabrik, ODbL) | **Alta** como geometría | Solo la parte gallega. Sin etapas ni kilometraje oficial. |
| Peregrinos por tramo | `CAMINOS` en `datos.py`: cifras por punto de entrada (Sarria 162.000, Tui 100.000, O Cebreiro 80.000…) atribuidas a «Oficina del Peregrino 2025» | **Baja / no trazable** | Ver §3. Varias cifras son estimaciones del autor sin fuente (O Cebreiro, Ribadeo, A Fonsagrada, Rubiá…), y Fisterra-Muxía usa una constante de 15.000 sin fuente. |
| Estacionalidad | — | **No existe** | El modelo usa cifras anuales; el Camino se concentra de mayo a octubre. |
| Alojamientos | REAT (Xunta, abertos.xunta.gal), copias 2025-03 (archive.org, **truncada**) y 2026-11 | **Alta** (registro oficial) | Licencia **CC BY-SA 4.0**, no CC BY. La copia de 2025 está cortada a media lectura (el propio código lo reconoce). |
| Bares, restaurantes, tiendas | OSM (3 extractos históricos Geofabrik) | **Media** | OSM no es un censo: «aperturas» pueden ser altas de mapeo. Se filtran duplicados a < 30 m, pero queda ruido. |
| Población | Censo 2021 en rejilla 1 km (INE) reescalado con el padrón 2023-2025 | **Alta** | El INE ya publica el padrón a 1-1-2026; el repositorio usa 2025. |
| Renta | Atlas de Distribución de Renta de los Hogares (INE, 2022) | **Alta** | Por sección censal. |
| Tráfico | Mapa de tráfico 2025 (Mº de Transportes) | **Alta** | Solo red estatal; aporta poco al Camino a pie. |
| Mapa base | Esri World Imagery sin cuenta | **Riesgo legal** | Sus condiciones exigen software Esri o cuenta ArcGIS; no está claro que se pueda usar así en una web pública. |
| Leaflet | `unpkg.com` sin SRI | Riesgo de cadena de suministro | Sin integridad ni versión fijada por hash. |

## 3. Cifras sin fuente, inventadas o engañosas

1. **Flujos de peregrinos.** Las cifras de `CAMINOS` se presentan como «Oficina del Peregrino 2025» pero son
   redondeos y repartos del autor; el README lo admite a medias («el reparto … es una estimación»). En la web no se
   distingue qué es dato oficial y qué estimación. *Acción:* sustituirlas por la tabla oficial por punto de inicio y
   ruta, con fecha y URL, y marcar como **estimación del modelo** el reparto por tramo.
2. **«Factibilidad» presentada como probabilidad con decimales** (p. ej. «12,3 %»). Es la probabilidad de que
   *se abra* un negocio de ese tipo, no de que sea rentable; los decimales sugieren una precisión que no existe.
   *Acción:* mostrarla como índice 0-100 en percentiles y explicar qué mide.
3. **«% de la demanda que ponen los peregrinos»**: contrafactual de un modelo (poner el tramo con los peregrinos del
   Camino de Invierno). Es razonable como estimación, pero se presenta como hecho. *Acción:* etiquetarlo como
   estimación del modelo y explicarlo.
4. **No había viabilidad económica**: ni ingresos, ni costes, ni punto de equilibrio. La pregunta «¿es viable abrir X
   en Y?» no se podía responder.

## 4. El modelo: qué es fiable

- **Validación honesta**: fuera de muestra por Camino (GroupKFold) y en el tiempo; compara con líneas base simples
  (solo peregrinos, solo población). Con aperturas OSM ruidosas, AUC 0,86-0,89 y 57-66 % de las aperturas en el 10 %
  mejor. Se conserva, se recalcula y se documenta como **estimación del modelo**.
- **Riesgos**: las aperturas de alojamiento solo tienen dos fechas (validación únicamente por Camino); el
  contrafactual depende de cómo se mida el flujo; los puntos de control fuera del Camino sesgan la parte local.

## 5. Qué sobra

- El proyecto de gasolineras y cargadores (`src/`, `ejecutar.ps1`, `docs/gasolineras/`, salidas en `output/`): se
  mueve a `legacy/`. `src/base.py` se reaprovecha en el pipeline. *(Después, `legacy/`, `docs/gasolineras/` y el
  `requirements.txt` de la versión 1 se quitaron del repositorio; siguen en el historial, hasta el commit `682e86b`.)*
- La página monolítica con 1,1 MB de JSON incrustado: se sustituye por API + frontend.
- Datos crudos de gasolineras en `data/raw/` (DGT, MITECO, electrolineras, movilidad, Natura 2000: ~1,6 GB) no los
  usa el Camino. Están fuera de git (`.gitignore`); no se borran.

## 6. Qué falta

| Falta | Cómo se resuelve en la 2.0 |
|---|---|
| El Camino como **línea** con kilometraje | Ejes por ruta en PostGIS y referenciación lineal (`ST_LineLocatePoint`), km a Santiago por tramo y negocio |
| Etapas | Etapas de referencia, situadas sobre el eje |
| Demanda mensual | Reparto mensual oficial de la Oficina del Peregrino + ocupación mensual de albergues (INE, EOA) |
| Viabilidad económica | Motor de escenarios con supuestos editables, equilibrio, recuperación y sensibilidad |
| Separar dato oficial / estimación / supuesto | Cada valor lleva su `origen` y su `fuente` en la API y en la interfaz |
| Fuentes y licencias | Tabla `fuente` y página de metodología |
| Backend, BD, tests, Docker, CI | FastAPI + PostGIS + pytest + Docker Compose + GitHub Actions |
| Accesibilidad, móvil, rendimiento | Frontend nuevo (Vite + React + MapLibre) auditado con `web-design-guidelines` |

## 7. Datos oficiales consultados con el conector del INE (14-12-2026)

Guardados en `datos/ine/` con operación, tabla, filtros y periodo:

| Uso | Operación | Tabla | Filtros |
|---|---|---|---|
| Ocupación mensual y plazas de albergues por comunidad | Encuesta de Ocupación en Albergues (328) | [9667](https://www.ine.es/jaxiT3/Tabla.htm?t=9667) | 9 CCAA del Camino + total; plazas, establecimientos, grado de ocupación por plazas; últimos 36 meses |
| Plazas y ocupación hotelera de Santiago | Encuesta de Ocupación Hotelera (238) | [75198](https://www.ine.es/jaxiT3/Tabla.htm?t=75198) | Punto turístico Santiago de Compostela; 24 meses |
| Tarifa media diaria (ADR) de Santiago | Indicadores de Rentabilidad del Sector Hotelero (180) | [46298](https://www.ine.es/jaxiT3/Tabla.htm?t=46298) | Santiago de Compostela; dato; 24 meses |
| Padrón municipal | Cifras oficiales de población (22) | [29005](https://www.ine.es/jaxiT3/Tabla.htm?t=29005) | Municipios de muestra; contraste con el fichero crudo |
| Empresas por municipio | DIRCE (43) | [4721](https://www.ine.es/jaxiT3/Tabla.htm?t=4721) | Municipios de muestra; total y comercio-transporte-hostelería |
| Coste laboral por trabajador | ETCL (303) | [6033](https://www.ine.es/jaxiT3/Tabla.htm?t=6033) | Divisiones 47, 55, 56; coste laboral total; 4 trimestres |
| Estructura de costes y margen del sector | Estadística Estructural de Empresas: Servicios (130) | [36179](https://www.ine.es/jaxiT3/Tabla.htm?t=36179) | CNAE 5520, 5610, 5630; 2024 |

Contraste: el padrón del fichero crudo coincide con el conector para 2025 (Santiago 100.965; Sarria 13.726;
Arzúa 5.916), pero el INE ya publica 1-1-2026 (Santiago 101.694), que el pipeline nuevo descarga.

## 8. Estado al cierre de la 2.0 (rama `release/2.0`)

| Hallazgo de la auditoría | Estado |
|---|---|
| Flujos de peregrinos sin fuente (§3.1) | Resuelto: totales por ruta, inicio y mes de la Oficina del Peregrino en `datos/peregrinos/` con URL y fecha. El reparto por tramo se etiqueta como **Estimación** |
| «Factibilidad» con decimales (§3.2) | Resuelto: índice 0-100 en percentiles, explicado en la ficha y en `/fuentes#modelo` |
| Sin viabilidad económica (§3.4) | Resuelto: simulador con tres escenarios, equilibrio, recuperación, sensibilidad e informes PDF/XLSX |
| Esri sin cuenta como mapa base | Resuelto: OpenFreeMap con atribución (sigue el riesgo de servicio sin garantía) |
| Leaflet desde `unpkg` sin SRI | Resuelto: MapLibre empaquetado en el propio build; CSP sin orígenes externos de script |
| REAT tratado como CC BY | Resuelto: CC BY-SA 4.0 en `/fuentes` y en el pie |
| Sin backend, BD, tests, Docker ni CI | Resuelto: ver `README.md` y `docs/deploy.md` |
| Camino sin km ni etapas | Resuelto: km a Santiago sobre el eje y 61 etapas de referencia situadas en él |
| Validación del modelo | Recalculada (aperturas de prueba entre la fecha de corte y noviembre de 2026; AUC con IC 95 % por bootstrap):<br>• bar: 0,85 [0,81-0,88];<br>• restaurante: 0,89 [0,86-0,92];<br>• tienda: 0,89 [0,86-0,92];<br>• alojamiento, solo por ruta: 0,88 [0,83-0,92].<br>Línea base «solo población a 2 km»: entre 0,70 y 0,85 |

Pendiente, fuera del código:
- autorización de la Oficina del Peregrino para el uso público de sus cifras;
- ~~decidir qué hacer con el mapa de la versión 1 publicado en GitHub Pages~~: se quitó (`docs/index.html`); sigue en el historial de git.
