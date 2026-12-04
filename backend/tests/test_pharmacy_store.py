"""
Unit & Integration Tests for MediTra Clinical Pharmacy & Automated Dispensing Verification.
Tests:
  1. OTC auto-approval (AUTO_APPROVED without requiring prescription)
  2. Prescribed Rx auto-approval with active report provenance
  3. Unprescribed Rx auto-rejection (AUTO_REJECTED with patient-friendly clinical reason)
  4. Discontinued / Historical Rx auto-rejection
  5. Prospective interaction safety gate (Aspirin + Warfarin, Aspirin in AERD)
  6. Cross-tenant isolation (User B cannot approve using User A's prescription)
  7. Order persistence, totals calculation, and audit logging
"""

import pytest
from datetime import datetime, timezone
from app.services.pharmacy.dispensing_service import (
    dispensing_service,
    ApprovalStatus,
    EligibilityStatus,
)
from app.services.pharmacy.catalog_data import get_catalog_item
from app.database import connect_db, close_db
from app.database.collections import (
    reports_collection,
    medication_reconciliation_history_collection,
    pharmacy_catalog_collection,
    pharmacy_orders_collection,
    pharmacy_audit_logs_collection,
)


@pytest.fixture(autouse=True)
async def db_lifecycle():
    await connect_db()
    try:
        yield
    finally:
        await close_db()



@pytest.mark.anyio
async def test_otc_auto_approval():
    """Rule 1: OTC medication must be AUTO_APPROVED with no prescription required."""
    res = await dispensing_service.verify_item(
        owner_user_id="test_user_otc_01",
        patient_id="test_patient_otc_01",
        medication_id="paracetamol-500",
        quantity=2,
    )
    assert res["approval_status"] == ApprovalStatus.AUTO_APPROVED.value
    assert "does not require a doctor's prescription" in res["decision_reason"]
    assert res["requires_prescription"] is False
    assert res["item_subtotal_inr"] == 64.0  # 32 * 2
    assert res["matched_report"] is None


@pytest.mark.anyio
async def test_prescribed_rx_auto_approval_with_report_provenance():
    """Rule 2: Prescription medication present in user's active report -> AUTO_APPROVED with provenance."""
    user_id = "test_user_rx_approved_02"
    report_id = "rep_clin_test_metformin_99"

    # Seed an active processed report in MongoDB for this user
    await reports_collection().insert_one({
        "file_id": report_id,
        "uid": user_id,
        "status": "processed",
        "original_filename": "Endocrinology_Prescription_Nov2026.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {
            "medications": ["Metformin HCl 500mg"],
        },
        "standardized_entities": [
            {"name": "Metformin", "source_text": "Metformin HCl 500mg", "domain": "medicine"}
        ]
    })

    try:
        res = await dispensing_service.verify_item(
            owner_user_id=user_id,
            patient_id=user_id,
            medication_id="metformin-500",
            quantity=1,
        )
        assert res["approval_status"] == ApprovalStatus.AUTO_APPROVED.value
        assert "Active prescription verified" in res["decision_reason"]
        assert res["requires_prescription"] is True
        assert res["matched_report"] is not None
        assert res["matched_report"]["matched_report_id"] == report_id
        assert res["matched_report"]["reconciliation_status"] == "CURRENTLY_PRESCRIBED"
    finally:
        await reports_collection().delete_many({"uid": user_id})


@pytest.mark.anyio
async def test_unprescribed_rx_auto_rejection():
    """Rule 3: Prescription medication NOT present in patient's reports -> AUTO_REJECTED."""
    user_id = "test_user_no_rx_03"

    res = await dispensing_service.verify_item(
        owner_user_id=user_id,
        patient_id=user_id,
        medication_id="amoxicillin-500",
        quantity=1,
    )
    assert res["approval_status"] == ApprovalStatus.AUTO_REJECTED.value
    assert "No active prescription was found in your verified medical reports" in res["decision_reason"]
    assert res["requires_prescription"] is True
    assert res["matched_report"] is None


@pytest.mark.anyio
async def test_cross_tenant_isolation_fails_closed():
    """Tenant Isolation: User B cannot approve an Rx item using User A's prescription report."""
    user_a = "user_alpha_legit_prescribed"
    user_b = "user_beta_unauthorized_attacker"
    rep_a = "rep_alpha_atorvastatin_777"

    # Seed prescription ONLY for User A
    await reports_collection().insert_one({
        "file_id": rep_a,
        "uid": user_a,
        "status": "processed",
        "original_filename": "Cardiology_Panel_Alpha.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {"medications": ["Atorvastatin 20mg"]},
        "standardized_entities": [{"name": "Atorvastatin", "domain": "medicine"}]
    })

    try:
        # User A verifies Atorvastatin -> Approved
        res_a = await dispensing_service.verify_item(
            owner_user_id=user_a,
            patient_id=user_a,
            medication_id="atorvastatin-20",
        )
        assert res_a["approval_status"] == ApprovalStatus.AUTO_APPROVED.value

        # User B attempts to verify Atorvastatin -> Rejected (fail-closed tenant isolation)
        res_b = await dispensing_service.verify_item(
            owner_user_id=user_b,
            patient_id=user_b,
            medication_id="atorvastatin-20",
        )
        assert res_b["approval_status"] == ApprovalStatus.AUTO_REJECTED.value
        assert "No active prescription was found in your verified medical reports" in res_b["decision_reason"]
    finally:
        await reports_collection().delete_many({"uid": user_a})


