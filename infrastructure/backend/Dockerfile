FROM python:3.12.16-alpine3.25 AS deps
WORKDIR /build
COPY requirements-api.txt requirements-web.txt ./
RUN apk upgrade --no-cache && python -m pip install --only-binary=:all: --no-cache-dir --no-compile --target /deps -r requirements-api.txt

FROM python:3.12.16-alpine3.25
# Runtime does not install packages. Keep the installer in the build stage only.
RUN apk upgrade --no-cache \
    && python -m pip uninstall -y pip \
    && rm -r /usr/local/lib/python3.12/ensurepip
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src:/deps
WORKDIR /app
COPY --from=deps /deps /deps
COPY src/ src/
COPY migrations/ migrations/
COPY alembic.ini ./
COPY docs/ docs/
COPY infrastructure/backend/entry.sh infrastructure/backend/migrate.py ./
USER 10001:10001
RUN python -c "from smartsupply.api.app import create_app; from smartsupply.database.evidence import demo; import psycopg, alembic, uvicorn, greenlet, pydantic_core, mako; assert psycopg.pq.__impl__ == 'binary'"
HEALTHCHECK --interval=10s --timeout=5s --retries=5 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=4).close()"]
ENTRYPOINT ["/bin/sh", "/app/entry.sh"]
CMD ["python","-m","uvicorn","smartsupply.api.app:create_app","--factory","--host","0.0.0.0","--port","8000","--no-proxy-headers","--no-access-log","--timeout-graceful-shutdown","15"]
