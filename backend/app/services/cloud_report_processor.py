"""
Cloud-native medical report processing fallback using PyMuPDF + Pillow + Gemini Vision.

Used automatically when the local/remote n8n OCR webhook engine is unreachable
or unconfigured in cloud deployments (e.g. Render).
"""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image as PILImage

from app.config import get_settings
from app.database import patient_profiles_collection
from app.database.neo4j_connection import save_patient_graph_nodes
from app.services.report_service import update_report_status

logger = logging.getLogger(__name__)

_MAX_IMAGE_EDGE = 1800
_MAX_PDF_PAGES = 5

_EXTRACTION_PROMPT = """You are a clinical document OCR and medical entity extraction engine.
Read the attached medical report page(s) carefully and return a single valid JSON object with EXACTLY these keys:
{
  "clean_text": "<verbatim transcription of the full medical report preserving headings, patient metadata, vitals (including Blood Pressure X/Y mmHg), lab test names with numeric values/units/reference ranges, diagnoses, symptoms, procedures, and prescribed medications with dosage/frequency>",
  "disease_entities": [
    {
      "entity": "<exact condition/symptom/procedure phrase from report>",
      "type": "DISEASE | SYMPTOM | PROCEDURE",
      "normalized_name": "<standardized medical term>",
      "assertion": "PRESENT | ABSENT | POSSIBLE | HISTORICAL",
      "confidence": 0.95
    }
  ],
  "standardized_entities": [
    {
      "entity_type": "DISEASE | MEDICINE | SYMPTOM | PROCEDURE | LAB_TEST",
      "source_text": "<exact phrase from report>",
      "standardized_name": "<canonical generic drug name, disease name, or lab name>",
      "dosage": "<dosage and frequency if medicine, or null>",
      "status": "<active / currently_prescribed / discontinued / historical if medicine, or null>",
      "assertion": "PRESENT | ABSENT | POSSIBLE | HISTORICAL",
      "source_confidence": 0.95
    }
  ]
}
Rules:
- Never fabricate values, test results, conditions, or medications that are not visibly present in the report.
- Output strictly valid JSON with no extra commentary."""


def _resize_rgb(img: PILImage.Image) -> PILImage.Image:
    rgb = img.convert("RGB")
    rgb.thumbnail((_MAX_IMAGE_EDGE, _MAX_IMAGE_EDGE), PILImage.Resampling.LANCZOS)
    return rgb


def _load_report_pages(file_path: Path, mime_type: str) -> Tuple[List[PILImage.Image], str, int]:
    """Loads page images (resized for memory safety) and any embedded PDF text."""
    is_pdf = (mime_type or "").lower() == "application/pdf" or file_path.suffix.lower() == ".pdf"
    if is_pdf:
        import fitz  # PyMuPDF

        images: List[PILImage.Image] = []
        text_chunks: List[str] = []
        with fitz.open(str(file_path)) as doc:
            page_count = len(doc)
            for idx, page in enumerate(doc):
                if idx >= _MAX_PDF_PAGES:
                    break
                page_text = (page.get_text("text") or "").strip()
                if page_text:
                    text_chunks.append(page_text)
                pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                pil_page = PILImage.frombytes("RGB", [pix.width, pix.height], pix.samples)
                images.append(_resize_rgb(pil_page))
        return images, "\n\n".join(text_chunks).strip(), max(1, page_count)

    with PILImage.open(str(file_path)) as img:
        return [_resize_rgb(img)], "", 1


def _parse_json_payload(raw_text: str) -> Dict[str, Any]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()
    parsed = json.loads(cleaned)
    return parsed if isinstance(parsed, dict) else {}


def _extract_with_gemini_sync(
    images: List[PILImage.Image],
    embedded_text: str,
    api_key: str,
    model_name: str,
) -> Dict[str, Any]:
    import google.generativeai as genai

    genai.configure(api_key=api_key)
    prompt = _EXTRACTION_PROMPT
    if embedded_text:
        prompt = f"{_EXTRACTION_PROMPT}\n\nEmbedded PDF text for cross-verification:\n{embedded_text[:12000]}"

    model = genai.GenerativeModel(
        model_name=model_name or "gemini-2.5-flash",
        generation_config=genai.types.GenerationConfig(
            temperature=0.1,
            max_output_tokens=4096,
            response_mime_type="application/json",
        ),
    )

    content: List[Any] = [prompt, *images]
    last_exc: Optional[Exception] = None
    for attempt in range(3):
        try:
            response = model.generate_content(content)
            text_out = getattr(response, "text", None) or ""
            if text_out.strip():
                return _parse_json_payload(text_out)
        except Exception as exc:
            last_exc = exc
            if "429" in str(exc) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise
    if last_exc:
        raise last_exc
    return {}


