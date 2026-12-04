"""
LinkedIn-style Patient Profile URL (/p/:patient_slug) & Hospital-Only Clinical Sharing API.

Patient Controls:
  GET   /api/v1/patient/share-profile
  PATCH /api/v1/patient/share-slug
  POST  /api/v1/patient/share-requests/{request_id}/approve
  POST  /api/v1/patient/share-requests/{request_id}/decline
  POST  /api/v1/patient/share-requests/{request_id}/revoke

Hospital Management Restricted Endpoints (Verified hospital_admin / hospital_management / clinician ONLY):
  GET   /api/v1/hospital/patients/{patient_slug}
  POST  /api/v1/hospital/patients/{patient_slug}/request-access
"""

from datetime import datetime, timezone
import logging
import secrets
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.api.auth.middleware import (
    CurrentUser,
    require_patient,
    require_verified_hospital_personnel,
)
from app.database import (
    clinical_access_audit_collection,
    hospital_patient_access_collection,
    patient_profiles_collection,
    reports_collection,
    users_collection,
)
from app.services.audit_service import log_audit_event
from app.services.dashboard_service import get_full_dashboard_data
from app.services.medication_safety.normalization import is_test_report_record
from app.services.user_service import (
    generate_unique_patient_slug,
    validate_custom_patient_slug,
)

logger = logging.getLogger(__name__)

patient_share_router = APIRouter(tags=["Patient Share & Hospital Portal"])


class UpdateSlugRequest(BaseModel):
    patient_slug: str = Field(..., min_length=3, max_length=48)


class HospitalAccessRequestBody(BaseModel):
    hospital_name: Optional[str] = None
    reason: Optional[str] = Field(default=None, max_length=300)


def _derive_frontend_origin(request: Request) -> str:
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if origin:
        return origin
    return "http://localhost:5173"


async def _ensure_user_patient_slug(user_doc: dict) -> str:
    uid = user_doc["uid"]
    slug = (user_doc.get("patient_slug") or "").strip().lower()
    if slug:
        return slug

    profile_doc = await patient_profiles_collection().find_one({"uid": uid})
    if profile_doc and profile_doc.get("patient_slug"):
        slug = str(profile_doc["patient_slug"]).strip().lower()
    else:
        seed = (
            (profile_doc.get("full_name") if profile_doc else None)
            or user_doc.get("display_name")
            or (user_doc.get("email", "").split("@")[0] if user_doc.get("email") else None)
            or user_doc.get("username")
            or "patient"
        )
        slug = await generate_unique_patient_slug(seed, exclude_uid=uid)

    await users_collection().update_one({"uid": uid}, {"$set": {"patient_slug": slug}})
    await patient_profiles_collection().update_one(
        {"uid": uid},
        {"$set": {"patient_slug": slug}},
        upsert=True,
    )
    return slug


def _format_share_request(doc: dict) -> Dict[str, Any]:
    req_at = doc.get("requested_at")
    app_at = doc.get("approved_at")
    rev_at = doc.get("revoked_at")
    return {
        "id": doc.get("id") or str(doc.get("_id", "")),
        "patient_uid": doc.get("patient_uid"),
        "requester_uid": doc.get("requester_uid"),
        "requester_name": doc.get("requester_name") or "Hospital Personnel",
        "requester_email": doc.get("requester_email"),
        "requester_role": doc.get("requester_role") or "hospital_management",
        "hospital_id": doc.get("hospital_id"),
        "hospital_name": doc.get("hospital_name") or "Verified Hospital Management",
        "reason": doc.get("reason") or "",
        "status": doc.get("status", "pending"),
        "requested_at": req_at.isoformat() if isinstance(req_at, datetime) else str(req_at or ""),
        "approved_at": app_at.isoformat() if isinstance(app_at, datetime) else (str(app_at) if app_at else None),
        "revoked_at": rev_at.isoformat() if isinstance(rev_at, datetime) else (str(rev_at) if rev_at else None),
    }


async def _find_patient_by_slug(patient_slug: str) -> Optional[dict]:
    clean_slug = (patient_slug or "").strip().lower()
    if not clean_slug:
        return None
    user_doc = await users_collection().find_one({"patient_slug": clean_slug})
    if user_doc:
        return user_doc
    prof_doc = await patient_profiles_collection().find_one({"patient_slug": clean_slug})
    if prof_doc:
        uid = prof_doc["uid"]
        user_doc = await users_collection().find_one({"uid": uid})
        if user_doc:
            return user_doc
        return {
            "uid": uid,
            "display_name": prof_doc.get("full_name") or "Patient",
            "patient_slug": clean_slug,
            "role": "patient",
            "authorized_hospitals": prof_doc.get("authorized_hospitals", []),
            "authorized_clinicians": prof_doc.get("authorized_clinicians", []),
        }
    return None


