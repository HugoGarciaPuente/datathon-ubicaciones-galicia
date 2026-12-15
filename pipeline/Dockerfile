# syntax=docker/dockerfile:1.7
# Job de carga: aplica las migraciones y carga los artefactos del pipeline en PostGIS.
# Los artefactos (data/processed/camino) no van en la imagen: se montan en solo lectura.
ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS deps
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /etl
COPY pipeline/pyproject.toml pipeline/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

FROM python:${PYTHON_VERSION}-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 10001 camino && useradd --system --uid 10001 --gid camino --no-create-home camino \
 && mkdir -p /srv/data/processed/camino /srv/data/artefactos && chown -R camino:camino /srv/data
ENV PATH=/opt/venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CAMINO_ROOT=/srv
COPY --from=deps /opt/venv /opt/venv
COPY db/migraciones /srv/db/migraciones
COPY datos /srv/datos
COPY pipeline/camino_etl /srv/pipeline/camino_etl
WORKDIR /srv/pipeline
USER camino
CMD ["python", "-m", "camino_etl.cargar"]
