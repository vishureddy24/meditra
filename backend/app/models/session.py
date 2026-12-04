from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class SessionModel(BaseModel):
    """Stored in the `sessions` collection."""

    id: str  # Generated unique session token hash (SHA-256)
    user_id: str
    token_hash: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_activity_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    mfa_authenticated_at: Optional[datetime] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    device_id: Optional[str] = None

    model_config = {"populate_by_name": True}


class MfaCredentialModel(BaseModel):
    """Stored in the `mfa_credentials` collection."""

    id: str
    user_id: str
    type: str  # totp | passkey | security_key
    encrypted_secret: Optional[str] = None  # encrypted secret for TOTP
    credential_id: Optional[str] = None  # credential public key details for WebAuthn/Passkey
    verified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}
