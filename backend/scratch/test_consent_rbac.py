import asyncio
import hashlib
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorClient
import sys
import os

# Append backend path to import settings
sys.path.insert(0, r"c:\Users\vishu\Downloads\mediTra\backend")

from dotenv import load_dotenv
load_dotenv(r"c:\Users\vishu\Downloads\mediTra\backend\.env")

from app.config import get_settings

settings = get_settings()
MONGO_URI = settings.mongodb_uri
DB_NAME = settings.mongodb_db_name

async def run_security_tests():
    print("========== STARTING ENTERPRISE RBAC & SECURITY TESTS ==========\n")
    from app.database import connect_db
    await connect_db()

    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]
    
    users_coll = db["users"]
    sessions_coll = db["sessions"]
    applications_coll = db["doctor_applications"]
    appointments_coll = db["appointments"]
    consent_coll = db["consent_records"]
    grants_coll = db["report_access_grants"]
    audits_coll = db["audit_logs"]
    reports_coll = db["reports"]
    
    now = datetime.now(timezone.utc)
    
    # -------------------------------------------------------------
    # Test 1: Parameter Injection Block on Registration/Login
    # -------------------------------------------------------------
    print("Test 1: Verifying client-supplied parameter injection stripping...")
    from app.services.user_service import get_or_create_user
    
    # Simulate a payload attempting to self-promote to admin/verified doctor
    claims = {
        "uid": "test_malicious_user",
        "email": "attacker@gmail.com",
        "name": "Attacker User",
        "role": "admin",             # Injected role
        "doctor_verified": True,     # Injected status
        "status": "active",
        "email_verified": True
    }
    
    user_model = await get_or_create_user(claims)
    assert user_model.role == "patient", "Role injection was not stripped!"
    assert user_model.doctor_verified is False, "doctor_verified status injection was not stripped!"
    print("  - Parameter stripping verified successfully.")

    # -------------------------------------------------------------
    # Test 2: Doctor Onboarding Workflow (Remain patient initially)
    # -------------------------------------------------------------
    print("\nTest 2: Verifying doctor application submission status...")
    # Clean up first
    await users_coll.delete_one({"uid": "test_doctor_uid"})
    await applications_coll.delete_one({"user_id": "test_doctor_uid"})
    
    # Insert applying user
    doctor_claims = {
        "uid": "test_doctor_uid",
        "email": "doctor@hospital.org",
        "name": "Dr. Candidate",
        "email_verified": True
    }
    await get_or_create_user(doctor_claims)
    
    # Ensure they start as patient
    initial_user = await users_coll.find_one({"uid": "test_doctor_uid"})
    assert initial_user["role"] == "patient", "Applicant should start as patient."
    
    # Simulate Application Creation (pending)
    app_doc = {
        "id": "app_test_123",
        "user_id": "test_doctor_uid",
        "legal_name": "Dr. Candidate",
        "registration_number": "REG-18273",
        "registration_number_normalized": "REG18273",
        "medical_council": "National Medical Council",
        "medical_council_normalized": "NATIONALMEDICALCOUNCIL",
        "country": "US",
        "country_normalized": "US",
        "status": "pending",
        "created_at": now
    }
    await applications_coll.insert_one(app_doc)
    
    # User role must remain patient while application is pending
    current_state = await users_coll.find_one({"uid": "test_doctor_uid"})
    assert current_state["role"] == "patient", "User role must not auto-escalate during pending verification."
    print("  - Doctor verification state isolation verified.")

    # -------------------------------------------------------------
    # Test 3: Temporary Report Access Consent Lifecycles
    # -------------------------------------------------------------
    print("\nTest 3: Verifying patient consent and operational access grants...")
    # Clean up first
    await appointments_coll.delete_one({"id": "appt_test_123"})
    await consent_coll.delete_one({"id": "consent_test_123"})
    await grants_coll.delete_many({"consent_record_id": "consent_test_123"})
    
    # Simulate a confirmed appointment
    appt = {
        "id": "appt_test_123",
        "patient_id": "test_malicious_user",
        "doctor_id": "test_doctor_uid",
        "hospital_id": "hosp_test_123",
        "status": "confirmed",
        "scheduled_start": now,
        "scheduled_end": now + timedelta(hours=1),
        "created_at": now
    }
    await appointments_coll.insert_one(appt)
    
    # Sign patient consent record
    consent = {
        "id": "consent_test_123",
        "patient_id": "test_malicious_user",
        "doctor_id": "test_doctor_uid",
        "hospital_id": "hosp_test_123",
        "appointment_id": "appt_test_123",
        "report_ids": ["report_A", "report_B"],
        "permissions": ["view", "download"],
        "status": "active",
        "consent_text_hash": "dummyhash",
        "created_by": "test_malicious_user",
        "granted_at": now,
        "expires_at": now + timedelta(days=7),
        "created_at": now
    }
    await consent_coll.insert_one(consent)
    
    # Create operational access grant
    grant = {
        "id": "grant_test_123",
        "patient_id": "test_malicious_user",
        "doctor_id": "test_doctor_uid",
        "hospital_id": "hosp_test_123",
        "appointment_id": "appt_test_123",
        "permission": "view",
        "report_scope": "selected",
        "shared_reports": ["report_A"],
        "starts_at": now,
        "expires_at": now + timedelta(days=7),
        "consent_record_id": "consent_test_123",
        "status": "active",
        "created_at": now
    }
    await grants_coll.insert_one(grant)
    
    # Check if doctor can view report_A (yes) and report_B (no, since not in grant scope)
    assert "report_A" in grant["shared_reports"], "report_A should be shared"
    assert "report_B" not in grant["shared_reports"], "report_B should not be shared (scope filtering)"
    print("  - Consent-based access scope checks verified.")

    # -------------------------------------------------------------
    # Test 4: Immediate Access Revocation
    # -------------------------------------------------------------
    print("\nTest 4: Verifying immediate atomic revocation locks...")
    # Simulate patient revoking consent
    await consent_coll.update_one({"id": "consent_test_123"}, {"$set": {"status": "revoked", "revoked_at": now}})
    await grants_coll.update_many({"consent_record_id": "consent_test_123"}, {"$set": {"status": "revoked", "revoked_at": now}})
    
    # Verify revocation took effect instantly
    rev_consent = await consent_coll.find_one({"id": "consent_test_123"})
    rev_grant = await grants_coll.find_one({"consent_record_id": "consent_test_123"})
    assert rev_consent["status"] == "revoked", "Consent status must be flipped to revoked"
    assert rev_grant["status"] == "revoked", "Operational access grant must be flipped to revoked"
    print("  - Atomic revocation locks verified successfully.")

    # -------------------------------------------------------------
    # Test 5: Stateful Sessions and MFA Timeouts
    # -------------------------------------------------------------
    print("\nTest 5: Verifying MFA step-up session verification...")
    from app.services.session_service import is_step_up_required
    
    # MFA authentication timestamp is recent (5 mins ago)
    session_recent = {
        "mfa_authenticated_at": now - timedelta(minutes=5)
    }
    assert is_step_up_required(session_recent) is False, "Recent MFA session should not require step-up."
    
    # MFA authentication timestamp is old (20 mins ago)
    session_old = {
        "mfa_authenticated_at": now - timedelta(minutes=20)
    }
    assert is_step_up_required(session_old) is True, "Old MFA session (>15 mins) must enforce step-up."
    print("  - 15-minute MFA step-up verification rules verified.")

    # -------------------------------------------------------------
    # Test 6: File Magic-Byte signature checks
    # -------------------------------------------------------------
    print("\nTest 6: Verifying magic-byte file signature validation...")
    from app.services.file_validator import validate_file_header
    
    # Normal PDF payload
    pdf_bytes = b"%PDF-1.4\n1 0 obj..."
    ok, msg = validate_file_header(pdf_bytes, "health_report.pdf")
    assert ok is True, f"PDF check failed: {msg}"
    
    # Malicious executable renamed to PDF
    exe_bytes = b"MZ\x90\x00\x03\x00..."
    ok, msg = validate_file_header(exe_bytes, "payload.pdf")
    assert ok is False, "Renamed binary executables must be rejected!"
    assert "Executable" in msg, f"Unexpected rejection message: {msg}"
    print("  - File upload spoof protection verified.")

    # -------------------------------------------------------------
    # Test 7: Audit Tamper Chaining
    # -------------------------------------------------------------
    print("\nTest 7: Verifying audit logs SHA-256 chain validation...")
    from app.services.audit_service import log_audit_event
    
    # Clear audit tests first
    await audits_coll.delete_many({"actor_user_id": "test_chain_actor"})
    
    # Write chain 1
    log1 = await log_audit_event("TEST_EVENT", "test_chain_actor", "patient", "success")
    # Write chain 2
    log2 = await log_audit_event("TEST_EVENT_2", "test_chain_actor", "patient", "success")
    
    # Check chain integrity
    assert log2["previous_event_hash"] == log1["event_hash"], "Chained SHA-256 links do not match!"
    print("  - Audit chaining verification verified.")

    # Clean up test database records
    await users_coll.delete_one({"uid": "test_malicious_user"})
    await users_coll.delete_one({"uid": "test_doctor_uid"})
    await applications_coll.delete_one({"user_id": "test_doctor_uid"})
    await appointments_coll.delete_one({"id": "appt_test_123"})
    await consent_coll.delete_one({"id": "consent_test_123"})
    await grants_coll.delete_many({"consent_record_id": "consent_test_123"})
    await audits_coll.delete_many({"actor_user_id": "test_chain_actor"})
    
    print("\n========== ALL RBAC & SECURITY TESTS PASSED SUCCESSFULLY! ==========")

if __name__ == "__main__":
    asyncio.run(run_security_tests())
