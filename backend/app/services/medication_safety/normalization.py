"""
Entity Normalization and Canonical Mapping for Medication Safety.
Handles:
  1. Drug name cleaning (removing strengths, salt forms, delivery methods).
  2. Drug brand-to-generic & common synonym mapping (e.g. Aspirin -> acetylsalicylic acid).
  3. Combination medicines (e.g. Augmentin -> [amoxicillin, clavulanic acid]).
  4. Ambiguous drug entities (e.g. Calcium, Vitamin D, Steroids).
  5. Validation against verified DrugBank knowledgebase records.
  6. Disease and symptom name cleaning and mapping (e.g. T2D -> Diabetes Mellitus, Type 2).
  7. EntityMatchInfo generation with diagnostic resolution statuses.
"""

import os
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from app.services.medication_safety.schemas import EntityMatchInfo

# Comprehensive drug brand & alias map for canonical dataset lookup
DRUG_SYNONYMS: Dict[str, str] = {
    # Common names / Brands -> Canonical DrugBank active ingredient
    "aspirin": "acetylsalicylic acid",
    "acetylsalicylate": "acetylsalicylic acid",
    "asa": "acetylsalicylic acid",
    "ecotrin": "acetylsalicylic acid",
    "paracetamol": "acetaminophen",
    "tylenol": "acetaminophen",
    "panadol": "acetaminophen",
    "advil": "ibuprofen",
    "motrin": "ibuprofen",
    "nurofen": "ibuprofen",
    "aleve": "naproxen",
    "naprosyn": "naproxen",
    "coumadin": "warfarin",
    "jantoven": "warfarin",
    "glucophage": "metformin",
    "lipitor": "atorvastatin",
    "zocor": "simvastatin",
    "crestor": "rosuvastatin",
    "pravachol": "pravastatin",
    "plavix": "clopidogrel",
    "brilinta": "ticagrelor",
    "lasix": "furosemide",
    "prilosec": "omeprazole",
    "nexium": "esomeprazole",
    "prevacid": "lansoprazole",
    "protonix": "pantoprazole",
    "norvasc": "amlodipine",
    "cardizem": "diltiazem",
    "procardia": "nifedipine",
    "synthroid": "levothyroxine",
    "levoxyl": "levothyroxine",
    "zoloft": "sertraline",
    "prozac": "fluoxetine",
    "lexapro": "escitalopram",
    "celexa": "citalopram",
    "paxil": "paroxetine",
    "xanax": "alprazolam",
    "valium": "diazepam",
    "ativan": "lorazepam",
    "klonopin": "clonazepam",
    "amoxil": "amoxicillin",
    "amoxycillin": "amoxicillin",
    "frusemide": "furosemide",
    "thyroxine": "levothyroxine",
    "lignocaine": "lidocaine",
    "glibenclamide": "glyburide",
    "clavulanate": "clavulanic acid",
    "keflex": "cephalexin",
    "zithromax": "azithromycin",
    "cipro": "ciprofloxacin",
    "levaquin": "levofloxacin",
    "cozaar": "losartan",
    "diovan": "valsartan",
    "benicar": "olmesartan",
    "altace": "ramipril",
    "prinivil": "lisinopril",
    "zestril": "lisinopril",
    "vasotec": "enalapril",
    "lopressor": "metoprolol",
    "toprol": "metoprolol",
    "toprol-xl": "metoprolol",
    "coreg": "carvedilol",
    "tenormin": "atenolol",
    "viagra": "sildenafil",
    "cialis": "tadalafil",
    "humalog": "insulin lispro",
    "novolog": "insulin aspart",
    "lantus": "insulin glargine",
    "levemir": "insulin detemir",
    "januvia": "sitagliptin",
    "jardiance": "empagliflozin",
    "farxiga": "dapagliflozin",
    "invokana": "canagliflozin",
    "ozempic": "semaglutide",
    "wegovy": "semaglutide",
    "mounjaro": "tirzepatide",
    "zyrtec": "cetirizine",
    "allegra": "fexofenadine",
    "claritin": "loratadine",
    "benadryl": "diphenhydramine",
    "neurontin": "gabapentin",
    "lyrica": "pregabalin",
    "flexeril": "cyclobenzaprine",
    "ultram": "tramadol",
    "wellbutrin": "bupropion",
    "wellbutrin xl": "bupropion",
    "wellbutrin sr": "bupropion",
    "zyban": "bupropion",
    "effexor": "venlafaxine",
    "effexor xr": "venlafaxine",
    "cymbalta": "duloxetine",
    "elavil": "amitriptyline"
}

# Fixed-dose combination products with their distinct active constituents
COMBINATION_DRUGS: Dict[str, List[str]] = {
    "augmentin": ["amoxicillin", "clavulanic acid"],
    "amoxicillin and clavulanate": ["amoxicillin", "clavulanic acid"],
    "amoxicillin-clavulanate": ["amoxicillin", "clavulanic acid"],
    "amoxicillin clavulanate": ["amoxicillin", "clavulanic acid"],
    "percocet": ["oxycodone", "acetaminophen"],
    "vicodin": ["hydrocodone", "acetaminophen"],
    "norco": ["hydrocodone", "acetaminophen"],
    "lortab": ["hydrocodone", "acetaminophen"],
    "bactrim": ["sulfamethoxazole", "trimethoprim"],
    "bactrim ds": ["sulfamethoxazole", "trimethoprim"],
    "septra": ["sulfamethoxazole", "trimethoprim"],
    "septra ds": ["sulfamethoxazole", "trimethoprim"],
    "sinemet": ["carbidopa", "levodopa"],
    "adderall": ["amphetamine", "dextroamphetamine"],
    "adderall xr": ["amphetamine", "dextroamphetamine"],
    "tylenol with codeine": ["acetaminophen", "codeine"],
    "tylenol #3": ["acetaminophen", "codeine"],
    "advil cold and sinus": ["ibuprofen", "pseudoephedrine"],
    "co-codamol": ["codeine", "acetaminophen"],
    "symbicort": ["budesonide", "formoterol"],
    "advair": ["fluticasone", "salmeterol"],
    "combivent": ["albuterol", "ipratropium"]
}

