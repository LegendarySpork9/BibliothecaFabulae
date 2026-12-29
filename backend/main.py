# Load libraries
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.responses import JSONResponse, Response

from backend.api.auth import router as auth_router
from backend.api.health import router as health_router
from backend.api.middleware import SetupGuardMiddleware
from backend.api.notifications import router as notifications_router
from backend.api.settings import router as settings_router
from backend.api.setup import router as setup_router
from backend.api.fics import router as fics_router
from backend.api.sources import router as sources_router
from backend.api.tags import router as tags_router
from backend.api.collections import router as collections_router
from backend.api.bulk import router as bulk_router
from backend.api.saved_filters import router as saved_filters_router
from backend.api.system_logs import router as system_logs_router
from backend.api.audio import router as audio_router
from backend.api.dialogue import router as dialogue_router
from backend.api.gpu import router as gpu_router
from backend.api.voice_profiles import router as voice_profiles_router
from backend.api.demucs import router as demucs_router
from backend.api.game_voices import router as game_voices_router
from backend.api.pronunciation import router as pronunciation_router
from backend.api.scanner import router as scanner_router
from backend.core.config import settings, validate_secrets
from backend.core.database import init_db
from backend.core.logging_config import attach_db_handler, setup_logging
from backend.core.security import limiter


# Configures startup and shutdown lifecycle events
@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_secrets()
    setup_logging()
    await init_db()

    from backend.core.database import async_session
    attach_db_handler(async_session)

    import logging as _logging
    _startup_logger = _logging.getLogger(__name__)

    if settings.VAULT_ADDR:
        from backend.core.vault import get_vault_secrets
        _test = get_vault_secrets("bibliotheca-fabulae/sources")

        if _test is not None:
            _startup_logger.info(
                "Vault connected",
                extra={"event_type": "vault", "details": json.dumps({"address": settings.VAULT_ADDR})},
            )

        else:
            _startup_logger.warning(
                "Vault configured but unreachable — using local secrets",
                extra={"event_type": "vault", "details": json.dumps({"address": settings.VAULT_ADDR})},
            )

    from backend.core.cloudflare import load_cloudflare_ips
    load_cloudflare_ips()

    from backend.core.scheduler import init_scheduler, scheduler
    await init_scheduler(async_session)
    scheduler.start()

    yield

    scheduler.shutdown()


app = FastAPI(
    title="BibliothecaFabulae",
    description="Self-hosted personal fanfiction archive and reader",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

app.add_middleware(SetupGuardMiddleware)


_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_ALLOWED_ORIGINS = {urlparse(o).netloc or urlparse(o).path for o in settings.CORS_ORIGINS}


# Blocks cross-origin state-changing API requests not from allowed origins
@app.middleware("http")
async def csrf_origin_check(request: Request, call_next) -> Response:
    if (
        request.method not in _SAFE_METHODS
        and request.url.path.startswith("/api")
    ):
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")

        if origin:
            origin_host = urlparse(origin).netloc
        elif referer:
            origin_host = urlparse(referer).netloc
        else:
            origin_host = None

        if origin_host and origin_host not in _ALLOWED_ORIGINS:
            return JSONResponse(
                status_code=403,
                content={"detail": "Cross-origin request blocked"},
            )

    return await call_next(request)


# Adds standard security response headers to every HTTP response
@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

    if settings.ENVIRONMENT != "development":
        response.headers["Strict-Transport-Security"] = (
            "max-age=63072000; includeSubDomains"
        )

    return response


# Route registration
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(setup_router)
app.include_router(settings_router)
app.include_router(notifications_router)
app.include_router(sources_router)
app.include_router(fics_router)
app.include_router(tags_router)
app.include_router(collections_router)
app.include_router(saved_filters_router)
app.include_router(bulk_router)
app.include_router(system_logs_router)
app.include_router(audio_router)
app.include_router(dialogue_router)
app.include_router(gpu_router)
app.include_router(voice_profiles_router)
app.include_router(demucs_router)
app.include_router(game_voices_router)
app.include_router(pronunciation_router)
app.include_router(scanner_router)

# SPA static file serving
frontend_build = os.path.join(os.path.dirname(__file__), "..", "frontend", "build")

if os.path.isdir(frontend_build):
    _frontend_base = Path(frontend_build).resolve()

    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_build, "assets")), name="assets")

    # Serves the SPA for all unmatched routes
    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        file_path = (_frontend_base / full_path).resolve()

        if not str(file_path).startswith(str(_frontend_base)):
            return FileResponse(_frontend_base / "index.html")

        if full_path and file_path.is_file():
            return FileResponse(file_path)

        return FileResponse(_frontend_base / "index.html")
