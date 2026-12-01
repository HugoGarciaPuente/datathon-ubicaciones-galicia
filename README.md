# ¿Qué negocio abrir en el Camino de Santiago? · Galicia

Factibilidad de cuatro tipos de negocio en cada tramo de 500 m de los Caminos de Santiago en Galicia (2.364 tramos): **alojamiento, bar o cafetería, restaurante y tienda de alimentación**. Usa datos públicos reales y se valida con las aperturas que ocurrieron **después** de la fecha de corte.

**Mapa:** https://hugogarciapuente.github.io/datathon-ubicaciones-galicia/ (copia en [`docs/index.html`](docs/index.html)).

Sobre imagen de satélite muestra:
- los **Caminos**, más gruesos cuantos más peregrinos pasan;
- las **mejores ubicaciones libres** de cada tipo de negocio, en población y en ruta, con el porqué de cada una;
- los **negocios actuales** a menos de 1 km del Camino;
- las **aperturas de prueba**, que ocurrieron después de la fecha de corte y sirven para comprobar el modelo.

Al hacer clic en cualquier punto de un Camino se ven los datos de ese tramo: peregrinos, población, negocios, oferta esperada y factibilidad.

El proyecto anterior (gasolineras y cargadores eléctricos) sigue en [`README_gasolineras.md`](README_gasolineras.md), con su mapa en [`/gasolineras/`](https://hugogarciapuente.github.io/datathon-ubicaciones-galicia/gasolineras/).

## Resultados

| | Alojamiento | Bar / cafetería | Restaurante | Tienda de alimentación |
|---|---|---|---|---|
| Hoy a menos de 300 m del Camino | 1.089 | 1.708 | 1.261 | 874 |
| Tramos con apertura de prueba | 45 (mar-2025 → nov-2026) | 138 | 124 | 103 |
| **Prueba con el futuro:** AUC / top 10 % | — | **0,86 / 59 %** | **0,89 / 66 %** | **0,89 / 64 %** |
| **Prueba con un Camino no visto:** AUC / top 10 % | **0,90 / 62 %** | 0,86 / 57 % | 0,89 / 65 % | 0,89 / 66 % |
| Alternativa simple: población a 2 km (AUC / top 10 %) | 0,69 / 29 % | 0,80 / 41 % | 0,84 / 44 % | 0,85 / 47 % |
| Alternativa simple: solo peregrinos (AUC) | 0,74 | 0,62 | 0,64 | 0,61 |
| Demanda que ponen los peregrinos en el Camino Francés | 82 % | 38 % | 53 % | 43 % |

**Cómo leer las pruebas:**
- **Top 10 %:** parte de las aperturas reales que cayeron en el 10 % de tramos con mejor score. Al azar sería el 10 %.
- **Prueba con el futuro (OpenStreetMap):** el modelo se entrena con la oferta de enero de 2023 y las aperturas de 2023, y se prueba con las aperturas de enero de 2024 a noviembre de 2026.
- **Prueba con un Camino no visto:** el modelo que puntúa un Camino se entrena sin ese Camino ni los pueblos de alrededor.
- **Alojamiento:** solo hay dos fechas del registro oficial, así que se valida solo por Camino.

**Demanda del peregrino:** es la parte de la oferta esperada que desaparecería si por ese mismo sitio pasaran tan pocos peregrinos como por el Camino de Invierno (unos 1.500 al año), con todo lo demás igual. En el Camino Francés después de Sarria es la mayor parte; en el Inglés o el Sanabrés pesa mucho menos, porque esos Caminos cruzan ciudades.

## Cómo funciona

1. **Tramos** (`camino/datos.py`):
   - Se toma un punto cada 500 m de los Caminos en Galicia, con el trazado de las relaciones de OpenStreetMap: Francés, Portugués, Portugués da Costa, Norte, Primitivo, Inglés, Sanabrés, Invierno y Fisterra-Muxía.
   - **Peregrinos por tramo:** los de cada punto de entrada en Galicia o de inicio se reparten por su Camino hasta Santiago. Las cifras son de la Oficina del Peregrino de 2025, por ejemplo Sarria 162.000, Tui 100.000 y Ferrol 28.000; los Caminos que se unen suman.
   - **Negocios:**
     - Alojamiento: registro REAT de Turismo de Galicia (albergues, pensiones, hoteles y turismo rural) de marzo de 2025 (copia de archive.org) y de noviembre de 2026. Las aperturas son las altas entre las dos fechas.
     - Bares, restaurantes y tiendas: OpenStreetMap a 1/1/2023, 1/1/2024 y 29/11/2026 (Geofabrik). Las aperturas son objetos nuevos a más de 30 m de uno anterior del mismo tipo.
   - **Contexto:** población (censo y padrón en rejilla de 1 km), edificios a 300 m, núcleos a 1 km, distancia al pueblo más cercano, renta, tráfico de la carretera y el resto de servicios a 1 km.
   - **Puntos de control:** 3.000 pueblos a más de 3 km de cualquier Camino, sin peregrinos, para que el modelo aprenda también la demanda puramente local.
2. **Modelo** (`camino/modelo.py`), para cada tipo de negocio:
   - **Oferta esperada λ:** Poisson con gradient boosting del número de negocios a menos de 300 m, siempre fuera de muestra por Camino.
   - **Factibilidad:** regresión logística de apertura con cuatro términos: log λ, hueco a 5 km (oferta esperada frente a real), negocios ya en el tramo y distancia al más cercano.
   - **Candidatas:** tramos sin ese negocio a menos de 300 m, separados 4 km. Son de dos tipos:
     - en población: al menos 2.000 habitantes a 2 km;
     - en ruta: el resto, con el más cercano a 1,5 km o más.
3. **Mapa** (`camino/mapa.py` y `camino/plantilla.html`): escribe `docs/index.html`.

## Ejecutar

```powershell
.\ejecutar_camino.ps1
```

Tarda unos 5 minutos la primera vez (lee los extractos de OSM) y menos de 1 minuto después. Necesita los datos en `data/raw/` (no están en el repositorio):
- `osm_galicia/`: `galicia-230101.osm.pbf`, `galicia-240101.osm.pbf` y `galicia-261129.osm.pbf` de download.geofabrik.de;
- `reat/`: directorio de alojamientos actual (abertos.xunta.gal) y la copia de marzo de 2025 de archive.org;
- `data/processed/base_celdas.parquet`: rejilla de población del proyecto anterior (`src/base.py`).

## Límites

- **Peregrinos por tramo estimados:** los totales por Camino y los grandes puntos de inicio son oficiales, pero el reparto entre quienes entran en Galicia y quienes empiezan dentro es una estimación. Los valores están en `CAMINOS`, en `camino/datos.py`.
- **Sin estacionalidad:** el Camino se concentra de mayo a octubre y el modelo usa cifras anuales.
- **OpenStreetMap no es un censo:** un bar nuevo en OSM puede ser un bar antiguo que alguien acaba de mapear. Se descartan los que sustituyen a otro en el mismo sitio, pero queda ruido. Los alojamientos usan el registro oficial y no tienen este problema.
- **Factibilidad = probabilidad de que abra:** el modelo dice dónde se abren negocios de ese tipo, no si serán rentables. No hay datos abiertos de ventas, alquileres ni cierres fiables.
- **Galicia solamente:** fuera de Galicia faltan el registro de alojamientos y la cifra de peregrinos por tramo.

## Fuentes

Oficina del Peregrino (estadísticas 2025), Turismo de Galicia (REAT, abertos.xunta.gal), OpenStreetMap (extractos de Geofabrik), INE (censo 2021 en rejilla, padrón y Atlas de Renta) y Mº de Transportes (mapa de tráfico 2025).
