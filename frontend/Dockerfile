FROM node:22-bookworm-slim AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY . .
RUN npm run build && node quality.mjs

FROM nginx:1.30.9-alpine3.24
RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r35' 'busybox-binsh>=1.37.0-r35' \
    'ssl_client>=1.37.0-r35' 'zlib>=1.4-r0'
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /web/dist /web
USER 101:101
STOPSIGNAL SIGQUIT
HEALTHCHECK --interval=10s --timeout=4s --retries=5 CMD wget -q -T 3 -O /dev/null http://127.0.0.1:8080/healthz || exit 1
ENTRYPOINT ["nginx"]
CMD ["-g","daemon off;"]