@patient_share_router.get("/patient/share-profile", summary="Get patient LinkedIn-style URL and hospital sharing consent state")
async def get_patient_share_profile(request: Request, current_user: CurrentUser):
    uid = current_user["uid"]
    patient_slug = await _ensure_user_patient_slug(current_user)
    origin = _derive_frontend_origin(request)
    share_url = f"{origin}/p/{patient_slug}"

    docs = await hospital_patient_access_collection().find({"patient_uid": uid}).sort("requested_at", -1).to_list(length=100)
    pending_requests = [_format_share_request(d) for d in docs if d.get("status") == "pending"]
    authorized_hospitals = [_format_share_request(d) for d in docs if d.get("status") == "approved"]

    user_doc = await users_collection().find_one({"uid": uid}) or current_user
    prof_doc = await patient_profiles_collection().find_one({"uid": uid}) or {}
    auth_clinicians = list(
        dict.fromkeys(
            list(user_doc.get("authorized_clinicians") or [])
            + list(prof_doc.get("authorized_clinicians") or [])
        )
    )
    auth_hospital_ids = list(
        dict.fromkeys(
            list(user_doc.get("authorized_hospitals") or [])
            + list(prof_doc.get("authorized_hospitals") or [])
        )
    )

    known_uids = {item.get("requester_uid") for item in authorized_hospitals}
    for cuid in auth_clinicians:
        if cuid and cuid not in known_uids:
            clin_user = await users_collection().find_one({"uid": cuid})
            authorized_hospitals.append({
                "id": cuid,
                "patient_uid": uid,
                "requester_uid": cuid,
                "requester_name": (clin_user.get("display_name") if clin_user else None) or cuid,
                "requester_email": clin_user.get("email") if clin_user else None,
                "requester_role": (clin_user.get("role") if clin_user else None) or "hospital_management",
                "hospital_id": clin_user.get("hospital_id") if clin_user else None,
                "hospital_name": (clin_user.get("hospital_name") if clin_user else None) or "Authorized Hospital Personnel",
                "reason": "Direct patient authorization",
                "status": "approved",
                "requested_at": "",
                "approved_at": None,
                "revoked_at": None,
            })

    return {
        "patient_slug": patient_slug,
        "share_url": share_url,
        "authorized_hospitals": authorized_hospitals,
        "authorized_hospital_ids": auth_hospital_ids,
        "authorized_clinicians": auth_clinicians,
        "pending_requests": pending_requests,
    }


@patient_share_router.patch("/patient/share-slug", summary="Customize patient LinkedIn-style profile handle")
async def update_patient_share_slug(
    payload: UpdateSlugRequest,
    request: Request,
    patient: dict = Depends(require_patient),
):
    uid = patient["uid"]
    try:
        new_slug = validate_custom_patient_slug(payload.patient_slug)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    # Collision check across users and patient_profiles
    u_conflict = await users_collection().find_one({"patient_slug": new_slug, "uid": {"$ne": uid}}, {"_id": 1})
    p_conflict = await patient_profiles_collection().find_one({"patient_slug": new_slug, "uid": {"$ne": uid}}, {"_id": 1})
    if u_conflict or p_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"The handle '/p/{new_slug}' is already claimed. Please choose another.",
        )

    now = datetime.now(timezone.utc)
    await users_collection().update_one(
        {"uid": uid},
        {"$set": {"patient_slug": new_slug, "updated_at": now}},
    )
    await patient_profiles_collection().update_one(
        {"uid": uid},
        {"$set": {"patient_slug": new_slug, "updated_at": now}},
        upsert=True,
    )

    await log_audit_event(
        event_type="PATIENT_SHARE_SLUG_UPDATED",
        actor_user_id=uid,
        actor_role="patient",
        outcome="success",
        target_type="patient_profile",
        target_id=new_slug,
        patient_id=uid,
        ip_address=request.client.host if request.client else None,
    )

    origin = _derive_frontend_origin(request)
    return {
        "patient_slug": new_slug,
        "share_url": f"{origin}/p/{new_slug}",
        "message": "Custom profile handle updated successfully.",
    }


