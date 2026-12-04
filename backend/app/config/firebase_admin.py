"""
Initialises the Firebase Admin SDK once using the service account JSON.
Safe to import multiple times — guards against double-initialisation.
"""

from pathlib import Path
import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
from app.config.settings import get_settings


def init_firebase() -> None:
    if firebase_admin._apps:
        return  # already initialised

    settings = get_settings()
    cred_path = Path(settings.firebase_service_account_path)
    if not cred_path.exists():
        backend_fallback = Path(__file__).resolve().parents[2] / "firebase-service-account.json"
        if backend_fallback.exists():
            cred_path = backend_fallback
    cred = credentials.Certificate(str(cred_path))
    firebase_admin.initialize_app(cred)
    print("[Firebase] Admin SDK initialised.")


def get_firebase_auth():
    """Return the firebase_admin.auth module (convenience accessor)."""
    return firebase_auth
