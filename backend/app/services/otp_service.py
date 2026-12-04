import secrets
import string
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import HTTPException, status
from app.config import get_settings
from app.database.collections import admin_otps_collection
from app.services.email_service import send_admin_otp

def hash_otp(otp: str) -> str:
    """Hashes the OTP using SHA-256."""
    return hashlib.sha256(otp.encode("utf-8")).hexdigest()

async def create_otp(email: str, ip_address: Optional[str] = None, user_agent: Optional[str] = None) -> None:
    """
    Generates a cryptographically secure 6-digit OTP code, hashes it,
    stores it in MongoDB, and triggers email transmission.
    Applies a 60-second rate limit on new OTP requests.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    
    # 1. Rate limiting check (1 request per 60 seconds per email)
    recent_otp = await admin_otps_collection().find_one({
        "email": email,
        "created_at": {"$gt": now - timedelta(seconds=60)}
    })
    if recent_otp:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Please wait 60 seconds before requesting a new verification code."
        )
        
    # 2. Generate 6-digit code
    otp = "".join(secrets.choice(string.digits) for _ in range(6))
    otp_hash = hash_otp(otp)
    
    # 3. Store hashed OTP in MongoDB
    expires_at = now + timedelta(minutes=settings.otp_expiry_minutes)
    otp_doc = {
        "email": email,
        "otp_hash": otp_hash,
        "expires_at": expires_at,
        "attempts": 0,
        "max_attempts": settings.otp_max_attempts,
        "used": False,
        "created_at": now,
        "ip_address": ip_address,
        "user_agent": user_agent
    }
    await admin_otps_collection().insert_one(otp_doc)
    
    # 4. Trigger email transmission
    send_admin_otp(email, otp)

async def verify_otp(email: str, otp: str) -> bool:
    """
    Verifies the provided OTP code against the latest valid code in MongoDB.
    Locks the OTP if max attempts are exceeded, and invalidates it upon success.
    """
    now = datetime.now(timezone.utc)
    
    # Get the latest active, unexpired OTP for this email
    otp_doc = await admin_otps_collection().find_one(
        {
            "email": email,
            "used": False,
            "expires_at": {"$gt": now}
        },
        sort=[("created_at", -1)]
    )
    
    if not otp_doc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active verification code found or code has expired. Please request a new one."
        )
        
    # Check max attempts limit
    if otp_doc.get("attempts", 0) >= otp_doc.get("max_attempts", 5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many failed verification attempts. Please request a new verification code."
        )
        
    # Validate the OTP hash
    provided_hash = hash_otp(otp)
    if provided_hash == otp_doc["otp_hash"]:
        # Success: mark OTP as used/invalidated
        await admin_otps_collection().update_one(
            {"_id": otp_doc["_id"]},
            {"$set": {"used": True, "updated_at": now}}
        )
        return True
    else:
        # Failure: increment verification attempts
        await admin_otps_collection().update_one(
            {"_id": otp_doc["_id"]},
            {"$inc": {"attempts": 1}, "$set": {"updated_at": now}}
        )
        return False