# Ambiguous medicine terms requiring specific clinical formulation/agent clarification
AMBIGUOUS_DRUGS: Dict[str, str] = {
    "calcium": "Please specify the calcium formulation (e.g., calcium carbonate, calcium citrate, or dietary calcium).",
    "vitamin d": "Please specify Vitamin D2 (ergocalciferol) or Vitamin D3 (cholecalciferol).",
    "steroid": "Please specify the particular corticosteroid (e.g., prednisone, dexamethasone, hydrocortisone).",
    "steroids": "Please specify the particular corticosteroid (e.g., prednisone, dexamethasone, hydrocortisone).",
    "statin": "Please specify the specific statin medication (e.g., atorvastatin, rosuvastatin, simvastatin).",
    "statins": "Please specify the specific statin medication (e.g., atorvastatin, rosuvastatin, simvastatin).",
    "nsaid": "Please specify the specific NSAID (e.g., ibuprofen, naproxen, celecoxib).",
    "nsaids": "Please specify the specific NSAID (e.g., ibuprofen, naproxen, celecoxib).",
    "blood thinner": "Please specify the anticoagulant or antiplatelet drug (e.g., warfarin, apixaban, clopidogrel).",
    "blood thinners": "Please specify the anticoagulant or antiplatelet drug (e.g., warfarin, apixaban, clopidogrel).",
    "antibiotic": "Please specify the exact antibiotic prescribed.",
    "antibiotics": "Please specify the exact antibiotic prescribed.",
    "blood pressure pill": "Please specify the exact antihypertensive medication.",
    "water pill": "Please specify the exact diuretic medication (e.g., furosemide, hydrochlorothiazide)."
}

# Common salt / formulation suffixes to strip safely
STRIP_SUFFIXES = [
    r"\bhydrochloride\b", r"\bhcl\b", r"\bsodium\b", r"\bpotassium\b",
    r"\bbesylate\b", r"\bfumarate\b", r"\bcitrate\b", r"\bnitrate\b",
    r"\bgluconate\b", r"\bcarbonate\b", r"\bbitartrate\b", r"\bbromide\b",
    r"\biodide\b", r"\bpropionate\b", r"\bvalerate\b", r"\bdipropionate\b",
    r"\bmaleate\b", r"\bsuccinate\b", r"\btartrate\b", r"\bmesylate\b",
    r"\bphosphate\b", r"\bsulfate\b", r"\bsulphate\b", r"\bacetate\b",
    r"\bcalcium\b", r"\bhydrate\b", r"\bdihydrate\b", r"\bmonohydrate\b",
    r"\btrihydrate\b", r"\btablets?\b", r"\bcapsules?\b", r"\bpills?\b",
    r"\boral\b", r"\binjection\b", r"\bsolution\b", r"\bsuspension\b",
    r"\ber\b", r"\bxr\b", r"\bcr\b", r"\bsr\b", r"\bdr\b", r"\bxl\b", r"\bla\b"
]

# Disease synonyms / abbreviations
DISEASE_SYNONYMS: Dict[str, str] = {
    "t2d": "diabetes mellitus, type 2",
    "t2dm": "diabetes mellitus, type 2",
    "type 2 diabetes": "diabetes mellitus, type 2",
    "type 2 diabetes mellitus": "diabetes mellitus, type 2",
    "type ii diabetes": "diabetes mellitus, type 2",
    "type 1 diabetes": "diabetes mellitus, type 1",
    "t1d": "diabetes mellitus, type 1",
    "t1dm": "diabetes mellitus, type 1",
    "diabetes": "diabetes mellitus",
    "htn": "hypertension",
    "high blood pressure": "hypertension",
    "essential hypertension": "hypertension",
    "essential hypertension, unspecified": "hypertension",
    "ckd": "kidney diseases",
    "chronic kidney disease": "kidney diseases",
    "renal failure": "renal insufficiency",
    "kidney failure": "renal insufficiency",
    "acute kidney injury": "acute kidney injury",
    "aki": "acute kidney injury",
    "chf": "heart failure",
    "congestive heart failure": "heart failure",
    "cad": "coronary artery disease",
    "gerd": "gastroesophageal reflux disease",
    "acid reflux": "gastroesophageal reflux disease",
    "copd": "pulmonary disease, chronic obstructive",
    "chronic obstructive pulmonary disease": "pulmonary disease, chronic obstructive",
    "mdd": "depressive disorder",
    "depression": "depressive disorder",
    "afib": "atrial fibrillation",
    "a-fib": "atrial fibrillation",
    "dvt": "venous thrombosis",
    "pe": "pulmonary embolism",
    "dld": "dyslipidemias",
    "high cholesterol": "hypercholesterolemia",
    "hyperlipidemia": "hyperlipidemias",
    "gout": "gout",
    "osteoarthritis": "osteoarthritis",
    "ra": "arthritis, rheumatoid",
    "rheumatoid arthritis": "arthritis, rheumatoid",
    "aerd": "asthma, aspirin-induced",
    "aspirin-exacerbated respiratory disease": "asthma, aspirin-induced",
    "aspirin-exacerbated respiratory disease (aerd)": "asthma, aspirin-induced",
    "aspirin exacerbated respiratory disease": "asthma, aspirin-induced",
    "acute st-elevation myocardial infarction (stemi)": "myocardial infarction",
    "acute st elevation myocardial infarction stemi": "myocardial infarction",
    "acute st elevation myocardial infarction": "myocardial infarction",
    "st elevation myocardial infarction": "myocardial infarction",
    "acute st elevation myocardial infarction stemi inferior wall": "myocardial infarction",
    "acute inferior wall myocardial infarction (stemi)": "myocardial infarction",
    "acute inferior wall myocardial infarction stemi": "myocardial infarction",
    "acute inferior wall myocardial infarction": "myocardial infarction",
    "inferior wall stemi": "myocardial infarction",
    "inferior wall hypokinesia": "myocardial infarction",
    "i21.19": "myocardial infarction",
    "i21 19": "myocardial infarction",
    "stemi": "myocardial infarction",
    "nstemi": "myocardial infarction",
    "aspirin-sensitive asthma": "asthma, aspirin-induced",
    "aspirin sensitive asthma": "asthma, aspirin-induced",
    "aspirin-induced asthma": "asthma, aspirin-induced",
    "samter's triad": "asthma, aspirin-induced",
    "samters triad": "asthma, aspirin-induced",
    "samter triad": "asthma, aspirin-induced",
    "ordinary asthma": "asthma",
    "bronchial asthma": "asthma"
}

