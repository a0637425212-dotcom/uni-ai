import asyncio
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.responses import JSONResponse

from app.config import get_settings
from app.engine.providers import build_provider
from app.engine.skills import load_registry
from app.errors import install_error_handlers
from app.routers import account, auth, engine, mcp, subscriptions

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

MAX_BODY_BYTES = 256 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not hasattr(app.state, "registry"):
        app.state.registry = load_registry(settings.skills_dir)
    if not hasattr(app.state, "provider"):
        app.state.provider = build_provider(settings)
    logging.getLogger("uni").info(
        "UNI API ready: %d skills, engine provider=%s configured=%s model=%s",
        len(app.state.registry),
        app.state.provider.name,
        app.state.provider.configured,
        getattr(app.state.provider, "model", None),
    )
    check = None
    router = _router(app.state.provider)
    if settings.engine_provider == "nvidia" and app.state.provider.configured:
        ids = list(router.specs) if router else [settings.nvidia_model]
        check = asyncio.create_task(_validate_nvidia_models(settings, ids))
    if router:
        router.start_prober(settings.router_probe_interval_seconds)
    yield
    if check and not check.done():
        check.cancel()
    if router:
        await router.aclose()


def _router(provider):
    """The model router behind the engine provider, if routing is on."""
    from app.engine.model_router import ModelRouter

    for candidate in (provider, getattr(provider, "primary", None)):
        if isinstance(candidate, ModelRouter):
            return candidate
    return None


async def _validate_nvidia_models(settings, ids: list[str]) -> None:
    """Startup check, logged only: the API still starts (and falls back) if a model is wrong."""
    from app.engine.nvidia_models import list_models, validate_model

    log = logging.getLogger("uni.engine")
    try:
        catalog = await list_models(settings)
    except Exception as exc:  # noqa: BLE001 - network problems must never stop the API
        log.warning("couldn't validate NVIDIA models: %s", type(exc).__name__)
        return
    for model in ids:
        found, close = validate_model(model, catalog)
        if found:
            log.info("NVIDIA model %s is available", model)
        else:
            log.warning("NVIDIA model %s not found. Close matches: %s", model, ", ".join(close) or "none")


class Health(BaseModel):
    status: str
    mode: str
    engine: dict[str, str | bool]
    skills: int


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="UNI.AI API",
        version="0.1.0",
        description="UNI Engine prompt optimization, authentication and dashboard sync.",
        lifespan=lifespan,
        docs_url="/docs" if settings.is_dev else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.is_dev else None,
    )
    install_error_handlers(app)

    ext_origins = [o for o in settings.extension_origins if re.fullmatch(r"chrome-extension://[a-p]{32}", o)]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[*settings.cors_origins, *ext_origins],
        # Unpacked dev builds get a random extension id; allow any extension origin in development only.
        allow_origin_regex=r"chrome-extension://[a-p]{32}" if settings.is_dev else None,
        allow_credentials=False,  # bearer tokens only, no cookies → no CSRF surface on the API
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"error": {"code": "payload_too_large", "message": "Request is too large."}}, status_code=413)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        if not settings.is_dev:
            response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        return response

    @app.get("/health", response_model=Health, tags=["meta"])
    async def health(request: Request) -> Health:
        p = request.app.state.provider
        return Health(
            status="ok",
            mode=settings.env,
            engine={
                "provider": p.name,
                "configured": p.configured,
                "credentials": getattr(p, "credentials", "none"),
                "paid": getattr(p, "paid", False),
                "model": getattr(p, "model", None) or "none",
                "routing": "auto" if _router(p) else "fixed",
            },
            skills=len(request.app.state.registry),
        )

    @app.get("/health/engine", tags=["meta"])
    async def engine_health(request: Request) -> dict:
        """Model router state: model ids, breakers, latency and quality numbers. Never keys or prompts."""
        p = request.app.state.provider
        router = _router(p)
        if router is None:
            return {"routing": "fixed", "provider": p.name, "model": getattr(p, "model", None), "configured": p.configured}
        return {"provider": p.name, "configured": p.configured, "paid_fallback": p is not router, **router.status()}

    app.include_router(auth.router)
    app.include_router(auth.devices_router)
    app.include_router(engine.router)
    app.include_router(account.router)
    app.include_router(subscriptions.router)
    app.include_router(mcp.router)
    return app


app = create_app()
