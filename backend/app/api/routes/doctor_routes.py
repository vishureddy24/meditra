import secrets
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request

from app.api.auth.middleware import get_current_user, require_doctor, require_verified_doctor, verify_patient_access
from app.database import users_collection, patient_profiles_collection, reports_collection, get_database, doctor_applications_collection
from app.services.audit_service import log_audit_event
from app.services.user_service import register_doctor_profile, get_doctor_profile
from app.models.doctor_profile import DoctorProfileModel

router = APIRouter(prefix="/doctors", tags=["doctors"])


# ─── Doctor Profile Creation & Lookup ────────────────────────────────────────

@router.post("/apply", response_model=dict, summary="Submit doctor verification application")
async def register_doctor(data: dict, request: Request, user: dict = Depends(get_current_user)):
    """
    Submits application details to become a verified doctor.
    Creates a pending application in doctor_applications.
    The user's role remains 'patient' until reviewed and approved by an admin.
    """
    uid = user["uid"]
    
    # Check if application already exists
    existing = await doctor_applications_collection().find_one({"user_id": uid})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already submitted a doctor verification application."
        )

    # Normalize fields
    reg_num = data.get("registration_number", "").strip().upper()
    reg_num_norm = "".join(c for c in reg_num if c.isalnum())
    council = data.get("medical_council", "").strip().upper()
    council_norm = "".join(c for c in council if c.isalnum())
    country = data.get("country", "").strip().upper()
    country_norm = "".join(c for c in country if c.isalnum())

    # Check normalized composite index collision manually as safety guard
    coll_check = await doctor_applications_collection().find_one({
        "registration_number_normalized": reg_num_norm,
        "medical_council_normalized": council_norm,
        "country_normalized": country_norm
    })
    if coll_check:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This medical registration details are already in use by another application."
        )

    app_id = f"app_{secrets.token_hex(8)}"
    from app.models.consent import DoctorApplicationModel
    
    app_model = DoctorApplicationModel(
        id=app_id,
        user_id=uid,
        legal_name=data.get("legal_name", user.get("display_name", "")),
        registration_number=data.get("registration_number", ""),
        registration_number_normalized=reg_num_norm,
        medical_council=data.get("medical_council", ""),
        medical_council_normalized=council_norm,
        country=data.get("country", "US"),
        country_normalized=country_norm,
        qualification=data.get("qualification", ""),
        specialty=data.get("specialty", ""),
        hospital_or_clinic_name=data.get("hospital_or_clinic_name", ""),
        professional_email=data.get("professional_email", user.get("email", "")),
        identity_document_storage_key=data.get("identity_document_storage_key"),
        license_document_storage_key=data.get("license_document_storage_key"),
        document_status="pending",
        malware_scan_status="clean",
        status="pending"
    )

    await doctor_applications_collection().insert_one(app_model.model_dump(by_alias=True))
    
    await log_audit_event(
        event_type="DOCTOR_APPLICATION_SUBMITTED",
        actor_user_id=uid,
        actor_role=user.get("role", "patient"),
        outcome="success",
        target_type="doctor_application",
        target_id=app_id,
        doctor_id=uid,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Application submitted successfully.", "application_id": app_id}


@router.get("/me", summary="Get authenticated doctor profile")
async def get_doctor_me(request: Request, doctor: dict = Depends(require_doctor)):
    """Returns the authenticated doctor profile details."""
    profile = await get_doctor_profile(doctor["uid"])
    return {
        "user": doctor,
        "profile": profile
    }


@router.get("/profile/{username_or_id}", summary="Lookup public doctor profile")
async def get_doctor_public_profile(username_or_id: str):
    """
    Returns public professional information for a doctor.
    Does not expose private details or contact options without auth.
    """
    user = await users_collection().find_one({
        "$or": [
            {"username_normalized": username_or_id.lower()},
            {"public_profile_id": username_or_id}
        ],
        "role": "doctor"
    })
    
    if not user:
        raise HTTPException(status_code=404, detail="Doctor profile not found.")
        
    profile = await get_doctor_profile(user["uid"])
    
    return {
        "uid": user["uid"],
        "name": user["display_name"],
        "photo_url": user["photo_url"],
        "username": user["username"],
        "public_profile_id": user["public_profile_id"],
        "specialization": profile.specialization if profile else "General Practitioner",
        "hospital": profile.hospital if profile else "Unknown Hospital",
        "bio": profile.bio if profile else None,
        "status": user.get("status", "pending")
    }


# ─── Patient clinical profile ──────────────────────────────────────────────────

@router.get("/patients", response_model=List[dict])
async def list_authorized_patients(doctor: dict = Depends(require_verified_doctor)):
    """Lists patients who have explicitly granted active access to this doctor."""
    doctor_uid = doctor["uid"]
    
    active_relationships = await get_database()["patient_doctor_access"].find({
        "doctor_id": doctor_uid,
        "status": "active"
    }).to_list(length=100)
    
    patients = []
    for rel in active_relationships:
        patient_uid = rel["patient_id"]
        patient_user = await users_collection().find_one({"uid": patient_uid, "role": "patient"})
        if patient_user:
            patients.append({
                "uid": patient_user["uid"],
                "name": patient_user["display_name"],
                "username": patient_user["username"],
                "public_profile_id": patient_user["public_profile_id"],
                "photo_url": patient_user["photo_url"],
                "access_id": str(rel["_id"]),
                "access_type": rel.get("access_type", "full"),
                "approved_at": rel.get("approved_at").isoformat() if rel.get("approved_at") else None,
                "expires_at": rel.get("expires_at").isoformat() if rel.get("expires_at") else None,
            })
            
    return patients


@router.get("/patients/{patient_identifier}", summary="Get patient clinical profile")
async def get_patient_clinical_profile(patient_identifier: str, request: Request, doctor: dict = Depends(require_verified_doctor)):
    """
    Retrieves the complete clinical profile of an authorized patient.
    Performs verification checks and logs the access audit log.
    """
    # 1. Resolve patient user
    patient = await users_collection().find_one({
        "$or": [
            {"username_normalized": patient_identifier.lower()},
            {"public_profile_id": patient_identifier}
        ],
        "role": "patient"
    })
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
        
    patient_uid = patient["uid"]
    doctor_uid = doctor["uid"]

    # 2. Check active access status
    access = await verify_patient_access(patient_uid, doctor_uid)
    access_type = access.get("access_type", "full")

    # 3. Log access audit event (strictly no clinical data in log)
    await log_audit_event(
        actor_id=doctor_uid,
        actor_role="doctor",
        action="VIEW_CLINICAL_PROFILE",
        patient_id=patient_uid,
        resource_type="clinical_profile",
        resource_id=patient_uid,
        request=request
    )

    # 4. Fetch details
    profile = await patient_profiles_collection().find_one({"uid": patient_uid})
    reports = await reports_collection().find({"uid": patient_uid}).sort("created_at", -1).to_list(length=50)

    # Format reports response
    formatted_reports = []
    report_ids = []
    for r in reports:
        formatted_reports.append({
            "file_id": r["file_id"],
            "original_filename": r["original_filename"],
            "mime_type": r["mime_type"],
            "status": r["status"],
            "stage": r["stage"],
            "created_at": r["created_at"].isoformat() if isinstance(r.get("created_at"), datetime) else str(r.get("created_at")),
            "error": r.get("error")
        })
        report_ids.append(r["file_id"])

    # Fetch medical entities and lab trends
    medications = []
    lab_results = []
    diagnoses = []
    
    if access_type in ("full", "reports") and report_ids:
        # Load from medical entities collection
        entities = await get_database()["medical_entities"].find({
            "report_id": {"$in": report_ids}
        }).to_list(length=200)
        
        normalized = await get_database()["normalized_entities"].find({
            "report_id": {"$in": report_ids}
        }).to_list(length=200)
        
        # Build mappings
        norm_map = {}
        for n in normalized:
            norm_map[(n["report_id"], n["original_text"].lower())] = {
                "text": n["normalized_text"],
                "source": n["source"],
                "id": n.get("external_id")
            }

        # Extract medicines, labs, diseases
        for e in entities:
            e_type = e["entity_type"]
            e_text = e["text"]
            rep_id = e["report_id"]
            
            # Lookup normalized name if any
            norm = norm_map.get((rep_id, e_text.lower()))
            norm_name = norm["text"] if norm else e_text
            ext_id = norm["id"] if norm else None
            
            if e_type == "medicine":
                medications.append({
                    "name": norm_name,
                    "original_text": e_text,
                    "report_id": rep_id,
                    "rxnorm": ext_id
                })
            elif e_type == "lab_test":
                # Find associated values in table parsing or ocr metadata if available
                # Let's extract any meta details
                meta = e.get("meta") or {}
                lab_results.append({
                    "test_name": norm_name,
                    "original_text": e_text,
                    "report_id": rep_id,
                    "value": meta.get("value"),
                    "unit": meta.get("unit"),
                    "reference_range": meta.get("reference_range"),
                    "loinc": ext_id
                })
            elif e_type == "disease":
                diagnoses.append({
                    "name": norm_name,
                    "original_text": e_text,
                    "report_id": rep_id,
                    "icd": ext_id
                })

    # AI recommendations / insights
    ai_insights = []
    if access_type in ("full", "profile"):
        insights_docs = await get_database()["recommendations"].find({
            "uid": patient_uid
        }).sort("created_at", -1).to_list(length=10)
        for ins in insights_docs:
            ai_insights.append({
                "id": str(ins["_id"]),
                "summary": ins.get("summary"),
                "recommendation": ins.get("recommendation"),
                "risk_score": ins.get("risk_score"),
                "created_at": ins["created_at"].isoformat() if isinstance(ins.get("created_at"), datetime) else str(ins.get("created_at"))
            })

    # Dynamic medical history timeline
    timeline = []
    
    # 1. Access granted event
    if access.get("approved_at"):
        timeline.append({
            "date": access["approved_at"].isoformat() if isinstance(access["approved_at"], datetime) else str(access["approved_at"]),
            "event": "Doctor clinical access granted",
            "type": "access",
            "details": f"Access granted to Dr. {doctor.get('display_name')}"
        })
        
    # 2. Upload events for each report
    for r in reports:
        timeline.append({
            "date": r["created_at"].isoformat() if isinstance(r["created_at"], datetime) else str(r["created_at"]),
            "event": f"Report '{r['original_filename']}' uploaded",
            "type": "report",
            "details": f"Status: {r['status'].capitalize()}"
        })
        
    # 3. Dynamic disease/diagnoses events
    for diag in diagnoses:
        # Resolve report date
        rep = next((r for r in reports if r["file_id"] == diag["report_id"]), None)
        if rep:
            timeline.append({
                "date": rep["created_at"].isoformat() if isinstance(rep["created_at"], datetime) else str(rep["created_at"]),
                "event": f"Diagnosis detected: {diag['name']}",
                "type": "diagnosis",
                "details": f"Extracted from report '{rep['original_filename']}'"
            })
            
    # Sort timeline by date descending
    timeline.sort(key=lambda x: x["date"], reverse=True)

    # Emergency info checks (only return sensitive contact info if full access is enabled)
    patient_info = {
        "uid": patient["uid"],
        "display_name": patient["display_name"],
        "photo_url": patient["photo_url"],
        "username": patient["username"],
        "public_profile_id": patient["public_profile_id"],
        "role": patient["role"],
        "email": patient["email"] if access_type == "full" else None,
        "phone_number": patient.get("phone_number") if access_type == "full" else None,
        "age": profile.get("age") if profile else None,
        "gender": profile.get("gender") if profile else None,
        "blood_group": profile.get("blood_group") if profile else None,
        "emergency_contact": profile.get("emergency_contact") if profile and access_type == "full" else None,
        "chronic_conditions": profile.get("chronic_conditions", []) if profile else [],
        "allergies": profile.get("allergies", []) if profile else [],
    }

    return {
        "patient": patient_info,
        "reports": formatted_reports,
        "medications": medications,
        "lab_results": lab_results,
        "diagnoses": diagnoses,
        "timeline": timeline,
        "ai_insights": ai_insights,
        "access_type": access_type
    }