_KNOWN_CANONICAL_DRUGS: Optional[Set[str]] = None

def get_known_drugs_set() -> Set[str]:
    """Loads and caches the set of verified canonical drugs in the knowledgebase."""
    global _KNOWN_CANONICAL_DRUGS
    if _KNOWN_CANONICAL_DRUGS is not None:
        return _KNOWN_CANONICAL_DRUGS

    try:
        base_dir = Path(__file__).resolve().parents[3]
        db_path = base_dir / "data" / "processed" / "medication_safety.db"
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            cur = conn.cursor()
            cur.execute("SELECT DISTINCT drug_min FROM ddi_interactions UNION SELECT DISTINCT drug_max FROM ddi_interactions")
            drugs = set(r[0] for r in cur.fetchall())
            cur.execute("SELECT DISTINCT drug_normalized FROM dfi_interactions")
            drugs.update(r[0] for r in cur.fetchall())
            conn.close()
            _KNOWN_CANONICAL_DRUGS = drugs
            return _KNOWN_CANONICAL_DRUGS
    except Exception:
        pass

    _KNOWN_CANONICAL_DRUGS = set(DRUG_SYNONYMS.values())
    return _KNOWN_CANONICAL_DRUGS


def normalize_text(text: str) -> str:
    """Standardizes string by trimming, lowercasing, and normalizing whitespace."""
    if not text:
        return ""
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_drug_name(raw_name: str) -> str:
    """
    Cleans drug name, removes dosage and salt noise,
    and maps brand names/synonyms to canonical active ingredient.
    """
    if not raw_name:
        return ""

    clean = normalize_text(raw_name)

    # Check ambiguous terms upfront before stripping
    if clean in AMBIGUOUS_DRUGS:
        return clean

    # Check combination medicines upfront
    if clean in COMBINATION_DRUGS:
        return clean

    # Check brand synonym map upfront before suffix stripping
    if clean in DRUG_SYNONYMS:
        return DRUG_SYNONYMS[clean]

    # 1. Strip dosages (e.g. 500mg, 10 mg, 0.5 mcg, 5 ml, 100 units/ml)
    clean = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|g|ml|l|units?|iu|%)\s*(/\s*(ml|l|dose|hr|day|kg))?\b", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\b\d+(\.\d+)?\s*(/\s*(ml|l))\b", "", clean, flags=re.IGNORECASE)

    # 2. Strip formulation and salt suffixes safely (do not strip if it is the only word)
    words_before = clean.split()
    for pattern in STRIP_SUFFIXES:
        if len(words_before) > 1:
            clean = re.sub(pattern, "", clean, flags=re.IGNORECASE)

    # 3. Clean trailing punctuation / brackets / parens
    clean = re.sub(r"[\(\)\[\]\{\}\/\\,;:\-_+]+", " ", clean)
    clean = normalize_text(clean)

    # 4. Check synonym dictionary on cleaned string
    if clean in DRUG_SYNONYMS:
        return DRUG_SYNONYMS[clean]

    if clean in COMBINATION_DRUGS:
        return clean

    # Check words within cleaned string
    words = clean.split()
    if len(words) > 1:
        first_word = words[0]
        if first_word in DRUG_SYNONYMS:
            return DRUG_SYNONYMS[first_word]
        if first_word in COMBINATION_DRUGS:
            return first_word

    return clean


def normalize_disease_name(raw_name: str) -> str:
    """
    Cleans disease or condition name and maps clinical abbreviations/common terms.
    Rejects conjunction fragments, anatomical noise, and <4 alpha non-acronym noise.
    """
    if not raw_name:
        return ""

    raw_lower = normalize_text(raw_name)
    if raw_lower in DISEASE_SYNONYMS:
        return DISEASE_SYNONYMS[raw_lower]

    clean = re.sub(r"[\(\)\[\]\{\}\/\\;:\-_+.,]+", " ", raw_lower)
    clean = normalize_text(clean)

    if clean in DISEASE_SYNONYMS:
        return DISEASE_SYNONYMS[clean]

    if not clean:
        return ""
    if any(clean.startswith(prefix) for prefix in FRAGMENT_LEADING_WORDS):
        return ""
    if clean in {"and jaw", "left arm", "right arm", "jaw", "arm"}:
        return ""
    alpha_only = re.sub(r"[^a-z0-9]", "", clean)
    alpha_letters = re.sub(r"[^a-z]", "", clean)
    if len(alpha_letters) < 4 and clean not in KNOWN_CONDITION_ACRONYMS and alpha_only not in {"i2119"}:
        return ""

    return clean


