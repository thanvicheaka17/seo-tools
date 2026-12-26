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

COPY app ./app
COPY schemas ./schemas
COPY database.py main.py models.py ./
COPY docker/api-entrypoint.sh ./docker/api-entrypoint.sh
COPY .amp-validator/package.json .amp-validator/package-lock.json ./.amp-validator/

RUN chmod +x docker/api-entrypoint.sh \
    && mkdir -p uploads/cloned_site uploads/amp_output data \
    && npm ci --prefix .amp-validator

ENV DATABASE_URL=sqlite:////app/data/database.db

EXPOSE 9000

ENTRYPOINT ["/app/docker/api-entrypoint.sh"]
# Railway injects PORT; docker compose uses 9000 by default.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-9000}"]
