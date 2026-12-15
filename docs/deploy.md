# Despliegue

O camiño das oportunidades se despliega como **dos contenedores y un job**: PostGIS, la API (que sirve también el frontend compilado,
en el mismo origen) y un job de carga que se ejecuta una vez por cada versión de los datos.

## 1. Requisitos

- Docker 24 o superior con Compose v2.
- Los artefactos del pipeline en `data/processed/camino/` (unos 42 MB; no están en git). Se generan con el
  pipeline (sección 5) o se copian desde la máquina donde se generaron.

## 2. Primera puesta en marcha

```powershell
Copy-Item .env.example .env
# Edita .env: POSTGRES_PASSWORD (sin @ : / ? #, porque va dentro de la URL) y PUERTO_WEB si 8090 está ocupado.
docker compose up -d --build db api
docker compose --profile carga run --rm carga
```

Comprobación:

```powershell
curl.exe -s http://127.0.0.1:8090/api/v1/salud
```

Debe devolver `"estado": "ok"` con la fecha de carga y el número de tramos (2.457 con los datos actuales).

## 3. Qué hace cada servicio

| Servicio | Imagen | Puertos | Notas |
|---|---|---|---|
| `db` | `postgis/postgis:16-3.4` | ninguno publicado | Volumen `camino_db`, healthcheck con `pg_isready` |
| `api` | `Dockerfile` (multietapa, 366 MB) | `127.0.0.1:${PUERTO_WEB}` → 8000 | Usuario sin privilegios (uid 10001), sistema de ficheros de solo lectura, `no-new-privileges`, healthcheck sobre `/api/v1/salud` |
| `carga` | `pipeline/Dockerfile` | — | Perfil `carga`: solo se ejecuta a mano. Aplica `db/migraciones/*.sql` y recarga todo en una transacción |

La carga es **idempotente y atómica**: vacía y rellena las tablas en una sola transacción. Si falla, quedan los
datos anteriores. Mientras dura (alrededor de un minuto), las consultas a la API esperan al bloqueo, así que
conviene recargar en horas valle.

## 4. Servidor público

La API publica solo en `127.0.0.1`. Delante hace falta un proxy inverso con TLS (Caddy, nginx o el balanceador
del proveedor) que reenvíe a `127.0.0.1:8090`. Uvicorn arranca con `--proxy-headers`. Ejemplo con Caddy:

```
camino.example.org {
    encode zstd gzip
    reverse_proxy 127.0.0.1:8090
}
```

La API ya envía estas cabeceras; el proxy no debe sobrescribirlas:

| Ruta | Cache-Control | Seguridad |
|---|---|---|
| `/assets/*` (nombres con hash) | `public, max-age=31536000, immutable` | — |
| `index.html` y rutas del cliente | `no-cache` | CSP estricta, `X-Frame-Options: DENY`, `nosniff` |
| `GET /api/v1/*` | `public, max-age=3600` | — |
| `POST /api/v1/*` (simulador, informes) | `no-store` | — |

La CSP permite solo el propio origen y `tiles.openfreemap.org`. Si se cambia el proveedor del mapa base, hay que
actualizarla en `backend/app/main.py`.

### Enlace temporal gratis desde este equipo

Para enseñar la web sin servidor ni dominio, `scripts/enlace-publico.ps1` levanta la pila y abre un túnel HTTPS
hacia `127.0.0.1:8090`. No hace falta cuenta y la web va tal cual: el túnel no toca las cabeceras ni la CSP.

```powershell
.\scripts\enlace-publico.ps1
```

| Túnel | Instalar | Enlace | Límites conocidos |
|---|---|---|---|
| Cloudflare Quick Tunnel (por defecto si hay `cloudflared`) | `winget install --id Cloudflare.cloudflared` | `https://<aleatorio>.trycloudflare.com` | Solo para pruebas según Cloudflare; 200 peticiones simultáneas; sin SLA |
| localhost.run (`-Tunel ssh`, respaldo) | Nada: usa el `ssh` de Windows | `https://<aleatorio>.lhr.life` | La dirección gratuita rota cada pocas horas; cuotas no publicadas. En la prueba (14-12-2026) se atascó: el mapa y el simulador no cargaron en más de 40 s. Úsalo solo si no puedes instalar `cloudflared` |

- Probado el 14-12-2026 con Cloudflare: mapa, simulador e informe PDF por el enlace en menos de 1 s cada uno.
- El enlace cambia en cada arranque y muere al cerrar la ventana, suspender o apagar el equipo.
- Cualquiera con el enlace puede usar la web y generar informes con la CPU de este equipo. Ciérralo al terminar.
- Antes de compartirlo fuera del equipo, ten en cuenta los avisos de la sección 8 (Oficina del Peregrino).
- Para un enlace estable, la vía es un túnel con nombre de Cloudflare (cuenta gratuita y un dominio propio) o la
  sección anterior.

## 5. Actualizar los datos

1. Descarga los datos crudos en `data/raw/`:
   - `osm_galicia/`: extractos `.osm.pbf` de Galicia de download.geofabrik.de;
   - `reat/`: directorio de alojamientos de abertos.xunta.gal;
   - `ine/`: rejilla de población, Atlas de Renta y padrón;
   - `cartografia/`: seccionado censal.
   La lista completa está en el docstring de cada paso de `pipeline/camino_etl/`.
2. Ejecuta el pipeline en orden: `base_celdas` → `tramos` → `municipios` → `modelo`.
3. Recarga con `docker compose --profile carga run --rm carga`.
4. Comprueba `/api/v1/salud` y la página `/fuentes`, que muestra la fecha de carga.

Las series oficiales pequeñas (INE, Oficina del Peregrino, etapas) están versionadas en `datos/`, cada una con su
operación, tabla y fecha de consulta.

## 6. Copias de seguridad

Los datos se regeneran con el pipeline, pero una copia acelera la recuperación:

```powershell
docker compose exec db pg_dump -U camino -Fc camino > camino.dump   # no se sube a git (.gitignore)
```

## 7. Tests con datos reales

Los tests de API (marca `db`) no se ejecutan en la CI porque necesitan los artefactos. En local, tras la carga:

```powershell
cd backend
$env:DATABASE_URL = "postgresql://camino:camino@127.0.0.1:5433/camino"; uv run pytest -q
```

## 8. Avisos antes de publicar

- **GitHub Pages** publica `docs/` desde `main`, pero ya no hay `docs/index.html` (el mapa de la versión 1 se quitó).
  Al fusionar en `main`, la web de Pages se queda sin portada y solo mostraría los `.md` de `docs/`. Si no se va a
  usar, conviene desactivarla en *Settings → Pages* del repositorio. La web actual necesita la API: se publica con
  Docker o con el enlace temporal de `scripts/enlace-publico.ps1`.
- **OpenFreeMap** no tiene acuerdo de servicio. Para un uso con tráfico, conviene teselas propias (PMTiles) o un
  proveedor con contrato.
- **Oficina del Peregrino:** su aviso legal reserva los derechos. Antes de un uso público o comercial, hay que pedir
  autorización.
