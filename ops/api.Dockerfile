FROM ghcr.io/astral-sh/uv:0.6.17 AS uv
FROM python:3.13.7-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
ARG APP_UID=10001
ARG APP_GID=10001
RUN groupadd --gid "${APP_GID}" app && useradd --uid "${APP_UID}" --gid "${APP_GID}" --no-create-home app
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV UV_NO_SYNC=true UV_OFFLINE=true UV_CACHE_DIR=/tmp/uv-cache
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
USER ${APP_UID}:${APP_GID}
EXPOSE 8000
ENTRYPOINT ["python", "-m", "app.container"]
CMD ["serve"]
