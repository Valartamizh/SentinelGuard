"""
SentinelGuard AI Behavioral Analysis Engine — FastAPI Application
Main entrypoint providing behavioral threat analysis, baseline calculation, and anomaly detection.
"""
from contextlib import asynccontextmanager
import logging
import secrets
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from .config import SERVICE_NAME, SERVICE_VERSION, INTERNAL_API_KEY, HOST, PORT
from .api.routes import router
from .models.model_registry import ModelRegistry
from .data.event_repository import EventRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("sentinelguard-ai")

@asynccontextmanager
async def lifespan(app):
    try:
        active = EventRepository().get_active_ai_model()
        if active and active.get("artifact_path"):
            ModelRegistry.get_instance().load_model(active["artifact_path"])
    except Exception as error:
        # Spring applies migrations independently. Inference retries loading on demand.
        logger.warning("Model unavailable at startup (%s)", type(error).__name__)
    yield


app = FastAPI(
    title=SERVICE_NAME,
    version=SERVICE_VERSION,
    description="SentinelGuard AI-Powered Endpoint Security & Insider Threat Detection Engine",
    lifespan=lifespan,
)


@app.middleware("http")
async def verify_internal_auth(request: Request, call_next):
    """
    Validates internal service authorization for backend-to-AI communication.
    Public health check is exempt.
    """
    path = request.url.path
    if path in ("/health", "/docs", "/openapi.json"):
        return await call_next(request)

    # Check X-Internal-Service-Key or Authorization Bearer header
    api_key = request.headers.get("X-Internal-Service-Key")
    auth_header = request.headers.get("Authorization")
    bearer_key = None
    if auth_header and auth_header.startswith("Bearer "):
        bearer_key = auth_header[7:]

    if INTERNAL_API_KEY and any(secrets.compare_digest(key.encode(), INTERNAL_API_KEY.encode())
                                for key in (api_key, bearer_key) if key):
        return await call_next(request)

    logger.warning("Unauthorized access attempt to %s from %s", path, request.client.host if request.client else "unknown")
    return JSONResponse(
        status_code=401,
        content={"error": "Unauthorized", "message": "Invalid or missing internal service credential"}
    )


# Include API routes
app.include_router(router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host=HOST, port=PORT, reload=False)
