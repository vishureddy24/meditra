from typing import Annotated, Optional
from datetime import datetime, timezone, timedelta
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
import jwt

from app.config import get_settings
from app.database import (
    users_collection,
    sessions_collection,
    report_access_grants_collection,
    consent_records_collection,
    rate_limits_collection,
    reports_collection,
)
from app.services.session_service import get_session, is_step_up_required

_bearer = HTTPBearer(auto_error=False)


# ─── Rate Limiter Helper ──────────────────────────────────────────────────────

async def check_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    """
    Database-backed rate limiter using the rate_limits collection.
    Throws 429 Too Many Requests if limits are exceeded.
    """
    now = datetime.now(timezone.utc)
    record = await rate_limits_collection().find_one({"key": key})

    if not record:
        expires_at = now + timedelta(seconds=window_seconds)
        await rate_limits_collection().insert_one({
            "key": key,
            "attempts": 1,
            "expires_at": expires_at
        })
        return

    # Check expiration
    expires_at = record["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if now > expires_at:
        # Reset window
        new_expiry = now + timedelta(seconds=window_seconds)
        await rate_limits_collection().update_one(
            {"key": key},
            {"$set": {"attempts": 1, "expires_at": new_expiry}}
        )
        return

    if record["attempts"] >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later."
        )

    await rate_limits_collection().update_one(
        {"key": key},
        {"$inc": {"attempts": 1}}
    )


# ─── Stateful User Resolution ─────────────────────────────────────────────────

