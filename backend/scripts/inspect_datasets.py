"""
MediTra AI — Dataset Inspection and Quality Assessment Script
Inspects:
  1. Drug-to-Food Interactions (JSON)
  2. Drug-Drug Interactions (CSV)
  3. Chemical-Disease Associations (CTD CSV)
Generates comprehensive report and statistics.
"""

import os
import json
import csv
import re
from collections import Counter
from typing import Dict, Any

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DFI_PATH = os.path.join(_REPO_ROOT, "data", "dataset", "Drug to Food interactions Dataset.json")
DDI_PATH = os.path.join(_REPO_ROOT, "data", "dataset", "db_drug_interactions.csv")
CTD_PATH = os.path.join(_REPO_ROOT, "data", "dataset", "CTD_chemicals_diseases.csv")
OUTPUT_REPORT_PATH = os.path.join(_REPO_ROOT, "backend", "data", "inspection_report.json")

def inspect_dfi() -> Dict[str, Any]:
    print("\n--- Inspecting Drug to Food Interactions Dataset ---")
    size_bytes = os.path.getsize(DFI_PATH)
    with open(DFI_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    total_records = len(data)
    unique_drugs = set()
    total_interactions = 0
    empty_interactions = 0
    missing_names = 0
    interaction_lengths = []
    sample_interactions = []

    # Common food categories regex
    food_categories = {
        "grapefruit": re.compile(r"\bgrapefruit\b", re.I),
        "dairy_calcium": re.compile(r"\b(dairy|milk|cheese|yogurt|calcium)\b", re.I),
        "alcohol": re.compile(r"\b(alcohol|ethanol|liquor|wine|beer)\b", re.I),
        "caffeine": re.compile(r"\b(caffeine|coffee|tea|energy drinks?)\b", re.I),
        "herbs_supplements": re.compile(r"\b(herbs?|supplements?|st\.? john'?s|ginkgo|garlic|ginseng)\b", re.I),
        "potassium_salt": re.compile(r"\b(potassium|salt substitutes?|bananas?)\b", re.I),
        "tyramine": re.compile(r"\b(tyramine|aged cheese|cured meats?)\b", re.I),
        "vitamin_k": re.compile(r"\b(vitamin k|leafy greens?|spinach|kale)\b", re.I),
        "high_fat": re.compile(r"\b(high[- ]fat|fatty meals?)\b", re.I),
        "food_general": re.compile(r"\b(with(out)? food|with meals?|empty stomach|take with)\b", re.I),
    }
    category_counts = Counter()

    for idx, item in enumerate(data):
        name = item.get("name")
        if not name:
            missing_names += 1
        else:
            unique_drugs.add(name.strip().lower())

        interactions = item.get("food_interactions", [])
        if not interactions:
            empty_interactions += 1
        else:
            for text in interactions:
                total_interactions += 1
                interaction_lengths.append(len(text))
                if len(sample_interactions) < 5:
                    sample_interactions.append({"drug": name, "text": text})
                for cat, pat in food_categories.items():
                    if pat.search(text):
                        category_counts[cat] += 1

    stats = {
        "dataset": "Drug to Food interactions Dataset.json",
        "file_size_bytes": size_bytes,
        "file_size_kb": round(size_bytes / 1024, 2),
        "total_records": total_records,
        "unique_drugs": len(unique_drugs),
        "missing_names": missing_names,
        "empty_interaction_records": empty_interactions,
        "total_interaction_statements": total_interactions,
        "avg_interactions_per_drug": round(total_interactions / max(total_records, 1), 2),
        "avg_statement_char_length": round(sum(interaction_lengths) / max(len(interaction_lengths), 1), 2) if interaction_lengths else 0,
        "common_food_topics": dict(category_counts.most_common(10)),
        "samples": sample_interactions,
    }
    print(json.dumps(stats, indent=2))
    return stats

def inspect_ddi() -> Dict[str, Any]:
    print("\n--- Inspecting Drug to Drug Interactions Dataset ---")
    size_bytes = os.path.getsize(DDI_PATH)
    
    total_rows = 0
    missing_drug1 = 0
    missing_drug2 = 0
    missing_desc = 0
    self_pairs = 0
    
    unique_drug1 = set()
    unique_drug2 = set()
    unique_drugs_all = set()
    
    exact_pairs = Counter()
    unordered_pairs = Counter()
    reversed_pairs_count = 0
    
    # Interaction pattern categorization (e.g. mechanism / severity markers)
    pattern_categories = {
        "increase_risk_adverse": re.compile(r"may increase the (risk|severity) of", re.I),
        "increase_level_concentration": re.compile(r"concentration of .* can be increased", re.I),
        "decrease_level_concentration": re.compile(r"concentration of .* can be decreased", re.I),
        "increase_activities": re.compile(r"may increase the .* activities", re.I),
        "decrease_activities": re.compile(r"may decrease the .* activities", re.I),
        "decrease_effectiveness": re.compile(r"may decrease the (efficacy|effectiveness)", re.I),
        "increase_serum_level": re.compile(r"serum concentration of .* can be increased", re.I),
        "decrease_metabolism": re.compile(r"metabolism of .* can be decreased", re.I),
        "increase_metabolism": re.compile(r"metabolism of .* can be increased", re.I),
        "increase_photosensitizing": re.compile(r"may increase the photosensitizing", re.I),
        "increase_hypotensive": re.compile(r"may increase the (hypotensive|antihypertensive)", re.I),
        "increase_qt_prolonging": re.compile(r"(QTc?-prolonging|cardiac)", re.I),
    }
    pattern_counts = Counter()
    sample_rows = []

    with open(DDI_PATH, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader)
        print("DDI Header:", header)
        
        for row in reader:
            if not row or len(row) < 3:
                continue
            total_rows += 1
            d1 = row[0].strip()
            d2 = row[1].strip()
            desc = row[2].strip()
            
            if not d1:
                missing_drug1 += 1
            if not d2:
                missing_drug2 += 1
            if not desc:
                missing_desc += 1
                
            d1_norm = d1.lower()
            d2_norm = d2.lower()
            
            unique_drug1.add(d1_norm)
            unique_drug2.add(d2_norm)
            unique_drugs_all.add(d1_norm)
            unique_drugs_all.add(d2_norm)
            
            if d1_norm == d2_norm:
                self_pairs += 1
                
            exact_pairs[(d1_norm, d2_norm)] += 1
            un_pair = tuple(sorted([d1_norm, d2_norm]))
            unordered_pairs[un_pair] += 1
            
            # Check if reversed already exists
            if (d2_norm, d1_norm) in exact_pairs and d1_norm != d2_norm:
                reversed_pairs_count += 1
                
            for cat, pat in pattern_categories.items():
                if pat.search(desc):
                    pattern_counts[cat] += 1
                    
            if len(sample_rows) < 5:
                sample_rows.append({"drug1": d1, "drug2": d2, "description": desc[:120]})

    duplicate_exact = sum(c - 1 for c in exact_pairs.values() if c > 1)
    duplicate_unordered = sum(c - 1 for c in unordered_pairs.values() if c > 1)

    stats = {
        "dataset": "db_drug_interactions.csv",
        "file_size_bytes": size_bytes,
        "file_size_mb": round(size_bytes / (1024 * 1024), 2),
        "columns": header,
        "total_rows": total_rows,
        "unique_drug1_count": len(unique_drug1),
        "unique_drug2_count": len(unique_drug2),
        "total_unique_drugs": len(unique_drugs_all),
        "total_unique_ordered_pairs": len(exact_pairs),
        "total_unique_unordered_pairs": len(unordered_pairs),
        "duplicate_exact_pairs": duplicate_exact,
        "duplicate_unordered_pairs": duplicate_unordered,
        "self_pairs": self_pairs,
        "missing_drug1": missing_drug1,
        "missing_drug2": missing_drug2,
        "missing_descriptions": missing_desc,
        "common_interaction_patterns": dict(pattern_counts.most_common(12)),
        "samples": sample_rows
    }
    print(json.dumps(stats, indent=2))
    return stats

def inspect_ctd() -> Dict[str, Any]:
    print("\n--- Inspecting CTD Chemicals-Diseases Dataset ---")
    size_bytes = os.path.getsize(CTD_PATH)
    
    total_rows = 0
    header_comments = []
    header_fields = []
    direct_evidence_counts = Counter()
    missing_direct_evidence = 0
    missing_chem_name = 0
    missing_disease_name = 0
    unique_chemicals = set()
    unique_diseases = set()
    direct_evidence_samples = []

    with open(CTD_PATH, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line_str = line.strip()
            if line_str.startswith("#"):
                header_comments.append(line_str)
                if "Fields:" in line_str:
                    continue
                if line_str.startswith("# ChemicalName,"):
                    header_fields = line_str.lstrip("# ").split(",")
                continue
            
            total_rows += 1
            # CSV parse
            parts = line_str.split(",")
            if len(parts) >= 6:
                chem_name = parts[0].strip()
                dis_name = parts[3].strip()
                direct_ev = parts[5].strip()
                
                if not chem_name:
                    missing_chem_name += 1
                else:
                    if len(unique_chemicals) < 500000:
                        unique_chemicals.add(chem_name.lower())
                        
                if not dis_name:
                    missing_disease_name += 1
                else:
                    if len(unique_diseases) < 500000:
                        unique_diseases.add(dis_name.lower())
                        
                if direct_ev:
                    direct_evidence_counts[direct_ev] += 1
                    if len(direct_evidence_samples) < 5:
                        direct_evidence_samples.append({
                            "chemical": chem_name,
                            "disease": dis_name,
                            "direct_evidence": direct_ev,
                            "raw_line": line_str[:120]
                        })
                else:
                    missing_direct_evidence += 1

    stats = {
        "dataset": "CTD_chemicals_diseases.csv",
        "file_size_bytes": size_bytes,
        "file_size_mb": round(size_bytes / (1024 * 1024), 2),
        "header_fields": header_fields,
        "total_data_rows": total_rows,
        "missing_chemical_name": missing_chem_name,
        "missing_disease_name": missing_disease_name,
        "direct_evidence_distribution": dict(direct_evidence_counts),
        "total_rows_with_direct_evidence": sum(direct_evidence_counts.values()),
        "rows_without_direct_evidence": missing_direct_evidence,
        "approx_unique_chemicals_sampled": len(unique_chemicals),
        "approx_unique_diseases_sampled": len(unique_diseases),
        "direct_evidence_samples": direct_evidence_samples
    }
    print(json.dumps(stats, indent=2))
    return stats

def main():
    os.makedirs(os.path.dirname(OUTPUT_REPORT_PATH), exist_ok=True)
    report = {
        "dfi": inspect_dfi(),
        "ddi": inspect_ddi(),
        "ctd": inspect_ctd()
    }
    with open(OUTPUT_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nInspection report saved successfully to: {OUTPUT_REPORT_PATH}")

if __name__ == "__main__":
    main()
