"""
Initialises the Firebase Admin SDK once using the service account JSON.
Safe to import multiple times — guards against double-initialisation.
"""

import json
import os
from pathlib import Path
import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
from app.config.settings import get_settings


def init_firebase() -> None:
    if firebase_admin._apps:
        return  # already initialised

    settings = get_settings()
    raw_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if raw_json:
        cred = credentials.Certificate(json.loads(raw_json))
        firebase_admin.initialize_app(cred)
        print("[Firebase] Admin SDK initialised from FIREBASE_SERVICE_ACCOUNT_JSON.")
        return

    cred_path = Path(settings.firebase_service_account_path)
    if not cred_path.exists():
        for fallback in (
            Path("/etc/secrets/firebase-service-account.json"),
            Path("/etc/secrets") / cred_path.name,
            Path(__file__).resolve().parents[2] / "firebase-service-account.json",
        ):
            if fallback.exists():
                cred_path = fallback
                break
    cred = credentials.Certificate(str(cred_path))
    firebase_admin.initialize_app(cred)
    print("[Firebase] Admin SDK initialised.")


def get_firebase_auth():
    """Return the firebase_admin.auth module (convenience accessor)."""
    return firebase_auth
