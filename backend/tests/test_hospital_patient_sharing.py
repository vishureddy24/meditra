"""
Tests for LinkedIn-style Patient Profile URL (/p/:patient_slug) and Hospital-Only Access Control:
  (a) Unauthenticated and regular patient requests to GET /api/v1/hospital/patients/{slug} return HTTP 403
  (b) Unapproved verified hospital personnel receive HTTP 403 with status="APPROVAL_REQUIRED"
  (c) Hospital request-access + Patient approval grants clinical record access and writes clinical_access_audit
  (d) Custom slug PATCH validates [a-z0-9-] and enforces uniqueness (409 Conflict)
"""

from datetime import datetime, timezone
import httpx
import pytest
from fastapi import FastAPI

from app.database import (
    connect_db,
    close_db,
    users_collection,
    patient_profiles_collection,
    hospital_patient_access_collection,
    clinical_access_audit_collection,
    reports_collection,
)
from app.api.routes import api_router
from app.api.auth.middleware import get_optional_current_user, get_current_user


@pytest.fixture(autouse=True)
async def db_lifecycle():
    await connect_db()
    try:
        yield
    finally:
        await close_db()


def _make_test_app(caller_ref: dict) -> FastAPI:
    test_app = FastAPI()
    test_app.include_router(api_router)

    async def _optional_override():
        return caller_ref.get("user")

    async def _current_override():
        return caller_ref["user"]

    test_app.dependency_overrides[get_optional_current_user] = _optional_override
    test_app.dependency_overrides[get_current_user] = _current_override
    return test_app


