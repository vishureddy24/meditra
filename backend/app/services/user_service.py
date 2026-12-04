"""
Business logic for user, patient-profile, and doctor-profile management.
All writes are upserts — safe to call on every login.
"""

from datetime import datetime, timezone
from typing import Optional, List
import secrets
import string
import re
from pymongo import ReturnDocument

from app.config import get_settings
from app.database import (
    users_collection,
    patient_profiles_collection,
    get_database
)
from app.models import UserModel, PatientProfileModel, DoctorProfileModel
from app.schemas import CreateProfileRequest, UpdateProfileRequest

# Helper collection accessors
def doctor_profiles_collection():
    return get_database()["doctor_profiles"]


def slugify(text: str) -> str:
    """Helper to convert string into a URL-safe lowercase slug."""
    text = text.lower().strip()
    text = re.sub(r'[^a-z0-9]+', '-', text)
    return re.sub(r'-+', '-', text).strip('-')


def generate_random_suffix(length: int = 9) -> str:
    """Generates a secure cryptographically random alphanumeric string."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


RESERVED_PATIENT_SLUGS = {
    "admin", "login", "signup", "dashboard", "settings", "profile",
    "hospital", "hospitals", "doctor", "doctors", "pharmacy", "api",
    "verify-email", "phone-auth", "forgot-password", "p", "patient",
}


async def generate_unique_patient_slug(base_name: str, exclude_uid: Optional[str] = None) -> str:
    """
    Generates a unique LinkedIn-style patient profile slug (`<normalized-name>-<4-hex>`),
    verifying collision-free uniqueness across `users` and `patient_profiles`.
    """
    base = slugify(base_name or "patient")[:32].strip("-") or "patient"
    attempts = 0
    while True:
        suffix = secrets.token_hex(2)  # 4 lowercase hex characters, e.g. '8f2a'
        candidate = f"{base}-{suffix}"
        if candidate in RESERVED_PATIENT_SLUGS:
            attempts += 1
            continue
        user_q: dict = {"patient_slug": candidate}
        prof_q: dict = {"patient_slug": candidate}
        if exclude_uid:
            user_q["uid"] = {"$ne": exclude_uid}
            prof_q["uid"] = {"$ne": exclude_uid}
        u_hit = await users_collection().find_one(user_q, {"_id": 1})
        p_hit = await patient_profiles_collection().find_one(prof_q, {"_id": 1})
        if not u_hit and not p_hit:
            return candidate
        attempts += 1
        if attempts > 50:
            return f"{base}-{secrets.token_hex(3)}"


def validate_custom_patient_slug(raw_slug: str) -> str:
    """Validates and normalizes a patient-chosen custom URL handle (`[a-z0-9-]`, 3..48 chars)."""
    slug = (raw_slug or "").strip().lower()
    if len(slug) < 3 or len(slug) > 48:
        raise ValueError("Custom handle must be between 3 and 48 characters.")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", slug) or "--" in slug:
        raise ValueError("Custom handle may only contain lowercase letters, numbers, and single hyphens (e.g. 'vishu-reddy').")
    if slug in RESERVED_PATIENT_SLUGS:
        raise ValueError(f"The handle '{slug}' is reserved.")
    return slug


async def backfill_patient_slugs() -> int:
    """Backfills unique `patient_slug` values on any existing `users` and `patient_profiles` missing one."""
    updated = 0
    cursor = users_collection().find(
        {
            "$or": [{"patient_slug": {"$exists": False}}, {"patient_slug": None}, {"patient_slug": ""}],
            "role": {"$ne": "admin"},
        }
    )
    async for u in cursor:
        uid = u.get("uid")
        if not uid:
            continue
        prof = await patient_profiles_collection().find_one({"uid": uid})
        base = (
            (prof.get("full_name") if prof else None)
            or u.get("display_name")
            or (u.get("email", "").split("@")[0] if u.get("email") else None)
            or u.get("username")
            or "patient"
        )
        slug = await generate_unique_patient_slug(base, exclude_uid=uid)
        await users_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
        if prof:
            await patient_profiles_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
        updated += 1

    # Also ensure any standalone patient_profiles without patient_slug get synced
    p_cursor = patient_profiles_collection().find(
        {"$or": [{"patient_slug": {"$exists": False}}, {"patient_slug": None}, {"patient_slug": ""}]}
    )
    async for prof in p_cursor:
        uid = prof.get("uid")
        if not uid:
            continue
        user_doc = await users_collection().find_one({"uid": uid})
        slug = user_doc.get("patient_slug") if user_doc else None
        if not slug:
            base = prof.get("full_name") or (user_doc.get("display_name") if user_doc else None) or "patient"
            slug = await generate_unique_patient_slug(base, exclude_uid=uid)
            if user_doc:
                await users_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
        await patient_profiles_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
        updated += 1

    return updated


async def generate_unique_username(base_name: str) -> str:
    """Generates a unique username/slug by checking MongoDB collisions."""
    base = slugify(base_name)
    if not base or base == "":
        base = "user"
        
    attempts = 0
    while True:
        suffix = generate_random_suffix(4).lower()
        username = f"{base}-{suffix}"
        username_normalized = username.lower()
        
        existing = await users_collection().find_one({"username_normalized": username_normalized})
        if not existing:
            return username
        attempts += 1
        if attempts > 50:
            return f"{base}-{suffix}-{attempts}"


# ─── User ─────────────────────────────────────────────────────────────────────

async def get_or_create_user(token_claims: dict) -> UserModel:
    """
    Called on every successful login.
    Creates the user document if it doesn't exist, otherwise updates
    last_login_at and mutable fields. Assigns admin role if matching ADMIN_EMAIL,
    otherwise sets default patient role.
    """
    settings = get_settings()
    uid: str = token_claims["uid"]
    email: Optional[str] = token_claims.get("email")
    now = datetime.now(timezone.utc)

    firebase_sign_in_provider: str = (
        token_claims.get("firebase", {}).get("sign_in_provider", "password")
    )

    # Check if user already exists
    existing_user = await users_collection().find_one({"uid": uid})

    if not existing_user:
        # Determine role and generate identifiers
        if email and email.lower() == settings.admin_email.lower():
            role = "admin"
            status_val = "active"
            username = "admin"
            public_id = "admin"
            patient_slug = None
        else:
            role = "patient"
            status_val = "active"
            display_name = token_claims.get("name") or (email.split("@")[0] if email else "user")
            username = await generate_unique_username(display_name)
            public_id = f"pt_{generate_random_suffix(9)}"
            patient_slug = await generate_unique_patient_slug(display_name, exclude_uid=uid)

        insert_fields = {
            "uid": uid,
            "email": email,
            "phone_number": token_claims.get("phone_number"),
            "display_name": token_claims.get("name"),
            "photo_url": token_claims.get("picture"),
            "email_verified": token_claims.get("email_verified", False),
            "provider": firebase_sign_in_provider,
            "role": role,
            "username": username,
            "username_normalized": username.lower(),
            "public_profile_id": public_id,
            "patient_slug": patient_slug,
            "authorized_hospitals": [],
            "authorized_clinicians": [],
            "status": status_val,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
            "last_login_at": now,
        }
        await users_collection().insert_one(insert_fields)
        existing_user = insert_fields
    else:
        # Update existing user details
        update_fields = {
            "phone_number": token_claims.get("phone_number") or existing_user.get("phone_number"),
            "display_name": token_claims.get("name") or existing_user.get("display_name"),
            "photo_url": token_claims.get("picture") or existing_user.get("photo_url"),
            "email_verified": token_claims.get("email_verified", False),
            "last_login_at": now,
            "updated_at": now,
        }
        
        # Ensure older users have a public_profile_id, username, and LinkedIn-style patient_slug
        if not existing_user.get("public_profile_id"):
            display_name = existing_user.get("display_name") or (existing_user.get("email").split("@")[0] if existing_user.get("email") else "user")
            username = await generate_unique_username(display_name)
            public_id = f"pt_{generate_random_suffix(9)}"
            update_fields["username"] = username
            update_fields["username_normalized"] = username.lower()
            update_fields["public_profile_id"] = public_id

        if not existing_user.get("patient_slug") and existing_user.get("role", "patient") != "admin":
            slug_seed = (
                update_fields.get("display_name")
                or existing_user.get("display_name")
                or (existing_user.get("email").split("@")[0] if existing_user.get("email") else "patient")
            )
            update_fields["patient_slug"] = await generate_unique_patient_slug(slug_seed, exclude_uid=uid)

        existing_user = await users_collection().find_one_and_update(
            {"uid": uid},
            {"$set": update_fields},
            return_document=ReturnDocument.AFTER,
        )

    # Ensure patient profile document is synced if user is a patient
    if existing_user.get("role") == "patient":
        await _ensure_patient_profile(uid)

    return UserModel(**existing_user)


async def get_user(uid: str) -> Optional[UserModel]:
    doc = await users_collection().find_one({"uid": uid})
    return UserModel(**doc) if doc else None


# ─── Patient Profile ──────────────────────────────────────────────────────────

async def _ensure_patient_profile(uid: str) -> None:
    """Create a bare patient profile if one doesn't exist yet, syncing patient_slug."""
    now = datetime.now(timezone.utc)
    user_doc = await users_collection().find_one({"uid": uid})
    slug = user_doc.get("patient_slug") if user_doc else None
    if not slug:
        seed_name = (user_doc.get("display_name") if user_doc else None) or "patient"
        slug = await generate_unique_patient_slug(seed_name, exclude_uid=uid)
        if user_doc:
            await users_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})

    profile_seed = PatientProfileModel(uid=uid, patient_slug=slug).model_dump()
    await patient_profiles_collection().update_one(
        {"uid": uid},
        {
            "$setOnInsert": profile_seed,
        },
        upsert=True,
    )
    await patient_profiles_collection().update_one(
        {"uid": uid, "$or": [{"patient_slug": {"$exists": False}}, {"patient_slug": None}, {"patient_slug": ""}]},
        {"$set": {"patient_slug": slug, "updated_at": now}},
    )


