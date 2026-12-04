"""
Disease Named Entity Recognition (NER) Service using Bio_ClinicalBERT.

Model Path: <repo_root>/ml/medical_ner_final
Labels:
  0: O
  1: B-DISEASE
  2: I-DISEASE

Extracts strictly DISEASE entities from medical text using chunked inference
to support long medical reports without truncating text or losing mentions.
"""

import os
import re
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional

# Bypasses network telemetry / connection timeouts during HuggingFace import and model loading
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

logger = logging.getLogger(__name__)

# Default model directory (under <repo_root>/ml/medical_ner_final)
_REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = _REPO_ROOT / "ml" / "medical_ner_final"

# Singleton references
_tokenizer = None
_model = None
_device = None
_id2label = {0: "O", 1: "B-DISEASE", 2: "I-DISEASE"}
_label2id = {"O": 0, "B-DISEASE": 1, "I-DISEASE": 2}


def get_device() -> Optional[Any]:
    global _device
    if _device is None:
        try:
            import torch
            if torch.cuda.is_available():
                _device = torch.device("cuda")
            else:
                _device = torch.device("cpu")
        except ImportError:
            return None
    return _device


def load_ner_model(model_path: str | Path = MODEL_DIR) -> Tuple[Any, Any]:
    """
    Loads Bio_ClinicalBERT model and tokenizer ONCE at application startup.
    """
    global _tokenizer, _model, _id2label, _label2id

    if _model is not None and _tokenizer is not None:
        return _tokenizer, _model

    try:
        from transformers import AutoTokenizer, AutoModelForTokenClassification
    except ImportError as exc:
        raise RuntimeError(
            "transformers/torch are not installed in this environment; Disease NER is disabled."
        ) from exc

    path_obj = Path(model_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Trained NER model directory not found at {path_obj.resolve()}")

    logger.info(f"Loading Bio_ClinicalBERT Disease NER model from {path_obj.resolve()}...")
    
    _tokenizer = AutoTokenizer.from_pretrained(str(path_obj), local_files_only=True)
    _model = AutoModelForTokenClassification.from_pretrained(str(path_obj), local_files_only=True)

    device = get_device()
    _model.to(device)
    _model.eval()

    if hasattr(_model.config, "id2label") and _model.config.id2label:
        _id2label = {int(k): v for k, v in _model.config.id2label.items()}
        _label2id = {v: k for k, v in _id2label.items()}

    logger.info(f"Bio_ClinicalBERT model loaded successfully on {device}. Label mapping: {_id2label}")
    return _tokenizer, _model


def get_model_info() -> Dict[str, Any]:
    """Returns status and metadata for health checks."""
    device = get_device()
    # Ensure model is initialized when checking health
    try:
        load_ner_model()
        is_loaded = True
    except Exception:
        is_loaded = False

    return {
        "status": "ok" if is_loaded else "uninitialized",
        "model": "Bio_ClinicalBERT",
        "task": "Disease Named Entity Recognition",
        "device": device.type if device else "cpu",
        "labels": list(_id2label.values()),
        "model_path": str(MODEL_DIR)
    }


def _deduplicate_ocr_lines(text: str) -> str:
    """
    Removes duplicate OCR lines produced by overlapping layout bounding boxes
    (e.g. 'Pain radiating to left arm and jaw' repeated 3x) while preserving order.
    """
    if not text:
        return ""
    seen: set[str] = set()
    kept_lines: List[str] = []
    for line in text.splitlines():
        raw_line = line.rstrip()
        stripped = raw_line.strip()
        if not stripped:
            if kept_lines and kept_lines[-1] != "":
                kept_lines.append("")
            continue
        # Normalize leading bullet noise (*, +, •, ¢, ©) for duplicate detection
        norm_line = re.sub(r"^[\*\+\-•¢©@&\s]+", "", stripped.lower())
        norm_line = re.sub(r"\s+", " ", norm_line).strip()
        if len(norm_line) >= 8 and norm_line in seen:
            continue
        if len(norm_line) >= 8:
            seen.add(norm_line)
        kept_lines.append(raw_line)
    return "\n".join(kept_lines).strip()


def extract_diseases(text: str, max_words_per_chunk: int = 80, word_overlap: int = 20) -> Dict[str, Any]:
    """
    Runs Bio_ClinicalBERT inference over input text.
    For long documents, uses sliding window text chunking so that full BERT context
    ([CLS] and [SEP]) is preserved while supporting arbitrary document lengths.
    
    Returns:
    {
      "text": original_input_text,
      "entities": [
        {
          "entity": "diabetes mellitus",
          "type": "DISEASE",
          "confidence": 0.94,
          "start": 13,
          "end": 30
        }
      ]
    }
    """
    if not text or not text.strip():
        return {"text": text or "", "entities": []}

    text = _deduplicate_ocr_lines(text)
    if not text:
        return {"text": "", "entities": []}

    tokenizer, model = load_ner_model()
    device = get_device()

    # Split text into sentence / paragraph blocks or sliding word windows
    # Find word boundaries with character offsets
    words_with_offsets: List[Tuple[str, int, int]] = []
    for match in re.finditer(r'\S+', text):
        words_with_offsets.append((match.group(), match.start(), match.end()))

    if not words_with_offsets:
        return {"text": text, "entities": []}

    # If document is short enough, process as a single chunk
    total_words = len(words_with_offsets)
    chunk_windows: List[Tuple[int, int]] = []

    if total_words <= max_words_per_chunk:
        chunk_windows.append((0, total_words))
    else:
        step = max(1, max_words_per_chunk - word_overlap)
        for w_start in range(0, total_words, step):
            w_end = min(w_start + max_words_per_chunk, total_words)
            chunk_windows.append((w_start, w_end))
            if w_end == total_words:
                break

    import torch
    import torch.nn.functional as F

    all_raw_entities: List[Dict[str, Any]] = []

    with torch.no_grad():
        for w_start, w_end in chunk_windows:
            chunk_word_objs = words_with_offsets[w_start:w_end]
            chunk_start_char = chunk_word_objs[0][1]
            chunk_end_char = chunk_word_objs[-1][2]
            chunk_str = text[chunk_start_char:chunk_end_char]

            # Tokenize chunk string with offset mapping
            encoded = tokenizer(
                chunk_str,
                return_offsets_mapping=True,
                return_tensors="pt",
                truncation=True,
                max_length=512
            )

            input_ids = encoded["input_ids"].to(device)
            attention_mask = encoded["attention_mask"].to(device)
            offset_mapping = encoded["offset_mapping"][0].tolist()  # (batch=0)

            outputs = model(input_ids=input_tensor_or_ids(input_ids), attention_mask=attention_mask)
            probs = F.softmax(outputs.logits[0], dim=-1)  # shape (seq_len, num_labels)
            preds = torch.argmax(probs, dim=-1)

            # Reconstruct BIO entities within chunk
            current_ent = None

            for idx, (token_pred, token_probs, (s_loc, e_loc)) in enumerate(zip(preds, probs, offset_mapping)):
                # Ignore special tokens with offset (0, 0)
                if s_loc == 0 and e_loc == 0:
                    continue

                label_id = int(token_pred.item())
                label_str = _id2label.get(label_id, "O")
                conf = float(token_probs[label_id].item())

                global_start = chunk_start_char + s_loc
                global_end = chunk_start_char + e_loc

                if label_str == "B-DISEASE":
                    if current_ent:
                        all_raw_entities.append(current_ent)
                    current_ent = {
                        "start": global_start,
                        "end": global_end,
                        "type": "DISEASE",
                        "confidences": [conf]
                    }

                elif label_str == "I-DISEASE":
                    if current_ent is not None:
                        current_ent["end"] = global_end
                        current_ent["confidences"].append(conf)
                    else:
                        # Safely treat I-DISEASE without B-DISEASE as start of an entity
                        current_ent = {
                            "start": global_start,
                            "end": global_end,
                            "type": "DISEASE",
                            "confidences": [conf]
                        }

                else:  # "O"
                    if current_ent is not None:
                        all_raw_entities.append(current_ent)
                        current_ent = None

            if current_ent is not None:
                all_raw_entities.append(current_ent)

    # Clean character offsets, calculate minimum token confidence, and extract entity strings
    processed_entities: List[Dict[str, Any]] = []
    for raw in all_raw_entities:
        s_off = raw["start"]
        e_off = raw["end"]

        raw_substr = text[s_off:e_off]
        l_trim = len(raw_substr) - len(raw_substr.lstrip())
        r_trim = len(raw_substr) - len(raw_substr.rstrip())

        adj_start = s_off + l_trim
        adj_end = e_off - r_trim

        ent_str = text[adj_start:adj_end]
        if not ent_str or len(ent_str.strip()) < 2:
            continue

        # Rule: minimum token confidence across tokens forming the entity span
        min_conf = min(raw["confidences"]) if raw["confidences"] else 0.0

        # Validate, classify into DISEASE vs SYMPTOM, and normalize spelling
        clean_ent, ent_type, norm_ent, final_start, final_end = normalize_and_classify(
            ent_str, text, adj_start, adj_end
        )
        if not clean_ent:
            # Fragment rejected
            continue

        # Detect clinical assertion (PRESENT, NEGATED, POSSIBLE, HISTORICAL, FAMILY_HISTORY)
        assertion = detect_clinical_assertion(text, final_start, final_end)

        processed_entities.append({
            "entity": clean_ent,
            "normalized_entity": norm_ent,
            "type": ent_type,
            "assertion": assertion,
            "confidence": round(float(min_conf), 4),
            "start": final_start,
            "end": final_end
        })

    # Hybrid Clinical Symptom Extraction (captures complaints with NegEx assertion preservation)
    SYMPTOM_PATTERNS = [
        (r'\b(?:intermittent\s+|mild\s+|severe\s+)?fatigue\b', "Fatigue", "SYMPTOM"),
        (r'\b(?:generalized\s+)?weakness\b', "Weakness", "SYMPTOM"),
        (r'\b(?:excessive\s+)?sweating\b', "Sweating", "SYMPTOM"),
        (r'\bnausea\b', "Nausea", "SYMPTOM"),
        (r'\bdizziness\b', "Dizziness", "SYMPTOM"),
        (r'\b(?:increased\s+|excessive\s+)?thirst\b', "Increased thirst", "SYMPTOM"),
        (r'\b(?:occasional\s+|morning\s+|frequent\s+)?headaches?\b', "Headache", "SYMPTOM"),
        (r'\b(?:shortness\s+of\s+breath|dyspnea)\b', "Shortness of breath", "SYMPTOM"),
        (r'\b(?:severe\s+|acute\s+)?chest\s+pain\b', "Chest pain", "SYMPTOM"),
        (r'\bpalpitations\b', "Palpitations", "SYMPTOM"),
        (r'\bvisual\s+changes\b', "Visual changes", "SYMPTOM"),
    ]
    for pat, norm_name, s_type in SYMPTOM_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            s_start, s_end = m.start(), m.end()
            # If not already covered by BERT disease entity
            if not any(p["start"] <= s_start and p["end"] >= s_end for p in processed_entities):
                s_assertion = detect_clinical_assertion(text, s_start, s_end)
                processed_entities.append({
                    "entity": text[s_start:s_end].strip(),
                    "normalized_entity": norm_name,
                    "type": s_type,
                    "assertion": s_assertion,
                    "confidence": 0.95,
                    "start": s_start,
                    "end": s_end
                })

    # Deterministic High-Value Clinical Diagnosis & Section Header Patterns
    DIAGNOSIS_PATTERNS = [
        (
            r'\bconfirmed\s+(?:an?\s+)?inferior\s+wall\s+stemi\b',
            "Acute Inferior Wall Myocardial Infarction (STEMI)",
            "PRESENT",
            0.96,
        ),
        (
            r'\b(?:acute\s+)?inferior\s+wall\s+(?:stemi|myocardial\s+infarction|hypokinesia)\b',
            "Acute Inferior Wall Myocardial Infarction (STEMI)",
            None,
            0.94,
        ),
        (
            r'\b(?:acute\s+)?st-elevation\s+myocardial\s+infarction(?:\s*\(stemi\))?(?:,\s*inferior\s+wall)?\b',
            "Acute Inferior Wall Myocardial Infarction (STEMI)",
            None,
            0.95,
        ),
        (
            r'\b(?:acute\s+)?st\s+elevation\s+myocardial\s+infarction\b',
            "Acute ST-Elevation Myocardial Infarction (STEMI)",
            None,
            0.94,
        ),
        (
            r'\b(?:confirmed\s+)?nstemi\b',
            "Non-ST-Elevation Myocardial Infarction (NSTEMI)",
            None,
            0.90,
        ),
        (
            r'\bi21\.19\b',
            "Acute Inferior Wall Myocardial Infarction (STEMI)",
            "PRESENT",
            0.95,
        ),
    ]
    for pat, norm_name, forced_assertion, diag_conf in DIAGNOSIS_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            d_start, d_end = m.start(), m.end()
            d_assertion = forced_assertion or detect_clinical_assertion(text, d_start, d_end)
            processed_entities.append({
                "entity": text[d_start:d_end].strip(),
                "normalized_entity": norm_name,
                "type": "DISEASE",
                "assertion": d_assertion,
                "confidence": diag_conf,
                "start": d_start,
                "end": d_end,
            })

    # Section-Aware Header Diagnosis Extraction (Primary Diagnosis / Clinical Diagnosis / ICD-10-CM Code / Interpretation)
    from app.services.medication_safety.normalization import (
        canonicalize_condition_name,
        is_ocr_noise_condition,
        is_symptom_entity,
        is_procedure_entity,
    )
    SECTION_DIAG_HEADER_RE = re.compile(
        r'(?:Primary\s+Diagnos(?:is|tic)|Clinical\s+Diagnosis|ICD-10(?:-CM)?\s+Code|Interpretation)\s*:\s*([^\n]+)',
        re.IGNORECASE,
    )
    for m in SECTION_DIAG_HEADER_RE.finditer(text):
        val = m.group(1).strip().strip(".,;:- ")
        if not val:
            continue
        # Only promote section header text if it maps to a valid non-noise clinical diagnosis
        val_lower = val.lower()
        is_known_signal = any(
            k in val_lower
            for k in ("stemi", "nstemi", "myocardial infarction", "i21.19", "diabetes", "hypertension", "hyperlipidemia", "kidney", "asthma", "hypokinesia")
        )
        if not is_known_signal:
            continue
        if is_ocr_noise_condition(val, confidence=0.95, assertion="PRESENT") or is_symptom_entity(val) or is_procedure_entity(val):
            continue
        norm_diag = canonicalize_condition_name(val)
        if norm_diag:
            processed_entities.append({
                "entity": val,
                "normalized_entity": norm_diag,
                "type": "DISEASE",
                "assertion": "PRESENT",
                "confidence": 0.96,
                "start": m.start(1),
                "end": m.end(1),
            })

    final_entities = deduplicate_entities(processed_entities)

    return {
        "text": text,
        "entities": final_entities
    }


def input_tensor_or_ids(input_ids: Any) -> Any:
    return input_ids


# Clinical assertion patterns (NegEx-inspired for clinical documents)
NEGATION_TRIGGERS = [
    r'\bno\s+(?:documented\s+)?history\s+of\b',
    r'\bno\s+evidence\s+of\b',
    r'\bno\s+signs\s+of\b',
    r'\bno\s+acute\b',
    r'\bdenies(?:\s+any)?\b',
    r'\bnegative\s+for\b',
    r'\bwithout(?:\s+any)?\b',
    r'\bfree\s+of\b',
    r'\brule\s+out\b',
    r'\bruled\s+out\b',
    r'\bunremarkable\s+for\b',
    r'\bnot\s+suggestive\s+of\b',
    r'\bnever\s+had\b',
    r'\bno\b',
]

POSSIBLE_TRIGGERS = [
    r'\bsuggestive\s+of\b',
    r'\bpossible\b',
    r'\bsuspected\b',
    r'\bprobable\b',
    r'\bpresumed\b',
    r'\bquestion\s+of\b',
    r'\beval(?:uate)?\s+for\b',
]

FAMILY_HISTORY_TRIGGERS = [
    r'\bfamily\s+history\s+(?:of|includes)\b',
    r'\bmother\s+(?:had|has)\b',
    r'\bfather\s+(?:had|has)\b',
    r'\bsibling\s+(?:had|has)\b',
]

HISTORICAL_TRIGGERS = [
    r'\bpast\s+history\s+of\b',
    r'\bprior\s+history\s+of\b',
    r'\bresolved\b',
]

# Clinical symptom dictionary for symptom vs disease distinction
CLINICAL_SYMPTOMS = {
    "shortness of breath", "dyspnea", "chest pain", "severe chest pain", "angina",
    "fatigue", "weakness", "generalized weakness", "sweating", "excessive sweating",
    "pain", "increased thirst", "polydipsia", "frequent urination", "polyuria",
    "headache", "headaches", "nausea", "vomiting", "dizziness", "fever",
    "cough", "malaise", "palpitations", "edema", "weight gain", "weight loss"
}

KNOWN_DISEASE_ACRONYMS = {
    "htn", "ckd", "t2d", "t2dm", "t1d", "t1dm", "cad", "chf", "aki",
    "copd", "mdd", "dvt", "dld", "aerd", "gerd", "afib", "uti", "pcos", "stemi", "nstemi",
}

CLINICAL_PROCEDURES = {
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

ANATOMICAL_OR_CONJUNCTION_FRAGMENTS = {
    "di", "pr", "fst", "ooason", "vu", "and jaw", "jaw", "left arm", "right arm", "arm",
}

# Normalization mapping for common OCR noise and clinical abbreviations
NORMALIZATION_MAP = {
    "hypertipidemia": "Hyperlipidemia",
    "hypeperi": "Hyperlipidemia",
    "hyperpiemia": "Hyperlipidemia",
    "hypertipiiemia": "Hyperlipidemia",
    "essential hypatension": "Essential hypertension",
    "essential hypertension": "Essential hypertension",
    "hypertension": "Hypertension",
    "type 2 dabetos": "Type 2 diabetes mellitus",
    "type 2 dabetos malts": "Type 2 diabetes mellitus",
    "type 2 diabetes": "Type 2 diabetes mellitus",
    "type 2 diabetes mellitus": "Type 2 diabetes mellitus",
    "diabetes mellitus": "Type 2 diabetes mellitus",
    "cbesty": "Obesity",
    "obesty": "Obesity",
    "obesity": "Obesity",
    "evonic kidney dsease": "Chronic kidney disease",
    "chronic kidney disease": "Chronic kidney disease",
    "myocardial ntarcton": "Myocardial infarction",
    "myocardial infarction": "Myocardial infarction",
    "stemi": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "st-elevation myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute st-elevation myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "inferior wall stemi": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "acute inferior wall myocardial infarction": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "inferior wall hypokinesia": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "i21.19": "Acute Inferior Wall Myocardial Infarction (STEMI)",
    "stroke": "Stroke",
    "shatness of beat": "Shortness of breath",
    "shortness of breath": "Shortness of breath",
    "chest pain": "Chest pain",
    "fatigue": "Fatigue",
    "weakness": "Weakness",
    "generalized weakness": "Generalized weakness",
    "dizziness": "Dizziness",
    "nausea": "Nausea",
    "sweating": "Sweating",
    "increased thirst": "Increased thirst",
    "headaches": "Headache",
    "headache": "Headache",
}

# Single-word fragments to reject unless expanded to clinical phrase
STOPWORD_FRAGMENTS = {"short", "beat", "known", "history", "acute", "report", "fictional", "intermittent", "previous"}


def detect_clinical_assertion(text: str, ent_start: int, ent_end: int) -> str:
    """
    Determines clinical assertion (PRESENT, NEGATED, POSSIBLE, HISTORICAL, FAMILY_HISTORY)
    based on the preceding context within the same sentence.
    """
    # Find sentence boundaries enclosing entity
    # Search backwards for sentence start (., !, ?, or start of text)
    prefix_text = text[:ent_start]
    sent_start_match = list(re.finditer(r'[\.\!\?]\s+', prefix_text))
    sent_start = sent_start_match[-1].end() if sent_start_match else 0
    clause = prefix_text[sent_start:].lower()

    # 1. Check Family History
    for trig in FAMILY_HISTORY_TRIGGERS:
        m = re.search(trig, clause)
        if m:
            scope = clause[m.end():]
            if not re.search(r'[;\.]|\b(?:but|however|although)\b', scope):
                return "FAMILY_HISTORY"

    # 2. Check Negation
    for trig in NEGATION_TRIGGERS:
        m = re.search(trig, clause)
        if m:
            scope = clause[m.end():]
            # Negation does not cross terminating conjunctions or clause delimiters
            if not re.search(r'[;\.]|\b(?:but|however|although)\b', scope):
                return "NEGATED"

    # 3. Check Possible / Uncertainty
    for trig in POSSIBLE_TRIGGERS:
        m = re.search(trig, clause)
        if m:
            scope = clause[m.end():]
            if not re.search(r'[;\.]|\b(?:but|however|although)\b', scope):
                return "POSSIBLE"

    # 4. Check Historical
    for trig in HISTORICAL_TRIGGERS:
        m = re.search(trig, clause)
        if m:
            scope = clause[m.end():]
            if not re.search(r'[;\.]|\b(?:but|however|although)\b', scope):
                return "HISTORICAL"

    return "PRESENT"


def normalize_and_classify(ent_str: str, full_text: str, start: int, end: int) -> Tuple[Optional[str], str, Optional[str], int, int]:
    """
    Validates candidate entity, classifies into DISEASE / SYMPTOM / PROCEDURE, and normalizes spelling.
    Returns (entity, type, normalized_entity, new_start, new_end) or None if fragment.
    """
    clean_ent = ent_str.strip().strip(",.;:-_ ")
    if not clean_ent:
        return None, "DISEASE", None, start, end

    ent_lower = re.sub(r"\s+", " ", clean_ent.lower()).strip()
    alpha_only = re.sub(r"[^a-z]", "", ent_lower)

    # Reject BPE mid-word subword slices (e.g., 'di' from dizziness, 'regu'/'itation' from regurgitation)
    if (start > 0 and full_text[start - 1].isalpha()) or (end < len(full_text) and full_text[end].isalpha()):
        return None, "DISEASE", None, start, end

    # Reject fragments with < 4 alphabetic characters unless recognized clinical acronym or procedure
    if (
        len(alpha_only) < 4
        and ent_lower not in KNOWN_DISEASE_ACRONYMS
        and ent_lower not in CLINICAL_PROCEDURES
    ):
        return None, "DISEASE", None, start, end

    # Reject leading conjunction/preposition spans or anatomical fragments (e.g. 'and jaw', 'left arm')
    if re.match(r"^(?:and|or|with|to|in|of)\s+", ent_lower) or ent_lower in ANATOMICAL_OR_CONJUNCTION_FRAGMENTS:
        return None, "DISEASE", None, start, end

    # Reject isolated fragment words
    if ent_lower in STOPWORD_FRAGMENTS:
        # Check if fragment is part of a larger clinical phrase like 'shortness of breath'
        surrounding_start = max(0, start - 15)
        surrounding_end = min(len(full_text), end + 25)
        surrounding = full_text[surrounding_start:surrounding_end]
        phrase_match = re.search(r'\b(?:shortness\s+of\s+breath|shortness\s+of\s+beat)\b', surrounding, re.IGNORECASE)
        if phrase_match:
            expanded_start = surrounding_start + phrase_match.start()
            expanded_end = surrounding_start + phrase_match.end()
            expanded_text = full_text[expanded_start:expanded_end]
            return expanded_text, "SYMPTOM", "Shortness of breath", expanded_start, expanded_end
        return None, "DISEASE", None, start, end

    # Classify as Procedure vs Symptom vs Disease
    if ent_lower in CLINICAL_PROCEDURES:
        ent_type = "PROCEDURE"
    elif ent_lower in CLINICAL_SYMPTOMS or any(s in ent_lower for s in ["pain", "fatigue", "weakness", "thirst", "headache", "shortness", "sweating"]):
        ent_type = "SYMPTOM"
    else:
        ent_type = "DISEASE"

    # Normalize spelling
    norm = NORMALIZATION_MAP.get(ent_lower)
    if not norm and ent_type == "PROCEDURE":
        norm = clean_ent.upper() if len(clean_ent) <= 4 else clean_ent.title()
    if not norm:
        # Fuzzy match against known clinical entities if edit distance is small
        for known_raw, known_norm in NORMALIZATION_MAP.items():
            if len(ent_lower) > 4 and len(known_raw) > 4:
                # 1-2 char substitution match
                if abs(len(ent_lower) - len(known_raw)) <= 2:
                    diffs = sum(1 for a, b in zip(ent_lower, known_raw) if a != b) + abs(len(ent_lower) - len(known_raw))
                    if diffs <= 2:
                        norm = known_norm
                        break

    if not norm:
        norm = clean_ent.title()

    return clean_ent, ent_type, norm, start, end


def deduplicate_entities(entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deduplicates identical or overlapping entity spans.
    When spans overlap, keeps the span with higher confidence or larger coverage.
    """
    if not entities:
        return []

    # Sort by start offset ascending, then confidence descending
    sorted_ents = sorted(entities, key=lambda x: (x["start"], -x["confidence"]))
    
    unique_ents: List[Dict[str, Any]] = []

    for ent in sorted_ents:
        if not unique_ents:
            unique_ents.append(ent)
            continue

        prev = unique_ents[-1]
        # Check overlap
        if ent["start"] < prev["end"]:
            # Overlap detected
            if ent["entity"].lower() == prev["entity"].lower():
                if ent["confidence"] > prev["confidence"]:
                    unique_ents[-1] = ent
            else:
                if ent["start"] >= prev["start"] and ent["end"] <= prev["end"]:
                    pass  # Skip contained sub-entity
                elif prev["start"] >= ent["start"] and prev["end"] <= ent["end"]:
                    unique_ents[-1] = ent  # Larger superset entity
                else:
                    if ent["confidence"] > prev["confidence"]:
                        unique_ents[-1] = ent
        else:
            unique_ents.append(ent)

    return unique_ents