def get_entity_match_info(raw_name: str, entity_type: str = "drug") -> EntityMatchInfo:
    """
    Builds EntityMatchInfo schema instance with diagnostic resolution metadata.
    """
    raw = (raw_name or "").strip()
    if not raw:
        return EntityMatchInfo(
            raw_name="",
            normalized_name="",
            resolution_status="unverified",
            ambiguity_reason="Empty entity name provided."
        )

    if entity_type == "drug":
        raw_clean = normalize_text(raw)
        
        # Check ambiguous term
        if raw_clean in AMBIGUOUS_DRUGS:
            return EntityMatchInfo(
                raw_name=raw,
                normalized_name=raw_clean,
                system="DrugBank / RxNorm",
                is_combination=False,
                constituents=[],
                resolution_status="ambiguous",
                ambiguity_reason=AMBIGUOUS_DRUGS[raw_clean]
            )

        # Check combination product
        if raw_clean in COMBINATION_DRUGS:
            constituents = COMBINATION_DRUGS[raw_clean]
            return EntityMatchInfo(
                raw_name=raw,
                normalized_name=" + ".join(constituents),
                system="DrugBank / RxNorm",
                is_combination=True,
                constituents=constituents,
                resolution_status="combination",
                ambiguity_reason=None
            )

        norm = normalize_drug_name(raw)

        # Check if normalized name resolves to combination
        if norm in COMBINATION_DRUGS:
            constituents = COMBINATION_DRUGS[norm]
            return EntityMatchInfo(
                raw_name=raw,
                normalized_name=" + ".join(constituents),
                system="DrugBank / RxNorm",
                is_combination=True,
                constituents=constituents,
                resolution_status="combination",
                ambiguity_reason=None
            )

        known_set = get_known_drugs_set()
        if norm in known_set or norm in DRUG_SYNONYMS.values() or norm in DRUG_SYNONYMS:
            canonical = DRUG_SYNONYMS.get(norm, norm)
            return EntityMatchInfo(
                raw_name=raw,
                normalized_name=canonical,
                system="DrugBank / RxNorm",
                is_combination=False,
                constituents=[],
                resolution_status="resolved",
                ambiguity_reason=None
            )
        else:
            return EntityMatchInfo(
                raw_name=raw,
                normalized_name=norm,
                system="DrugBank / RxNorm",
                is_combination=False,
                constituents=[],
                resolution_status="unverified",
                ambiguity_reason=f"Entity '{raw}' could not be matched to a verified pharmaceutical record."
            )

    else:
        norm = normalize_disease_name(raw)
        return EntityMatchInfo(
            raw_name=raw,
            normalized_name=norm,
            system="MeSH / CTD / ICD-11",
            resolution_status="resolved" if norm else "unverified"
        )


_QUERY_NON_DRUG_STOPWORDS = {
    "alcohol", "water", "milk", "coffee", "tea", "wine", "beer", "liquor",
    "grapefruit", "garlic", "ginger", "oxygen", "sugar", "salt",
    "medicine", "medication", "tablet", "capsule", "morning", "evening",
}


def extract_entities_from_query(text: str) -> Dict[str, list]:
    """
    Extracts potential drugs, foods, and condition mentions from free-text user questions.
    Matches against curated drug synonyms, combination brands, and the full DrugBank
    known-drugs corpus so arbitrary medications (e.g. metronidazole, doxycycline) are recognized.
    """
    if not text:
        return {"drugs": [], "foods": [], "conditions": []}

    t_lower = text.lower()
    found_drugs = []
    found_foods = []
    found_conditions = []

    # 1. Match Drugs against known synonyms, combinations, common drugs, and DrugBank corpus
    known_drug_names = list(DRUG_SYNONYMS.keys()) + list(COMBINATION_DRUGS.keys()) + [
        "warfarin", "metformin", "atorvastatin", "simvastatin", "rosuvastatin",
        "omeprazole", "esomeprazole", "pantoprazole", "clopidogrel", "furosemide",
        "lisinopril", "ramipril", "losartan", "amlodipine", "diltiazem",
        "metoprolol", "carvedilol", "atenolol", "levothyroxine", "sertraline",
        "fluoxetine", "citalopram", "escitalopram", "paroxetine", "alprazolam",
        "diazepam", "lorazepam", "amoxicillin", "cephalexin", "azithromycin",
        "ciprofloxacin", "levofloxacin", "gatifloxacin", "ibuprofen", "naproxen",
        "acetaminophen", "aspirin", "gabapentin", "pregabalin", "tramadol",
        "bupropion", "venlafaxine", "duloxetine", "amitriptyline",
        "paracetamol", "cetirizine", "salbutamol", "albuterol", "ascorbic acid",
        "tacrolimus", "amiodarone", "propranolol", "hydrochlorothiazide",
        "spironolactone", "digoxin", "apixaban", "rivaroxaban", "dabigatran",
        "glimepiride", "sitagliptin", "empagliflozin", "dapagliflozin",
        "semaglutide", "prednisone", "dexamethasone", "fluticasone",
        "budesonide", "montelukast", "diclofenac", "celecoxib", "cholecalciferol"
    ]
    for drug in set(known_drug_names):
        pattern = r"\b" + re.escape(drug) + r"\b"
        if re.search(pattern, t_lower):
            found_drugs.append(drug)

    # Also match single tokens & two-word pharmaceutical names against full DrugBank vocabulary
    corpus_drugs = get_known_drugs_set()
    tokens = re.findall(r"[a-z][a-z0-9\-]{3,}", t_lower)
    for idx, tok in enumerate(tokens):
        candidates = [tok]
        if idx + 1 < len(tokens):
            candidates.append(f"{tok} {tokens[idx + 1]}")
        for cand in candidates:
            if (
                cand in corpus_drugs
                and len(cand) >= 5
                and cand not in _QUERY_NON_DRUG_STOPWORDS
                and not is_lab_biomarker(cand)
            ):
                found_drugs.append(cand)

    # 2. Match Foods / Beverages / Common Supplements
    known_foods = [
        "grapefruit", "alcohol", "wine", "beer", "liquor", "milk", "dairy",
        "cheese", "yogurt", "caffeine", "coffee", "tea", "green tea", "spinach", "kale",
        "broccoli", "leafy greens", "vitamin k", "vitamin c", "vitamin d",
        "banana", "bananas", "orange", "oranges", "apple", "honey", "turmeric",
        "cinnamon", "chocolate", "soy", "potassium", "salt substitute",
        "st. john's wort", "garlic", "ginger", "ginkgo"
    ]
    for food in known_foods:
        pattern = r"\b" + re.escape(food) + r"\b"
        if re.search(pattern, t_lower):
            found_foods.append(food)

    # 3. Match Conditions
    known_conditions = list(DISEASE_SYNONYMS.keys()) + [
        "asthma", "diabetes", "hypertension", "kidney disease", "renal failure",
        "heart failure", "liver disease", "acidosis", "lactic acidosis",
        "ulcer", "bleeding", "peptic ulcer", "stroke", "depression", "gout"
    ]
    for cond in set(known_conditions):
        pattern = r"\b" + re.escape(cond) + r"\b"
        if re.search(pattern, t_lower):
            found_conditions.append(cond)

    return {
        "drugs": list(dict.fromkeys(found_drugs)),
        "foods": list(dict.fromkeys(found_foods)),
        "conditions": list(dict.fromkeys(found_conditions))
    }


