# syntax=docker/dockerfile:1
FROM nginx:1.27-alpine

# Замінюємо стандартний конфіг на власний (статика + reverse proxy до бекендів)
RUN rm /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/bar-inventory.conf
COPY public/ /usr/share/nginx/html/

EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD wget -qO- http://127.0.0.1/healthz || exit 1