@patient_share_router.post("/patient/share-requests/{request_id}/approve", summary="Patient approves hospital management access request")
async def approve_hospital_access_request(
    request_id: str,
    request: Request,
    patient: dict = Depends(require_patient),
):
    uid = patient["uid"]
    req_doc = await hospital_patient_access_collection().find_one({
        "patient_uid": uid,
        "$or": [{"id": request_id}, {"requester_uid": request_id}],
    })
    if not req_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital access request not found.")

    now = datetime.now(timezone.utc)
    await hospital_patient_access_collection().update_one(
        {"_id": req_doc["_id"]},
        {"$set": {"status": "approved", "approved_at": now, "revoked_at": None, "updated_at": now}},
    )

    requester_uid = req_doc.get("requester_uid")
    hospital_id = req_doc.get("hospital_id")
    add_ops: Dict[str, Any] = {}
    if requester_uid:
        add_ops["authorized_clinicians"] = requester_uid
    if hospital_id:
        add_ops["authorized_hospitals"] = hospital_id

    if add_ops:
        await users_collection().update_one({"uid": uid}, {"$addToSet": add_ops})
        await patient_profiles_collection().update_one({"uid": uid}, {"$addToSet": add_ops}, upsert=True)

    await clinical_access_audit_collection().insert_one({
        "audit_id": f"caud_{secrets.token_hex(8)}",
        "patient_uid": uid,
        "accessor_uid": requester_uid,
        "actor_uid": uid,
        "actor_role": "patient",
        "action": "HOSPITAL_ACCESS_APPROVED",
        "request_id": req_doc.get("id") or request_id,
        "accessed_at": now,
        "ip_address": request.client.host if request.client else None,
    })
    await log_audit_event(
        event_type="HOSPITAL_ACCESS_APPROVED",
        actor_user_id=uid,
        actor_role="patient",
        outcome="success",
        target_type="hospital_access",
        target_id=req_doc.get("id") or request_id,
        patient_id=uid,
        ip_address=request.client.host if request.client else None,
    )
    return {"message": "Hospital access approved.", "request_id": req_doc.get("id") or request_id}


@patient_share_router.post("/patient/share-requests/{request_id}/decline", summary="Patient declines hospital management access request")
async def decline_hospital_access_request(
    request_id: str,
    request: Request,
    patient: dict = Depends(require_patient),
):
    uid = patient["uid"]
    req_doc = await hospital_patient_access_collection().find_one({
        "patient_uid": uid,
        "$or": [{"id": request_id}, {"requester_uid": request_id}],
    })
    if not req_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital access request not found.")

    now = datetime.now(timezone.utc)
    await hospital_patient_access_collection().update_one(
        {"_id": req_doc["_id"]},
        {"$set": {"status": "rejected", "updated_at": now}},
    )
    requester_uid = req_doc.get("requester_uid")
    if requester_uid:
        await users_collection().update_one({"uid": uid}, {"$pull": {"authorized_clinicians": requester_uid}})
        await patient_profiles_collection().update_one({"uid": uid}, {"$pull": {"authorized_clinicians": requester_uid}})

    await clinical_access_audit_collection().insert_one({
        "audit_id": f"caud_{secrets.token_hex(8)}",
        "patient_uid": uid,
        "accessor_uid": requester_uid,
        "actor_uid": uid,
        "actor_role": "patient",
        "action": "HOSPITAL_ACCESS_DECLINED",
        "request_id": req_doc.get("id") or request_id,
        "accessed_at": now,
    })
    return {"message": "Hospital access request declined."}


@patient_share_router.post("/patient/share-requests/{request_id}/revoke", summary="Patient revokes hospital management access")
async def revoke_hospital_access(
    request_id: str,
    request: Request,
    patient: dict = Depends(require_patient),
):
    uid = patient["uid"]
    req_doc = await hospital_patient_access_collection().find_one({
        "patient_uid": uid,
        "$or": [{"id": request_id}, {"requester_uid": request_id}, {"hospital_id": request_id}],
    })

    now = datetime.now(timezone.utc)
    target_requester_uid = request_id
    target_hospital_id = None
    if req_doc:
        target_requester_uid = req_doc.get("requester_uid") or request_id
        target_hospital_id = req_doc.get("hospital_id")
        await hospital_patient_access_collection().update_one(
            {"_id": req_doc["_id"]},
            {"$set": {"status": "revoked", "revoked_at": now, "updated_at": now}},
        )

    pull_ops: Dict[str, Any] = {"authorized_clinicians": target_requester_uid, "authorized_hospitals": request_id}
    if target_hospital_id:
        pull_ops["authorized_hospitals"] = target_hospital_id
    await users_collection().update_one({"uid": uid}, {"$pull": pull_ops})
    await patient_profiles_collection().update_one({"uid": uid}, {"$pull": pull_ops})

    await clinical_access_audit_collection().insert_one({
        "audit_id": f"caud_{secrets.token_hex(8)}",
        "patient_uid": uid,
        "accessor_uid": target_requester_uid,
        "actor_uid": uid,
        "actor_role": "patient",
        "action": "HOSPITAL_ACCESS_REVOKED",
        "request_id": (req_doc.get("id") if req_doc else None) or request_id,
        "accessed_at": now,
    })
    return {"message": "Hospital access revoked successfully."}