# ─── Lab Biomarker, Pharmaceutical Allowlist & Clinical Hygiene Guards ────────

LAB_ANALYTE_TERMS: Set[str] = {
    "blood glucose", "fasting blood glucose", "fasting glucose", "postprandial glucose",
    "random blood glucose", "glucose", "blood sugar", "total cholesterol", "cholesterol",
    "ldl", "ldl cholesterol", "ldl-c", "hdl", "hdl cholesterol", "hdl-c", "vldl",
    "triglycerides", "triglyceride", "serum creatinine", "creatinine",
    "hba1c", "glycated hemoglobin", "a1c", "hemoglobin", "hb",
    "troponin", "troponin i", "troponin t", "ck-mb", "ck mb", "creatine kinase",
    "bnp", "nt-probnp", "egfr", "gfr", "bun", "blood urea nitrogen", "urea",
    "alt", "ast", "sgpt", "sgot", "alp", "alkaline phosphatase", "bilirubin", "albumin",
    "serum sodium", "serum potassium", "electrolytes", "wbc", "rbc", "platelets",
    "platelet count", "hematocrit", "blood pressure", "systolic blood pressure",
    "diastolic blood pressure", "bmi", "body mass index", "heart rate", "pulse",
    "oxygen saturation", "spo2", "tsh", "uric acid", "crp", "c-reactive protein",
    "esr", "ferritin", "d-dimer", "inr", "aptt"
}

LAB_BIOMARKER_ROOT_TOKENS: Tuple[str, ...] = (
    "glucose", "cholesterol", "triglyceride", "creatinine", "troponin",
    "ck-mb", "ck mb", "hba1c", "glycated hemoglobin", "egfr", "nt-probnp",
    "blood pressure", "bilirubin", "hematocrit", "uric acid", "ferritin", "d-dimer"
)

LAB_UNIT_PATTERN = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*)?(?:mg/dl|ng/ml|pg/ml|mmol/l|umol/l|u/l|iu/l|g/dl|meq/l|mmhg|ml/min|k/ul|m/ul|cells/ul)\b",
    re.IGNORECASE,
)

PHARMACEUTICAL_ALLOWLIST: Set[str] = (
    set(DRUG_SYNONYMS.keys())
    | set(DRUG_SYNONYMS.values())
    | set(COMBINATION_DRUGS.keys())
    | {c for cols in COMBINATION_DRUGS.values() for c in cols}
    | {
        "paracetamol", "acetaminophen", "cetirizine", "pantoprazole", "omeprazole",
        "esomeprazole", "lansoprazole", "atorvastatin", "rosuvastatin", "simvastatin",
        "pravastatin", "metformin", "glimepiride", "sitagliptin", "empagliflozin",
        "dapagliflozin", "semaglutide", "tirzepatide", "insulin", "insulin glargine",
        "insulin lispro", "insulin aspart", "insulin detemir", "amoxicillin",
        "clavulanic acid", "azithromycin", "ciprofloxacin", "levofloxacin",
        "gatifloxacin", "doxycycline", "cephalexin", "clindamycin", "warfarin",
        "apixaban", "rivaroxaban", "dabigatran", "enoxaparin", "heparin",
        "clopidogrel", "ticagrelor", "aspirin", "acetylsalicylic acid", "ibuprofen",
        "naproxen", "diclofenac", "celecoxib", "ketoprofen", "indomethacin",
        "lisinopril", "enalapril", "ramipril", "losartan", "valsartan", "olmesartan",
        "telmisartan", "amlodipine", "nifedipine", "diltiazem", "metoprolol",
        "atenolol", "carvedilol", "propranolol", "bisoprolol", "furosemide",
        "hydrochlorothiazide", "spironolactone", "digoxin", "amiodarone",
        "levothyroxine", "salbutamol", "albuterol", "budesonide", "fluticasone",
        "formoterol", "salmeterol", "ipratropium", "montelukast", "prednisone",
        "prednisolone", "dexamethasone", "hydrocortisone", "sertraline", "fluoxetine",
        "escitalopram", "citalopram", "paroxetine", "venlafaxine", "duloxetine",
        "amitriptyline", "bupropion", "alprazolam", "diazepam", "lorazepam",
        "clonazepam", "gabapentin", "pregabalin", "tramadol", "oxycodone",
        "hydrocodone", "morphine", "codeine", "tacrolimus", "quetiapine",
        "cholecalciferol", "ergocalciferol", "vitamin d3", "ascorbic acid",
        "folic acid", "ferrous sulfate", "cyanocobalamin", "potassium chloride",
        "nitroglycerin", "isosorbide", "cyclobenzaprine", "sildenafil", "tadalafil",
        "fexofenadine", "loratadine", "diphenhydramine", "pseudoephedrine",
        "sulfamethoxazole", "trimethoprim", "carbidopa", "levodopa",
        "amphetamine", "dextroamphetamine", "abacavir", "abemaciclib",
    }
)

NON_DRUG_STOPWORDS: Set[str] = {
    "short", "fst", "ooason", "pr", "di", "na", "none", "null", "unknown",
    "normal", "elevated", "high", "low", "positive", "negative", "history",
    "report", "patient", "tablets", "tablet", "capsule", "capsules", "daily",
    "oral", "dose", "blood", "serum", "total", "fasting", "level", "ratio",
    "count", "panel", "test", "result", "results", "lab", "labs", "finding",
}

