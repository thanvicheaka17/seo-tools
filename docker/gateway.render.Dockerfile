# Public gateway for Render. Reuses nginx.prod.conf so routes stay in one place.
FROM nginx:alpine

COPY docker/nginx.prod.conf /etc/nginx/templates/default.conf.template

# Hosts come from render.yaml. Render terminates TLS, so the original scheme is https.
RUN sed -i \
      -e 's/server api:9000;/server ${API_HOST}:9000;/' \
      -e 's/server frontend:3000;/server ${FRONTEND_HOST}:3000;/' \
      -e 's/listen 80;/listen 10000;/' \
      -e 's/X-Forwarded-Proto \$scheme;/X-Forwarded-Proto https;/' \
      /etc/nginx/templates/default.conf.template

# Substitute only our two variables, never nginx's own ($host, $http_host, ...).
ENV NGINX_ENVSUBST_FILTER="^(API_HOST|FRONTEND_HOST)$"

EXPOSE 10000
