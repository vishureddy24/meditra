import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "Document Analysis & Extraction Backend"
    APP_VERSION: str = "1.0.0"
    
    # Servers & Ports
    MAIN_PORT: int = 8000
    CROP_PORT: int = 8001
    
    # Model Configurations
    DOCLAYNET_MODEL: str = "Aryn/deformable-detr-DocLayNet"
    BIOBERT_MODEL: str = "d4data/biomedical-ner-all"
    
    # HF Inference API support
    HF_API_KEY: str = ""
    HF_INFERENCE_URL_DOCLAYNET: str = "https://api-inference.huggingface.co/models/Aryn/deformable-detr-DocLayNet"
    HF_INFERENCE_URL_BIOBERT: str = "https://api-inference.huggingface.co/models/d4data/biomedical-ner-all"
    
    # CORS Origins (specifically allowing local n8n on http://localhost:5678)
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5678",
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5678",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]

    # MongoDB Configuration (set MONGODB_URL in doc_analysis_service/.env)
    MONGODB_URL: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "meditra_db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

settings = Settings()