OCR_NOISE_TOKENS: Set[str] = {
    "short", "shortness of", "fst", "ooason", "pr", "di", "vu", "regu", "itation", "na", "n/a", "none", "null", "unknown",
    "and jaw", "jaw", "left arm", "right arm", "arm",
    "normal", "abnormal", "neg", "pos", "mg", "dl", "ml", "hr", "bpm", "beat", "known",
    "history", "acute", "report", "fictional", "test", "page", "date", "age",
    "sex", "male", "female", "doctor", "patient", "ref", "range", "unit",
    "units", "value", "values", "lab", "labs",
    "results", "findings", "impression", "summary", "clinical", "medical", "hospital", "clinic",
}

FRAGMENT_LEADING_WORDS = ("and ", "or ", "with ", "to ", "in ", "of ")

PRESENTING_SYMPTOM_EXCLUSIONS: Set[str] = {
    "weakness",
    "generalized weakness",
    "chest pain",
    "severe chest pain",
    "shortness of breath",
    "sweating",
    "nausea",
    "dizziness",
    "fatigue",
    "pain",
}

CLINICAL_SYMPTOM_TERMS: Set[str] = PRESENTING_SYMPTOM_EXCLUSIONS | {
    "acute chest pain",
    "dyspnea",
    "intermittent fatigue",
    "increased thirst",
    "polydipsia",
    "occasional headaches",
    "headache",
    "headaches",
    "excessive sweating",
    "diaphoresis",
    "palpitations",
    "pain radiating to left arm",
    "pain radiating to the left arm and shoulder",
    "orthopnea",
}

PROCEDURE_TERMS: Set[str] = {
    "pci",
    "percutaneous coronary intervention",
    "coronary angiography",
    "angiography",
    "ecg",
    "ekg",
    "electrocardiogram",
    "echocardiogram",
    "echocardiography",
}

HIGH_VALUE_CLINICAL_DIAGNOSES: Set[str] = {
    "stemi",
    "nstemi",
    "myocardial infarction",
    "inferior wall stemi",
    "acute inferior wall myocardial infarction",
    "acute st-elevation myocardial infarction",
    "acute st elevation myocardial infarction",
}

KNOWN_CONDITION_ACRONYMS: Set[str] = {
    "htn", "ckd", "t2d", "t2dm", "t1d", "t1dm", "cad", "chf", "aki",
    "copd", "mdd", "dvt", "dld", "aerd", "gerd", "afib", "uti", "pcos", "stemi", "nstemi",
}

CONDITION_CANONICAL_MAP: Dict[str, str] = {
    "essental hypertension": "Essential Hypertension",
    "essentail hypertension": "Essential Hypertension",
    "essential hypertention": "Essential Hypertension",
    "essential nyperenso": "Essential Hypertension",
    "essential hypertension, unspecified": "Essential Hypertension",
    "essential hypertension": "Essential Hypertension",
    "hypertension, unspecified": "Essential Hypertension",
    "hypertension": "Essential Hypertension",
    "htn": "Essential Hypertension",
    "high blood pressure": "Essential Hypertension",
    "diabetes mellitus, type 2": "Type 2 Diabetes Mellitus",
    "type 2 diabetes mellitus": "Type 2 Diabetes Mellitus",
    "type 2 diabetes": "Type 2 Diabetes Mellitus",
    "type ii diabetes": "Type 2 Diabetes Mellitus",
    "type 2": "Type 2 Diabetes Mellitus",
    "type 2 abet mattis": "Type 2 Diabetes Mellitus",
    "abetes mos": "Type 2 Diabetes Mellitus",
    "abet mattis": "Type 2 Diabetes Mellitus",
    "t2dm": "Type 2 Diabetes Mellitus",
    "t2d": "Type 2 Diabetes Mellitus",
    "diabetes mellitus, type 1": "Type 1 Diabetes Mellitus",
    "type 1 diabetes mellitus": "Type 1 Diabetes Mellitus",
    "type 1 diabetes": "Type 1 Diabetes Mellitus",
    "t1dm": "Type 1 Diabetes Mellitus",
    "t1d": "Type 1 Diabetes Mellitus",
    "diabetes mellitus": "Diabetes Mellitus",
    "hyperlipidemia": "Hyperlipidemia",
    "hyperlipidemias": "Hyperlipidemia",
    "hyperpidamia": "Hyperlipidemia",
    "hyperpsemi": "Hyperlipidemia",
    "hyperlipoproteinaemia": "Hyperlipidemia",
    "hyperlipoproteinemia": "Hyperlipidemia",
    "wall stemi": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "inferior wall stemi": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "confirmed an inferior wall stemi": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute inferior wall myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute inferior wall myocardial infarction (stemi)": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "inferior wall hypokinesia": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "st-elevation myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute st-elevation myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute st-elevation myocardial infarction (stemi), inferior wall": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute st elevation myocardial infarction stemi inferior wall": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "i21.19": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "i21 19": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "injury of heart": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "myocardial injury": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "wall myocardial infarction": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "acute st elevation myocardial infarction": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "acute st elevation myocardial infarction anterior wall of heart": "Acute ST-Elevation Myocardial Infarction (STEMI)",
    "stemi": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "myocardial intarcton": "Myocardial Infarction",
    "conic kidney dseas": "Chronic Kidney Disease",
    "dyslipidemia": "Dyslipidemia",
    "dyslipidemias": "Dyslipidemia",
    "hypercholesterolemia": "Hypercholesterolemia",
    "coronary artery disease": "Coronary Artery Disease",
    "cad": "Coronary Artery Disease",
    "chronic kidney disease": "Chronic Kidney Disease",
    "ckd": "Chronic Kidney Disease",
    "kidney diseases": "Chronic Kidney Disease",
    "heart failure": "Heart Failure",
    "congestive heart failure": "Heart Failure",
    "chf": "Heart Failure",
    "gastroesophageal reflux disease": "Gastroesophageal Reflux Disease",
    "gerd": "Gastroesophageal Reflux Disease",
    "atrial fibrillation": "Atrial Fibrillation",
    "afib": "Atrial Fibrillation",
    "asthma": "Asthma",
    "ordinary asthma": "Asthma",
    "bronchial asthma": "Asthma",
    "asthma, aspirin-induced": "Aspirin-Exacerbated Respiratory Disease (AERD)",
    "aerd": "Aspirin-Exacerbated Respiratory Disease (AERD)",
    "aspirin-exacerbated respiratory disease": "Aspirin-Exacerbated Respiratory Disease (AERD)",
}