@pytest.mark.anyio
async def test_prospective_safety_interaction_warning():
    """Rule 4: Prospective safety check flags high-alert interaction (e.g. Aspirin + Warfarin)."""
    user_id = "test_user_warfarin_patient"

    # Patient is actively prescribed Warfarin
    await reports_collection().insert_one({
        "file_id": "rep_warfarin_01",
        "uid": user_id,
        "status": "processed",
        "original_filename": "Anticoagulation_Record.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {"medications": ["Warfarin 5mg"]},
    })

    try:
        # Patient adds OTC Aspirin to cart -> Approved because OTC, but flags high alert interaction!
        res = await dispensing_service.verify_item(
            owner_user_id=user_id,
            patient_id=user_id,
            medication_id="aspirin-75-otc",
        )
        assert res["approval_status"] == ApprovalStatus.AUTO_APPROVED.value
        assert len(res["interaction_warnings"]) > 0
        assert res["requires_clinical_acknowledgment"] is True
        assert any("Warfarin" in w.get("description", "") or "hemorrhage" in w.get("description", "") for w in res["interaction_warnings"])
    finally:
        await reports_collection().delete_many({"uid": user_id})


@pytest.mark.anyio
async def test_create_order_persistence_and_audit():
    """Verify order creation with mixed OTC and Rx items, total calculation, and audit logging."""
    user_id = "test_user_order_checkout"

    order = await dispensing_service.create_order(
        owner_user_id=user_id,
        patient_id=user_id,
        items=[
            {"medication_id": "paracetamol-500", "quantity": 2},  # 32 * 2 = 64 (Approved)
            {"medication_id": "amoxicillin-500", "quantity": 1},  # Rejected (No Rx)
        ],
        delivery_address="42 Clinical Avenue, Bengaluru, Karnataka 560001",
        patient_notes="Deliver before 5 PM",
    )

    assert order["order_id"].startswith("MED-")
    assert order["status"] == "CONFIRMED"
    assert order["total_items"] == 2
    assert order["approved_items_count"] == 1
    assert order["rejected_items_count"] == 1
    assert order["total_amount_inr"] == 64.0
    assert order["delivery_address"] == "42 Clinical Avenue, Bengaluru, Karnataka 560001"

    # Verify MongoDB persistence
    persisted = await pharmacy_orders_collection().find_one({"order_id": order["order_id"]})
    assert persisted is not None
    assert persisted["owner_user_id"] == user_id

    # Verify audit log
    audit = await pharmacy_audit_logs_collection().find_one({"order_id": order["order_id"]})
    assert audit is not None
    assert audit["action"] == "PHARMACY_ORDER_PLACED"

    # Cleanup
    await pharmacy_orders_collection().delete_many({"owner_user_id": user_id})
    await pharmacy_audit_logs_collection().delete_many({"owner_user_id": user_id})


