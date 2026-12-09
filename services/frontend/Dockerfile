# syntax=docker/dockerfile:1

# ---------- build: bundling і мініфікація статики (esbuild) ----------
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY build.mjs ./
COPY public ./public
RUN npm run build

# ---------- runtime: nginx роздає зібрану статику і проксіює API ----------
FROM nginx:stable-alpine AS runtime

# Оновлюємо пакети базового образу (закриваємо відомі вразливості, які перевіряє сканер у CI)
# і прибираємо стандартний конфіг nginx — замість нього власний (статика + reverse proxy)
RUN apk upgrade --no-cache \
    && rm /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/bar-inventory.conf
COPY --from=build /src/dist/ /usr/share/nginx/html/

EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD ["wget", "-qO-", "http://127.0.0.1/healthz"]
