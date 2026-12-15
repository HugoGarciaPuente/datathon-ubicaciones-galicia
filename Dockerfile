# syntax=docker/dockerfile:1.7
# Imagen de la aplicación: compila el frontend y lo sirve desde la API, en un único origen.
ARG NODE_VERSION=26
ARG PYTHON_VERSION=3.13

# 1. Frontend: dependencias exactas del lockfile y build estático con nombres con hash
FROM node:${NODE_VERSION}-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2. Dependencias de Python en un entorno virtual aislado (sin herramientas de desarrollo)
FROM python:${PYTHON_VERSION}-slim AS deps
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

# 3. Ejecución: solo el entorno, el código y el frontend compilado; usuario sin privilegios
FROM python:${PYTHON_VERSION}-slim AS runtime
RUN groupadd --system --gid 10001 camino && useradd --system --uid 10001 --gid camino --no-create-home camino
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENTORNO=produccion \
    FRONTEND_DIR=/app/web
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY --from=web /web/dist ./web
USER camino
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import sys, urllib.request as u; sys.exit(0 if u.urlopen('http://127.0.0.1:8000/api/v1/salud', timeout=4).status == 200 else 1)"]
CMD ["fastapi", "run", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--workers", "2"]