@pytest.mark.anyio
async def test_salt_level_rx_approval_and_ddi_on_indian_catalog_item():
    """Salt-level verification matches Amoxycillin spelling/salt to Augmentin & screens multi-salt DDIs."""
    user_id = "test_user_indian_salt_04"
    test_med_id = "in-med-test-augmentin-01"
    test_asa_id = "in-med-test-aspirin-02"

    await pharmacy_catalog_collection().update_one(
        {"medication_id": test_med_id},
        {"$set": {
            "medication_id": test_med_id,
            "brand_name": "Test Augmentin 625 Duo Tablet",
            "generic_name": "Amoxycillin (500mg) + Clavulanic Acid (125mg)",
            "active_ingredients": ["Amoxycillin (500mg)", "Clavulanic Acid (125mg)"],
            "normalized_salts": ["amoxicillin", "clavulanic acid"],
            "strength": "500mg + 125mg",
            "manufacturer": "Test GSK Pharma",
            "pack_size": "strip of 10 tablets",
            "price_inr": 223.42,
            "dosage_form": "blister_strip",
            "category": "Antibiotics",
            "package_theme_color": "#0f766e",
            "accent_color": "#14b8a6",
            "rxnorm_code": "723",
            "requires_prescription": True,
            "dosage_instructions": "Take after meals.",
            "storage_instructions": "Cool dry place.",
            "clinical_precautions": ["Complete full antibiotic course."],
            "images": [],
        }},
        upsert=True,
    )
    await pharmacy_catalog_collection().update_one(
        {"medication_id": test_asa_id},
        {"$set": {
            "medication_id": test_asa_id,
            "brand_name": "Test Ecosprin-Warfarin Check 75 Tablet",
            "generic_name": "Acetylsalicylic Acid (75mg)",
            "active_ingredients": ["Acetylsalicylic Acid (75mg)"],
            "normalized_salts": ["acetylsalicylic acid"],
            "strength": "75mg",
            "manufacturer": "Test USV",
            "pack_size": "strip of 14 tablets",
            "price_inr": 5.5,
            "dosage_form": "blister_strip",
            "category": "Cardiology",
            "package_theme_color": "#1e3a8a",
            "accent_color": "#3b82f6",
            "rxnorm_code": "1191",
            "requires_prescription": False,
            "dosage_instructions": "Once daily.",
            "storage_instructions": "Cool dry place.",
            "clinical_precautions": ["Bleeding caution."],
            "images": [],
        }},
        upsert=True,
    )

    await reports_collection().insert_one({
        "file_id": "rep_salt_amoxy_01",
        "uid": user_id,
        "status": "processed",
        "original_filename": "ENT_Rx_2026.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {"medications": ["Amoxycillin 500mg", "Warfarin 5mg"]},
    })

    try:
        res_aug = await dispensing_service.verify_item(
            owner_user_id=user_id,
            patient_id=user_id,
            medication_id=test_med_id,
            quantity=1,
        )
        assert res_aug["approval_status"] == ApprovalStatus.AUTO_APPROVED.value
        assert res_aug["matched_report"]["matched_report_id"] == "rep_salt_amoxy_01"
        assert "amoxicillin" in res_aug["normalized_salts"]
        assert len(res_aug["images"]) == 4

        res_asa = await dispensing_service.verify_item(
            owner_user_id=user_id,
            patient_id=user_id,
            medication_id=test_asa_id,
            quantity=1,
        )
        assert res_asa["approval_status"] == ApprovalStatus.AUTO_APPROVED.value
        assert res_asa["requires_clinical_acknowledgment"] is True
        assert any("Warfarin" in (w.get("description") or "") for w in res_asa["interaction_warnings"])
    finally:
        await reports_collection().delete_many({"uid": user_id})
        await pharmacy_catalog_collection().delete_many({"medication_id": {"$in": [test_med_id, test_asa_id]}})


@pytest.mark.anyio
async def test_reconciliation_reconciled_at_and_test_report_filtering():
    """Verifies latest reconciliation record is respected via reconciled_at and #test-* reports are ignored."""
    user_id = "test_user_reconcile_05"
    await reports_collection().insert_one({
        "file_id": "test-rpt-fixture-999",
        "uid": user_id,
        "is_test": True,
        "status": "processed",
        "original_filename": "#test-rpt-rx.pdf",
        "created_at": datetime.now(timezone.utc),
        "analysis_result": {"medications": ["Atorvastatin 40mg"]},
    })
    await medication_reconciliation_history_collection().insert_one({
        "reconciliation_id": "rec_latest_01",
        "owner_user_id": user_id,
        "reconciled_at": datetime.now(timezone.utc).isoformat(),
        "current_medications": [
            {"raw_name": "Metformin 500mg", "standardized_name": "metformin", "source_report_id": "rep_real_01"}
        ],
        "discontinued_medications": [
            {"raw_name": "Atorvastatin 20mg", "standardized_name": "atorvastatin", "source_report_id": "rep_old_00"}
        ],
    })

    try:
        res_met = await dispensing_service.verify_item(user_id, user_id, "metformin-500")
        assert res_met["approval_status"] == ApprovalStatus.AUTO_APPROVED.value

        # #test-rpt excluded & Atorvastatin discontinued -> AUTO_REJECTED
        res_ator = await dispensing_service.verify_item(user_id, user_id, "atorvastatin-20")
        assert res_ator["approval_status"] == ApprovalStatus.AUTO_REJECTED.value
    finally:
        await reports_collection().delete_many({"uid": user_id})
        await medication_reconciliation_history_collection().delete_many({"owner_user_id": user_id})


