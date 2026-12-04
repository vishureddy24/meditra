"""FastAPI inference service for Bio_ClinicalBERT disease NER."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoModelForTokenClassification, AutoTokenizer

MODEL_NAME = "Bio_ClinicalBERT-NCBI-Disease-NER"
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "medical_ner"
LABELS = {0: "O", 1: "B-DISEASE", 2: "I-DISEASE"}

class ExtractRequest(BaseModel):
    text: str | None = Field(default=None, description="Clinical text to analyze")
    patient_id: str | None = None
    report_id: str | None = None
    cleaned_ocr: str | list[Any] | None = None
    structured_json: dict[str, Any] | None = None

class Entity(BaseModel):
    text: str
    entity_type: str
    start: int
    end: int
    confidence: float

class ExtractResponse(BaseModel):
    entities: list[Entity]
    model: str = MODEL_NAME
    patient_id: str | None = None
    report_id: str | None = None

class ServiceState:
    tokenizer = None
    model = None
    device = torch.device("cpu")

state = ServiceState()

def resolve_text(request: ExtractRequest) -> str:
    if request.text and request.text.strip():
        return request.text
    if isinstance(request.cleaned_ocr, str) and request.cleaned_ocr.strip():
        return request.cleaned_ocr
    if isinstance(request.cleaned_ocr, list):
        parts = []
        for section in request.cleaned_ocr:
            if isinstance(section, dict) and section.get("cleaned_text"):
                parts.append(str(section["cleaned_text"]))
            elif isinstance(section, str) and section.strip():
                parts.append(section)
        if parts:
            return "\n".join(parts)
    raise HTTPException(status_code=422, detail="Provide non-empty text or cleaned_ocr")

@asynccontextmanager
async def lifespan(app: FastAPI):
    if not (MODEL_DIR / "config.json").is_file():
        raise RuntimeError(f"Trained model not found at {MODEL_DIR}; run train_ner.py first")
    state.tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), use_fast=True)
    state.model = AutoModelForTokenClassification.from_pretrained(str(MODEL_DIR))
    state.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    state.model.to(state.device).eval()
    yield
    state.model = None
    state.tokenizer = None

app = FastAPI(title="MediGraph AI Medical Entity Extraction Agent", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "healthy", "model": MODEL_NAME}

@app.post("/extract/entities", response_model=ExtractResponse)
def extract_entities(request: ExtractRequest):
    text = resolve_text(request)
    if state.model is None or state.tokenizer is None:
        raise HTTPException(status_code=503, detail="NER model is not loaded")
    encoded = state.tokenizer(text, return_tensors="pt", return_offsets_mapping=True, truncation=True, max_length=512)
    offsets = encoded.pop("offset_mapping")[0].tolist()
    encoded = {key: value.to(state.device) for key, value in encoded.items()}
    with torch.inference_mode():
        probabilities = torch.softmax(state.model(**encoded).logits, dim=-1)[0]
    predictions = probabilities.argmax(dim=-1).tolist()
    entities = []
    current = None
    for index, (label_id, (start, end)) in enumerate(zip(predictions, offsets)):
        label = LABELS.get(label_id, "O")
        if start == end or not label.endswith("DISEASE"):
            if current:
                entities.append(current)
                current = None
            continue
        prefix = label[:1]
        if prefix == "B" or current is None:
            if current:
                entities.append(current)
            current = {"text": text[start:end], "entity_type": "DISEASE", "start": start, "end": end, "confidence": [float(probabilities[index, label_id])]}
        else:
            current["end"] = end
            current["text"] = text[current["start"]:end]
            current["confidence"].append(float(probabilities[index, label_id]))
    if current:
        entities.append(current)
    for entity in entities:
        entity["confidence"] = round(sum(entity["confidence"]) / len(entity["confidence"]), 6)
    return ExtractResponse(entities=entities, patient_id=request.patient_id, report_id=request.report_id)