@pytest.mark.anyio
async def test_hospital_patient_url_access_control_and_audit():
    patient_uid = "test_patient_share_01"
    other_patient_uid = "test_patient_share_other_02"
    hospital_uid = "test_hospital_admin_01"
    slug = "vishu-share-test-9c1d"
    custom_slug = "vishu-reddy-custom-01"

    await users_collection().update_one(
        {"uid": patient_uid},
        {"$set": {
            "uid": patient_uid,
            "email": "patient.share@example.com",
            "display_name": "Vishu Reddy",
            "role": "patient",
            "status": "active",
            "is_active": True,
            "email_verified": True,
            "provider": "password",
            "patient_slug": slug,
            "authorized_hospitals": [],
            "authorized_clinicians": [],
            "created_at": datetime.now(timezone.utc),
            "last_login_at": datetime.now(timezone.utc),
        }},
        upsert=True,
    )
    await patient_profiles_collection().update_one(
        {"uid": patient_uid},
        {"$set": {
            "uid": patient_uid,
            "full_name": "Vishu Reddy",
            "age": 29,
            "gender": "male",
            "blood_group": "O+",
            "allergies": ["Penicillin"],
            "chronic_conditions": ["Hypertension"],
            "patient_slug": slug,
            "authorized_hospitals": [],
            "authorized_clinicians": [],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }},
        upsert=True,
    )
    await users_collection().update_one(
        {"uid": other_patient_uid},
        {"$set": {
            "uid": other_patient_uid,
            "display_name": "Other Patient",
            "role": "patient",
            "status": "active",
            "patient_slug": "taken-handle-9999",
            "created_at": datetime.now(timezone.utc),
            "last_login_at": datetime.now(timezone.utc),
        }},
        upsert=True,
    )
    await reports_collection().insert_one({
        "file_id": "rep_hospital_share_01",
        "uid": patient_uid,
        "status": "processed",
        "original_filename": "Cardiology_Checkup_Nov2026.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {"summary": "Routine cardiac follow-up."},
    })

    caller_ref: dict = {"user": None}
    app = _make_test_app(caller_ref)

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # (a1) Unauthenticated caller -> HTTP 403, zero clinical data
            caller_ref["user"] = None
            res_anon = await client.get(f"/api/v1/hospital/patients/{slug}")
            assert res_anon.status_code == 403
            assert "Hospital Management" in res_anon.json()["detail"]
            assert "demographics" not in res_anon.json()

            # (a2) Authenticated regular patient -> HTTP 403, zero clinical data
            caller_ref["user"] = {"uid": other_patient_uid, "role": "patient", "status": "active"}
            res_pat = await client.get(f"/api/v1/hospital/patients/{slug}")
            assert res_pat.status_code == 403
            assert "Hospital Management" in res_pat.json()["detail"]
            assert "demographics" not in res_pat.json()

            # (b) Verified hospital management BEFORE approval -> HTTP 403 with APPROVAL_REQUIRED
            caller_ref["user"] = {
                "uid": hospital_uid,
                "role": "hospital_admin",
                "status": "active",
                "display_name": "CityCare Admin",
                "email": "admin@citycare.org",
                "hospital_id": "hosp_citycare_01",
                "hospital_name": "CityCare Cardiology Hospital",
            }
            res_unapproved = await client.get(f"/api/v1/hospital/patients/{slug}")
            assert res_unapproved.status_code == 403
            assert res_unapproved.json()["status"] == "APPROVAL_REQUIRED"
            assert "demographics" not in res_unapproved.json()

            # Hospital submits access request
            req_res = await client.post(
                f"/api/v1/hospital/patients/{slug}/request-access",
                json={"hospital_name": "CityCare Cardiology Hospital", "reason": "Inpatient Cardiology Review"},
            )
            assert req_res.status_code == 200
            assert req_res.json()["status"] == "PENDING_APPROVAL"
            req_id = req_res.json()["request"]["id"]

            # Switch to patient -> inspect share-profile, customize slug, approve hospital request
            caller_ref["user"] = await users_collection().find_one({"uid": patient_uid})
            sp_res = await client.get("/api/v1/patient/share-profile")
            assert sp_res.status_code == 200
            assert sp_res.json()["patient_slug"] == slug
            assert len(sp_res.json()["pending_requests"]) == 1

            # Conflict check on custom slug
            conflict_res = await client.patch("/api/v1/patient/share-slug", json={"patient_slug": "taken-handle-9999"})
            assert conflict_res.status_code == 409

            # Valid custom slug update
            patch_res = await client.patch("/api/v1/patient/share-slug", json={"patient_slug": custom_slug})
            assert patch_res.status_code == 200
            assert patch_res.json()["patient_slug"] == custom_slug

            # Patient approves hospital access
            app_res = await client.post(f"/api/v1/patient/share-requests/{req_id}/approve")
            assert app_res.status_code == 200

            # (c) Approved hospital management fetches full record & triggers clinical_access_audit
            caller_ref["user"] = {
                "uid": hospital_uid,
                "role": "hospital_admin",
                "status": "active",
                "display_name": "CityCare Admin",
                "email": "admin@citycare.org",
                "hospital_id": "hosp_citycare_01",
                "hospital_name": "CityCare Cardiology Hospital",
            }
            res_allowed = await client.get(f"/api/v1/hospital/patients/{custom_slug}")
            assert res_allowed.status_code == 200
            body = res_allowed.json()
            assert body["patient_slug"] == custom_slug
            assert body["demographics"]["full_name"] == "Vishu Reddy"
            assert body["demographics"]["blood_group"] == "O+"
            assert len(body["reports"]) >= 1
            assert body["audit"]["accessor_role"] == "hospital_admin"

            audit_doc = await clinical_access_audit_collection().find_one({
                "patient_uid": patient_uid,
                "accessor_uid": hospital_uid,
                "action": "HOSPITAL_CLINICAL_RECORD_VIEWED",
            })
            assert audit_doc is not None

            # Patient revokes hospital access -> access denied again
            caller_ref["user"] = await users_collection().find_one({"uid": patient_uid})
            rev_res = await client.post(f"/api/v1/patient/share-requests/{req_id}/revoke")
            assert rev_res.status_code == 200

            caller_ref["user"] = {
                "uid": hospital_uid,
                "role": "hospital_admin",
                "status": "active",
                "display_name": "CityCare Admin",
                "email": "admin@citycare.org",
                "hospital_id": "hosp_citycare_01",
            }
            res_revoked = await client.get(f"/api/v1/hospital/patients/{custom_slug}")
            assert res_revoked.status_code == 403
            assert res_revoked.json()["status"] == "APPROVAL_REQUIRED"
    finally:
        await users_collection().delete_many({"uid": {"$in": [patient_uid, other_patient_uid]}})
        await patient_profiles_collection().delete_many({"uid": patient_uid})
        await hospital_patient_access_collection().delete_many({"patient_uid": patient_uid})
        await clinical_access_audit_collection().delete_many({"patient_uid": patient_uid})
        await reports_collection().delete_many({"uid": patient_uid})
