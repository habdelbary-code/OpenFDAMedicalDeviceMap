# One image for both uses (decision D3): the public app, with a read-only SQLite database
# built in, and the local Compose setup, where it loads and serves PostgreSQL instead.
FROM python:3.13.18-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Web requirements only, before the code, so this layer is reused when only code changes.
COPY requirements-web.txt .
RUN pip install -r requirements-web.txt

COPY device_map/ device_map/
COPY static/ static/
COPY config/ config/
COPY data/processed/ data/processed/

# Files stay owned by root, readable by everyone and writable by no one else. The SQLite
# database is built from the committed CSV (decision D4) here, as root, then made read-only.
RUN chmod -R a+rX,go-w /app \
    && python -m device_map.load \
    && chmod 0444 /app/data/devices.db

# Read-only and immutable: the running app cannot change the data.
ENV DATABASE_URL="sqlite:///file:/app/data/devices.db?mode=ro&immutable=1&uri=true"

RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER 10001

EXPOSE 8080
# Cloud Run sets PORT. 0.0.0.0 is needed inside the container; Compose publishes the port
# on 127.0.0.1 only.
CMD ["sh", "-c", "exec uvicorn device_map.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
