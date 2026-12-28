import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.db.base import Base
from app.db.migrations import migrate_schema
from app.db.session import SessionLocal, engine, storage_info
from app.routers import (
    amp,
    auth,
    cloaking,
    clone,
    health,
    ip_checker,
    link_shortener,
    qr,
    subscriptions,
    users,
)
from app.services.auth.service import seed_admin_user
from app.services.billing.stripe import sync_stripe_prices
from app.services.billing.subscriptions import backfill_subscriptions, seed_plans
from app.services.ownership import backfill_resource_owners


@asynccontextmanager
async def lifespan(app: FastAPI):
    if storage_info()["ready"]:
        Base.metadata.create_all(bind=engine)
        migrate_schema()
        db = SessionLocal()
        try:
            seed_admin_user(db)
            seed_plans(db)
            sync_stripe_prices(db)
            backfill_subscriptions(db)
            backfill_resource_owners(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="SEO Toolkit",
        description="API for shortening URLs, tracking click statistics, and generating QR codes",
        version="0.2.0",
        lifespan=lifespan,
        root_path=os.environ.get("API_ROOT_PATH", ""),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

    @app.exception_handler(Exception)
    async def unhandled_error(_request: Request, _exc: Exception) -> JSONResponse:
        # The traceback is still logged; the default body would be plain text.
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        response = await http_exception_handler(request, exc)
        if exc.status_code == 404 and "text/html" in request.headers.get("accept", ""):
            # nginx swaps the JSON for the frontend's "Page not found" screen.
            response.headers["X-Accel-Redirect"] = "@not_found"
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(subscriptions.router)
    app.include_router(users.router)
    app.include_router(qr.router)
    app.include_router(ip_checker.router)  # before /{short_code}, which would match /ip
    app.include_router(link_shortener.router)
    app.include_router(clone.router)
    app.include_router(cloaking.router)
    app.include_router(amp.router)

    return app


app = create_app()
