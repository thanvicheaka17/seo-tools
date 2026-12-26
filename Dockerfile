# Production image (Render default): nginx + frontend + API on one URL.
# docker compose uses docker/api.Dockerfile and frontend/Dockerfile instead.
FROM node:20-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_API_URL=/api
RUN npm run build && npm prune --omit=dev

FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 curl xvfb \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m camoufox fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/default

COPY .amp-validator/package.json .amp-validator/package-lock.json ./.amp-validator/
RUN npm ci --prefix .amp-validator

COPY --from=frontend /frontend/package.json ./frontend/package.json
COPY --from=frontend /frontend/node_modules ./frontend/node_modules
COPY --from=frontend /frontend/build ./frontend/build

COPY app ./app
COPY schemas ./schemas
COPY database.py main.py models.py ./
COPY docker/render-start.sh ./docker/render-start.sh

# Reuse the production routes, pointed at processes inside this container.
# Render terminates TLS, so the original scheme is https.
COPY docker/nginx.prod.conf /etc/nginx/app.conf.template
RUN sed -i \
      -e 's/server api:9000;/server 127.0.0.1:9001;/' \
      -e 's/server frontend:3000;/server 127.0.0.1:3001;/' \
      -e 's/listen 80;/listen __PORT__;/' \
      -e 's/X-Forwarded-Proto \$scheme;/X-Forwarded-Proto https;/' \
      /etc/nginx/app.conf.template \
    && chmod +x docker/render-start.sh

# Mount the Render disk at /app/data to keep the database and uploads.
ENV DATABASE_URL=sqlite:////app/data/database.db \
    UPLOAD_DIR=/app/data/uploads \
    API_ROOT_PATH=/api \
    COOKIE_SECURE=true

EXPOSE 10000
CMD ["/app/docker/render-start.sh"]
