"""
Thread-safe Evidence Retrieval Service for Medication Safety.
Queries the indexed SQLite database (`medication_safety.db`) for:
  1. Canonical Drug-Drug Interactions (DDI)
  2. Drug-Food Dietary Guidance & Interactions (DFI)
  3. Chemical-Disease Associations & Clinical Evidence (CTD)
"""

import os
import json
import sqlite3
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Resolve path to SQLite database
BASE_DIR = Path(__file__).resolve().parents[3]
DB_PATH = BASE_DIR / "data" / "processed" / "medication_safety.db"

def get_db_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with Row factory enabled."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Medication safety database not found at {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def lookup_ddi(drug_a_norm: str, drug_b_norm: str) -> Optional[Dict[str, Any]]:
    """
    Looks up canonical drug pair in ddi_interactions.
    Returns matched dictionary or None.
    """
    if not drug_a_norm or not drug_b_norm or drug_a_norm == drug_b_norm:
        return None

    drug_min = min(drug_a_norm, drug_b_norm)
    drug_max = max(drug_a_norm, drug_b_norm)

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # 1. Exact match on canonical pair
        cur.execute(
            """
            SELECT drug1_orig, drug2_orig, mechanism, description
            FROM ddi_interactions
            WHERE drug_min = ? AND drug_max = ?
            LIMIT 1
            """,
            (drug_min, drug_max)
        )
        row = cur.fetchone()
        if row:
            return {
                "drug1_orig": row["drug1_orig"],
                "drug2_orig": row["drug2_orig"],
                "mechanism": row["mechanism"],
                "description": row["description"]
            }

        # 2. Substring fallback if entities are at least 4 characters
        if len(drug_min) >= 4 and len(drug_max) >= 4:
            cur.execute(
                """
                SELECT drug1_orig, drug2_orig, mechanism, description
                FROM ddi_interactions
                WHERE (drug_min LIKE ? AND drug_max LIKE ?)
                   OR (drug_min LIKE ? AND drug_max LIKE ?)
                LIMIT 1
                """,
                (f"%{drug_min}%", f"%{drug_max}%", f"%{drug_max}%", f"%{drug_min}%")
            )
            row = cur.fetchone()
            if row:
                return {
                    "drug1_orig": row["drug1_orig"],
                    "drug2_orig": row["drug2_orig"],
                    "mechanism": row["mechanism"],
                    "description": row["description"]
                }
        return None
    except Exception as exc:
        logger.error(f"[DDI Retrieval Error] Failed querying pair ({drug_min}, {drug_max}): {exc}")
        return None
    finally:
        conn.close()


def lookup_dfi(drug_norm: str) -> List[Dict[str, Any]]:
    """
    Looks up food interaction instructions for a drug in dfi_interactions.
    """
    if not drug_norm:
        return []

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # 1. Exact normalized match
        cur.execute(
            """
            SELECT drug_name, drug_normalized, categories, instruction, reference
            FROM dfi_interactions
            WHERE drug_normalized = ?
            """,
            (drug_norm,)
        )
        rows = cur.fetchall()

        # 2. Substring match if exact match returned nothing
        if not rows and len(drug_norm) >= 4:
            cur.execute(
                """
                SELECT drug_name, drug_normalized, categories, instruction, reference
                FROM dfi_interactions
                WHERE drug_normalized LIKE ?
                """,
                (f"%{drug_norm}%",)
            )
            rows = cur.fetchall()

        results = []
        for r in rows:
            try:
                cats = json.loads(r["categories"]) if r["categories"] else []
            except Exception:
                cats = []
            results.append({
                "drug_name": r["drug_name"],
                "drug_normalized": r["drug_normalized"],
                "categories": cats,
                "instruction": r["instruction"],
                "reference": r["reference"]
            })
        return results
    except Exception as exc:
        logger.error(f"[DFI Retrieval Error] Failed querying drug {drug_norm}: {exc}")
        return []
    finally:
        conn.close()


def lookup_ctd_disease(drug_norm: str, disease_norm: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Looks up chemical-disease evidence from CTD.
    Prioritizes direct evidence (therapeutic, marker/mechanism) over computational inferences.
    """
    if not drug_norm or not disease_norm:
        return []

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # 1. Exact pair match
        cur.execute(
            """
            SELECT chemical_name, chemical_id, disease_name, disease_id,
                   direct_evidence, inference_gene, inference_score, pubmed_ids
            FROM ctd_evidence
            WHERE chemical_normalized = ? AND disease_normalized = ?
            ORDER BY
                CASE
                    WHEN direct_evidence = 'therapeutic' THEN 1
                    WHEN direct_evidence = 'marker/mechanism' THEN 2
                    ELSE 3
                END,
                inference_score DESC
            LIMIT ?
            """,
            (drug_norm, disease_norm, limit)
        )
        rows = cur.fetchall()

        # 2. Substring matching if no exact records found
        if not rows and len(disease_norm) >= 4:
            cur.execute(
                """
                SELECT chemical_name, chemical_id, disease_name, disease_id,
                       direct_evidence, inference_gene, inference_score, pubmed_ids
                FROM ctd_evidence
                WHERE chemical_normalized = ? AND disease_normalized LIKE ?
                ORDER BY
                    CASE
                        WHEN direct_evidence = 'therapeutic' THEN 1
                        WHEN direct_evidence = 'marker/mechanism' THEN 2
                        ELSE 3
                    END,
                    inference_score DESC
                LIMIT ?
                """,
                (drug_norm, f"%{disease_norm}%", limit)
            )
            rows = cur.fetchall()

        # 3. Drug substring match if still empty
        if not rows and len(drug_norm) >= 4 and len(disease_norm) >= 4:
            cur.execute(
                """
                SELECT chemical_name, chemical_id, disease_name, disease_id,
                       direct_evidence, inference_gene, inference_score, pubmed_ids
                FROM ctd_evidence
                WHERE chemical_normalized LIKE ? AND disease_normalized LIKE ?
                ORDER BY
                    CASE
                        WHEN direct_evidence = 'therapeutic' THEN 1
                        WHEN direct_evidence = 'marker/mechanism' THEN 2
                        ELSE 3
                    END,
                    inference_score DESC
                LIMIT ?
                """,
                (f"%{drug_norm}%", f"%{disease_norm}%", limit)
            )
            rows = cur.fetchall()

        results = []
        for r in rows:
            results.append({
                "chemical_name": r["chemical_name"],
                "chemical_id": r["chemical_id"],
                "disease_name": r["disease_name"],
                "disease_id": r["disease_id"],
                "direct_evidence": r["direct_evidence"],
                "inference_gene": r["inference_gene"],
                "inference_score": r["inference_score"],
                "pubmed_ids": r["pubmed_ids"]
            })
        return results
    except Exception as exc:
        logger.error(f"[CTD Retrieval Error] Failed querying pair ({drug_norm}, {disease_norm}): {exc}")
        return []
    finally:
        conn.close()
