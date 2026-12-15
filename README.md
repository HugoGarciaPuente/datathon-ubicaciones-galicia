# O camiño das oportunidades · ¿Es viable abrir aquí un negocio del Camino de Santiago?

O camiño das oportunidades responde a una pregunta concreta: **¿es viable abrir un albergue, un bar, un restaurante o una tienda de
alimentación en este punto del Camino?** Cubre la parte gallega de nueve rutas. Para cada punto da:

- la **demanda**: peregrinos que pasan al año y en el día punta;
- la **competencia**: negocios del mismo tipo a 300 m, 1 km y 5 km;
- un **índice de oportunidad**: dónde suelen abrirse negocios así, validado con aperturas reales (benchmark de 4 modelos con ganador LightGBM Poisson monotónico, ablación, slices y explicación local por punto);
- un **simulador probabilístico** con incertidumbre real (Monte Carlo correlacionado de 2.500 trayectorias), probabilidad de beneficio, colchón recomendado de invierno, optimizador estacional y lugares gemelos. Cada supuesto lleva su origen y se puede editar (al editarlo, fija su valor en la simulación).

> **No es asesoramiento financiero.** Los resultados son rangos orientativos a partir de datos públicos y de
> supuestos que debes revisar con tu propia información.

Cada cifra que muestra la web lleva una etiqueta de origen:

| Etiqueta | Qué significa |
|---|---|
| **Dato oficial** | Publicado por un organismo (INE, Oficina del Peregrino, Xunta), con la tabla o la fuente citadas; no se edita |
| **Estimación** | Del modelo, a partir de datos oficiales: el reparto de peregrinos por tramo, el índice de oportunidad |
| **Supuesto** | Valor de partida razonable sin fuente específica para ese punto (alquiler, inversión…), para que lo cambies |
| **Tuyo** | Valor que el usuario ha cambiado |

## Pantallas

1. **Inicio** (`/`): lo esencial a primera vista. Cuatro cifras de la afluencia (compostelas del último año y su
   variación, el camino que más crece, el peso de la temporada alta y del invierno), los **mejores concellos ahora**
   para el negocio elegido, con el resultado de cada mes en miniatura, y la evolución por camino y por mes de 2023 a 2025.
2. **Mapa** (`/mapa`): rutas por tramos de 500 m con cuatro capas (demanda, competencia, saturación e índice) y la ficha del punto. Los enlaces antiguos `/?tramo=…` llevan aquí.
3. **Analizar** (`/analizar?tramo=…`): todo lo de un punto en una pantalla, con tres pestañas.
   - **Resultado** (la que se abre): veredicto en rango, los supuestos que más pesan y el año tipo; el resto de
     supuestos, la sensibilidad, los avisos, la comparación con el sector y los informes PDF o XLSX, plegados a un clic.
   - **En la ruta**: la ruta como una línea, km a km hasta Santiago, con tu punto marcado y su etapa resaltada;
     las cifras de la ruta y la tabla por etapas, plegadas.
   - **Comparar**: tu punto frente a otros tres como mucho, con los mismos supuestos que hayas cambiado.
   Los enlaces antiguos (`/simulador`, `/perfil`, `/comparar`) abren la pestaña que corresponde.
4. **Municipio** (`/municipio/:ine`): población, empresas y renta (INE, con la tabla citada), más su tramo del Camino.
5. **Fuentes y método** (`/fuentes`): cada fuente con su licencia, la validación del modelo y el método de viabilidad.

Todo el estado va en la URL: un enlace reproduce exactamente lo que se veía, supuestos editados incluidos.

## Ranking, afluencia y estacionalidad

- **Ranking** (`GET /api/v1/ranking?sector=&ruta=&n=`): simula con el modelo acoplado (cuota gravitatoria de Huff, regularización Empirical Bayes frente al subregistro rural de OSM, demanda local por contrafactual ML y simulación probabilística) todos los puntos con peregrinos asignados y deja el mejor de cada concello, mostrando también la probabilidad de dar beneficio y si es final de etapa.
- **Afluencia** (`GET /api/v1/afluencia`): compostelas por camino y por mes de 2023 a 2025 (Oficina del Peregrino) y la
  estacionalidad que se deriva (los cuatro meses fuertes, noviembre a febrero, mes pico frente al más flojo).
- **Estacionalidad, optimización e incertidumbre**: cada mes usa el reparto oficial de peregrinos; el simulador propaga la incertidumbre real de cada fuente (P25–P75 de SERPAVI/MIVAU, volatilidad 2023–2025 por ruta y completitud de OSM) para estimar probabilidad de beneficio, rango P10–P50–P90, colchón de caja de invierno y sugerencia estacional de apertura/refuerzo.
- **Ocupación del albergue**: la media gallega del INE (EOA) se corrige según los peregrinos por plaza a 5 km frente a la mediana gallega y el efecto de proximidad a final de etapa (`finales_de_etapa.csv`).

## Costes del local y del sector

El alquiler y la compra del local salen de datos públicos de cada municipio, no de un valor fijo:

- **Alquiler por m²**: SERPAVI (Ministerio de Vivienda, contratos de 2024 declarados a Hacienda), ajustado a un
  contrato nuevo con las fianzas de la Xunta. Para un bar, restaurante o tienda se multiplica por la relación
  local/piso del Catastro en ese municipio; para un albergue se usa el precio de una vivienda entera (8 m² por plaza).
  Los municipios con muy pocos contratos toman la mediana de los de su provincia y tamaño.
- **Compra por m²**: valor tasado de la vivienda en la provincia (Ministerio de Vivienda), repartido entre municipios
  según su alquiler. En el simulador eliges alquilar o comprar; si compras, el precio se suma a la inversión.