async def get_patient_profile(uid: str) -> Optional[PatientProfileModel]:
    doc = await patient_profiles_collection().find_one({"uid": uid})
    return PatientProfileModel(**doc) if doc else None


async def create_or_update_profile(
    uid: str, data: CreateProfileRequest
) -> PatientProfileModel:
    now = datetime.now(timezone.utc)
    update = {k: v for k, v in data.model_dump().items() if v is not None}
    update["updated_at"] = now

    existing_prof = await patient_profiles_collection().find_one({"uid": uid})
    user_doc = await users_collection().find_one({"uid": uid})
    slug = (
        (existing_prof.get("patient_slug") if existing_prof else None)
        or (user_doc.get("patient_slug") if user_doc else None)
    )
    if not slug:
        seed_name = (
            update.get("full_name")
            or (user_doc.get("display_name") if user_doc else None)
            or "patient"
        )
        slug = await generate_unique_patient_slug(seed_name, exclude_uid=uid)
        if user_doc:
            await users_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
    update.setdefault("patient_slug", slug)

    doc = await patient_profiles_collection().find_one_and_update(
        {"uid": uid},
        {
            "$set": update,
            "$setOnInsert": {"uid": uid, "created_at": now},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return PatientProfileModel(**doc)


async def update_profile(
    uid: str, data: UpdateProfileRequest
) -> Optional[PatientProfileModel]:
    now = datetime.now(timezone.utc)
    update = {k: v for k, v in data.model_dump().items() if v is not None}
    if not update:
        return await get_patient_profile(uid)
    update["updated_at"] = now

    doc = await patient_profiles_collection().find_one_and_update(
        {"uid": uid},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    return PatientProfileModel(**doc) if doc else None


# ─── Doctor Profile ──────────────────────────────────────────────────────────

async def get_doctor_profile(uid: str) -> Optional[DoctorProfileModel]:
    doc = await doctor_profiles_collection().find_one({"uid": uid})
    return DoctorProfileModel(**doc) if doc else None


async def register_doctor_profile(uid: str, email: str, data: dict) -> DoctorProfileModel:
    """
    Submits doctor application details, transitioning the user role to 'doctor'
    and setting their verification status to 'pending'.
    """
    now = datetime.now(timezone.utc)
    name = data.get("name", "Dr. User")
    
    # Generate doctor username slug & public id
    username = await generate_unique_username(f"dr-{name}")
    public_id = f"dr_{generate_random_suffix(9)}"
    
    # 1. Update user account role & status
    await users_collection().update_one(
        {"uid": uid},
        {
            "$set": {
                "role": "doctor",
                "status": "pending",
                "username": username,
                "username_normalized": username.lower(),
                "public_profile_id": public_id,
                "updated_at": now
            }
        }
    )
    
    # 2. Save doctor registration details
    profile_data = {
        "uid": uid,
        "name": name,
        "email": email,
        "phone": data.get("phone"),
        "specialization": data.get("specialization"),
        "license_number": data.get("license_number"),
        "hospital": data.get("hospital"),
        "photo_url": data.get("photo_url"),
        "bio": data.get("bio"),
        "created_at": now,
        "updated_at": now
    }
    
    doc = await doctor_profiles_collection().find_one_and_update(
        {"uid": uid},
        {"$set": profile_data},
        upsert=True,
        return_document=ReturnDocument.AFTER
    )
    
    return DoctorProfileModel(**doc)


# ─── Patient CRUD Admin Operations ─────────────────────────────────────────────

async def delete_patient_profile(uid: str) -> bool:
    """Deletes the patient profile document for a user."""
    res = await patient_profiles_collection().delete_one({"uid": uid})
    return res.deleted_count > 0


async def list_patient_users(
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50
) -> dict:
    """Lists patient users with optional search filtering and patient profile attachment."""
    from app.database import reports_collection

    query: dict = {"role": "patient"}
    if search and search.strip():
        term = re.escape(search.strip())
        query["$or"] = [
            {"email": {"$regex": term, "$options": "i"}},
            {"display_name": {"$regex": term, "$options": "i"}},
            {"username": {"$regex": term, "$options": "i"}},
            {"phone_number": {"$regex": term, "$options": "i"}},
        ]

    total = await users_collection().count_documents(query)
    cursor = users_collection().find(query).sort("created_at", -1).skip(skip).limit(limit)
    user_docs = await cursor.to_list(length=limit)

    results = []
    for u in user_docs:
        uid = u["uid"]
        profile_doc = await patient_profiles_collection().find_one({"uid": uid})
        report_cnt = await reports_collection().count_documents({"uid": uid})
        
        profile_data = None
        if profile_doc:
            profile_doc.pop("_id", None)
            profile_data = profile_doc

        results.append({
            "uid": uid,
            "email": u.get("email"),
            "phone_number": u.get("phone_number"),
            "display_name": u.get("display_name"),
            "photo_url": u.get("photo_url"),
            "role": u.get("role", "patient"),
            "status": u.get("status", "active"),
            "username": u.get("username"),
            "public_profile_id": u.get("public_profile_id"),
            "created_at": u.get("created_at", datetime.now(timezone.utc)),
            "last_login_at": u.get("last_login_at", datetime.now(timezone.utc)),
            "profile": profile_data,
            "report_count": report_cnt,
        })

    return {"patients": results, "total": total}


async def get_patient_user_details(uid: str) -> Optional[dict]:
    """Retrieves full patient user account, profile, and report metrics."""
    from app.database import reports_collection

    user_doc = await users_collection().find_one({"uid": uid, "role": "patient"})
    if not user_doc:
        return None

    profile_doc = await patient_profiles_collection().find_one({"uid": uid})
    report_cnt = await reports_collection().count_documents({"uid": uid})

    profile_data = None
    if profile_doc:
        profile_doc.pop("_id", None)
        profile_data = profile_doc

    return {
        "uid": uid,
        "email": user_doc.get("email"),
        "phone_number": user_doc.get("phone_number"),
        "display_name": user_doc.get("display_name"),
        "photo_url": user_doc.get("photo_url"),
        "role": user_doc.get("role", "patient"),
        "status": user_doc.get("status", "active"),
        "username": user_doc.get("username"),
        "public_profile_id": user_doc.get("public_profile_id"),
        "created_at": user_doc.get("created_at", datetime.now(timezone.utc)),
        "last_login_at": user_doc.get("last_login_at", datetime.now(timezone.utc)),
        "profile": profile_data,
        "report_count": report_cnt,
    }


async def create_patient_user_admin(data: dict) -> dict:
    """Manually creates a new patient user and linked medical profile."""
    import uuid
    now = datetime.now(timezone.utc)
    uid = f"pt_{uuid.uuid4().hex[:12]}"
    email = data["email"].strip().lower()
    display_name = data.get("display_name", email.split("@")[0])

    username = await generate_unique_username(display_name)
    public_id = f"pt_{generate_random_suffix(9)}"

    user_doc = {
        "uid": uid,
        "email": email,
        "email_normalized": email,
        "phone_number": data.get("phone_number"),
        "display_name": display_name,
        "photo_url": None,
        "email_verified": True,
        "provider": "admin_created",
        "role": "patient",
        "status": "active",
        "is_active": True,
        "username": username,
        "username_normalized": username.lower(),
        "public_profile_id": public_id,
        "created_at": now,
        "updated_at": now,
        "last_login_at": now,
    }

    await users_collection().insert_one(user_doc)

    profile_doc = {
        "uid": uid,
        "full_name": data.get("full_name") or display_name,
        "age": data.get("age"),
        "gender": data.get("gender"),
        "blood_group": data.get("blood_group"),
        "allergies": data.get("allergies", []),
        "chronic_conditions": data.get("chronic_conditions", []),
        "emergency_contact": data.get("emergency_contact"),
        "created_at": now,
        "updated_at": now,
    }

    await patient_profiles_collection().insert_one(profile_doc)

    return await get_patient_user_details(uid)  # type: ignore


async def update_patient_user_admin(uid: str, data: dict) -> Optional[dict]:
    """Updates user and/or patient profile details."""
    now = datetime.now(timezone.utc)
    user_updates = {}
    if data.get("email"):
        user_updates["email"] = data["email"].strip().lower()
        user_updates["email_normalized"] = data["email"].strip().lower()
    if data.get("display_name"):
        user_updates["display_name"] = data["display_name"]
    if data.get("phone_number") is not None:
        user_updates["phone_number"] = data["phone_number"]
    if data.get("status"):
        user_updates["status"] = data["status"]

    if user_updates:
        user_updates["updated_at"] = now
        await users_collection().update_one({"uid": uid, "role": "patient"}, {"$set": user_updates})

    profile_keys = ["full_name", "age", "gender", "blood_group", "allergies", "chronic_conditions", "emergency_contact"]
    profile_updates = {k: data[k] for k in profile_keys if k in data and data[k] is not None}

    if profile_updates:
        profile_updates["updated_at"] = now
        await patient_profiles_collection().update_one(
            {"uid": uid},
            {"$set": profile_updates, "$setOnInsert": {"uid": uid, "created_at": now}},
            upsert=True
        )

    return await get_patient_user_details(uid)


async def delete_patient_user_admin(uid: str) -> bool:
    """Deletes patient user, profile, reports, entities, and revokes sessions."""
    from app.database import reports_collection, medical_entities_collection
    from app.database.collections import standardized_medical_entities_collection
    from app.services.session_service import revoke_all_sessions

    # Revoke sessions
    await revoke_all_sessions(uid)

    # Delete application records
    await reports_collection().delete_many({"uid": uid})
    await medical_entities_collection().delete_many({"patient_id": uid})
    await standardized_medical_entities_collection().delete_many({"patient_id": uid})
    await patient_profiles_collection().delete_one({"uid": uid})

    res = await users_collection().delete_one({"uid": uid, "role": "patient"})
    return res.deleted_count > 0


async def suspend_patient_user_admin(uid: str, suspend: bool = True) -> Optional[dict]:
    """Suspends or reactivates a patient account."""
    from app.services.session_service import revoke_all_sessions

    new_status = "suspended" if suspend else "active"
    now = datetime.now(timezone.utc)

    result = await users_collection().find_one_and_update(
        {"uid": uid, "role": "patient"},
        {"$set": {"status": new_status, "updated_at": now}},
        return_document=ReturnDocument.AFTER
    )

    if not result:
        return None

    if suspend:
        await revoke_all_sessions(uid)

    return await get_patient_user_details(uid)

