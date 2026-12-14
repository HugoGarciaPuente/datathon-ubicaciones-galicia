# Proyecto anterior · ¿Dónde abrir en Galicia? Gasolineras y cargadores eléctricos

Score para cada celda de 1 km² de Galicia (19.437 celdas) y para dos sectores, con datos públicos reales. Se valida con las aperturas que ocurrieron **después** de la fecha de corte.

**Mapa:** https://hugogarciapuente.github.io/datathon-ubicaciones-galicia/gasolineras/ (copia en [`docs/gasolineras/index.html`](docs/gasolineras/index.html), 0,3 MB).

Sobre imagen de satélite muestra:
- las **candidatas** propuestas por el modelo (15 urbanas y 15 de carretera por sector), con el porqué de cada una al hacer clic;
- la **oferta actual** (gasolineras o puntos de recarga);
- las **aperturas de prueba**, que ocurrieron después de la fecha de corte y sirven para comprobar el modelo;
- las **vías principales**: autovías, autopistas y carreteras nacionales del mapa de tráfico 2025.

Un selector cambia entre gasolineras y cargadores eléctricos. Cada elemento se puede ocultar desde la leyenda.

Versiones anteriores (solo en local, en `output/`): España entera con capas de score (`src/v2/`) y la primera, solo gasolineras de la península (`src/v1/`).

## Cómo se entrena y se valida

- **Entrenamiento:** los modelos se entrenan con **toda la península**. Galicia sola tiene pocas aperturas (24 gasolineras y 51 ubicaciones de recarga en el periodo de prueba) y la península aporta 675 y 3.690 para aprender.
- **Score y validación:** se calculan **solo en Galicia**.
- **Periodos:**
  - Gasolineras: se entrena con el corte del 1/1/2024 y las aperturas de 2024, y se prueba con las de enero de 2025 a diciembre de 2026.
  - Cargadores: se entrena con la red de septiembre de 2024 y las nuevas hasta diciembre de 2025, y se prueba con las de diciembre de 2025 a septiembre de 2026.

## Variables: qué se añadió y qué se quitó

Variables nuevas candidatas:
- **Censo 2021 en rejilla (INE):** % de mayores de 64, % con estudios superiores, % de población activa y % de extranjeros, todos a 2 km.
- **Población:** dispersión del poblamiento (núcleos habitados a 5 km) y crecimiento desde 2021 (padrón).
- **Carreteras:** IMD estatal y de pesados (ahora usable porque Galicia la tiene) y distancia a autovía o autopista.
- **Distancia a Portugal**, por el turismo de carburante (Natural Earth).
- **Motorización:** turismos nuevos de particulares por 1.000 habitantes (DGT).
- **Precio del gasóleo de la zona** frente a la provincia, como término del score de gasolineras.

**Selección:**
- **Método:** eliminación hacia atrás usando **solo el periodo de entrenamiento** (`--seleccion`). Se quita la variable cuya ausencia menos baja el AUC de apertura con validación cruzada por provincias, mientras no baje más de 0,0005.
- **Prueba:** el periodo de prueba no interviene en la selección; solo sirve para comprobarla.

| | Gasolineras | Cargadores |
|---|---|---|
| Candidatas → seleccionadas | 22 → **12** | 25 → **7** |
| Se quedan (nuevas en negrita) | suelo comercial e industrial, viajes/día, población (celda, 2 y 10 km), **distancia a autovía**, **dispersión**, **% estudios superiores**, **distancia a Portugal**, **% extranjeros**, supermercados | población (celda y 5 km), gasolineras a 2 km, hoteles, suelo comercial e industrial, viajes/día |
| Salen | renta, IMD y pesados, viajes de celdas vecinas, población a 5 km, hoteles, % mayores, % activos, crecimiento, motorización; el precio de la zona tampoco mejora el score | **coches eléctricos (flota y tasa)**, renta, IMD, todas las de censo, distancia a autovía y a Portugal, población a 2 y 10 km, supermercados, motorización |

