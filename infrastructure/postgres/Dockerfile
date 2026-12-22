FROM postgres:16.16-alpine3.25
# Compose runs the server directly as postgres. No root-to-user helper is needed.
RUN apk upgrade --no-cache \
    && test "$(id -u postgres):$(id -g postgres)" = 70:70 \
    && test "$PG_MAJOR" = 16 \
    && rm /usr/local/bin/su-exec /usr/local/bin/gosu
USER 70:70
RUN postgres --version && pg_restore --version
