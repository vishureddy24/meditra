"""
MediTra AI — Preprocessing and Index Building Script for Medication Safety
Processes:
  1. Drug-Drug Interactions (db_drug_interactions.csv)
  2. Drug-Food Interactions (Drug to Food interactions Dataset.json)
  3. Chemical-Disease Evidence (CTD_chemicals_diseases.csv)

Outputs:
  - backend/data/processed/ddi_processed.jsonl
  - backend/data/processed/dfi_processed.json
  - backend/data/processed/ctd_curated_evidence.jsonl
  - backend/data/processed/medication_safety.db (SQLite indexed store)
  - backend/data/processed/preprocessing_summary.json
"""

import os
import json
import csv
import re
import sqlite3
from typing import Dict, Any, List, Set, Tuple

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DIR = os.path.join(_REPO_ROOT, "data", "dataset")
PROCESSED_DIR = os.path.join(_REPO_ROOT, "backend", "data", "processed")
DB_PATH = os.path.join(PROCESSED_DIR, "medication_safety.db")

DDI_CSV = os.path.join(RAW_DIR, "db_drug_interactions.csv")
DFI_JSON = os.path.join(RAW_DIR, "Drug to Food interactions Dataset.json")
CTD_CSV = os.path.join(RAW_DIR, "CTD_chemicals_diseases.csv")

def normalize_text(text: str) -> str:
    """Standardizes string by trimming, lowercasing, and normalizing whitespace."""
    if not text:
        return ""
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text

def categorize_ddi_mechanism(desc: str) -> str:
    """Maps free-text DDI description to standardized clinical pharmacological mechanism."""
    desc_lower = desc.lower()
    if any(k in desc_lower for k in ["risk or severity of adverse effects", "risk or severity of bleeding", "risk or severity of qtc", "risk or severity of hypotension"]):
        return "increased_risk_adverse_effects"
    elif "concentration" in desc_lower and "can be increased" in desc_lower:
        return "increased_serum_concentration"
    elif "concentration" in desc_lower and "can be decreased" in desc_lower:
        return "decreased_serum_concentration"
    elif "metabolism" in desc_lower and "can be decreased" in desc_lower:
        return "decreased_metabolism"
    elif "metabolism" in desc_lower and "can be increased" in desc_lower:
        return "increased_metabolism"
    elif "may increase" in desc_lower and any(w in desc_lower for w in ["activities", "activity", "effects"]):
        return "increased_pharmacodynamic_activity"
    elif ("may decrease" in desc_lower and any(w in desc_lower for w in ["activities", "activity", "effects"])) or "efficacy" in desc_lower or "effectiveness" in desc_lower:
        return "decreased_efficacy_or_antagonism"
    else:
        return "other_interaction"

def extract_food_categories(text: str) -> List[str]:
    """Identifies specific food/substance categories in DFI text."""
    t_lower = text.lower()
    cats = []
    if "grapefruit" in t_lower:
        cats.append("grapefruit")
    if any(k in t_lower for k in ["dairy", "milk", "cheese", "yogurt", "calcium"]):
        cats.append("dairy_calcium")
    if any(k in t_lower for k in ["alcohol", "ethanol", "liquor", "wine", "beer"]):
        cats.append("alcohol")
    if any(k in t_lower for k in ["caffeine", "coffee", "tea", "energy drink"]):
        cats.append("caffeine")
    if any(k in t_lower for k in ["herb", "supplement", "st. john", "ginkgo", "garlic", "ginseng"]):
        cats.append("herbs_supplements")
    if any(k in t_lower for k in ["potassium", "salt substitute", "banana"]):
        cats.append("potassium_salt")
    if any(k in t_lower for k in ["tyramine", "aged cheese", "cured meat"]):
        cats.append("tyramine")
    if any(k in t_lower for k in ["vitamin k", "leafy green", "spinach", "kale"]):
        cats.append("vitamin_k")
    if any(k in t_lower for k in ["high-fat", "fatty meal", "high fat"]):
        cats.append("high_fat")
    if any(k in t_lower for k in ["with food", "without food", "with meals", "empty stomach", "take with"]):
        cats.append("food_general")
    if not cats:
        cats.append("general_dietary")
    return cats

def init_sqlite_db(conn: sqlite3.Connection):
    """Initializes tables and indices in SQLite."""
    cur = conn.cursor()
    # DDI Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ddi_interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug_min TEXT NOT NULL,
            drug_max TEXT NOT NULL,
            drug1_orig TEXT NOT NULL,
            drug2_orig TEXT NOT NULL,
            mechanism TEXT NOT NULL,
            description TEXT NOT NULL
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ddi_pair ON ddi_interactions(drug_min, drug_max)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ddi_d1 ON ddi_interactions(drug_min)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ddi_d2 ON ddi_interactions(drug_max)")

    # DFI Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS dfi_interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drug_name TEXT NOT NULL,
            drug_normalized TEXT NOT NULL,
            categories TEXT NOT NULL,
            instruction TEXT NOT NULL,
            reference TEXT
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_dfi_drug ON dfi_interactions(drug_normalized)")

    # CTD Evidence Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ctd_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chemical_name TEXT NOT NULL,
            chemical_normalized TEXT NOT NULL,
            chemical_id TEXT,
            disease_name TEXT NOT NULL,
            disease_normalized TEXT NOT NULL,
            disease_id TEXT,
            direct_evidence TEXT,
            inference_gene TEXT,
            inference_score REAL,
            pubmed_ids TEXT
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ctd_chem ON ctd_evidence(chemical_normalized)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ctd_dis ON ctd_evidence(disease_normalized)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ctd_pair ON ctd_evidence(chemical_normalized, disease_normalized)")
    conn.commit()

