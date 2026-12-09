import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.core.config import get_settings
from backend.db.database import init_db, SessionLocal
from backend.services.vector_service import vector_service
from backend.api.v1 import auth, workspaces, documents, assistant, search, studyforge, modules, admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("campusassist.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("CampusAssist AI Backend initialized successfully.")
    yield


settings = get_settings()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled backend error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


@app.get("/health")
@app.get("/api/v1/health")
def health_check():
    """Real subsystem health verification (never claims healthy without checking)."""
    db_status = "ok"
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception as exc:
        db_status = f"error: {type(exc).__name__}"

    vec_health = vector_service.health_check()
    storage_ok = True
    try:
        from backend.services.storage_service import storage_service
        storage_ok = storage_service.root.exists()
    except Exception:
        storage_ok = False

    ai_ok = settings.is_groq_configured
    overall = (
        "healthy"
        if db_status == "ok" and vec_health.get("status") == "ok" and storage_ok and ai_ok
        else "degraded"
    )
    return {
        "status": overall,
        "version": settings.VERSION,
        "environment": settings.APP_ENV,
        "checks": {
            "database": db_status,
            "vector_store": vec_health,
            "private_storage": "ok" if storage_ok else "error",
            "ai_provider_configured": ai_ok,
        },
    }


app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(workspaces.router, prefix=settings.API_V1_PREFIX)
app.include_router(documents.router, prefix=settings.API_V1_PREFIX)
app.include_router(assistant.router, prefix=settings.API_V1_PREFIX)
app.include_router(search.router, prefix=settings.API_V1_PREFIX)
app.include_router(studyforge.router, prefix=settings.API_V1_PREFIX)
app.include_router(modules.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