async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> dict:
    """
    Resolves the user. Checks:
    1. Stateful 'session_token' cookie first.
    2. Admin 'admin_session' cookie.
    3. Firebase ID Token Bearer header (as a fallback).
    Attaches the active session metadata to request.state.session.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    request.state.session = None

    # 1. Try Stateful Session Cookie (All roles)
    session_token = request.cookies.get("session_token")
    if session_token:
        session = await get_session(session_token)
        if session:
            user_doc = await users_collection().find_one({"uid": session["user_id"]})
            if user_doc:
                if user_doc.get("status") in ["suspended", "rejected"]:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Your account has been suspended or rejected."
                    )
                request.state.session = session
                return user_doc

    # 2. Try Admin HttpOnly Session Cookie
    admin_cookie = request.cookies.get("admin_session")
    if admin_cookie:
        try:
            payload = jwt.decode(admin_cookie, settings.jwt_secret, algorithms=["HS256"])
            email = payload.get("email")
            role = payload.get("role")
            
            if role == "admin" and email == settings.admin_email:
                admin_user = await users_collection().find_one({"email": email, "role": "admin"})
                if not admin_user:
                    # Lazily seed database admin entry
                    admin_doc = {
                        "uid": "admin",
                        "email": email,
                        "email_normalized": email.lower().strip(),
                        "role": "admin",
                        "username": "admin",
                        "username_normalized": "admin",
                        "public_profile_id": "admin",
                        "status": "active",
                        "doctor_verified": False,
                        "mfa_required": False,
                        "created_at": now,
                        "updated_at": now,
                        "last_login_at": now,
                    }
                    await users_collection().update_one(
                        {"email": email, "role": "admin"},
                        {"$setOnInsert": admin_doc},
                        upsert=True
                    )
                    admin_user = await users_collection().find_one({"email": email, "role": "admin"})
                return admin_user
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin session expired. Please sign in again."
            )
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid admin session."
            )
        except Exception:
            pass

    # 3. Try Authorization Bearer Token (Firebase User Fallback)
    token = credentials.credentials if credentials else None
    if token:
        try:
            decoded = firebase_auth.verify_id_token(token, clock_skew_seconds=60)
            uid = decoded["uid"]
            user_doc = await users_collection().find_one({"uid": uid})
            if not user_doc:
                from app.services.user_service import get_or_create_user
                user_model = await get_or_create_user(decoded)
                user_doc = user_model.model_dump()

            if user_doc:
                if user_doc.get("status") in ["suspended", "rejected"]:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Your account has been suspended or rejected."
                    )
                return user_doc
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials missing.",
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentUser = Annotated[dict, Depends(get_current_user)]

HOSPITAL_MANAGEMENT_ROLES = {"hospital_admin", "hospital_management", "clinician"}


async def get_optional_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> Optional[dict]:
    """Resolves the authenticated user if credentials are present, else returns None."""
    try:
        return await get_current_user(request=request, credentials=credentials)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            return None
        raise


async def require_verified_hospital_personnel(
    user: Optional[dict] = Depends(get_optional_current_user),
) -> dict:
    """
    Strictly limits access to authenticated, active Hospital Management / Clinician personnel.
    Returns HTTP 403 for unauthenticated visitors and non-hospital roles (including patients).
    """
    if not user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to verified Hospital Management personnel only.",
        )

    role = str(user.get("role") or "").strip().lower()
    if role not in HOSPITAL_MANAGEMENT_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to verified Hospital Management personnel only.",
        )

    account_status = str(user.get("status") or "active").strip().lower()
    if account_status in ("suspended", "rejected", "pending"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to verified Hospital Management personnel only.",
        )

    if user.get("is_verified") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to verified Hospital Management personnel only.",
        )

    return user


# ─── Role Guards ──────────────────────────────────────────────────────────────

async def require_admin(user: CurrentUser) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required."
        )
    return user


async def require_patient(user: CurrentUser) -> dict:
    if user.get("role") != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient role required."
        )
    return user


async def require_doctor(user: CurrentUser) -> dict:
    if user.get("role") != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor role required."
        )
    return user


async def require_hospital_staff(user: CurrentUser) -> dict:
    if user.get("role") not in ["hospital_staff", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hospital staff or admin role required."
        )
    return user


async def require_verified_doctor(user: CurrentUser) -> dict:
    """
    Enforces active, verified doctor status.
    """
    if user.get("role") != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor privileges required."
        )
    if not user.get("doctor_verified"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile pending verification."
        )
    if user.get("status") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile is not active (suspended/rejected)."
        )
    return user


# ─── Clinical Access Guard ────────────────────────────────────────────────────

async def require_clinical_report_access(
    patient_id: str,
    report_id: str,
    request: Request,
    user: CurrentUser
) -> dict:
    """
    Guards patient report endpoints.
    Enforces: Verified active doctor, recent MFA completed (15 min window),
    unrevoked consent record, and active non-expired report grant matching the requested file.
    """
    # 1. Require verified active doctor
    await require_verified_doctor(user)

    # 2. Check MFA Step-up limits (15 minute window)
    session = request.state.session
    if user.get("mfa_required"):
        if not session or is_step_up_required(session):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Step-up Multi-Factor Authentication required."
            )

    now = datetime.now(timezone.utc)

    # 3. Fetch active access grant
    grant = await report_access_grants_collection().find_one({
        "doctor_id": user["uid"],
        "patient_id": patient_id,
        "status": "active",
        "starts_at": {"$lte": now},
        "expires_at": {"$gt": now},
        "revoked_at": None
    })

    if not grant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active report access grant found for this doctor-patient relationship."
        )

    # 4. Fetch associated consent record to verify it remains unrevoked
    consent = await consent_records_collection().find_one({
        "id": grant["consent_record_id"],
        "status": "active",
        "revoked_at": None
    })

    if not consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The patient consent authorization has been revoked or has expired."
        )

    # 5. Fetch report details to verify scope constraints
    report = await reports_collection().find_one({"file_id": report_id, "uid": patient_id})
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medical report not found."
        )

    # 6. Verify scope boundaries
    scope = grant.get("report_scope", "selected")
    if scope == "selected":
        if report_id not in grant.get("shared_reports", []):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This report is not shared within the scope of your access grant."
            )
    elif scope == "date_range":
        start_date = grant.get("starts_at")
        end_date = grant.get("expires_at")
        report_date = report.get("created_at")

        if report_date.tzinfo is None:
            report_date = report_date.replace(tzinfo=timezone.utc)

        if not (start_date <= report_date <= end_date):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Report creation date falls outside the authorized access grant window."
            )
    elif scope == "category":
        allowed_categories = grant.get("allowed_categories", [])
        if report.get("category") not in allowed_categories:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Report category is not authorized under this access grant."
            )

    return report


async def verify_patient_access(patient_uid: str, doctor_uid: str) -> dict:
    """
    Validates if an active sharing relationship exists between patient and doctor.
    Raises HTTP 403 on invalid access.
    """
    now = datetime.now(timezone.utc)
    
    grant = await report_access_grants_collection().find_one({
        "patient_id": patient_uid,
        "doctor_id": doctor_uid,
        "status": "active",
        "starts_at": {"$lte": now},
        "expires_at": {"$gt": now},
        "revoked_at": None
    })
    
    if not grant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this patient's medical profile."
        )
        
    consent = await consent_records_collection().find_one({
        "id": grant["consent_record_id"],
        "status": "active",
        "revoked_at": None
    })
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The patient consent has been revoked or has expired."
        )
        
    return grant