@pytest.mark.anyio
async def test_search_catalog_pagination_and_filters():
    """Search, OTC/Rx/Eligible filter, and pagination return bounded slices with deterministic metadata."""
    user_id = "test_user_search_06"
    temp_otc_id = "in-med-test-dolo-650"
    await pharmacy_catalog_collection().update_one(
        {"medication_id": temp_otc_id},
        {"$set": {
            "medication_id": temp_otc_id,
            "brand_name": "TestDoloXYZ 650 Tablet",
            "generic_name": "Paracetamol (650mg)",
            "active_ingredients": ["Paracetamol (650mg)"],
            "normalized_salts": ["acetaminophen"],
            "strength": "650mg",
            "manufacturer": "Micro Labs",
            "pack_size": "strip of 15 tablets",
            "price_inr": 30.76,
            "dosage_form": "blister_strip",
            "category": "Pain & Fever",
            "package_theme_color": "#b45309",
            "accent_color": "#f59e0b",
            "rxnorm_code": "161",
            "requires_prescription": False,
            "dosage_instructions": "Take after food.",
            "storage_instructions": "Cool dry place.",
            "clinical_precautions": ["Do not exceed 4g/day."],
            "images": [],
        }},
        upsert=True,
    )

    try:
        res = await dispensing_service.search_catalog(
            owner_user_id=user_id,
            q="TestDoloXYZ",
            filter_mode="otc",
            category="Pain & Fever",
            page=1,
            limit=5,
        )
        assert res["total"] >= 1
        assert res["page"] == 1
        assert res["limit"] == 5
        assert res["total_pages"] >= 1
        matched = [it for it in res["items"] if it["medication_id"] == temp_otc_id]
        assert len(matched) == 1
        assert matched[0]["eligibility_status"] == EligibilityStatus.ELIGIBLE_OTC.value
        assert len(matched[0]["images"]) == 4
    finally:
        await pharmacy_catalog_collection().delete_many({"medication_id": temp_otc_id})


@pytest.mark.anyio
async def test_search_catalog_brand_relevance_atorva_and_ecosprin():
    """Exact brand-name matches (Atorva Tablet, Ecosprin) rank ahead of generic salt matches on Page 1."""
    user_id = "test_user_brand_rank_07"
    res_atorva = await dispensing_service.search_catalog(
        owner_user_id=user_id,
        q="Atorva",
        filter_mode="all",
        page=1,
        limit=24,
    )
    assert res_atorva["total"] >= 1
    assert any(
        it["brand_name"] == "Atorva Tablet"
        and (it.get("manufacturer") or "") == "Zydus Cadila"
        and abs(float(it["price_inr"]) - 102.31) < 0.01
        for it in res_atorva["items"]
    )
    assert res_atorva["items"][0]["brand_name"].lower().startswith("atorva")

    res_ecosprin = await dispensing_service.search_catalog(
        owner_user_id=user_id,
        q="Ecosprin",
        filter_mode="all",
        page=1,
        limit=24,
    )
    assert res_ecosprin["total"] >= 1
    assert res_ecosprin["items"][0]["brand_name"].lower().startswith("ecosprin")


@pytest.mark.anyio
async def test_discontinued_medication_included_in_catalog_and_rejected_at_verify():
    """Discontinued medicines remain inspectable in catalog but are AUTO_REJECTED during verification."""
    user_id = "test_user_discontinued_08"
    disc_id = "in-med-test-discontinued-01"
    await pharmacy_catalog_collection().update_one(
        {"medication_id": disc_id},
        {"$set": {
            "medication_id": disc_id,
            "brand_name": "TestDiscontinuedBrand 500 Tablet",
            "generic_name": "Paracetamol (500mg)",
            "active_ingredients": ["Paracetamol (500mg)"],
            "normalized_salts": ["acetaminophen"],
            "strength": "500mg",
            "manufacturer": "Legacy Pharma",
            "pack_size": "strip of 10 tablets",
            "price_inr": 15.0,
            "dosage_form": "blister_strip",
            "category": "Pain & Fever",
            "package_theme_color": "#b45309",
            "accent_color": "#f59e0b",
            "rxnorm_code": "161",
            "requires_prescription": False,
            "is_discontinued": True,
            "dosage_instructions": "Take with water.",
            "storage_instructions": "Cool dry place.",
            "clinical_precautions": ["Discontinued formulation."],
            "images": [],
        }},
        upsert=True,
    )

    try:
        included = await dispensing_service.search_catalog(
            owner_user_id=user_id,
            q="TestDiscontinuedBrand",
            include_discontinued=True,
        )
        assert included["total"] >= 1
        assert included["items"][0]["is_discontinued"] is True

        excluded = await dispensing_service.search_catalog(
            owner_user_id=user_id,
            q="TestDiscontinuedBrand",
            include_discontinued=False,
        )
        assert excluded["total"] == 0

        ver = await dispensing_service.verify_item(user_id, user_id, disc_id, quantity=1)
        assert ver["is_discontinued"] is True
        assert ver["approval_status"] == ApprovalStatus.AUTO_REJECTED.value
        assert "marked discontinued in the Indian retail registry" in ver["decision_reason"]
    finally:
        await pharmacy_catalog_collection().delete_many({"medication_id": disc_id})
