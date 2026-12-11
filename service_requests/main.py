"""Point d'entrée du service requests.

Lancement :
    python -m uvicorn service_requests.main:create_app --factory --port 8001
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from service_requests import db
from service_requests.api import auth, dashboard, proxies
from service_requests.api import requests as requests_api
from service_requests.pages import router as pages_router
from shared.config import Settings, get_settings
from shared.http import make_client
from shared.logging import configure_logging


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    documents_client = make_client(settings.documents_service_url, settings, transport)
    notifications_client = make_client(
        settings.notifications_service_url, settings, transport
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_schema(settings)
        try:
            yield
        finally:
            await documents_client.aclose()
            await notifications_client.aclose()

    app = FastAPI(
        title="Service Demandes — Lab 1",
        description=(
            "Interface centrale, authentification et gestion des demandes "
            "administratives expérimentales."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.documents_client = documents_client
    app.state.notifications_client = notifications_client

    app.mount(
        "/static",
        StaticFiles(directory=str(Path(__file__).parent / "static")),
        name="static",
    )

    app.include_router(auth.router)
    app.include_router(requests_api.router)
    app.include_router(dashboard.router)
    app.include_router(proxies.router)
    app.include_router(pages_router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            (
                "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                "script-src 'self'; form-action 'self'; frame-ancestors 'none'; "
                "base-uri 'self'"
            ),
        )
        return response

    @app.get("/health", tags=["Santé"])
    def health() -> dict:
        return {"status": "ok", "service": "requests"}

    return app