@patient_share_router.post(
    "/hospital/patients/{patient_slug}/request-access",
    summary="Verified hospital management requests patient approval for clinical access",
)
async def request_hospital_patient_access(
    patient_slug: str,
    request: Request,
    body: Optional[HospitalAccessRequestBody] = None,
    hospital_user: dict = Depends(require_verified_hospital_personnel),
):
    patient_doc = await _find_patient_by_slug(patient_slug)
    if not patient_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")

    patient_uid = patient_doc["uid"]
    requester_uid = hospital_user["uid"]
    now = datetime.now(timezone.utc)

    existing = await hospital_patient_access_collection().find_one({
        "patient_uid": patient_uid,
        "requester_uid": requester_uid,
    })
    if existing and existing.get("status") == "approved":
        return {
            "status": "ALREADY_APPROVED",
            "message": "Your hospital account is already authorized to view this clinical record.",
            "request": _format_share_request(existing),
        }

    req_id = (existing.get("id") if existing else None) or f"hreq_{secrets.token_hex(6)}"
    hospital_name = (
        (body.hospital_name if body else None)
        or hospital_user.get("hospital_name")
        or hospital_user.get("organization")
        or "Verified Hospital Management"
    )
    reason = (body.reason if body else None) or "Clinical review & emergency care continuity"

    doc_fields = {
        "id": req_id,
        "patient_uid": patient_uid,
        "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
        "requester_uid": requester_uid,
        "requester_name": hospital_user.get("display_name") or hospital_user.get("email") or requester_uid,
        "requester_email": hospital_user.get("email"),
        "requester_role": hospital_user.get("role", "hospital_management"),
        "hospital_id": hospital_user.get("hospital_id"),
        "hospital_name": hospital_name,
        "reason": reason,
        "status": "pending",
        "requested_at": now,
        "approved_at": None,
        "revoked_at": None,
        "updated_at": now,
    }
    await hospital_patient_access_collection().update_one(
        {"patient_uid": patient_uid, "requester_uid": requester_uid},
        {"$set": doc_fields},
        upsert=True,
    )

    await clinical_access_audit_collection().insert_one({
        "audit_id": f"caud_{secrets.token_hex(8)}",
        "patient_uid": patient_uid,
        "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
        "accessor_uid": requester_uid,
        "accessor_role": hospital_user.get("role"),
        "hospital_name": hospital_name,
        "action": "HOSPITAL_ACCESS_REQUESTED",
        "request_id": req_id,
        "accessed_at": now,
        "ip_address": request.client.host if request.client else None,
    })

    return {
        "status": "PENDING_APPROVAL",
        "message": "Clinical access request sent to patient for approval.",
        "request": _format_share_request(doc_fields),
    }


