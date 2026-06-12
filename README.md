# SEO Toolkit

URL shortener, click analytics, and QR code generator.

## Docker (one port)

```bash
docker compose up -d --build
```

Open **http://localhost:9000** (or `http://0.0.0.0:9000`):

| URL | Service |
|-----|---------|
| `/` | Frontend dashboard |
| `/qr` | QR generator UI |
| `/api/health` | API health check |
| `/api/shorten` | Create short link |
| `/docs` or `/api/docs` | API documentation (Swagger UI) |
| `/{short_code}` | Short link redirect |

Change the port in `.env`:

```env
APP_PORT=9000
```

### Dev mode (hot reload)

```bash
docker compose -f docker-compose.dev.yml up -d --build
```

Same URLs on `http://localhost:${APP_PORT}`.
