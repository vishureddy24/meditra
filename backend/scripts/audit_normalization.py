"""
MediTra AI — Independent Audit of Drug Normalization.
Tests:
  1. Brand and generic synonyms
  2. Drug salts (besylate, fumarate, citrate, etc.)
  3. Formulations (IR vs ER, XR, XL, SR)
  4. Strengths and dosages
  5. Combination medicines (Augmentin, Percocet, Vicodin, Bactrim, Sinemet)
  6. Ambiguous names and unknown/unresolvable medicines
"""

import os
import sys
sys.path.insert(0, os.path.abspath("backend"))

import sqlite3
from app.services.medication_safety.normalization import (
    normalize_drug_name,
    normalize_disease_name,
    get_entity_match_info
)

DB_PATH = r"C:\Users\vishu\Downloads\mediTra\backend\data\processed\medication_safety.db"

def run_normalization_audit():
    print("=" * 70)
    print("STEP 2: DRUG NORMALIZATION AUDIT")
    print("=" * 70)

    # Load canonical drugs from SQLite
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT drug_min FROM ddi_interactions UNION SELECT DISTINCT drug_max FROM ddi_interactions")
    known_canonical_drugs = set(r[0] for r in cur.fetchall())
    conn.close()
    print(f"Total known canonical drugs in DrugBank index: {len(known_canonical_drugs)}")

    test_cases = [
        # (Category, Raw Input, Expected Canonical, Note)
        ("Brand -> Generic", "Aspirin", "acetylsalicylic acid", "Direct brand/synonym"),
        ("Brand -> Generic", "Lipitor", "atorvastatin", "Common statin brand"),
        ("Brand -> Generic", "Plavix", "clopidogrel", "Antiplatelet brand"),
        ("Brand -> Generic", "Coumadin", "warfarin", "Anticoagulant brand"),
        
        ("Salts", "Amlodipine besylate", "amlodipine", "Besylate salt"),
        ("Salts", "Metoprolol succinate", "metoprolol", "Succinate salt"),
        ("Salts", "Metoprolol tartrate", "metoprolol", "Tartrate salt"),
        ("Salts", "Quetiapine fumarate", "quetiapine", "Fumarate salt"),
        ("Salts", "Sildenafil citrate", "sildenafil", "Citrate salt"),
        
        ("Dosage Stripping", "Metformin 500mg", "metformin", "Numeric mg"),
        ("Dosage Stripping", "Atorvastatin 20 mg oral tablet", "atorvastatin", "mg + oral tablet"),
        ("Dosage Stripping", "Levothyroxine 50 mcg", "levothyroxine", "mcg dosage"),
        ("Dosage Stripping", "Insulin 100 units/ml", "insulin", "units/ml"),

        ("Formulations", "Metoprolol ER", "metoprolol", "Extended release"),
        ("Formulations", "Wellbutrin XL", "bupropion", "XL formulation brand"),
        ("Formulations", "Adderall XR", "amphetamine/dextroamphetamine", "XR mixed salts"),

        ("Combinations", "Augmentin", "amoxicillin / clavulanate", "Amox + Clavulanic acid"),
        ("Combinations", "Percocet", "oxycodone / acetaminophen", "Oxycodone + APAP"),
        ("Combinations", "Vicodin", "hydrocodone / acetaminophen", "Hydrocodone + APAP"),
        ("Combinations", "Bactrim", "sulfamethoxazole / trimethoprim", "SMX + TMP"),
        ("Combinations", "Sinemet", "carbidopa / levodopa", "Carbidopa + Levodopa"),

        ("Ambiguous / Unknown", "Calcium", "ambiguous", "Could be carbonate, citrate, dietary"),
        ("Ambiguous / Unknown", "Vitamin D", "ambiguous", "D2 (ergocalciferol) vs D3 (cholecalciferol)"),
        ("Ambiguous / Unknown", "FakeDrugXYZ999", "unresolvable", "Completely unindexed drug entity")
    ]

    print("\nResults on Test Cases with Current Normalizer:")
    for cat, raw, expected, note in test_cases:
        res = normalize_drug_name(raw)
        in_db = res in known_canonical_drugs
        print(f"[{cat:<19}] '{raw}' -> '{res}' | In DB: {in_db} (Expected: {expected})")

    print("\nResults on EntityMatchInfo with Enhanced Normalizer:")
    for test in ['Augmentin', 'Percocet', 'Bactrim', 'Calcium', 'Vitamin D', 'FakeDrugXYZ999', 'Amlodipine besylate', 'Wellbutrin XL']:
        info = get_entity_match_info(test)
        print(f"'{test:<20}' -> status: {info.resolution_status:<11} | norm: '{info.normalized_name:<30}' | constituents: {info.constituents}")

if __name__ == "__main__":
    run_normalization_audit()
