import os
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # MongoDB
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "meditra"

    # Firebase
    firebase_service_account_path: str = "./firebase-service-account.json"

    # File uploads and storage
    upload_directory: str = "./uploads"
    storage_root: str = "./storage"
    max_upload_size_bytes: int = 20 * 1024 * 1024  # 20 MB
    allowed_mime_types: List[str] = [
        "application/pdf",
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/tiff",
        "image/bmp",
    ]

    # DocLayNet / OCR / medical model paths
    doctlaynet_config_path: str = "./datasets/DocLayNet/config.yaml"
    doctlaynet_weights_path: str = "./datasets/DocLayNet/model_final.pth"
    biobert_model_path: str = "./datasets/BioBERT"
    loinc_xml_path: str = "./datasets/Loinc_2.82/Loinc_2.82/loinc.xml"
    ctd_csv_path: str = "./datasets/CTD_chemicals_diseases.csv"
    ddis_csv_path: str = "./datasets/ddis.csv"
    ocr_engine: str = os.getenv("OCR_ENGINE", "tesseract")  # "tesseract" (fast, stable) or "paddleocr_vl"

    # RxNorm / DailyMed
    rxnorm_client_id: str = ""
    rxnorm_client_secret: str = ""
    dailymed_api_base: str = "https://dailymed.nlm.nih.gov/dailymed/services/v2/"

    # CORS
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # N8N Integration
    n8n_webhook_url: str = "http://localhost:5678/webhook/medical-report-processing"
    n8n_workflow_6_webhook_url: str = "http://localhost:5678/webhook/workflow-6-clinical-interaction-analysis"
    analysis_provider: str = "rules"

    # Admin & OTP Auth
    admin_email: str = "Vishureddy2401@gmail.com"
    otp_expiry_minutes: int = 5
    otp_max_attempts: int = 5
    jwt_secret: str = "supersecretadminjwtsecretkey123"

    # Email config
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@meditra.ai"
    resend_api_key: str = ""
    resend_from: str = "MediTra AI <onboarding@resend.dev>"

    # Gemini AI & Neo4j Config
    gemini_api_key: str = ""
    gemini_model_name: str = "gemini-2.5-flash"
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"

    # Terminology Standards (Workflow 3: Medical Standardization Agent)
    who_icd_client_id: str = ""
    who_icd_client_secret: str = ""
    who_icd_token_url: str = "https://icdaccessmanagement.who.int/connect/token"
    who_icd_search_url: str = "https://id.who.int/icd/release/11/2026-01/mms/search"
    loinc_username: str = ""
    loinc_password: str = ""
    loinc_search_url: str = "https://loinc.regenstrief.org/searchapi/loincs"
    rxnorm_api_base: str = "https://rxnav.nlm.nih.gov/REST/"

    # NCBI PubMed & PMC E-utilities
    ncbi_tool: str = "MediTraAI"
    ncbi_email: str = "dev@meditra.ai"
    ncbi_api_key: str = ""
    ncbi_request_timeout: int = 20
    ncbi_max_results: int = 20
    ncbi_cache_ttl: int = 86400

    # Environment
    environment: str = "development"
    app_name: str = "MediTra AI"
    app_version: str = "2.0.0"

    _backend_dir: Path = Path(__file__).resolve().parent.parent.parent
    _backend_env: Path = _backend_dir / ".env"

    model_config = SettingsConfigDict(
        env_file=(str(_backend_env), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_development(self) -> bool:
        return self.environment.lower() == "development"

    @property
    def upload_root(self) -> Path:
        return Path(self.upload_directory)

    @property
    def storage_root_path(self) -> Path:
        return Path(self.storage_root)


@lru_cache
def get_settings() -> Settings:
    return Settings()
