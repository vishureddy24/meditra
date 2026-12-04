"""
MediTra AI — FastAPI application entry point.

Startup sequence
----------------
1. Initialise Firebase Admin SDK
2. Connect to MongoDB Atlas
3. Ensure collection indexes exist
4. Mount all API routers
5. Register global error handlers
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.config.firebase_admin import init_firebase
from app.database import connect_db, close_db, create_indexes
from app.api.routes import api_router
from app.utils import register_error_handlers


# ─── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    # Ensure upload directory exists
    Path(settings.upload_directory).mkdir(parents=True, exist_ok=True)

    # Firebase Admin SDK
    init_firebase()

    # MongoDB
    await connect_db()
    await create_indexes()

    # Backfill LinkedIn-style patient_slug handles for existing records
    try:
        from app.services.user_service import backfill_patient_slugs
        backfilled = await backfill_patient_slugs()
        if backfilled:
            print(f"[Users] Backfilled patient_slug on {backfilled} existing patient records.")
    except Exception as exc:
        print(f"[Users Warning] Could not backfill patient slugs on startup: {exc}")

    # Preload Bio_ClinicalBERT Disease NER model
    try:
        from app.services.disease_ner_service import load_ner_model
        load_ner_model()
    except Exception as exc:
        print(f"[ML Warning] Could not preload Disease NER model: {exc}")

    # Preload Medication Safety DDI ML model
    try:
        from app.services.medication_safety.ddi_service import load_ddi_model
        load_ddi_model()
    except Exception as exc:
        print(f"[ML Warning] Could not preload DDI model: {exc}")

    yield  # ← application runs here

    # Teardown
    await close_db()


# ─── App factory ──────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "MediTra AI — Enterprise Medical AI Platform. "
            "Provides authenticated endpoints for user management, "
            "patient profiles, medical report uploads, and Bio_ClinicalBERT Disease NER."
        ),
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Sanitise n8n expression body leading '=' & stringified JSON ──────────
    @app.middleware("http")
    async def sanitize_n8n_json_body(request, call_next):
        if request.method in ("POST", "PUT", "PATCH") and "application/json" in request.headers.get("content-type", "").lower():
            body_bytes = await request.body()
            if body_bytes:
                stripped = body_bytes.strip()
                if stripped.startswith(b"=") or stripped.startswith(b"\n=") or stripped.startswith(b"\r\n="):
                    stripped = stripped.lstrip(b"=\r\n ").strip()
                
                # If n8n sent a JSON stringified string object instead of JSON object
                if stripped.startswith(b'"') and stripped.endswith(b'"'):
                    import json
                    try:
                        parsed = json.loads(stripped.decode("utf-8"))
                        if isinstance(parsed, str):
                            stripped = parsed.encode("utf-8")
                        elif isinstance(parsed, dict):
                            stripped = json.dumps(parsed).encode("utf-8")
                    except Exception:
                        pass
                
                cleaned_bytes = stripped
                request._body = cleaned_bytes
                async def receive():
                    return {"type": "http.request", "body": cleaned_bytes}
                request._receive = receive
        return await call_next(request)

    # ── Routes ────────────────────────────────────────────────────────────────
    app.include_router(api_router)
    from app.api.routes import ml_router, chat_router, standardization_router
    app.include_router(ml_router)
    app.include_router(chat_router)
    app.include_router(standardization_router)

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["health"], summary="Health check")
    async def health():
        from app.services.disease_ner_service import get_model_info
        from app.database.connection import get_client
        from app.database.neo4j_connection import get_neo4j_driver

        info = get_model_info()

        # Check MongoDB status
        mongo_status = "connected"
        try:
            client = get_client()
            if not client:
                mongo_status = "disconnected"
        except Exception:
            mongo_status = "disconnected"

        # Check Neo4j connectivity
        try:
            neo4j_driver = get_neo4j_driver()
            neo4j_status = "connected" if neo4j_driver is not None else "offline_or_fallback"
        except Exception:
            neo4j_status = "offline_or_fallback"

        info["databases"] = {
            "mongodb": mongo_status,
            "neo4j": neo4j_status,
        }
        info["app_name"] = settings.app_name
        info["app_version"] = settings.app_version
        return JSONResponse(info)

    # ── Root ──────────────────────────────────────────────────────────────────
    @app.get("/", tags=["health"], include_in_schema=False)
    async def root():
        return {"message": f"Welcome to {settings.app_name} API", "docs": "/docs"}

    # ── Error handlers ────────────────────────────────────────────────────────
    register_error_handlers(app)

    return app


app = create_app()