**Resultado en el periodo de prueba (Galicia):**

| | Gasolineras: AUC | Gasolineras: top 5 % | Cargadores: AUC | Cargadores: top 5 % |
|---|---|---|---|---|
| Variables de la v2 | 0,869 | 46 % | 0,964 | 78 % |
| Todas las candidatas | 0,882 | 50 % | 0,962 | 75 % |
| **Seleccionadas** | **0,881** | **54 %** | **0,963** | **76 %** |

**Lectura:**
- **Gasolineras.** Las variables nuevas mejoran algo la predicción en Galicia (AUC +0,012, top 5 % +8 puntos). Con 24 aperturas de prueba la mejora es orientativa; en la península el AUC apenas cambia (0,889 → 0,890).
- **Cargadores.** La selección no mejora la precisión, pero deja un modelo **igual de bueno con 7 variables en lugar de 25**. La flota de coches eléctricos no aporta nada que no explique ya la población, porque los operadores despliegan donde hay gente, gasolineras y hoteles.

## Resultados en Galicia

| | Gasolineras | Cargadores |
|---|---|---|
| Oferta hoy | 716 gasolineras | 450 ubicaciones de recarga (259 con carga rápida) |
| Aperturas de prueba | 24 | 51 |
| AUC del score | **0,881** | **0,963** |
| Aperturas en el 5 % de celdas mejor puntuadas | **54 %** | **76 %** |
| Alternativa simple: población a 5 km | AUC 0,736 | AUC 0,867 |

**Viabilidad (gasolineras):**
- **Modelo:** regresión logística L1, entrenada con los 80 cierres de 2024 de la península y probada con los 216 de 2025-26.
- **Resultados:** AUC 0,62 en la península y 0,69 con los 8 cierres de Galicia.
- **Variables nuevas:** se añadieron % de mayores, crecimiento de población, IMD y distancias a autovía y a Portugal. Más mayores y menos crecimiento suben el riesgo.

## Cómo funciona

1. **Demanda esperada λ:** Poisson con gradient boosting (variables seleccionadas), fuera de muestra por provincias.
2. **Score:** regresión logística de apertura con cinco términos: log λ, hueco a 5 km, oferta en la celda, oferta a 2 km y distancia a la más cercana.
3. **Candidatas:** celdas gallegas sin oferta, fuera de Red Natura y con una vía con datos. Urbanas: al menos 2.000 habitantes a 2 km, separadas 3 km. Carretera: el resto, separadas 8 km.

## Ejecutar

```powershell
.\ejecutar.ps1
```

Tarda unos 5 minutos y escribe el mapa en `output/mapa_galicia.html` y en `docs/gasolineras/index.html`. Con `-Seleccion` repite también la selección de variables, unos 15 minutos más; sin ese parámetro usa las listas guardadas en `data/processed/seleccion_*.json`. El código común de variables está en `src/variables.py`.

## Fuentes (en `data/raw/`)

MITECO (carburantes, 16 instantáneas), DGT (puntos de recarga del Punto de Acceso Nacional y microdatos de matriculaciones), INE (censo 2021 en rejilla, padrón, Atlas de Renta, secciones), Mº de Transportes (mapa de tráfico 2025, movilidad con big data), OpenStreetMap, MITERD (Red Natura 2000) y Natural Earth (frontera con Portugal).

## Límites

- **Pocas aperturas en Galicia:** con 24 y 51 aperturas de prueba, las cifras por provincia son orientativas.
- **POIs de OSM de hoy** en todos los periodos (Overpass no respondió a las consultas históricas). Sin ellos, el AUC en Galicia baja de 0,881 a 0,861 en gasolineras y no cambia en cargadores (0,964).
- **Sin datos abiertos de ventas, precio del suelo ni planeamiento urbanístico.**
- **Censo perturbado:** la rejilla del censo redondea las cuentas pequeñas, así que los porcentajes se suavizan a 2 km.