def process_ddi(conn: sqlite3.Connection) -> Dict[str, Any]:
    print("[1/3] Processing Drug-Drug Interactions...")
    output_jsonl = os.path.join(PROCESSED_DIR, "ddi_processed.jsonl")
    cur = conn.cursor()
    cur.execute("DELETE FROM ddi_interactions")

    rows_read = 0
    unique_canonical_pairs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    mechanism_counts: Dict[str, int] = {}

    with open(DDI_CSV, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            if not row or len(row) < 3:
                continue
            rows_read += 1
            d1_orig, d2_orig, desc = row[0].strip(), row[1].strip(), row[2].strip()
            d1_norm, d2_norm = normalize_text(d1_orig), normalize_text(d2_orig)
            if not d1_norm or not d2_norm or d1_norm == d2_norm:
                continue

            drug_min = min(d1_norm, d2_norm)
            drug_max = max(d1_norm, d2_norm)
            pair_key = (drug_min, drug_max)

            mech = categorize_ddi_mechanism(desc)
            mechanism_counts[mech] = mechanism_counts.get(mech, 0) + 1

            # Store in unique canonical dictionary
            if pair_key not in unique_canonical_pairs:
                unique_canonical_pairs[pair_key] = {
                    "drug_min": drug_min,
                    "drug_max": drug_max,
                    "drug1_orig": d1_orig,
                    "drug2_orig": d2_orig,
                    "mechanism": mech,
                    "description": desc,
                    "other_descriptions": []
                }
            else:
                # Store secondary description if distinct
                existing = unique_canonical_pairs[pair_key]
                if desc != existing["description"] and desc not in existing["other_descriptions"]:
                    existing["other_descriptions"].append(desc)

    print(f"  Read {rows_read} raw rows. Unique canonical pairs: {len(unique_canonical_pairs)}")

    # Bulk insert into SQLite & write JSONL
    db_records = []
    with open(output_jsonl, "w", encoding="utf-8") as out_f:
        for p_key, record in unique_canonical_pairs.items():
            out_f.write(json.dumps(record) + "\n")
            db_records.append((
                record["drug_min"],
                record["drug_max"],
                record["drug1_orig"],
                record["drug2_orig"],
                record["mechanism"],
                record["description"]
            ))

    cur.executemany("""
        INSERT INTO ddi_interactions (drug_min, drug_max, drug1_orig, drug2_orig, mechanism, description)
        VALUES (?, ?, ?, ?, ?, ?)
    """, db_records)
    conn.commit()
    print(f"  Inserted {len(db_records)} canonical DDI pairs into SQLite.")

    return {
        "raw_rows": rows_read,
        "canonical_pairs": len(unique_canonical_pairs),
        "mechanism_distribution": mechanism_counts,
        "jsonl_path": output_jsonl
    }

def process_dfi(conn: sqlite3.Connection) -> Dict[str, Any]:
    print("[2/3] Processing Drug-Food Interactions...")
    output_json = os.path.join(PROCESSED_DIR, "dfi_processed.json")
    cur = conn.cursor()
    cur.execute("DELETE FROM dfi_interactions")

    with open(DFI_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    processed_drugs = []
    db_records = []
    total_instructions = 0
    cat_counts: Dict[str, int] = {}

    for item in data:
        name = item.get("name", "").strip()
        ref = item.get("reference", "").strip()
        instructions = item.get("food_interactions", [])
        name_norm = normalize_text(name)

        drug_entry = {
            "drug_name": name,
            "drug_normalized": name_norm,
            "reference": ref,
            "instructions": []
        }

        for inst in instructions:
            inst_clean = inst.strip()
            if not inst_clean:
                continue
            total_instructions += 1
            cats = extract_food_categories(inst_clean)
            for c in cats:
                cat_counts[c] = cat_counts.get(c, 0) + 1

            drug_entry["instructions"].append({
                "instruction": inst_clean,
                "categories": cats
            })

            db_records.append((
                name,
                name_norm,
                json.dumps(cats),
                inst_clean,
                ref
            ))

        processed_drugs.append(drug_entry)

    with open(output_json, "w", encoding="utf-8") as out_f:
        json.dump(processed_drugs, out_f, indent=2)

    cur.executemany("""
        INSERT INTO dfi_interactions (drug_name, drug_normalized, categories, instruction, reference)
        VALUES (?, ?, ?, ?, ?)
    """, db_records)
    conn.commit()
    print(f"  Inserted {len(db_records)} DFI instruction records for {len(processed_drugs)} drugs into SQLite.")

    return {
        "total_drugs": len(processed_drugs),
        "total_instructions": total_instructions,
        "category_counts": cat_counts,
        "json_path": output_json
    }

def process_ctd(conn: sqlite3.Connection) -> Dict[str, Any]:
    print("[3/3] Processing CTD Chemical-Disease Evidence...")
    output_jsonl = os.path.join(PROCESSED_DIR, "ctd_curated_evidence.jsonl")
    cur = conn.cursor()
    cur.execute("DELETE FROM ctd_evidence")

    total_rows = 0
    curated_rows = 0
    inferred_high_conf = 0
    db_records = []

    with open(CTD_CSV, "r", encoding="utf-8", errors="replace") as f:
        # Skip header lines starting with #
        lines = (line for line in f if not line.startswith("#"))
        reader = csv.reader(lines)

        with open(output_jsonl, "w", encoding="utf-8") as out_f:
            for row in reader:
                total_rows += 1
                if len(row) < 6:
                    continue

                chem_name = row[0].strip()
                chem_id = row[1].strip() if len(row) > 1 else ""
                dis_name = row[3].strip() if len(row) > 3 else ""
                dis_id = row[4].strip() if len(row) > 4 else ""
                direct_ev = row[5].strip() if len(row) > 5 else ""
                inf_gene = row[6].strip() if len(row) > 6 else ""
                inf_score_str = row[7].strip() if len(row) > 7 else ""
                pubmed_ids = row[9].strip() if len(row) > 9 else ""

                if not chem_name or not dis_name:
                    continue

                inf_score = 0.0
                if inf_score_str:
                    try:
                        inf_score = float(inf_score_str)
                    except ValueError:
                        inf_score = 0.0

                # Select:
                # 1. All records with DirectEvidence ('therapeutic' or 'marker/mechanism')
                # 2. Or high-confidence inferred associations (inf_score >= 60.0)
                is_direct = direct_ev in ("therapeutic", "marker/mechanism")
                is_high_conf = inf_score >= 60.0

                if is_direct or is_high_conf:
                    if is_direct:
                        curated_rows += 1
                    else:
                        inferred_high_conf += 1

                    chem_norm = normalize_text(chem_name)
                    dis_norm = normalize_text(dis_name)

                    entry = {
                        "chemical_name": chem_name,
                        "chemical_normalized": chem_norm,
                        "chemical_id": chem_id,
                        "disease_name": dis_name,
                        "disease_normalized": dis_norm,
                        "disease_id": dis_id,
                        "direct_evidence": direct_ev if direct_ev else "inferred_high_confidence",
                        "inference_gene": inf_gene,
                        "inference_score": inf_score,
                        "pubmed_ids": pubmed_ids
                    }
                    out_f.write(json.dumps(entry) + "\n")
                    db_records.append((
                        chem_name,
                        chem_norm,
                        chem_id,
                        dis_name,
                        dis_norm,
                        dis_id,
                        entry["direct_evidence"],
                        inf_gene,
                        inf_score,
                        pubmed_ids
                    ))

                # Batch insert to avoid huge memory holding
                if len(db_records) >= 50000:
                    cur.executemany("""
                        INSERT INTO ctd_evidence (
                            chemical_name, chemical_normalized, chemical_id,
                            disease_name, disease_normalized, disease_id,
                            direct_evidence, inference_gene, inference_score, pubmed_ids
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, db_records)
                    conn.commit()
                    db_records = []

    if db_records:
        cur.executemany("""
            INSERT INTO ctd_evidence (
                chemical_name, chemical_normalized, chemical_id,
                disease_name, disease_normalized, disease_id,
                direct_evidence, inference_gene, inference_score, pubmed_ids
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, db_records)
        conn.commit()

    print(f"  Processed {total_rows} total rows.")
    print(f"  Retained {curated_rows} direct evidence records and {inferred_high_conf} high-confidence inferred records.")

    return {
        "total_rows_scanned": total_rows,
        "curated_direct_evidence_rows": curated_rows,
        "inferred_high_confidence_rows": inferred_high_conf,
        "total_indexed_records": curated_rows + inferred_high_conf,
        "jsonl_path": output_jsonl
    }

def main():
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_sqlite_db(conn)

    ddi_res = process_ddi(conn)
    dfi_res = process_dfi(conn)
    ctd_res = process_ctd(conn)
    conn.close()

    summary = {
        "database_path": DB_PATH,
        "ddi": ddi_res,
        "dfi": dfi_res,
        "ctd": ctd_res
    }

    summary_path = os.path.join(PROCESSED_DIR, "preprocessing_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\nPreprocessing completed successfully. Summary saved to: {summary_path}")

if __name__ == "__main__":
    main()