@patient_share_router.get(
    "/hospital/patients/{patient_slug}",
    summary="Retrieve patient clinical summary via unique /p/:patient_slug (Verified Hospital Management ONLY)",
)
async def get_hospital_patient_record(
    patient_slug: str,
    request: Request,
    hospital_user: dict = Depends(require_verified_hospital_personnel),
):
    patient_doc = await _find_patient_by_slug(patient_slug)
    if not patient_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")

    patient_uid = patient_doc["uid"]
    requester_uid = hospital_user["uid"]
    requester_hospital_id = hospital_user.get("hospital_id")
    now = datetime.now(timezone.utc)

    profile_doc = await patient_profiles_collection().find_one({"uid": patient_uid}) or {}
    authorized_clinicians = set(
        list(patient_doc.get("authorized_clinicians") or [])
        + list(profile_doc.get("authorized_clinicians") or [])
    )
    authorized_hospitals = set(
        list(patient_doc.get("authorized_hospitals") or [])
        + list(profile_doc.get("authorized_hospitals") or [])
    )

    access_doc = await hospital_patient_access_collection().find_one({
        "patient_uid": patient_uid,
        "requester_uid": requester_uid,
    })

    is_authorized = (
        requester_uid in authorized_clinicians
        or (requester_hospital_id and requester_hospital_id in authorized_hospitals)
        or (access_doc is not None and access_doc.get("status") == "approved")
    )

    if not is_authorized:
        await clinical_access_audit_collection().insert_one({
            "audit_id": f"caud_{secrets.token_hex(8)}",
            "patient_uid": patient_uid,
            "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
            "accessor_uid": requester_uid,
            "accessor_role": hospital_user.get("role"),
            "accessor_email": hospital_user.get("email"),
            "action": "HOSPITAL_ACCESS_DENIED_APPROVAL_REQUIRED",
            "accessed_at": now,
            "ip_address": request.client.host if request.client else None,
        })
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": "Patient consent is required before accessing this clinical record.",
                "status": "APPROVAL_REQUIRED",
                "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
                "has_pending_request": bool(access_doc and access_doc.get("status") == "pending"),
            },
        )

    # Assemble clinical summary safely
    full_dash = await get_full_dashboard_data(patient_uid)
    raw_reports = await reports_collection().find(
        {"uid": patient_uid, "status": {"$in": ["processed", "completed"]}}
    ).sort("created_at", -1).to_list(length=50)

    reports_out = []
    for r in raw_reports:
        if is_test_report_record(r):
            continue
        created_at = r.get("created_at")
        reports_out.append({
            "file_id": str(r.get("file_id") or r.get("_id") or ""),
            "original_filename": r.get("original_filename") or "Clinical Report",
            "status": r.get("status") or "processed",
            "report_date": created_at.isoformat() if isinstance(created_at, datetime) else str(created_at or ""),
            "summary": (r.get("analysis_result") or {}).get("summary") or "",
        })

    safety_alerts: List[Dict[str, Any]] = []
    med_safety = full_dash.medication_safety
    for ddi in med_safety.drug_drug:
        safety_alerts.append({
            "type": "DRUG_DRUG",
            "severity": ddi.severity,
            "title": f"{ddi.drug_a} + {ddi.drug_b}",
            "description": ddi.description,
        })
    for dis in med_safety.drug_disease:
        safety_alerts.append({
            "type": "DRUG_DISEASE",
            "severity": dis.severity,
            "title": f"{dis.drug} & {dis.condition}",
            "description": dis.description,
        })
    for food in med_safety.drug_food:
        safety_alerts.append({
            "type": "DRUG_FOOD",
            "severity": food.severity,
            "title": f"{food.drug} + {food.food}",
            "description": food.description,
        })

    # Write immutable clinical access audit log
    audit_id = f"caud_{secrets.token_hex(8)}"
    await clinical_access_audit_collection().insert_one({
        "audit_id": audit_id,
        "patient_uid": patient_uid,
        "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
        "accessor_uid": requester_uid,
        "accessor_role": hospital_user.get("role"),
        "accessor_name": hospital_user.get("display_name") or hospital_user.get("email") or requester_uid,
        "accessor_email": hospital_user.get("email"),
        "hospital_id": requester_hospital_id,
        "hospital_name": hospital_user.get("hospital_name") or (access_doc.get("hospital_name") if access_doc else None) or "Verified Hospital Management",
        "action": "HOSPITAL_CLINICAL_RECORD_VIEWED",
        "accessed_at": now,
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    })
    await log_audit_event(
        event_type="HOSPITAL_CLINICAL_RECORD_VIEWED",
        actor_user_id=requester_uid,
        actor_role=str(hospital_user.get("role") or "hospital_management"),
        outcome="success",
        target_type="patient_clinical_record",
        target_id=patient_uid,
        patient_id=patient_uid,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    return {
        "patient_slug": patient_doc.get("patient_slug") or patient_slug.lower(),
        "patient_uid": patient_uid,
        "demographics": {
            "full_name": profile_doc.get("full_name") or patient_doc.get("display_name") or "Patient",
            "age": profile_doc.get("age"),
            "gender": profile_doc.get("gender"),
            "blood_group": profile_doc.get("blood_group"),
            "allergies": profile_doc.get("allergies", []),
            "chronic_conditions": profile_doc.get("chronic_conditions", []),
            "emergency_contact": profile_doc.get("emergency_contact"),
            "email": patient_doc.get("email"),
            "phone_number": patient_doc.get("phone_number"),
        },
        "active_medications": [m.model_dump() for m in full_dash.medications],
        "verified_conditions": [c.model_dump() for c in full_dash.conditions],
        "lab_results": [l.model_dump() for l in full_dash.lab_results],
        "reports": reports_out,
        "safety_alerts": safety_alerts,
        "audit": {
            "audit_id": audit_id,
            "accessed_by": hospital_user.get("display_name") or hospital_user.get("email") or requester_uid,
            "accessor_role": hospital_user.get("role"),
            "accessed_at": now.isoformat(),
        },
    }
