FROM python:3.12-slim

# uv is pinned to the version that built uv.lock, so image builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

# Zone files, so TZ sets the local date (the default start date).
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# The version comes from git tags outside the image; the build passes it in (ADR-027).
ARG APP_VERSION=0.0.0
LABEL org.opencontainers.image.version=$APP_VERSION

# Dependencies first so this layer is cached until the lock file changes.
COPY pyproject.toml uv.lock .python-version README.md ./
RUN SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION uv sync --locked --no-dev --no-install-project

COPY src ./src
COPY alembic.ini ./
RUN SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION uv sync --locked --no-dev

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
    && mkdir /data \
    && chown app:app /data

ENV MEALIE_MANAGER_DATA_DIR=/data
VOLUME /data
EXPOSE 6325
USER app

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD ["python", "-c", "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:6325/healthz', timeout=3).status == 200 else 1)"]

CMD ["/app/.venv/bin/uvicorn", "--factory", "mealie_manager.main:create_app", "--host", "0.0.0.0", "--port", "6325"]
