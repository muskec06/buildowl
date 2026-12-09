# BuildOwl images: `--target api` (FastAPI) and `--target web` (Caddy + built web app).
# Build: docker build --target api -t buildowl-api:<version> .   (compose builds both)

FROM node:22-alpine AS web-build
WORKDIR /web
RUN corepack enable
COPY apps/web/package.json apps/web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY apps/web/ ./
RUN pnpm build

FROM python:3.12-slim AS api
# pg_dump / pg_restore for `buildowl backup` and `restore`, same major version as the server
# (a newer pg_restore cannot restore into an older server, D-101). PGDG repository.
ARG PG_MAJOR=16
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-${PG_MAJOR} \
    && apt-get clean
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project
COPY alembic.ini ./
COPY buildowl/ buildowl/
RUN uv sync --locked --no-dev \
    && useradd --system --uid 10001 --home /app buildowl \
    && mkdir -p /data/files /backups && chown buildowl /data/files /backups
USER buildowl
ARG VERSION=dev
ENV BUILDOWL_ENV=production BUILDOWL_VERSION=${VERSION} \
    BUILDOWL_STORAGE_PATH=/data/files FORWARDED_ALLOW_IPS="*"
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2)"
CMD ["buildowl", "api", "--host", "0.0.0.0", "--port", "8000"]

FROM caddy:2-alpine AS web
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=web-build /web/dist /srv
