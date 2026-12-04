import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from config import settings
from database import connect_to_mongo, close_mongo_connection
from routers import api_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await connect_to_mongo()
    yield
    # Shutdown
    await close_mongo_connection()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Modular FastAPI Microservice Backend for Document Conversion, Layout Analysis, OCR, Clinical Named Entity Recognition (NER), and DB Storage.",
    lifespan=lifespan
)

# CORS middleware configured to allow requests from local n8n instances and general frontend hosts
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routers
app.include_router(api_router)

@app.get("/health", tags=["System"])
async def health():
    return JSONResponse({
        "status": "ok",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION
    })

@app.get("/", include_in_schema=False)
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "docs": "/docs",
        "version": settings.APP_VERSION
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=settings.MAIN_PORT, reload=True)