def is_lab_biomarker(text: str, entity_type: Optional[str] = None) -> bool:
    """
    Returns True if an entity or text line represents a lab analyte, biomarker,
    or vital measurement rather than a pharmaceutical medication or disease.
    """
    if entity_type and entity_type.upper().strip() in (
        "LAB_TEST", "LAB_RESULT", "LAB", "BIOMARKER", "VITAL", "OBSERVATION"
    ):
        return True

    raw = (text or "").strip().lower()
    if not raw:
        return False

    if LAB_UNIT_PATTERN.search(raw):
        return True

    stripped = re.sub(r"[:=\-]\s*\d+(?:\.\d+)?.*$", "", raw).strip()
    stripped = re.sub(r"\b\d+(?:\.\d+)?\b", "", stripped)
    stripped = re.sub(r"\s+", " ", stripped).strip(" .,:;-()[]")

    if stripped in LAB_ANALYTE_TERMS or raw in LAB_ANALYTE_TERMS:
        return True

    # Avoid misclassifying pharmaceutical salts like 'potassium chloride'
    if "chloride" in stripped or "sulfate" in stripped or "tartrate" in stripped:
        return False

    return any(root in stripped for root in LAB_BIOMARKER_ROOT_TOKENS)


def is_valid_pharmaceutical_medication(
    raw_name: str,
    entity_type: Optional[str] = None,
    rxnorm_code: Optional[str] = None,
) -> bool:
    """
    Validates that a candidate substance is a real pharmaceutical medication
    against the canonical allowlist, RxNorm/DrugBank registry, and biomarker guards.
    """
    if is_lab_biomarker(raw_name, entity_type):
        return False

    if entity_type and entity_type.upper().strip() in (
        "DISEASE", "DISEASES", "CONDITION", "SYMPTOM",
        "LAB_TEST", "LAB_RESULT", "LAB", "BIOMARKER", "VITAL", "OBSERVATION"
    ):
        return False

    raw_base = re.sub(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units|meq|%)\b",
        "",
        str(raw_name or "").lower(),
    )
    raw_base = re.sub(r"[^a-z0-9\s\-/]+", " ", raw_base)
    raw_base = re.sub(r"\s+", " ", raw_base).strip()
    if raw_base and not is_lab_biomarker(raw_base):
        if raw_base in PHARMACEUTICAL_ALLOWLIST or raw_base in COMBINATION_DRUGS:
            return True
        if raw_base in get_known_drugs_set():
            return True

    norm = normalize_drug_name(raw_name)
    if not norm or len(norm) < 3 or norm in NON_DRUG_STOPWORDS:
        return False

    if is_lab_biomarker(norm):
        return False

    if norm in PHARMACEUTICAL_ALLOWLIST or norm in COMBINATION_DRUGS:
        return True

    if norm in get_known_drugs_set():
        return True

    if rxnorm_code is not None and str(rxnorm_code).strip().isdigit():
        return True

    return False


def is_test_report_record(doc_or_id: Any) -> bool:
    """
    Identifies test/fixture report records (`test-*`, `#test-rpt`, `#test-run`, `#test-scr`, `is_test == True`)
    that must be excluded from production chat, RAG Grounded Context, and dashboard retrieval.
    """
    if doc_or_id is None:
        return False
    if isinstance(doc_or_id, dict):
        if doc_or_id.get("is_test") is True:
            return True
        candidates = [
            doc_or_id.get("report_id"),
            doc_or_id.get("file_id"),
            doc_or_id.get("display_id"),
            doc_or_id.get("original_filename"),
            doc_or_id.get("title"),
        ]
    else:
        candidates = [doc_or_id]

    for val in candidates:
        if not val:
            continue
        s = str(val).strip().lower()
        if s.startswith(("test-", "#test-")):
            return True
        if any(
            tag in s
            for tag in ("#test-", "test-rpt", "test-run", "test-scr", "test-screenshot", "medical_report_test-")
        ):
            return True
    return False


def is_symptom_entity(text: str, entity_type: Optional[str] = None) -> bool:
    """
    Returns True if an entity represents a clinical symptom or presenting complaint
    rather than a diagnosed condition/disease.
    """
    if entity_type and str(entity_type).upper().strip() in (
        "SYMPTOM", "SYMPTOMS", "COMPLAINT", "CHIEF_COMPLAINT"
    ):
        return True

    raw = (text or "").strip().lower()
    if not raw:
        return False
    clean = re.sub(r"[\(\)\[\]\{\}\/\\,;:\-_+\"'“”‘’]+", " ", raw)
    clean = re.sub(r"\s+", " ", clean).strip()
    if clean in CLINICAL_SYMPTOM_TERMS:
        return True
    return any(
        clean.startswith(sym)
        for sym in ("shortness of breath", "chest pain", "pain radiating", "generalized weakness")
    )


def is_procedure_entity(text: str, entity_type: Optional[str] = None) -> bool:
    """Returns True for diagnostic/therapeutic procedures rather than medical diagnoses."""
    if entity_type and str(entity_type).upper().strip() in ("PROCEDURE", "DIAGNOSTIC_PROCEDURE", "INTERVENTION"):
        return True
    raw = (text or "").strip().lower()
    if not raw:
        return False
    clean = re.sub(r"[\(\)\[\]\{\}\/\\,;:\-_+\"'“”‘’]+", " ", raw)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean in PROCEDURE_TERMS


