"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app import __version__
from app.api import api_keys, attendance, auth, commands, devices, health, integrations, setup
from app.config import get_settings
from app.database.session import SessionLocal
from app.protocols.adms.receiver import router as adms_router
from app.security.hardening import security_headers, validate_production_settings
from app.security.rate_limit import limiter
from app.services.admin_service import AdminService
from app.services.device_watch import device_watch_loop

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("biometric-server")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    import asyncio

    validate_production_settings(settings)
    logger.info(
        "Starting %s v%s env=%s auth_enabled=%s",
        settings.app_name,
        __version__,
        settings.app_env,
        settings.auth_enabled,
    )
    logger.warning(
        "Hardware compatibility with ZKTeco K40/K40 Pro is PENDING physical device verification. "
        "Simulator results are not proof of firmware compatibility."
    )
    db = SessionLocal()
    try:
        AdminService(db).ensure_seed_admin(settings)
    except Exception:  # noqa: BLE001 - do not block boot if DB not ready yet; migrate handles schema
        logger.exception("Admin seed skipped (database may still be migrating)")
    finally:
        db.close()

    stop = asyncio.Event()
    watch_task = asyncio.create_task(device_watch_loop(settings, stop))
    try:
        yield
    finally:
        stop.set()
        await watch_task
        logger.info("Shutting down %s", settings.app_name)


# Production defaults to docs off; set DOCS_ENABLED=true to expose Swagger.
_docs_url = "/docs" if settings.docs_enabled else None
_redoc_url = "/redoc" if settings.docs_enabled else None

app = FastAPI(
    title="Centralized Biometric Attendance Server",
    description=(
        "ADMS/Push protocol receiver and HRMS REST APIs for biometric attendance devices. "
        "Hardware compatibility pending physical verification."
    ),
    version=__version__,
    lifespan=lifespan,
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    openapi_url="/openapi.json" if _docs_url else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def security_and_limits(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit():
        if int(content_length) > settings.max_request_body_bytes:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request body too large"},
            )
    response = await call_next(request)
    for key, value in security_headers().items():
        response.headers.setdefault(key, value)
    if "server" in response.headers:
        del response.headers["server"]
    return response


# Protocol receiver (plain-text ADMS responses — not under /api)
app.include_router(adms_router)

# REST APIs
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(devices.router)
app.include_router(attendance.router)
app.include_router(commands.router)
app.include_router(integrations.router)
app.include_router(setup.router)
app.include_router(api_keys.router)


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "version": __version__,
        "admin_ui": "/",
        "login": "/login",
        "integrations": {
            "add_device": "POST /api/v1/integrations/devices",
            "pull_punches": "GET /api/v1/integrations/punches",
        },
        "docs": _docs_url,
        "health": "/health",
        "hardware_compatibility": "PENDING_PHYSICAL_DEVICE_VERIFICATION",
    }


@app.get("/ui")
def ui_redirect() -> RedirectResponse:
    return RedirectResponse(url="/login", status_code=307)
