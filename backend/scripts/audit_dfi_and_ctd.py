"""
MediTra AI — Independent Audit of DFI and CTD Retrieval Services.
Audits:
  Section 3: Drug-Food Interactions
    - Exact vs substring matching
    - Grapefruit, Dairy, Alcohol, Caffeine, Vitamin K
    - Duplicate precautions in dataset
    - Unlisted food handling
    - Evidence description preservation
  Section 4: CTD Drug-Disease Interpretation
    - Direct therapeutic vs marker/mechanism separation
    - Inferred associations (not presented as contraindications)
    - PubMed IDs preservation
    - Absence of association disclaimers
"""

import os
import sys
sys.path.insert(0, os.path.abspath("backend"))

import sqlite3
from app.services.medication_safety.dfi_service import check_drug_food_interaction
from app.services.medication_safety.drug_disease_service import check_drug_disease_evidence

DB_PATH = r"C:\Users\vishu\Downloads\mediTra\backend\data\processed\medication_safety.db"

def run_dfi_and_ctd_audit():
    print("=" * 70)
    print("STEP 3: DRUG-FOOD (DFI) AUDIT")
    print("=" * 70)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Total DFI rows and duplicates
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT drug_normalized) FROM dfi_interactions")
    total_dfi, unique_dfi_drugs = cur.fetchone()
    print(f"Total DFI records: {total_dfi} across {unique_dfi_drugs} unique drugs.")

    cur.execute("""
        SELECT drug_normalized, instruction, COUNT(*) as c
        FROM dfi_interactions
        GROUP BY drug_normalized, instruction
        HAVING c > 1
    """)
    dup_rows = cur.fetchall()
    print(f"Duplicate (drug, instruction) pairs in SQLite: {len(dup_rows)}")

    # Test key categories
    categories_to_test = [
        ("Atorvastatin", "grapefruit", "Grapefruit"),
        ("Warfarin", "spinach", "Vitamin K"),
        ("Aspirin", "alcohol", "Alcohol"),
        ("Ciprofloxacin", "milk", "Dairy / Calcium"),
        ("Ciprofloxacin", "coffee", "Caffeine"),
        ("Atorvastatin", "watermelon", "Unlisted Food (negative case)"),
        ("UnknownDrugXYZ", "grapefruit", "Unknown Drug")
    ]

    print("\nDFI Test Case Validations:")
    for drug, food, desc in categories_to_test:
        res = check_drug_food_interaction(drug, food)
        print(f"  [{desc:<25}] Drug: {drug}, Food: {food}")
        print(f"    - Detected:     {res.interaction_detected}")
        print(f"    - Match Status: {res.match_status}")
        print(f"    - Relevant Inst Count: {len(res.relevant_instructions)}")
        if res.relevant_instructions:
            print(f"    - Instruction:  {res.relevant_instructions[0].instruction[:80]}...")
        print(f"    - Uncertainty:  {res.uncertainty_note}")

    print("\n" + "=" * 70)
    print("STEP 4: CTD DRUG-DISEASE AUDIT")
    print("=" * 70)

    # Check CTD direct vs inferred counts
    cur.execute("SELECT direct_evidence, COUNT(*) FROM ctd_evidence GROUP BY direct_evidence")
    ctd_counts = cur.fetchall()
    print("CTD Evidence Table Distribution:")
    for ev_type, count in ctd_counts:
        print(f"  {str(ev_type):<25}: {count:>7} records")

    # Test CTD cases
    ctd_test_cases = [
        ("Metformin", "Diabetes Mellitus, Type 2", "Known Therapeutic Indication"),
        ("Metformin", "Acidosis, Lactic", "Known Marker / Mechanism / Adverse link"),
        ("Metformin", "Breast Neoplasms", "Inferred Gene-Network Association"),
        ("Metformin", "ImaginarySyndrome123", "No Documented Association")
    ]

    print("\nCTD Test Case Validations:")
    for drug, disease, desc in ctd_test_cases:
        res = check_drug_disease_evidence(drug, disease)
        print(f"  [{desc:<35}] Drug: {drug}, Disease: {disease}")
        print(f"    - Association Found: {res.association_found}")
        print(f"    - Therapeutic Indication: {res.is_therapeutic_indication}")
        print(f"    - Marker/Mechanism: {res.is_biomarker_or_mechanism}")
        print(f"    - Evidence Items:   {len(res.evidence_items)}")
        if res.evidence_items:
            item0 = res.evidence_items[0]
            print(f"    - Top Item Type:    {item0.evidence_type} (PubMed: {bool(item0.pubmed_ids)})")
        print(f"    - Interpretation:   {res.clinical_interpretation[:90]}...")
        print(f"    - Guidance:         {res.safety_guidance[:90]}...")

    conn.close()

if __name__ == "__main__":
    run_dfi_and_ctd_audit()