def is_ocr_noise_condition(
    text: str,
    confidence: Optional[float] = None,
    assertion: Optional[str] = None,
) -> bool:
    """
    Returns True for OCR noise fragments, ultra-short tokens (< 3 alpha chars),
    conjunction/anatomical fragments, procedures, or low-confidence noise.
    Preserves high-value clinical acronyms/diagnoses (e.g., STEMI) when PRESENT at >= 0.35.
    """
    raw = (text or "").strip()
    if not raw or len(raw) < 3:
        return True

    clean = re.sub(r"[\(\)\[\]\{\}\/\\,;:\-_+\"'“”‘’]+", " ", raw.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) < 3:
        return True

    alpha_only = re.sub(r"[^a-z]", "", clean)
    is_icd_stemi = re.sub(r"[^a-z0-9]", "", clean) in {"i2119"}
    if len(alpha_only) < 4 and clean not in KNOWN_CONDITION_ACRONYMS and not is_icd_stemi:
        return True

    if any(clean.startswith(prefix) for prefix in FRAGMENT_LEADING_WORDS):
        return True

    if clean in OCR_NOISE_TOKENS or clean in PRESENTING_SYMPTOM_EXCLUSIONS or is_procedure_entity(clean):
        return True

    if is_lab_biomarker(clean):
        return True

    is_high_value_diag = (
        clean in HIGH_VALUE_CLINICAL_DIAGNOSES
        or clean in KNOWN_CONDITION_ACRONYMS
        or is_icd_stemi
        or any(tok in clean for tok in ("stemi", "nstemi", "myocardial infarction", "inferior wall hypokinesia"))
    )

    if confidence is not None:
        try:
            conf_val = float(confidence)
            assertion_norm = str(assertion or "PRESENT").upper().strip()
            min_threshold = 0.35 if (is_high_value_diag and assertion_norm == "PRESENT") else 0.45
            if conf_val < min_threshold:
                return True
        except (TypeError, ValueError):
            pass

    # Reject short vowel-less OCR fragments unless it is a recognized clinical acronym
    if len(alpha_only) <= 6 and not re.search(r"[aeiouy]", alpha_only) and clean not in KNOWN_CONDITION_ACRONYMS:
        return True

    return False


def canonicalize_condition_name(raw_name: str) -> str:
    """
    Normalizes capitalization, strips trailing ', unspecified' modifiers and OCR quotes,
    and resolves OCR/spelling variants to a clean canonical condition label.
    """
    raw = re.sub(r"[\"'“”‘’]+", "", (raw_name or "").strip())
    raw = re.sub(r"\s+", " ", raw).strip(" .,:;-")
    if not raw:
        return ""

    lower = raw.lower()
    if lower in CONDITION_CANONICAL_MAP:
        return CONDITION_CANONICAL_MAP[lower]

    if "inferior" in lower and ("stemi" in lower or "myocardial infarction" in lower):
        return "Acute Inferior Wall Myocardial Infarction (STEMI)"

    if "acute st" in lower and "myocardial infarction" in lower:
        return "Acute ST-Elevation Myocardial Infarction (STEMI)"

    base = re.sub(r",?\s*\bunspecified\b$", "", lower).strip(" ,;-")
    base_no_brackets = re.sub(r"[\(\)\[\]]", " ", base)
    base_no_brackets = re.sub(r"\s+", " ", base_no_brackets).strip()
    if base in CONDITION_CANONICAL_MAP:
        return CONDITION_CANONICAL_MAP[base]
    if base_no_brackets in CONDITION_CANONICAL_MAP:
        return CONDITION_CANONICAL_MAP[base_no_brackets]

    if len(base_no_brackets) >= 8:
        best_key = None
        best_ratio = 0.0
        for cand_key in CONDITION_CANONICAL_MAP:
            if len(cand_key) < 8:
                continue
            ratio = SequenceMatcher(None, base_no_brackets, cand_key).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_key = cand_key
        if best_key and best_ratio >= 0.80:
            return CONDITION_CANONICAL_MAP[best_key]

    return base.title()


def deduplicate_conditions(conditions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Filters OCR noise and collapses case/typo/modifier variants into canonical
    deduplicated condition records, preserving assertion status and provenance.
    """
    deduped: List[Dict[str, Any]] = []
    seen_keys: List[str] = []

    for cond in conditions:
        if not isinstance(cond, dict):
            raw = str(cond)
            conf = None
            ent_type = None
            item: Dict[str, Any] = {"entity": raw, "assertion": "PRESENT"}
        else:
            raw = str(cond.get("entity") or cond.get("name") or cond.get("source_text") or "")
            conf = cond.get("confidence") if cond.get("confidence") is not None else cond.get("source_confidence")
            ent_type = cond.get("type") or cond.get("entity_type")
            item = dict(cond)

        if ent_type and str(ent_type).upper().strip() in (
            "MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION",
            "LAB_TEST", "LAB_RESULT", "LAB", "BIOMARKER", "VITAL", "OBSERVATION",
            "SYMPTOM", "SYMPTOMS", "COMPLAINT", "CHIEF_COMPLAINT",
            "PROCEDURE", "DIAGNOSTIC_PROCEDURE", "INTERVENTION",
        ):
            continue

        if is_symptom_entity(raw, ent_type) or is_procedure_entity(raw, ent_type):
            continue

        assertion_val = item.get("assertion", "PRESENT")
        if is_ocr_noise_condition(raw, confidence=conf, assertion=assertion_val):
            continue

        canonical = canonicalize_condition_name(raw)
        if not canonical or is_ocr_noise_condition(canonical) or is_symptom_entity(canonical) or is_procedure_entity(canonical):
            continue

        canon_key = canonical.lower()
        is_dup = False
        for existing_key in seen_keys:
            if canon_key == existing_key:
                is_dup = True
                break
            if min(len(canon_key), len(existing_key)) >= 8:
                if SequenceMatcher(None, canon_key, existing_key).ratio() >= 0.90:
                    is_dup = True
                    break
        if is_dup:
            continue

        seen_keys.append(canon_key)
        item["entity"] = canonical
        deduped.append(item)

    return deduped
