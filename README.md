# SEO Toolkit

A web app that puts everyday SEO tools in one place, with user accounts, subscription plans and Stripe payments.

- [Tools](#tools)
- [Run the app](#run-the-app)
- [Settings](#settings)
- [Database](#database)
- [Deploy to Render](#deploy-to-render)
- [Project layout](#project-layout)
- [Troubleshooting](#troubleshooting)

## Tools

| Tool | Page | What it does | Who can use it |
|------|------|--------------|----------------|
| Link Shortener | `/link-shortener` | Short links with statistics for each link: IP addresses, countries, cities, devices, referrers and UTM tags | Free and Pro |
| QR Codes | `/qr` | QR codes with colors, a logo and download tracking | Pro |
| Website Clone | `/clone` | Saves a website as static files, with a preview and ZIP download | Pro |
| AMP Checker | `/amp` | Converts HTML or a ZIP to AMP and runs Google's AMP validator | Pro |
| Cloaking Checker | `/cloaking` | Compares what bots, referrers and browsers see on a page | Pro |
| IP Checker | `/ip-checker` | Shows the owner and location of IP addresses | Admin (not in a plan yet) |
| Users | `/users` | Manages accounts, roles and plans | Admin |

Admins can use every tool. Meta Tags, Sitemap Checker and Keyword Density are in the menu as "coming soon".

**Built with:** FastAPI and SQLAlchemy (API), React Router and Tailwind CSS (frontend), nginx (puts both on one URL), and SQLite or PostgreSQL (data).

## Run the app

You need [Docker](https://docs.docker.com/get-docker/) with Compose. The first build takes a while because it downloads browsers for the clone tool.

### 1. Create your settings

```bash
cp .env.example .env
```

In `.env`, set at least `SECRET_KEY` (run `openssl rand -hex 32` to make one), `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Do this **before the first start**: the admin account is created then, and changing `ADMIN_PASSWORD` later does not change its password.

### 2. Start it

For development, where code changes load automatically:

```bash
touch database.db   # first time only; Docker needs the file to exist
docker compose -f docker-compose.dev.yml up -d --build
```

Or, to run the production build:

```bash
docker compose up -d --build
```

Use one or the other, not both: they share container names and the same port. They also keep **separate databases** (see [Database](#database)).

### 3. Open it

| Address | What it is |
|---------|------------|
| <http://localhost:9000> | The app. Log in with your admin email and password. |
| <http://localhost:9000/docs> | API documentation (development only) |
| <http://localhost:9000/api/health> | Health check. It should show `"ready": true`. |

To use another port, change `APP_PORT` in `.env`.

### Everyday commands

These are for development. For the production build, leave out `-f docker-compose.dev.yml`.

```bash
docker compose -f docker-compose.dev.yml logs -f api        # follow the API logs
docker compose -f docker-compose.dev.yml restart api        # restart the API
docker compose -f docker-compose.dev.yml up -d              # apply changes to .env
docker compose -f docker-compose.dev.yml up -d --build      # after changing requirements.txt
docker compose -f docker-compose.dev.yml down               # stop everything
```

### Update to the latest version

[Back up the database](#back-up) first, then:

```bash
git pull
docker compose -f docker-compose.dev.yml up -d --build
```

The database is upgraded automatically when the API starts.

### Run without Docker

You need Python 3.10+, Node.js 20+ and a filled-in `.env`.

```bash
# Terminal 1: API on port 9000
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium && python -m camoufox fetch   # browsers for clone and cloaking
npm ci --prefix .amp-validator                            # AMP validator
set -a; source .env; set +a                               # the API does not read .env itself
uvicorn app.main:app --reload --reload-dir app --port 9000
```

```bash
# Terminal 2: frontend on port 5173
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>.

## Settings

Settings are environment variables. Locally they come from `.env`, which must never be committed. [.env.example](.env.example) lists the common ones.

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Signs login sessions. Use a long random value and keep it private. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The admin account created on first start |
| `PUBLIC_APP_URL` | The app's public address, used for Google login redirects |
| `COOKIE_SECURE` | Set to `true` when the site uses HTTPS |
| `DATABASE_URL` | Which database to use (see [Database](#database)) |
| `UPLOAD_DIR` | Folder for QR images, clones and AMP files |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google login (optional) |
| `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRO_PRICE_ID` | Pro plan payments (optional) |
| `CLONE_CF_MAX_CONCURRENT` | How many Cloudflare-protected sites to clone at once. Use `1` on small servers. |

To test Stripe webhooks locally, run this and put the secret it prints in `STRIPE_WEBHOOK_SECRET`:

```bash
stripe listen --forward-to localhost:9000/api/webhooks/stripe
```

## Database

The app uses SQLite by default, so the whole database is one file:

| How you run it | Database | Uploaded files |
|----------------|----------|----------------|
| Docker, development | `database.db` in this folder | `uploads/` in this folder |
| Docker, production build | `/app/data/database.db`, in the `api-data` volume | `api-uploads` volume |
| Without Docker | `database.db` in this folder | `uploads/` in this folder |
| Render | `/app/data/database.db`, on the disk | `/app/data/uploads`, on the disk |

Tables: `users`, `plans`, `subscriptions`, `short_links`, `clicks`, `qr_codes` and `qr_analytics`.

### What happens on every start

1. New migrations in [app/migrations/versions/](app/migrations/versions/) are applied, in order. The `alembic_version` table records the last one.
2. The admin account is created if it doesn't exist.
3. The Free and Pro plans are reset to the values in [subscriptions.py](app/services/billing/subscriptions.py). Change plan names, prices and tools there, not in the database.

Restarting the API is enough to upgrade a database.

### Back up

Do this before every update or database change. It is safe while the app is running.

```bash
# Development
docker compose -f docker-compose.dev.yml exec api python -c \
  "import sqlite3; sqlite3.connect('/app/database.db').backup(sqlite3.connect('/tmp/backup.db'))"
docker compose -f docker-compose.dev.yml cp api:/tmp/backup.db ./backup-$(date +%F).db
```

```bash
# Production build
docker compose exec api python -c \
  "import sqlite3; sqlite3.connect('/app/data/database.db').backup(sqlite3.connect('/tmp/backup.db'))"
docker compose cp api:/tmp/backup.db ./backup-$(date +%F).db
```

This copies the database only. Back up the uploaded files separately.

### Restore

This **replaces the current data** with the backup.

```bash
# Development
docker compose -f docker-compose.dev.yml stop api
cp backup-2026-01-31.db database.db
docker compose -f docker-compose.dev.yml start api
```

```bash
# Production build
docker compose stop api
docker compose cp backup-2026-01-31.db api:/app/data/database.db
docker compose start api
```

### Look at the data

```bash
docker compose -f docker-compose.dev.yml exec api python -c "
import sqlite3
for row in sqlite3.connect('/app/database.db').execute('SELECT id, email, role FROM users'):
    print(row)
"
```

You can also open a backup in a viewer such as [DB Browser for SQLite](https://sqlitebrowser.org/).

### Change the tables

Migrations use [Alembic](https://alembic.sqlalchemy.org/). For example, to add `title` to short links:

1. Change the model in [app/models/link.py](app/models/link.py). For a new table, also import its model in [app/models/\_\_init\_\_.py](app/models/__init__.py).

   ```python
   title = Column(String, nullable=True)
   ```

2. Write the migration:

   ```bash
   docker compose -f docker-compose.dev.yml exec api python -m app.db.new_migration "add title to short links"
   ```

3. Check the new file in `app/migrations/versions/`, then commit it with the model.

In development the API reloads and applies the new file straight away, so back up first if it does more than add something. Between steps 1 and 2, requests that use the table fail because the column is missing.

- Make new columns nullable or give them a `server_default`, because existing rows have no value for them.
- A renamed column is written as a drop and an add, which **loses its data**. Replace that with `batch_op.alter_column("old", new_column_name="new")` before the file is applied: stop the API first and use `run --rm` instead of `exec` in step 2.
- Tables without a model are never dropped automatically.
- Don't edit a migration that has been applied. Write another one.
- To return a column from the API, add it to the matching model in `app/schemas/` too.

```bash
# Which migration is the database on? (also: history, downgrade -1)
docker compose -f docker-compose.dev.yml exec api alembic -c app/alembic.ini current
```

### Run migrations by hand, without Docker

Run these in the project folder. They use `database.db` there, or the database in `DATABASE_URL` if it is set.

Once, or after `requirements.txt` changes:

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

In every new terminal, run `source venv/bin/activate` first. **Stop the API** before you start, or it applies each migration file as soon as it is saved. Then back up:

```bash
python -c "import sqlite3; sqlite3.connect('database.db').backup(sqlite3.connect('backup.db'))"
```

**1. Write the migration.** Either generate it from your changes in `app/models/`:

```bash
python -m app.db.new_migration "add title to short links"
```

or create an empty one and fill it in yourself. Use the next free number in `app/migrations/versions/`:

```bash
alembic -c app/alembic.ini revision --rev-id 0003 -m "rename title to name"
```

```python
def upgrade() -> None:
    with op.batch_alter_table("short_links") as batch_op:
        batch_op.alter_column("title", new_column_name="name")


def downgrade() -> None:
    with op.batch_alter_table("short_links") as batch_op:
        batch_op.alter_column("name", new_column_name="title")
```

Other changes inside `batch_op`: `add_column(sa.Column("notes", sa.String(), nullable=True))` and `drop_column("notes")`. Make the same change in the model.

**2. Apply it**, then start the API again:

```bash
alembic -c app/alembic.ini upgrade head
```

| Command | What it does |
|---------|--------------|
| `alembic -c app/alembic.ini current` | Shows the migration the database is on |
| `alembic -c app/alembic.ini history` | Lists all migrations |
| `alembic -c app/alembic.ini upgrade head` | Applies all new migrations |
| `alembic -c app/alembic.ini downgrade -1` | Undoes the last one. Columns it added are deleted with their data. |

After a downgrade, remove or fix the migration file before starting the API, because the API applies it again. The first migration, `0001`, can't be undone; restore a backup instead.

### Reset a password

Admins can change other people's passwords on the **Users** page. If you are locked out of the admin account, run this with your own email and new password:

```bash
docker compose -f docker-compose.dev.yml exec -T api python - admin@example.com 'new-password' <<'EOF'
import sys
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User

email, password = sys.argv[1:]
with SessionLocal() as db:
    user = db.query(User).filter(User.email == email.lower()).one()
    user.hashed_password = hash_password(password)
    db.commit()
    print("Password updated for", user.email)
EOF
```

### Start again with an empty database

This **permanently deletes** all users, links and QR codes. Back up first.

```bash
docker compose -f docker-compose.dev.yml stop api
rm database.db && touch database.db
docker compose -f docker-compose.dev.yml up -d --force-recreate api
```

### Use PostgreSQL

1. Create an empty PostgreSQL database that accepts TLS connections. The app requires TLS everywhere except on Railway.
2. Set the connection string:

   ```env
   DATABASE_URL=postgresql://user:password@host:5432/dbname
   ```

   With Docker Compose, change the `DATABASE_URL` line in the compose file, because it overrides `.env`. Don't commit the password. On Render, add the variable to the service.
3. Restart the API. The tables are created automatically.

Data already in SQLite is **not** copied across.

## Deploy to Render

The root [Dockerfile](Dockerfile) builds the frontend, API and nginx into one service with one URL, and [render.yaml](render.yaml) describes that service.

1. In Render, choose **New → Blueprint** and select this repository.
2. Fill in the values it asks for. Use a strong `ADMIN_PASSWORD`.
3. After the deploy, open `https://<your-app>.onrender.com/api/health`.
4. For payments, add the Stripe webhook `https://<your-app>.onrender.com/api/webhooks/stripe` with the events `checkout.session.completed`, `customer.subscription.updated` and `customer.subscription.deleted`.
5. For Google login, set the redirect address to `https://<your-app>.onrender.com/api/auth/google/callback`.

- **Keep the disk at `/app/data`.** Without it, all data is lost on every deploy.
- **Use at least 2 GB of memory.** The clone and cloaking tools open real browsers.

## Project layout

```text
main.py            Entry point for Vercel and `python main.py`
app/
  main.py          Builds the FastAPI app (`uvicorn app.main:app`)
  core/            Settings, password hashing and access tokens
  db/              Database URL, sessions and running migrations
  migrations/      Alembic migrations, one file per change in versions/
  models/          SQLAlchemy tables
  schemas/         Request and response models
  dependencies/    Login, role and plan checks for routes, and the services they use
  routers/         HTTP endpoints, one module per API
  services/        Business rules: LinkService, QRService, CloneService and more
  repositories/    Database queries: LinkRepository, UserRepository and more
  templates/       HTML pages returned by the API
  utils/           Small shared helpers
```

Each API request passes through three layers:

| Layer | Does | Doesn't |
|-------|------|---------|
| Router | Reads the request, checks access, returns the response | Contain business rules or queries |
| Service | Applies the rules, and uses repositories and other services | Query the database itself |
| Repository | Reads and saves database rows | Make decisions, or handle files |

| API | Service | Repository |
|-----|---------|------------|
| Login | `AuthService` | `UserRepository` |
| Users | `UserService` | `UserRepository` |
| Plans and payments | `SubscriptionService`, `StripeService` | `SubscriptionRepository`, `PlanRepository` |
| Link shortener | `LinkService` | `LinkRepository` |
| QR codes | `QRService` | `QRRepository` |
| Website clone | `CloneService` | None: files (`CloneStorage`) and memory (`CloneJobStore`) |
| AMP checker | `AmpService` | None: files (`AmpStorage`) |
| Cloaking checker | `CloakingService` | None |
| IP checker | `IPCheckerService` | None |

Classes follow this pattern:

```python
class CategoryRepository:
    def __init__(self, db: Session):
        self.db = db


class CategoryService:
    def __init__(self, db: Session):
        self.repository = CategoryRepository(db)
```

To add an API, write its service, and a repository if it has a database table, add the service to [dependencies/services.py](app/dependencies/services.py), then write a router and include it in [main.py](app/main.py).

```text
frontend/app/      React pages (routes/), components and API client (lib/api.ts)
docker/            nginx settings, API image and start scripts
.amp-validator/    Google's AMP validator (Node.js)
```

nginx sends page addresses to the frontend and data calls to the API. When you add an API route under a new address, add it to both files, [nginx.dev.conf](docker/nginx.dev.conf) and [nginx.prod.conf](docker/nginx.prod.conf), and to the proxy in [vite.config.ts](frontend/vite.config.ts).

Before committing, check the code:

```bash
pip install ruff                                  # once
ruff check . && ruff format .                     # API
npm run typecheck --prefix frontend               # frontend
```

## Troubleshooting

| Problem | What to do |
|---------|------------|
| `unable to open database file` in development | Docker created `database.db` as a folder. Stop the app, run `rmdir database.db && touch database.db`, then start it with `up -d --force-recreate`. |
| 502 error just after starting | The API or frontend is still starting. Wait a moment, then check the logs. |
| 502 error or stopped clone on a server | The server probably ran out of memory. Use 2 GB and set `CLONE_CF_MAX_CONCURRENT=1`. |
| Admin password from `.env` doesn't work | It only applies on first start. See [Reset a password](#reset-a-password). |
| A site can't be cloned because of Cloudflare | The site is blocking automated access. If you own it, allow your server in Cloudflare. |
| `/docs` shows "Page not found" | API documentation is only available in development. |
