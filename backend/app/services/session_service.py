import hashlib
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
from app.database import sessions_collection
from app.models.session import SessionModel


def get_token_hash(token: str) -> str:
    """
    Returns the SHA-256 hash of a session token.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def create_session(
    user_id: str, ip_address: Optional[str] = None, user_agent: Optional[str] = None
) -> Tuple[str, dict]:
    """
    Generates a secure session token, hashes it, and stores the session details.
    Lifetime: 2 hours.
    """
    raw_token = secrets.token_hex(32)
    token_hash = get_token_hash(raw_token)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=2)

    session_doc = SessionModel(
        id=token_hash,  # use token_hash as document ID
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent
    )

    await sessions_collection().insert_one(session_doc.model_dump(by_alias=True))
    return raw_token, session_doc.model_dump()


async def get_session(raw_token: str) -> Optional[dict]:
    """
    Retrieves and validates an active, unrevoked, unexpired session using the raw token.
    """
    token_hash = get_token_hash(raw_token)
    now = datetime.now(timezone.utc)

    session = await sessions_collection().find_one(
        {
            "token_hash": token_hash,
            "revoked_at": None,
            "expires_at": {"$gt": now}
        }
    )

    if session:
        # Update last activity
        await sessions_collection().update_one(
            {"_id": session["_id"]},
            {"$set": {"last_activity_at": now}}
        )
        session["last_activity_at"] = now

    return session


async def revoke_session(raw_token: str) -> None:
    """
    Revokes a specific session.
    """
    token_hash = get_token_hash(raw_token)
    now = datetime.now(timezone.utc)
    await sessions_collection().update_one(
        {"token_hash": token_hash},
        {"$set": {"revoked_at": now}}
    )


async def revoke_all_sessions(user_id: str) -> None:
    """
    Revokes all active sessions for a user (e.g. on privilege/password updates).
    """
    now = datetime.now(timezone.utc)
    await sessions_collection().update_many(
        {"user_id": user_id, "revoked_at": None},
        {"$set": {"revoked_at": now}}
    )


async def record_mfa_completion(raw_token: str) -> None:
    """
    Marks MFA as successfully authenticated for the current session.
    """
    token_hash = get_token_hash(raw_token)
    now = datetime.now(timezone.utc)
    await sessions_collection().update_one(
        {"token_hash": token_hash},
        {"$set": {"mfa_authenticated_at": now}}
    )


def is_step_up_required(session: dict) -> bool:
    """
    Returns True if MFA completion is older than 15 minutes or missing.
    """
    mfa_time = session.get("mfa_authenticated_at")
    if not mfa_time:
        return True

    # Handle datetime comparison timezone safety
    if mfa_time.tzinfo is None:
        mfa_time = mfa_time.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)
    return (now - mfa_time) > timedelta(minutes=15)