def _normalize_extracted_entities(
    raw_payload: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    disease_entities: List[Dict[str, Any]] = []
    for item in raw_payload.get("disease_entities") or []:
        if not isinstance(item, dict):
            continue
        ent_text = str(item.get("entity") or item.get("normalized_name") or "").strip()
        if not ent_text:
            continue
        disease_entities.append({
            "entity": ent_text,
            "type": str(item.get("type") or "DISEASE").upper(),
            "normalized_name": str(item.get("normalized_name") or ent_text).strip(),
            "assertion": str(item.get("assertion") or "PRESENT").upper(),
            "confidence": float(item.get("confidence") or 0.92),
        })

    standardized_entities: List[Dict[str, Any]] = []
    for item in raw_payload.get("standardized_entities") or []:
        if not isinstance(item, dict):
            continue
        std_name = str(item.get("standardized_name") or item.get("source_text") or "").strip()
        src_text = str(item.get("source_text") or std_name).strip()
        if not std_name:
            continue
        standardized_entities.append({
            "entity_type": str(item.get("entity_type") or "DISEASE").upper(),
            "source_text": src_text,
            "standardized_name": std_name,
            "dosage": item.get("dosage"),
            "status": item.get("status"),
            "assertion": str(item.get("assertion") or "PRESENT").upper(),
            "source_confidence": float(item.get("source_confidence") or 0.92),
        })

    return disease_entities, standardized_entities


async def process_report_with_cloud_fallback(report: Any) -> Dict[str, Any]:
    """
    Processes an uploaded medical report directly in-process using Gemini Vision
    and PyMuPDF, then persists entities, knowledge graph nodes, and analysis.
    """
    started = time.monotonic()
    settings = get_settings()
    report_id = report.file_id
    file_path = Path(report.file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            "Uploaded report file is no longer present on temporary server storage. Please re-upload the file."
        )

    await update_report_status(
        report_id, status_value="processing", stage_value="ocr", progress_value=40
    )

    images, embedded_text, page_count = await asyncio.to_thread(
        _load_report_pages, file_path, report.mime_type
    )

    clean_text = embedded_text
    disease_entities: List[Dict[str, Any]] = []
    standardized_entities: List[Dict[str, Any]] = []

    api_key = (settings.gemini_api_key or "").strip()
    if api_key:
        await update_report_status(
            report_id, status_value="processing", stage_value="entity_extraction", progress_value=65
        )
        extracted = await asyncio.to_thread(
            _extract_with_gemini_sync,
            images,
            embedded_text,
            api_key,
            settings.gemini_model_name or "gemini-2.5-flash",
        )
        clean_text = str(extracted.get("clean_text") or embedded_text or "").strip()
        disease_entities, standardized_entities = _normalize_extracted_entities(extracted)
    elif not clean_text:
        raise RuntimeError("Neither n8n OCR webhook nor GEMINI_API_KEY is available to process this report.")

    # Resolve patient display name for knowledge graph persistence
    patient_name = "Patient"
    try:
        profile_doc = await patient_profiles_collection().find_one({"uid": report.uid})
        if profile_doc:
            patient_name = str(profile_doc.get("full_name") or profile_doc.get("name") or "Patient")
    except Exception:
        pass

    await update_report_status(
        report_id, status_value="processing", stage_value="knowledge_graph", progress_value=80
    )
    try:
        await save_patient_graph_nodes(
            patient_id=report.uid,
            patient_name=patient_name,
            report_id=report_id,
            entities=standardized_entities,
            owner_user_id=report.uid,
        )
    except Exception as graph_err:
        logger.warning("Cloud fallback graph sync notice for %s: %s", report_id, graph_err)

    await update_report_status(
        report_id, status_value="processing", stage_value="saving", progress_value=92
    )

    from app.api.routes.pipeline_routes import PersistReportRequest, persist_report

    elapsed = round(time.monotonic() - started, 2)
    req = PersistReportRequest(
        patient_id=report.uid,
        patient_name=patient_name,
        report_id=report_id,
        owner_user_id=report.uid,
        clean_text=clean_text,
        raw_text=clean_text,
        disease_entities=disease_entities,
        standardized_entities=standardized_entities,
        ocr_confidence=0.94,
        page_count=page_count,
        processing_time=elapsed,
        metadata={"processor": "cloud_gemini_fallback"},
    )
    return await persist_report(req, current_user={"uid": report.uid})