- **Coste variable y gastos fijos**: proporciones medias del sector en España (INE, Estadística Estructural de
  Empresas): consumos sobre ventas, alquiler y otros servicios exteriores. Si el alquiler estimado pesa menos de la
  mitad que la media del sector, la web lo avisa: los locales a pie del Camino pueden costar más que la vivienda.

Se generan con `cd pipeline; uv run python -m camino_etl.costes` (descarga a `data/raw/costes/`, escribe
`datos/costes/precios_inmuebles.csv`) y se cargan con `camino_etl.cargar`. Son rangos de referencia: pon tu precio
real si lo tienes.

## Arquitectura

```
pipeline/ (Python, uv)        backend/ (FastAPI, psycopg)           frontend/ (Vite, React, MapLibre)
  tramos → municipios →   →   PostGIS 16  →  /api/v1/*         →   SPA servida por la propia API
  modelo → cargar              dominio/ servicios/ repositorios/      estado en la URL, React Query
                               api/ informes/ (PDF, XLSX)
```

- **Pipeline** (`pipeline/camino_etl`):
  - Lee OSM (Geofabrik), el REAT de la Xunta, el INE y la Oficina del Peregrino.
  - Genera un punto cada 500 m, reparte los peregrinos por la red y entrena el modelo de aperturas.
  - Carga todo en PostGIS en una sola transacción. El km a Santiago se calcula sobre el eje de cada ruta con `ST_LineLocatePoint`.
- **Backend** (`backend/app`): arquitectura en capas. El motor de viabilidad (`dominio/`) es Python puro y tiene tests sin base de datos.
- **Frontend** (`frontend/src`): identidad visual basada en el mojón, la piedra kilométrica del Camino. En español, gallego e inglés (`?lang=`), con modo oscuro opcional. Paletas validadas para daltonismo en los dos temas, todos los gráficos con tabla accesible y WCAG AA.

Las decisiones y los problemas encontrados están en [`AGENTS.md`](AGENTS.md); el estado de partida, en [`docs/auditoria.md`](docs/auditoria.md).

## Puesta en marcha

### Con Docker (lo más rápido)

Necesita los artefactos del pipeline en `data/processed/camino/` (no están en git). Si no los tienes, ver
«Regenerar los datos».

```powershell
Copy-Item .env.example .env      # y cambia POSTGRES_PASSWORD
docker compose up -d --build db api
docker compose --profile carga run --rm carga
```

La web queda en http://127.0.0.1:8090. Despliegue en servidor: [`docs/deploy.md`](docs/deploy.md).

### Desarrollo

```powershell
docker run -d --name camino-db-dev -p 127.0.0.1:5433:5432 -e POSTGRES_DB=camino -e POSTGRES_USER=camino -e POSTGRES_PASSWORD=camino postgis/postgis:16-3.4
cd pipeline; uv run python -m camino_etl.cargar; cd ..
cd backend; uv run fastapi run --port 8000 --host 127.0.0.1; cd ..
cd frontend; npm ci; npm run dev            # http://localhost:5173, con proxy de /api a :8000
```

### Tests y calidad

```powershell
cd backend;  uv run ruff check .; uv run pytest -q      # los tests de API necesitan la base cargada
cd pipeline; uv run ruff check camino_etl; uv run pytest -q
cd frontend; npx tsc -b; npx eslint .; npx vitest run; npm run build
```

La CI (`.github/workflows/ci.yml`) ejecuta todo esto, salvo los tests que necesitan base de datos, y construye la imagen.

### Regenerar los datos

Los datos crudos van en `data/raw/` (fuera de git, ver `docs/deploy.md`). Orden:
`base_celdas` → `tramos` → `municipios` → `modelo` → `cargar`. Ejemplo:

```powershell
cd pipeline; uv run python -m camino_etl.tramos
```

## Límites que conviene conocer

- **Peregrinos por tramo:**
  - Los totales por ruta y lugar de inicio son de la Oficina del Peregrino.
  - Su reparto por tramo es una **estimación del modelo**.
  - Solo cuenta a quien recoge la Compostela: los peregrinos que no la piden no están.
- **OpenStreetMap no es un censo:** una «apertura» puede ser un negocio antiguo recién mapeado. El alojamiento usa el registro oficial (REAT).
- **El índice dice dónde se abren negocios, no si serán rentables.** La rentabilidad la estima el simulador con supuestos que debes ajustar.
- **Solo Galicia:** fuera de Galicia faltan el registro de alojamientos y el flujo por tramo.
- **Serie corta:** la Oficina del Peregrino solo publica por camino y mes de forma descargable desde 2023; la tendencia es
  de tres años. La serie de viajeros en albergues del INE (EOA) no sirve para la tendencia: cambió de cobertura y baja
  mientras las compostelas suben.
- **Flujo constante entre cruces:** dentro de un mismo camino el flujo solo cambia donde entra gente; por eso muchos
  puntos seguidos empatan y el ranking los separa por competencia y por el índice del modelo.

## Licencias de los datos

- © colaboradores de OpenStreetMap, ODbL 1.0.
- REAT de la Xunta de Galicia, CC BY-SA 4.0.
- INE, CC BY 4.0.
- Teselas del mapa base de OpenFreeMap / OpenMapTiles.
- Las cifras agregadas de la Oficina del Peregrino se citan como hechos publicados. **Su aviso legal reserva los derechos y la autorización está pendiente de solicitar**; los detalles están en `/fuentes`.

## Proyecto anterior

La versión 1 (un mapa estático publicado en GitHub Pages desde `docs/index.html`) y otro proyecto anterior del
repositorio (gasolineras y cargadores eléctricos) se quitaron del árbol: la plataforma actual los sustituye. Siguen en
el historial de git (último commit que los contiene: `682e86b`).
