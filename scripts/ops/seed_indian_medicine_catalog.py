"""
Idempotent MongoDB seeder for data/updated_indian_medicine_data.csv -> pharmacy_catalog.

Usage:
    .venv/Scripts/python.exe scripts/ops/seed_indian_medicine_catalog.py
    .venv/Scripts/python.exe scripts/ops/seed_indian_medicine_catalog.py --limit 1000 --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pymongo import ASCENDING, InsertOne, UpdateOne

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
DEFAULT_CSV_PATH = ROOT_DIR / "data" / "updated_indian_medicine_data.csv"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.connection import close_db, connect_db  # noqa: E402
from app.database.collections import pharmacy_catalog_collection  # noqa: E402
from app.database.indexes import create_indexes  # noqa: E402
from app.services.medication_safety.normalization import normalize_drug_name  # noqa: E402

# Canonical RxNorm identifiers for common clinical salts
RXNORM_MAP: Dict[str, str] = {
    "acetaminophen": "161",
    "acetylsalicylic acid": "1191",
    "amoxicillin": "723",
    "clavulanic acid": "48203",
    "azithromycin": "18631",
    "ciprofloxacin": "2551",
    "levofloxacin": "82122",
    "cefixime": "25033",
    "cefuroxime": "2193",
    "atorvastatin": "83367",
    "rosuvastatin": "301542",
    "simvastatin": "36567",
    "metformin": "6809",
    "glimepiride": "25789",
    "sitagliptin": "593411",
    "dapagliflozin": "1488564",
    "empagliflozin": "1545653",
    "amlodipine": "17767",
    "telmisartan": "73494",
    "losartan": "52175",
    "ramipril": "35296",
    "lisinopril": "29046",
    "metoprolol": "6918",
    "atenolol": "1202",
    "bisoprolol": "19484",
    "furosemide": "4603",
    "clopidogrel": "32968",
    "ticagrelor": "1116632",
    "warfarin": "11289",
    "apixaban": "1364430",
    "rivaroxaban": "1114195",
    "pantoprazole": "40790",
    "omeprazole": "7646",
    "rabeprazole": "114979",
    "esomeprazole": "283742",
    "cetirizine": "20610",
    "levocetirizine": "352272",
    "fexofenadine": "87636",
    "loratadine": "28889",
    "montelukast": "88249",
    "albuterol": "435",
    "salbutamol": "435",
    "levosalbutamol": "237159",
    "budesonide": "19831",
    "fluticasone": "41126",
    "levothyroxine": "10582",
    "ibuprofen": "5640",
    "diclofenac": "3355",
    "naproxen": "7258",
    "alprazolam": "596",
    "clonazepam": "2598",
    "escitalopram": "321988",
    "sertraline": "36437",
    "cholecalciferol": "2418",
    "ascorbic acid": "1151",
    "folic acid": "4511",
}

# Standard OTC basics (normalized lowercase names). A medicine is marked OTC ONLY when
# all active salts belong to this safe set AND the dosage form is non-parenteral.
OTC_SAFE_SALTS = {
    "acetaminophen",
    "paracetamol",
    "cetirizine",
    "fexofenadine",
    "loratadine",
    "oral rehydration salts",
    "ors",
    "sodium chloride",
    "dextrose",
    "potassium chloride",
    "sodium citrate",
    "cholecalciferol",
    "vitamin d3",
    "ergocalciferol",
    "ascorbic acid",
    "vitamin c",
    "folic acid",
    "calcium carbonate",
    "magaldrate",
    "simethicone",
    "dimethicone",
    "aluminium hydroxide",
    "aluminum hydroxide",
    "magnesium hydroxide",
    "sodium bicarbonate",
    "sodium alginate",
    "pantoprazole",
    "omeprazole",
    "famotidine",
    "ranitidine",
    "ibuprofen",
    "guaifenesin",
    "dextromethorphan",
    "menthol",
    "zinc sulfate",
    "zinc",
}

# Explicit Schedule H/H1/Rx therapeutic classes (never auto-marked OTC)
RX_FORCE_SALTS = {
    "amoxicillin",
    "clavulanic acid",
    "azithromycin",
    "ciprofloxacin",
    "levofloxacin",
    "ofloxacin",
    "cefixime",
    "cefuroxime",
    "cefpodoxime",
    "ceftriaxone",
    "doxycycline",
    "metronidazole",
    "clarithromycin",
    "atorvastatin",
    "rosuvastatin",
    "simvastatin",
    "pravastatin",
    "amlodipine",
    "telmisartan",
    "losartan",
    "olmesartan",
    "valsartan",
    "ramipril",
    "lisinopril",
    "enalapril",
    "metoprolol",
    "atenolol",
    "bisoprolol",
    "carvedilol",
    "nebivolol",
    "furosemide",
    "hydrochlorothiazide",
    "chlorthalidone",
    "spironolactone",
    "warfarin",
    "apixaban",
    "rivaroxaban",
    "dabigatran",
    "clopidogrel",
    "ticagrelor",
    "prasugrel",
    "acetylsalicylic acid",
    "metformin",
    "glimepiride",
    "gliclazide",
    "glipizide",
    "sitagliptin",
    "vildagliptin",
    "teneligliptin",
    "empagliflozin",
    "dapagliflozin",
    "canagliflozin",
    "pioglitazone",
    "levosalbutamol",
    "salbutamol",
    "albuterol",
    "montelukast",
    "budesonide",
    "fluticasone",
    "formoterol",
    "tiotropium",
    "alprazolam",
    "clonazepam",
    "diazepam",
    "lorazepam",
    "sertraline",
    "escitalopram",
    "fluoxetine",
    "pregabalin",
    "gabapentin",
    "prednisolone",
    "methylprednisolone",
    "dexamethasone",
    "deflazacort",
    "levothyroxine",
    "domperidone",
    "ondansetron",
    "tramadol",
    "diclofenac",
    "aceclofenac",
    "nimesulide",
    "etoricoxib",
}

CATEGORY_RULES: List[Tuple[str, set[str], Tuple[str, str]]] = [
    (
        "Antibiotics",
        {
            "amoxicillin",
            "clavulanic acid",
            "azithromycin",
            "ciprofloxacin",
            "levofloxacin",
            "ofloxacin",
            "cefixime",
            "cefuroxime",
            "cefpodoxime",
            "doxycycline",
            "metronidazole",
            "cephalexin",
            "clarithromycin",
        },
        ("#0f766e", "#14b8a6"),
    ),
    (
        "Cardiology",
        {
            "atorvastatin",
            "rosuvastatin",
            "simvastatin",
            "amlodipine",
            "telmisartan",
            "losartan",
            "ramipril",
            "lisinopril",
            "enalapril",
            "metoprolol",
            "atenolol",
            "bisoprolol",
            "carvedilol",
            "furosemide",
            "clopidogrel",
            "ticagrelor",
            "warfarin",
            "apixaban",
            "rivaroxaban",
            "acetylsalicylic acid",
        },
        ("#1e3a8a", "#3b82f6"),
    ),
    (
        "Diabetes Care",
        {
            "metformin",
            "glimepiride",
            "gliclazide",
            "sitagliptin",
            "vildagliptin",
            "teneligliptin",
            "empagliflozin",
            "dapagliflozin",
            "canagliflozin",
            "pioglitazone",
            "insulin",
        },
        ("#0369a1", "#0ea5e9"),
    ),
    (
        "Allergy & Respiratory",
        {
            "cetirizine",
            "levocetirizine",
            "fexofenadine",
            "loratadine",
            "montelukast",
            "levosalbutamol",
            "salbutamol",
            "albuterol",
            "budesonide",
            "fluticasone",
            "formoterol",
            "ambroxol",
            "guaifenesin",
            "dextromethorphan",
            "pheniramine",
            "hydroxyzine",
        },
        ("#4338ca", "#6366f1"),
    ),
    (
        "Gastric & Acid Relief",
        {
            "pantoprazole",
            "omeprazole",
            "rabeprazole",
            "esomeprazole",
            "lansoprazole",
            "ranitidine",
            "famotidine",
            "domperidone",
            "magaldrate",
            "simethicone",
            "aluminium hydroxide",
            "magnesium hydroxide",
            "sucralfate",
            "ondansetron",
        },
        ("#047857", "#10b981"),
    ),
    (
        "Pain & Fever",
        {
            "acetaminophen",
            "ibuprofen",
            "diclofenac",
            "aceclofenac",
            "naproxen",
            "etoricoxib",
            "nimesulide",
            "tramadol",
            "ketorolac",
        },
        ("#b45309", "#f59e0b"),
    ),
    (
        "Vitamins & Electrolytes",
        {
            "cholecalciferol",
            "vitamin d3",
            "ascorbic acid",
            "vitamin c",
            "folic acid",
            "calcium carbonate",
            "oral rehydration salts",
            "sodium chloride",
            "dextrose",
            "zinc sulfate",
            "methylcobalamin",
        },
        ("#0d9488", "#2dd4bf"),
    ),
    (
        "Neuro & Psychiatry",
        {
            "alprazolam",
            "clonazepam",
            "diazepam",
            "lorazepam",
            "sertraline",
            "escitalopram",
            "fluoxetine",
            "pregabalin",
            "gabapentin",
            "amitriptyline",
            "duloxetine",
            "venlafaxine",
        },
        ("#6d28d9", "#8b5cf6"),
    ),
]


def _clean_whitespace(val: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (val or "").strip())


def _parse_salts(row: Dict[str, str]) -> Tuple[str, List[str], List[str], str]:
    raw_salt_comp = _clean_whitespace(row.get("salt_composition"))
    if not raw_salt_comp:
        parts = [_clean_whitespace(row.get("short_composition1")), _clean_whitespace(row.get("short_composition2"))]
        raw_salt_comp = " + ".join([p for p in parts if p])

    tokens = [t.strip() for t in re.split(r"\s*\+\s*", raw_salt_comp) if t.strip()]
    active_ingredients: List[str] = []
    normalized_salts: List[str] = []
    strengths: List[str] = []

    for token in tokens:
        cleaned_token = _clean_whitespace(token)
        active_ingredients.append(cleaned_token)

        # Pull strength inside parentheses if present
        paren_matches = re.findall(r"\(([^)]+)\)", cleaned_token)
        if paren_matches:
            strengths.extend([_clean_whitespace(m) for m in paren_matches if _clean_whitespace(m)])

        base_salt = re.sub(r"\([^)]*\)", "", cleaned_token).strip()
        norm_salt = normalize_drug_name(base_salt) or base_salt.lower()
        norm_salt = _clean_whitespace(norm_salt)
        if norm_salt and norm_salt not in normalized_salts:
            normalized_salts.append(norm_salt)

    generic_name = " + ".join(active_ingredients) if active_ingredients else "Generic Formulation"
    strength_label = " + ".join(strengths) if strengths else "Standard Dose"
    return generic_name, active_ingredients, normalized_salts, strength_label


def _infer_dosage_form(pack_size: str, brand_name: str) -> str:
    combined = f"{pack_size} {brand_name}".lower()
    if any(k in combined for k in ("inhaler", "rotacap", "mdi", "respule", "nebul", "nasal spray")):
        return "inhaler"
    if any(k in combined for k in ("capsule", "softgel", "syrup", "suspension", "bottle", "drops", "solution", "liquid")):
        return "capsule_bottle"
    if any(k in combined for k in ("strip", "blister", "tablet dt", "tablet md", "tablet sr")):
        return "blister_strip"
    return "tablet_box"


def _infer_rx_requirement(normalized_salts: List[str], pack_size: str, brand_name: str) -> bool:
    if not normalized_salts:
        return True

    combined_form = f"{pack_size} {brand_name}".lower()
    if any(k in combined_form for k in ("injection", "infusion", "vial", "ampoule", "prefilled syringe")):
        return True

    # Any recognized Schedule H/H1 salt requires a prescription
    for salt in normalized_salts:
        if salt in RX_FORCE_SALTS:
            return True
        if not any(safe == salt or salt.startswith(f"{safe} ") for safe in OTC_SAFE_SALTS):
            return True
    return False


def _infer_category_and_palette(normalized_salts: List[str], requires_rx: bool) -> Tuple[str, str, str]:
    salt_set = set(normalized_salts)
    for category, keywords, (theme, accent) in CATEGORY_RULES:
        if salt_set & keywords:
            return category, theme, accent
    if requires_rx:
        return "Prescription Therapeutics", "#334155", "#0f766e"
    return "OTC & Wellness", "#0f766e", "#10b981"


def _parse_price(raw_price: Optional[str]) -> float:
    cleaned = re.sub(r"[^0-9.]", "", raw_price or "")
    if not cleaned:
        return 0.0
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return 0.0


def _dosage_instructions(dosage_form: str, brand_name: str, requires_rx: bool) -> str:
    prefix = "Use strictly as prescribed by your physician." if requires_rx else "Use as directed on pack or advised by clinician."
    if dosage_form == "inhaler":
        return f"{prefix} Prime inhaler before use and rinse mouth after corticosteroid doses."
    if dosage_form == "capsule_bottle":
        return f"{prefix} Measure liquid doses carefully or swallow capsules whole with water."
    return f"{prefix} Swallow {brand_name} whole with water after meals unless directed otherwise."


def transform_csv_row(row: Dict[str, str], now_iso: str) -> Optional[Dict[str, Any]]:
    is_discontinued = _clean_whitespace(row.get("Is_discontinued")).lower() in {"true", "1", "yes"}

    row_id = _clean_whitespace(row.get("id"))
    brand_name = _clean_whitespace(row.get("name"))
    if not row_id or not brand_name:
        return None

    generic_name, active_ingredients, normalized_salts, strength = _parse_salts(row)
    pack_size = _clean_whitespace(row.get("pack_size_label")) or "Standard Pack"
    manufacturer = _clean_whitespace(row.get("manufacturer_name")) or "Verified Indian Pharma"
    price_inr = _parse_price(row.get("price"))
    dosage_form = _infer_dosage_form(pack_size, brand_name)
    requires_rx = _infer_rx_requirement(normalized_salts, pack_size, brand_name)
    category, theme_color, accent_color = _infer_category_and_palette(normalized_salts, requires_rx)

    rxnorm_code = ""
    for salt in normalized_salts:
        if salt in RXNORM_MAP:
            rxnorm_code = RXNORM_MAP[salt]
            break

    medicine_desc = _clean_whitespace(row.get("medicine_desc"))
    raw_side_effects = _clean_whitespace(row.get("side_effects"))
    side_effects_list = [s.strip() for s in raw_side_effects.split(",") if s.strip()][:6]

    precautions: List[str] = []
    if requires_rx:
        precautions.append("Schedule H / Prescription verification required prior to clinical dispensing.")
    else:
        precautions.append("Standard OTC formulation; consult a clinician if symptoms persist beyond 72 hours.")
    if side_effects_list:
        precautions.append(f"Commonly reported effects: {', '.join(side_effects_list[:4])}.")
    if medicine_desc:
        first_sentence = medicine_desc.split(".")[0].strip()
        if first_sentence:
            precautions.append(f"{first_sentence}.")

    return {
        "medication_id": f"in-med-{row_id}",
        "csv_id": row_id,
        "brand_name": brand_name,
        "brand_name_normalized": brand_name.lower(),
        "generic_name": generic_name,
        "active_ingredients": active_ingredients,
        "normalized_salts": normalized_salts,
        "strength": strength,
        "manufacturer": manufacturer,
        "pack_size": pack_size,
        "price_inr": price_inr,
        "dosage_form": dosage_form,
        "category": category,
        "package_theme_color": theme_color,
        "accent_color": accent_color,
        "rxnorm_code": rxnorm_code,
        "requires_prescription": requires_rx,
        "is_discontinued": is_discontinued,
        "medicine_desc": medicine_desc[:600] if medicine_desc else "",
        "side_effects": side_effects_list,
        "dosage_instructions": _dosage_instructions(dosage_form, brand_name, requires_rx),
        "storage_instructions": "Store in a cool, dry place below 25°C away from direct sunlight and moisture.",
        "clinical_precautions": precautions[:3],
        "images": [],
        "source": "indian_medicine_dataset",
        "updated_at": now_iso,
    }


async def seed_catalog(
    csv_path: Path,
    batch_size: int = 5000,
    limit: Optional[int] = None,
    dry_run: bool = False,
    skip_indexes: bool = False,
    force_update: bool = False,
) -> Dict[str, Any]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset CSV not found at {csv_path}")

    now_iso = datetime.now(timezone.utc).isoformat()
    scanned = 0
    skipped_invalid = 0
    prepared = 0
    active_count = 0
    discontinued_count = 0
    otc_count = 0
    rx_count = 0
    upserted_count = 0
    modified_count = 0
    sample_docs: List[Dict[str, Any]] = []

    if not dry_run:
        os.chdir(str(BACKEND_DIR))
        await connect_db()

    try:
        coll = pharmacy_catalog_collection() if not dry_run else None
        if not dry_run and coll is not None:
            await coll.create_index([("medication_id", ASCENDING)], unique=True)

        async def _flush_chunk(chunk_docs: List[Dict[str, Any]]) -> Tuple[int, int]:
            if dry_run or coll is None or not chunk_docs:
                return 0, 0
            chunk_ids = [d["medication_id"] for d in chunk_docs]
            present: Dict[str, Any] = {}
            async for existing_doc in coll.find(
                {"medication_id": {"$in": chunk_ids}},
                {"medication_id": 1, "is_discontinued": 1, "_id": 0},
            ):
                mid = existing_doc.get("medication_id")
                if mid:
                    present[mid] = existing_doc.get("is_discontinued")

            ops: List[Any] = []
            for d in chunk_docs:
                mid = d["medication_id"]
                if mid not in present:
                    ops.append(InsertOne(d))
                elif force_update:
                    ops.append(UpdateOne({"medication_id": mid}, {"$set": d}, upsert=True))
                elif present[mid] is None or bool(present[mid]) != d["is_discontinued"]:
                    ops.append(
                        UpdateOne(
                            {"medication_id": mid},
                            {"$set": {"is_discontinued": d["is_discontinued"]}},
                        )
                    )
            if not ops:
                return 0, 0
            res = await coll.bulk_write(ops, ordered=False)
            return (
                res.inserted_count + res.upserted_count,
                res.modified_count + res.matched_count,
            )

        chunk_docs: List[Dict[str, Any]] = []

        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                scanned += 1
                doc = transform_csv_row(row, now_iso)
                if doc is None:
                    skipped_invalid += 1
                    continue

                prepared += 1
                if doc["is_discontinued"]:
                    discontinued_count += 1
                else:
                    active_count += 1
                if doc["requires_prescription"]:
                    rx_count += 1
                else:
                    otc_count += 1

                if len(sample_docs) < 5:
                    sample_docs.append(doc)

                if not dry_run and coll is not None:
                    chunk_docs.append(doc)
                    if len(chunk_docs) >= batch_size:
                        ins, mod = await _flush_chunk(chunk_docs)
                        upserted_count += ins
                        modified_count += mod
                        chunk_docs.clear()
                        print(f"[Seed] Checked {prepared} records (inserted={upserted_count}, scanned={scanned})...")

                if limit is not None and prepared >= limit:
                    break

        if not dry_run and coll is not None and chunk_docs:
            ins, mod = await _flush_chunk(chunk_docs)
            upserted_count += ins
            modified_count += mod
            chunk_docs.clear()

        total_in_db = None
        if not dry_run and coll is not None:
            if not skip_indexes:
                await create_indexes()
            total_in_db = await coll.count_documents({})

        summary = {
            "csv_path": str(csv_path),
            "dry_run": dry_run,
            "scanned_rows": scanned,
            "skipped_invalid": skipped_invalid,
            "total_prepared": prepared,
            "active_count": active_count,
            "discontinued_count": discontinued_count,
            "otc_count": otc_count,
            "rx_count": rx_count,
            "upserted_new": upserted_count,
            "matched_existing": modified_count,
            "total_in_db": total_in_db,
        }
        print(f"[Seed Complete] {summary}")
        if dry_run:
            for item in sample_docs[:3]:
                print(
                    f"  Sample: {item['medication_id']} | {item['brand_name']} | "
                    f"salts={item['normalized_salts']} | form={item['dosage_form']} | "
                    f"rx={item['requires_prescription']} | discontinued={item['is_discontinued']} | ₹{item['price_inr']}"
                )
        return summary
    finally:
        if not dry_run:
            await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Indian retail medicine catalog into MongoDB")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV_PATH, help="Path to updated_indian_medicine_data.csv")
    parser.add_argument("--batch-size", type=int, default=5000, help="MongoDB bulk_write batch size")
    parser.add_argument("--limit", type=int, default=None, help="Optional max rows to seed")
    parser.add_argument("--dry-run", action="store_true", help="Parse and classify without writing to MongoDB")
    parser.add_argument("--skip-indexes", action="store_true", help="Skip create_indexes() after seeding")
    parser.add_argument("--force-update", action="store_true", help="Force $set update on already-seeded rows")
    args = parser.parse_args()

    asyncio.run(
        seed_catalog(
            csv_path=args.csv,
            batch_size=args.batch_size,
            limit=args.limit,
            dry_run=args.dry_run,
            skip_indexes=args.skip_indexes,
            force_update=args.force_update,
        )
    )


if __name__ == "__main__":
    main()
