import httpx
from typing import List, Dict, Any
from config import settings

_local_ner_pipeline = None


def get_local_ner_pipeline():
    """
    Lazily loads the local Hugging Face NER pipeline.
    """
    global _local_ner_pipeline
    if _local_ner_pipeline is None:
        try:
            from transformers import pipeline
            import torch
            device = 0 if torch.cuda.is_available() else -1
            print(f"Initializing local NER pipeline for model: {settings.BIOBERT_MODEL} on device: {device}")
            _local_ner_pipeline = pipeline(
                "ner",
                model=settings.BIOBERT_MODEL,
                aggregation_strategy="simple",
                device=device
            )
        except ImportError as imp_err:
            raise RuntimeError(
                "Local model dependencies (torch, transformers) are not installed. "
                "Please run `pip install torch transformers` or configure a valid `HF_API_KEY` to use the HF Inference API."
            ) from imp_err
        except Exception as e:
            raise RuntimeError(f"Failed to load local NER model {settings.BIOBERT_MODEL}: {str(e)}")
    return _local_ner_pipeline


async def query_hf_ner_api(text: str) -> List[Dict[str, Any]]:
    """
    Queries Hugging Face Inference API for NER tags.
    Supports both authenticated and anonymous requests.
    """
    headers = {
        "Content-Type": "application/json"
    }
    if settings.HF_API_KEY:
        headers["Authorization"] = f"Bearer {settings.HF_API_KEY}"
        
    payload = {
        "inputs": text,
        "parameters": {
            "aggregation_strategy": "simple"
        }
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            settings.HF_INFERENCE_URL_BIOBERT,
            headers=headers,
            json=payload,
            timeout=30.0
        )
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 503:
            raise RuntimeError("Hugging Face NER model is currently loading on their servers (503). Please retry shortly.")
        else:
            raise RuntimeError(f"HF Inference API returned status {response.status_code}: {response.text}")


async def extract_medical_entities(text: str) -> List[Dict[str, Any]]:
    """
    Extracts medical entities from text using BioBERT / biomedical NER.
    Maps entities to standardized categories: Diagnosis, Prescription, Dosage.
    """
    if not text.strip():
        return []

    raw_entities = None
    api_error_msg = ""
    
    # 1. Try Hugging Face Inference API first (fast and resource-free)
    try:
        print("Attempting Hugging Face Inference API for Medical NER extraction...")
        raw_entities = await query_hf_ner_api(text)
        print("Successfully retrieved NER extraction from Hugging Face Inference API.")
    except Exception as api_err:
        api_error_msg = str(api_err)
        print(f"HF API NER extraction failed: {api_error_msg}. Attempting local NER pipeline fallback...")

    # 2. Fallback to local model execution
    if raw_entities is None:
        try:
            ner_pipe = get_local_ner_pipeline()
            raw_entities = ner_pipe(text)
            print("Successfully extracted NER using local model.")
        except Exception as local_err:
            raise RuntimeError(
                f"NER extraction failed. Hugging Face API error: {api_error_msg}. "
                f"Local fallback error: {str(local_err)}"
            )

    # 3. Postprocess and map entities
    mapped_entities = []
    
    # Define mapping to standard categories requested: Diagnosis, Prescription, Dosage
    label_mapping = {
        "medication": "Prescription",
        "disease_disorder": "Diagnosis",
        "dosage": "Dosage",
        "sign_symptom": "Diagnosis",
        "diagnostic_procedure": "Diagnostic_Procedure",
        "frequency": "Frequency",
        "duration": "Duration"
    }

    for ent in raw_entities:
        if not isinstance(ent, dict):
            continue
            
        raw_label = ent.get("entity_group", ent.get("entity", "unknown")).lower()
        word = ent.get("word", "").strip()
        score = float(ent.get("score", 0.0))
        start = int(ent.get("start", 0))
        end = int(ent.get("end", 0))
        
        standard_label = label_mapping.get(raw_label, raw_label.title())
        
        mapped_entities.append({
            "entity": word,
            "label": standard_label,
            "raw_label": raw_label.title(),
            "confidence": score,
            "start": start,
            "end": end
        })
        
    return mapped_entities
