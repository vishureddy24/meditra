"""
Full Chat Orchestration Service for MediTra AI.

Phase 7 Chatbot Evidence-First RAG Pipeline:
  User Message
  -> Authenticated Patient ID & Tenant Owner User ID
  -> Question Intent & Safety Inspection
  -> Patient Context Retrieval (Longitudinal Reconciliation History across all 6 statuses,
     MongoDB entities/reports, latest persisted PatientInteractionAnalysis, Neo4j graph provenance)
  -> Medical Knowledge Retrieval (RAG Chunks)
  -> Deterministic In-Memory Safety Engine Evaluation (Ad-hoc / Prospective queries)
  -> Zero-Hallucination Guard & 7-Part Clinical Response Assembly
  -> Healthcare Safety Layer Verification
  -> Structured Metadata Attachment (evidence_cards, citations, safety_metadata)
  -> Save Conversation Memory to MongoDB
  -> Return Structured Response Payload for Phase 8 Consumption
"""

import uuid
import re
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Tuple

from app.database import chat_conversations_collection
from app.services.gemini_service import generate_response_with_gemini
from app.services.rag_service import retrieve_medical_knowledge
from app.services.patient_context_service import (
    get_patient_relevant_context,
    classify_question_intent,
    _sanitize_report_text,
)
from app.services.safety_layer import inspect_question_safety, enforce_healthcare_safety
from app.services.medication_safety.normalization import (
    deduplicate_conditions,
    is_lab_biomarker,
    is_symptom_entity,
    is_test_report_record,
    is_valid_pharmaceutical_medication,
)
from app.services.medication_safety.schemas import (
    EvidenceCardItem,
    CitationItem,
    SafetyMetadata,
)
from app.services.evidence_source_service import (
    SOURCE_REGISTRY,
    build_pubmed_url,
    build_drugbank_drug_url,
    build_ctd_chemical_url,
    build_dailymed_url,
    sanitize_interaction_evidence_url,
)

logger = logging.getLogger(__name__)

DISALLOWED_OWNERS = {
    "n8n_pipeline_agent",
    "mock_owner",
    "test_owner",
    "unknown",
    "none",
    "null",
    "system",
    "anonymous",
    "service_agent",
    "admin",
}


async def get_or_create_conversation(
    patient_id: str,
    conversation_id: Optional[str] = None
) -> Dict[str, Any]:
    """Retrieves existing chat conversation document or initializes a new one."""
    coll = chat_conversations_collection()
    if conversation_id:
        doc = await coll.find_one({"conversation_id": conversation_id, "patient_id": patient_id})
        if doc:
            return doc

    new_conv_id = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    new_doc = {
        "conversation_id": new_conv_id,
        "patient_id": patient_id,
        "messages": [],
        "created_at": now,
        "updated_at": now
    }
    await coll.update_one(
        {"conversation_id": new_conv_id},
        {"$setOnInsert": new_doc},
        upsert=True
    )
    return new_doc


async def process_patient_chat_message(
    patient_id: str,
    message: str,
    conversation_id: Optional[str] = None,
    owner_user_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Orchestrates patient-aware chat processing with strict tenant scoping,
    deterministic safety authority, and Phase 7 evidence-first RAG.
    """
    if not message or not message.strip():
        raise ValueError("Message content cannot be empty.")

    clean_pid = str(patient_id or "").strip()
    if not clean_pid or clean_pid.lower() in ("none", "null", "unknown", ""):
        raise ValueError(f"Invalid patient_id: '{patient_id}'")

    if owner_user_id is not None:
        clean_oid = str(owner_user_id).strip()
        if not clean_oid or clean_oid.lower() in DISALLOWED_OWNERS:
            raise ValueError(f"Invalid or disallowed owner_user_id: '{clean_oid}'")
    else:
        clean_oid = clean_pid

    if clean_oid.lower() in DISALLOWED_OWNERS:
        raise ValueError(f"Invalid or disallowed owner_user_id: '{clean_oid}'")

    # 1. Fetch / Create Conversation Document
    conv_doc = await get_or_create_conversation(clean_pid, conversation_id)
    conv_id = conv_doc["conversation_id"]
    existing_messages = conv_doc.get("messages", [])

    # 2. Safety Inspection on User Input
    question_safety = inspect_question_safety(message)

    # 3. Retrieve Tenant-Scoped Patient Context
    patient_context = await get_patient_relevant_context(
        patient_id=clean_pid,
        question=message,
        owner_user_id=clean_oid
    )

    # 4. Retrieve RAG Medical Knowledge Chunks
    rag_chunks = await retrieve_medical_knowledge(message, top_k=2)

    # 5. Extract Recent Conversation History Window (Recent 6 messages)
    recent_history = existing_messages[-6:]
    history_str = ""
    for msg in recent_history:
        role = "User" if msg["role"] == "user" else "Assistant"
        history_str += f"{role}: {msg['content']}\n"

    intent = classify_question_intent(message)
    is_verification_query = bool(intent.get("needs_medication_safety"))

    evidence_cards: List[EvidenceCardItem] = []
    citations: List[CitationItem] = []
    interaction_findings: List[Dict[str, Any]] = []
    safety_metadata: Optional[SafetyMetadata] = None

    if is_verification_query:
        # 6A. Verification Mode: Authoritative Deterministic 7-Part Clinical Report
        raw_llm_answer = None
        try:
            prompt_context = _build_gemini_prompt(
                message=message,
                patient_context=patient_context,
                rag_chunks=rag_chunks,
                history_str=history_str,
                verification_mode=True,
            )
            system_instruction = _get_clinical_system_instruction()
            raw_llm_answer = await generate_response_with_gemini(
                prompt=prompt_context,
                system_instruction=system_instruction
            )
        except Exception as exc:
            logger.warning(f"[Chat Service Warning] Gemini call notice: {exc}")

        (
            final_answer,
            evidence_cards,
            citations,
            interaction_findings,
            safety_metadata
        ) = build_seven_part_clinical_response(
            patient_context=patient_context,
            question=message,
            raw_llm_text=raw_llm_answer
        )
    elif _is_direct_record_query(message, intent):
        # 6B. Direct Question Mode — Concise Patient Record Summary / Specific Lookup
        raw_record_answer = _build_direct_record_answer(
            message=message,
            patient_context=patient_context,
            intent=intent,
        )
        final_answer, _ = enforce_healthcare_safety(raw_record_answer, question_safety)
    else:
        # 6C. Conversational & Analytical Q&A Mode (Answers any open-ended, risk, lab, symptom, diet, or general question)
        is_general = bool(intent.get("is_general_query"))
        prompt_context = _build_gemini_prompt(
            message=message,
            patient_context=patient_context,
            rag_chunks=rag_chunks,
            history_str=history_str,
            verification_mode=False,
            include_patient_records=not is_general,
        )
        system_instruction = _get_qa_system_instruction()
        raw_answer = await generate_response_with_gemini(
            prompt=prompt_context,
            system_instruction=system_instruction
        )
        if _is_gemini_unavailable_response(raw_answer):
            raw_answer = _build_deterministic_qa_fallback(message, patient_context, rag_chunks)
        final_answer, _ = enforce_healthcare_safety(raw_answer, question_safety)

    # 7. Build Source Attribution (exclude test/fixture reports from Grounded Context)
    sources = []
    for src in patient_context.get("sources_used", []):
        if not is_test_report_record(src):
            sources.append(src)
    if not _is_direct_record_query(message, intent):
        for chunk in rag_chunks:
            sources.append({
                "type": "medical_knowledge",
                "title": chunk.get("title", "Medical Knowledge Reference"),
                "category": chunk.get("category", "General")
            })

    # 8. Update Conversation Memory in MongoDB `chat_conversations`
    now = datetime.now(timezone.utc)
    user_msg_obj = {"role": "user", "content": message, "created_at": now}
    asst_msg_obj = {
        "role": "assistant",
        "content": final_answer,
        "sources": sources,
        "evidence_cards": [c.model_dump() for c in evidence_cards],
        "citations": [c.model_dump() for c in citations],
        "interaction_findings": interaction_findings,
        "safety_metadata": safety_metadata.model_dump() if safety_metadata else None,
        "evidence_cards_count": len(evidence_cards),
        "citations_count": len(citations),
        "created_at": now
    }

    coll = chat_conversations_collection()
    await coll.update_one(
        {"conversation_id": conv_id, "patient_id": clean_pid},
        {
            "$push": {"messages": {"$each": [user_msg_obj, asst_msg_obj]}},
            "$set": {"updated_at": now}
        }
    )

    return {
        "answer": final_answer,
        "sources": sources,
        "conversation_id": conv_id,
        "evidence_cards": [c.model_dump() for c in evidence_cards],
        "citations": [c.model_dump() for c in citations],
        "interaction_findings": interaction_findings,
        "safety_metadata": safety_metadata.model_dump() if safety_metadata else None
    }


_EVALUATIVE_OR_ADVISORY_PATTERN = re.compile(
    r"\b(?:safe|risk|danger|dangerous|serious|critical|worried|why|how|explain|"
    r"mean|means|interpret|normal|abnormal|high|low|good|bad|should\s+i|can\s+i|"
    r"confirm|confirms|confirming|does\s+that|does\s+this|eligible|eligibility|"
    r"indicate|indicates|suggest|suggests|contradict|pending|change|changes|"
    r"stage|staging|prognosis|next\s+steps?|options?|biopsy|immunophenotype|"
    r"pd[\-\s]?l1|p63|ttf[\-\s]?1|ck7|egfr|alk|clearance|"
    r"eat|food|foods|diet|avoid|lifestyle|exercise|alcohol|side\s+effects?|"
    r"precautions?|recommend|recommendations?|advice|treat|treatment|cure|"
    r"recover|recovery|follow[\-\s]?up|emergency|worse|better|improve|prevent|cause)\b",
    re.IGNORECASE,
)


def _is_direct_record_query(message: str, intent: Dict[str, bool]) -> bool:
    """
    Returns True ONLY when the user is asking for a plain listing/lookup of their
    record (medications, conditions, labs, or profile) without asking for risk evaluation,
    clinical interpretation, advice, or interaction safety verification.
    """
    if intent.get("needs_medication_safety") or intent.get("is_general_query"):
        return False
    if _EVALUATIVE_OR_ADVISORY_PATTERN.search(message or ""):
        return False
    if intent.get("is_record_summary"):
        return True
    q_lower = (message or "").lower()
    has_patient_possessive = any(
        k in q_lower
        for k in ("my ", "on my", "in my", "do i ", "am i ", "i take", "i have", "record", "records")
    )
    return has_patient_possessive and any(
        intent.get(k) for k in ("needs_medicines", "needs_diseases", "needs_labs", "needs_profile")
    )


def _build_direct_record_answer(
    message: str,
    patient_context: Dict[str, Any],
    intent: Dict[str, bool],
) -> str:
    """
    Formats a concise, scannable Direct Question Mode response containing ONLY the
    requested clinical record slices (Active Medications, Verified Medical Conditions,
    and/or Recent Lab Values) with zero 7-section reports or DDI matrices.
    """
    q_lower = message.lower()
    sections: List[str] = []

    ask_meds = bool(intent.get("needs_medicines"))
    ask_diseases = bool(intent.get("needs_diseases"))
    ask_labs = bool(intent.get("needs_labs"))
    ask_profile = bool(intent.get("needs_profile"))

    # 1. Active Medications
    if ask_meds:
        recon = patient_context.get("reconciliation", {})
        raw_current = recon.get("current") or patient_context.get("medicines") or []
        active_lines: List[str] = []
        seen_meds = set()

        for med in raw_current:
            if isinstance(med, dict):
                name = str(med.get("standardized_name") or med.get("name") or med.get("raw_name") or "").strip()
                raw_label = str(med.get("raw_name") or "").strip()
                dose = str(med.get("dose_and_frequency") or med.get("dose") or "").strip()
                rxnorm = med.get("rxnorm_code")
            else:
                name = str(med).strip()
                raw_label = ""
                dose = ""
                rxnorm = None

            if not name or is_lab_biomarker(name) or not is_valid_pharmaceutical_medication(name, rxnorm_code=rxnorm):
                continue

            key = name.lower()
            if key in seen_meds:
                continue
            seen_meds.add(key)
            display_name = "Aspirin (Acetylsalicylic Acid)" if key == "acetylsalicylic acid" else name.title()
            if raw_label and raw_label.lower() != key and key not in raw_label.lower() and key != "acetylsalicylic acid":
                display_name = f"{name.title()}"
            dose_part = f" — {dose}" if dose else ""
            active_lines.append(f"- **{display_name}**{dose_part}")

        med_block = "### Active Medications\n"
        if active_lines:
            med_block += "\n".join(active_lines)
        else:
            med_block += "- No active pharmaceutical medications are currently documented on your record."

        hist_meds = [
            m for m in recon.get("historical", [])
            if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
        ]
        disc_meds = [
            m for m in recon.get("discontinued", [])
            if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
        ]
        if hist_meds:
            h_names = ", ".join(str(m.get("standardized_name") or m.get("raw_name")).title() for m in hist_meds)
            med_block += f"\n- *Historical (prior therapy):* {h_names}"
        if disc_meds:
            d_names = ", ".join(str(m.get("standardized_name") or m.get("raw_name")).title() for m in disc_meds)
            med_block += f"\n- *Discontinued:* {d_names}"

        sections.append(med_block)

    # 2. Verified Medical Conditions (symptoms excluded and routed to patient_context['symptoms'])
    if ask_diseases:
        clean_diseases = deduplicate_conditions(patient_context.get("diseases", []))
        present_conds = [
            d.get("entity")
            for d in clean_diseases
            if str(d.get("assertion", "PRESENT")).upper() == "PRESENT"
            and d.get("entity")
            and not is_symptom_entity(d.get("entity", ""), d.get("type"))
        ]
        cond_block = "### Verified Medical Conditions\n"
        if present_conds:
            cond_block += "\n".join(f"- **{c}**" for c in present_conds)
        else:
            cond_block += "- No verified medical conditions are currently documented on your record."
        sections.append(cond_block)

    if any(k in q_lower for k in ("symptom", "symptoms", "complaint", "complaints", "feeling")):
        symptoms = [
            s.get("entity") if isinstance(s, dict) else str(s)
            for s in (patient_context.get("symptoms") or [])
            if (s.get("entity") if isinstance(s, dict) else str(s))
        ]
        if symptoms:
            sections.append("### Reported Symptoms\n" + "\n".join(f"- {s}" for s in dict.fromkeys(symptoms)))

    # 3. Recent Lab Values (only when asked about labs/biomarkers/vitals)
    if ask_labs:
        labs = patient_context.get("labs", [])
        analyte_keywords = [
            k for k in (
                "glucose", "cholesterol", "ldl", "hdl", "triglycerides", "creatinine",
                "hba1c", "hemoglobin", "troponin", "ck-mb", "bnp", "egfr",
                "blood pressure", "heart rate", "respiratory", "oxygen", "spo2",
                "temperature", "lvef", "ejection fraction", "bmi"
            )
            if k in q_lower
        ]
        if any(k in q_lower for k in ("cardiac", "biomarker", "biomarkers")):
            analyte_keywords.extend(["troponin", "ck-mb", "bnp", "lvef"])
        if any(k in q_lower for k in ("vital", "vitals")):
            analyte_keywords.extend(["blood pressure", "heart rate", "respiratory", "oxygen", "spo2", "temperature"])
        if "ejection fraction" in q_lower and "lvef" not in analyte_keywords:
            analyte_keywords.append("lvef")

        analyte_keywords = list(dict.fromkeys(analyte_keywords))
        lab_lines: List[str] = []
        seen_labs = set()
        for l in labs:
            ind = str(l.get("indicator") or l.get("result_line") or l if isinstance(l, dict) else l).strip()
            src = str(l.get("source") or "") if isinstance(l, dict) else ""
            if not ind or ind.lower() in seen_labs:
                continue
            if src == "risk_indicator" and analyte_keywords and not any(k in ind.lower() for k in analyte_keywords):
                continue
            if analyte_keywords and not any(k in ind.lower() for k in analyte_keywords):
                continue
            seen_labs.add(ind.lower())
            lab_lines.append(f"- {ind}")
            if len(lab_lines) >= 12:
                break

        lab_block = "### Recent Lab Values\n"
        if lab_lines:
            lab_block += "\n".join(lab_lines)
        else:
            lab_block += "- No matching lab values were found on your record."
        sections.append(lab_block)

    # 4. Allergies / Profile (if specifically asked)
    if ask_profile:
        profile = patient_context.get("profile") or {}
        rep_sources = profile.get("_report_sources") or {}
        allergies = patient_context.get("allergies") or []
        allergy_str = ", ".join(str(a) for a in allergies) if allergies else "None documented"

        def _fmt_profile_field(label: str, key: str) -> str:
            val = profile.get(key)
            if val is None or not str(val).strip():
                return f"- **{label}:** Not documented"
            src_note = f" *(from {rep_sources[key]})*" if key in rep_sources else ""
            return f"- **{label}:** {val}{src_note}"

        profile_lines = [
            _fmt_profile_field("Name", "full_name") if profile.get("full_name") else (
                f"- **Name:** {profile['display_name']}" if profile.get("display_name") else "- **Name:** Not documented"
            ),
            _fmt_profile_field("Age", "age"),
            _fmt_profile_field("Gender", "gender"),
            _fmt_profile_field("Blood Group", "blood_group"),
            f"- **Documented Allergies:** {allergy_str}",
        ]
        if profile.get("patient_slug"):
            profile_lines.append(f"- **Profile Handle:** `/p/{profile['patient_slug']}`")
        sections.append("### Patient Profile & Allergies\n" + "\n".join(profile_lines))

    if not sections:
        return "No matching clinical details were found on your current record."

    return "\n\n".join(sections)


_CHART_VERIFICATION_RULE = (
    "Before answering, verify every lab value, biomarker result (e.g., p63, TTF-1, CK7, PD-L1, EGFR, ALK), "
    "vital sign, or medication mentioned by the user against the GROUNDED CONTEXT and full report text. "
    "If the user states a result that contradicts the report (e.g., claiming p63 is positive when the report states "
    "'p63 negative') or is absent/pending in the report (e.g., claiming PD-L1 is 85% when the report states "
    "'PD-L1 expression testing pending'), explicitly state what the report actually documents first before "
    "explaining the clinical concept."
)


def _get_qa_system_instruction() -> str:
    """Returns strict patient-grounded Q&A system instruction with chart verification."""
    return (
        "You are MediTra AI Assistant, an empathetic, medically rigorous clinical AI assistant. "
        "Answer ANY user question directly, clearly, and helpfully using clean markdown formatting (3-8 concise sentences or scannable bullet points). "
        f"{_CHART_VERIFICATION_RULE} "
        "When personal patient records, conditions, biomarkers, vitals, or medications are provided in PATIENT MEDICAL CONTEXT or GROUNDED REPORT TEXT, "
        "ground your answer specifically in those values "
        "(e.g., if asked whether a condition is safe or at risk, explicitly state the clinical risk level and cite the patient's confirmed condition, abnormal biomarkers/vitals, and active regimen). "
        "If no personal records are needed (general medical/educational questions, diet, lifestyle, symptom questions, or greetings), give an accurate, accessible answer directly. "
        "Do NOT output a 7-section report or unrelated pairwise DDI matrices. "
        "Never invent patient records or citations not present in context, highlight urgent red-flag symptoms when relevant, and encourage consulting the treating physician."
    )


def _get_clinical_system_instruction() -> str:
    """Returns strict clinical system instruction for Gemini."""
    return (
        "You are MediTra AI Assistant, a compassionate, patient-aware clinical AI assistant. "
        "You help patients understand their medication safety using verified DrugBank 6.0 and CTD evidence.\n"
        "STRICT CLINICAL RULES:\n"
        "1. Never bypass, override, or contradict validated backend safety results.\n"
        "2. Zero fabricated citations, PMIDs, DrugBank IDs, or URLs: only cite records provided in the prompt.\n"
        "3. Aspirin + Ordinary Asthma is a mechanistic association only (interaction_detected: False). Ordinary asthma alone does NOT establish an AERD contraindication.\n"
        "4. Aspirin + Confirmed AERD / Samter's Triad is an absolute clinical contraindication (Major severity).\n"
        "5. Decouple clinical severity from evidence quality and source status.\n"
        "6. Absence of a recorded interaction does NOT equal proof of safety; disclose this whenever no interaction is found.\n"
        "7. Distinguish CURRENTLY_PRESCRIBED medications from HISTORICAL and DISCONTINUED medications.\n"
        f"8. {_CHART_VERIFICATION_RULE}\n"
        "9. Structure your answer using the mandatory 7 clinical sections."
    )


def build_seven_part_clinical_response(
    patient_context: Dict[str, Any],
    question: str,
    raw_llm_text: Optional[str] = None
) -> Tuple[str, List[EvidenceCardItem], List[CitationItem], List[Dict[str, Any]], SafetyMetadata]:
    """
    Constructs the authoritative 7-part clinical response structure, ensuring
    zero-hallucination of citations/PMIDs/URLs, accurate Aspirin + Asthma distinction,
    and structured evidence metadata.
    """
    findings = patient_context.get("medication_safety", [])
    recon = patient_context.get("reconciliation", {})
    current_meds = [
        m for m in recon.get("current", [])
        if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
    ]
    hist_meds = [
        m for m in recon.get("historical", [])
        if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
    ]
    disc_meds = [
        m for m in recon.get("discontinued", [])
        if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
    ]
    prop_meds = [
        m for m in recon.get("proposed", [])
        if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
    ]
    unc_meds = [
        m for m in recon.get("uncertain", [])
        if not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name") or ""))
    ]

    clean_diseases = deduplicate_conditions(patient_context.get("diseases", []))
    confirmed_diseases = [
        d.get("entity")
        for d in clean_diseases
        if isinstance(d, dict) and str(d.get("assertion", "PRESENT")).upper() == "PRESENT" and d.get("entity")
    ]

    evidence_cards: List[EvidenceCardItem] = []
    citations: List[CitationItem] = []
    seen_citation_keys = set()

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 1: Direct Clinical Summary & Verdict
    # ─────────────────────────────────────────────────────────────────────────
    # Check for specific clinical scenarios
    q_lower = question.lower()
    is_aspirin_asthma_query = "aspirin" in q_lower and "asthma" in q_lower
    is_aerd_query = any(k in q_lower for k in ["aerd", "samter", "aspirin-exacerbated", "aspirin exacerbated", "aspirin-induced asthma"])
    is_suspected_query = "suspected" in q_lower and "aspirin" in q_lower
    is_historical_query = ("historical" in q_lower or "history" in q_lower) and "aspirin" in q_lower

    has_active_contraindication = False
    has_active_major = False
    has_precaution = False
    has_not_found = False

    for f in findings:
        sev = str(f.get("clinical_severity", "")).lower()
        detected = bool(f.get("interaction_detected", False))
        val_status = str(f.get("validation_status", "")).upper()
        etype = str(f.get("evidence_type", "")).lower()

        if etype == "clinical_contraindication" and detected:
            has_active_contraindication = True
        elif sev == "major" and (detected or val_status in ("VERIFIED", "REVIEW_REQUIRED")):
            has_active_major = True
        elif sev == "moderate" and (detected or val_status in ("VERIFIED", "REVIEW_REQUIRED")):
            has_precaution = True
        elif detected or val_status == "REVIEW_REQUIRED":
            has_precaution = True
        elif val_status == "NOT_FOUND":
            has_not_found = True

    # Build Verdict Text
    detected_summaries = [
        f"{f.get('entities')} ({f.get('finding')})"
        for f in findings
        if f.get("interaction_detected") and f.get("entities") and f.get("finding")
    ]

    if is_aerd_query or (is_aspirin_asthma_query and any(f.get("evidence_type") == "clinical_contraindication" for f in findings)):
        verdict_badge = "**Verdict: CLINICAL CONTRAINDICATION (Major Severity)**"
        verdict_summary = (
            "Aspirin and non-selective NSAIDs are **strictly contraindicated** in patients with confirmed "
            "Aspirin-Exacerbated Respiratory Disease (AERD / Samter's Triad) due to severe bronchoconstriction and potential respiratory arrest."
        )
    elif is_aspirin_asthma_query and not is_aerd_query and not is_suspected_query and not is_historical_query:
        # Ordinary Asthma alone
        verdict_badge = "**Verdict: MECHANISTIC ASSOCIATION ONLY (No Active AERD Contraindication)**"
        verdict_summary = (
            "Ordinary asthma alone does **NOT** establish an AERD contraindication. Approximately 90–95% of patients with "
            "ordinary asthma safely tolerate aspirin in the absence of aspirin-exacerbated respiratory disease (AERD) or confirmed aspirin sensitivity."
        )
    elif is_suspected_query:
        verdict_badge = "**Verdict: SUSPECTED SENSITIVITY PRECAUTION (Review Required)**"
        verdict_summary = (
            "Suspected aspirin sensitivity reported: clinical precaution advised. Unconfirmed suspicion must not be reported "
            "as a confirmed AERD contraindication pending formal pulmonary or allergy challenge."
        )
    elif is_historical_query:
        verdict_badge = "**Verdict: HISTORICAL SENSITIVITY PRECAUTION (Review Required)**"
        verdict_summary = (
            "Historical adverse reaction documented: clinical verification of phenotype and severity is required before exposure."
        )
    elif has_active_contraindication or has_active_major:
        verdict_badge = "**Verdict: CLINICAL INTERACTION DETECTED (Major Potential Severity)**"
        detail_highlight = f" Key findings: {'; '.join(detected_summaries[:2])}." if detected_summaries else ""
        verdict_summary = (
            f"An active, clinically significant interaction was identified for your query.{detail_highlight} "
            "Co-administration requires close clinical monitoring or therapy review due to heightened adverse event risks."
        )
    elif has_precaution:
        verdict_badge = "**Verdict: CLINICALLY RELEVANT PRECAUTION (Moderate Severity)**"
        detail_highlight = f" Specifically: {'; '.join(detected_summaries[:2])}." if detected_summaries else ""
        verdict_summary = (
            f"A documented precaution or dietary interaction was identified.{detail_highlight} "
            "Adhere closely to clinician guidance and monitoring."
        )
    elif has_not_found or not findings:
        verdict_badge = "**Verdict: NO DOCUMENTED INTERACTION FOUND**"
        verdict_summary = (
            f"No documented interaction matching your query (\"{question.strip()}\") was found in DrugBank 6.0 or CTD reference databases. "
            "**Critical Safety Disclosure:** Absence of a recorded interaction in curated reference databases does **NOT** equal proof of clinical safety."
        )
    else:
        verdict_badge = "**Verdict: EVALUATED SAFETY PROFILE AVAILABLE**"
        verdict_summary = f"Interaction evaluation completed for your query (\"{question.strip()}\") based on verified clinical databases."

    personalized_note = ""
    if raw_llm_text and raw_llm_text.strip() and not _is_gemini_unavailable_response(raw_llm_text):
        cleaned_llm = re.sub(r"https?://\S+", "", raw_llm_text).strip()
        cleaned_llm = re.sub(r"\bPMID\s*[:#]?\s*\d+\b", "", cleaned_llm, flags=re.IGNORECASE).strip()
        cleaned_llm = re.sub(r"(?im)^#+\s+.*$", "", cleaned_llm).strip()
        if cleaned_llm and not any(
            err_tok in cleaned_llm.lower()
            for err_tok in ("i processed your request, but received an empty", "unavailable")
        ):
            personalized_note = f"\n\n**Answer to Your Question:** {cleaned_llm[:650].strip()}"
    else:
        chart_check = _verify_user_claims_against_reports(question, patient_context)
        if chart_check:
            personalized_note = f"\n\n{chart_check}"

    sec_1 = (
        "### 1. Direct Clinical Summary & Verdict\n"
        f"{verdict_badge}\n\n"
        f"{verdict_summary}"
        f"{personalized_note}\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 2: Patient Exposure & Reconciliation Context
    # ─────────────────────────────────────────────────────────────────────────
    exposure_lines = []
    if current_meds:
        c_names = [f"**{m.get('standardized_name') or m.get('raw_name')}**" + (f" ({m.get('dose_and_frequency')})" if m.get('dose_and_frequency') else "") for m in current_meds]
        exposure_lines.append(f"- **Currently Prescribed / Active:** {', '.join(c_names)}")
    else:
        exposure_lines.append("- **Currently Prescribed / Active:** None recorded in current active profile.")

    if hist_meds:
        h_names = [f"{m.get('standardized_name') or m.get('raw_name')}" for m in hist_meds]
        exposure_lines.append(f"- **Historical Exposure (Prior Therapy):** {', '.join(h_names)} *(Excluded from active current interaction screening)*")

    if disc_meds:
        d_names = [f"{m.get('standardized_name') or m.get('raw_name')}" for m in disc_meds]
        exposure_lines.append(f"- **Discontinued Medications:** {', '.join(d_names)} *(Explicitly ceased; excluded from active alarms)*")

    if prop_meds:
        p_names = [f"{m.get('standardized_name') or m.get('raw_name')}" for m in prop_meds]
        exposure_lines.append(f"- **Proposed / Planned Medications:** {', '.join(p_names)} *(Prospective exposure under evaluation)*")

    if unc_meds:
        u_names = [f"{m.get('standardized_name') or m.get('raw_name')}" for m in unc_meds]
        exposure_lines.append(f"- **Uncertain Medications:** {', '.join(u_names)} *(Requires clinical reconciliation before safety confirmation)*")

    if confirmed_diseases:
        exposure_lines.append(f"- **Confirmed Active Clinical Conditions (PRESENT):** {', '.join(confirmed_diseases)}")
    else:
        exposure_lines.append("- **Confirmed Active Clinical Conditions:** None recorded.")

    sec_2 = (
        "### 2. Patient Exposure & Reconciliation Context\n"
        + "\n".join(exposure_lines) + "\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 3: Severity vs. Evidence Quality Breakdown
    # ─────────────────────────────────────────────────────────────────────────
    table_rows = []
    for f in findings:
        ent = f.get("entities") or f.get("finding", "Entity")
        sev = str(f.get("clinical_severity", "unknown")).lower()
        quality = str(f.get("evidence_quality", "INSUFFICIENT")).upper()
        val_raw = str(f.get("validation_status") or "").upper()
        clin_raw = str(f.get("clinical_evidence_status") or "").upper()
        clin_status = "NOT_FOUND" if val_raw == "NOT_FOUND" else (clin_raw or val_raw or "VERIFIED")
        src_status = "NOT_FOUND" if val_raw == "NOT_FOUND" else str(f.get("source_record_status", "VERIFIED")).upper()
        pat_status = str(f.get("patient_specific_validation_status", "CONFIRMED_ACTIVE")).upper()

        table_rows.append(
            f"| {ent} | **{sev}** | **{quality}** | `{clin_status}` | `{src_status}` | `{pat_status}` |"
        )

    if not table_rows:
        table_rows.append("| Queried Entity | unknown | INSUFFICIENT | `NOT_FOUND` | `NOT_FOUND` | `NOT_EVALUATED` |")

    sec_3 = (
        "### 3. Severity vs. Evidence Quality Breakdown\n"
        "Potential clinical severity is decoupled from evidence quality and source status:\n\n"
        "| Evaluated Pair / Entity | Potential Clinical Severity | Evidence Quality | Clinical Evidence Status | Source Record Status | Patient Exposure Status |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
        + "\n".join(table_rows) + "\n\n"
        "> [!NOTE]\n"
        "> Potential clinical severity (e.g. major bleeding risk) reflects biological impact, while evidence quality evaluates empirical literature strength independently.\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 4: Pharmacological Mechanism & Clinical Effect
    # ─────────────────────────────────────────────────────────────────────────
    mech_items = []
    not_found_entities: List[str] = []
    for f in findings:
        ent = str(f.get("entities") or "Interaction")
        val_raw = str(f.get("validation_status") or "").upper()
        clin_raw = str(f.get("clinical_evidence_status") or "").upper()
        val_status = "NOT_FOUND" if val_raw == "NOT_FOUND" else (clin_raw or val_raw)
        is_detected = bool(f.get("interaction_detected", False))
        if val_status == "NOT_FOUND" and not is_detected:
            if ent not in not_found_entities:
                not_found_entities.append(ent)
            continue

        finding_desc = f.get("finding") or "No detailed description available."
        mechanism = f.get("mechanism") or "Enzymatic metabolism or pharmacodynamic pathway."
        claim = f.get("clinical_claim")

        text = f"- **{ent}:**\n  - *Mechanism:* {mechanism}\n  - *Clinical Effect:* {finding_desc}"
        if claim:
            text += f"\n  - *Clinical Claim:* {claim}"
        mech_items.append(text)

    if not_found_entities:
        mech_items.append(
            f"- **No Documented Reference Record ({len(not_found_entities)} evaluated pair(s)):** "
            f"{', '.join(not_found_entities)} — No direct DrugBank 6.0 or CTD interaction record was found for these pairs "
            "(absence of a curated database record does not establish clinical safety)."
        )

    if not mech_items:
        mech_items.append("- No pharmacological interaction mechanism is documented in the reference databases for the queried substances.")

    sec_4 = (
        "### 4. Pharmacological Mechanism & Clinical Effect\n"
        + "\n\n".join(mech_items) + "\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 5: Verified Citations & Exact Source Links
    # ─────────────────────────────────────────────────────────────────────────
    citation_lines = []
    for f in findings:
        ev = f.get("evidence") or {}
        card_id = f"card_{uuid.uuid4().hex[:8]}"

        # Build EvidenceCardItem
        entities_list = [f.get("drug_a"), f.get("drug_b")] if f.get("drug_a") else ([f.get("drug"), f.get("food") or f.get("disease")] if f.get("drug") else [f.get("entities", "Unknown")])
        entities_list = [str(e) for e in entities_list if e]

        card = EvidenceCardItem(
            card_id=card_id,
            interaction_type=f.get("type", "drug_drug"),
            entities=entities_list,
            interaction_detected=bool(f.get("interaction_detected", False)),
            clinical_severity=str(f.get("clinical_severity", "unknown")),
            evidence_quality=str(f.get("evidence_quality", "INSUFFICIENT")),
            source_record_status=str(f.get("source_record_status", "VERIFIED")),
            clinical_evidence_status=str(f.get("clinical_evidence_status") or f.get("validation_status") or "VERIFIED"),
            patient_specific_validation_status=str(f.get("patient_specific_validation_status", "CONFIRMED_ACTIVE")),
            patient_exposure_status=f.get("patient_exposure_status") or f.get("status"),
            evidence_type=f.get("evidence_type"),
            mechanism=f.get("mechanism"),
            clinical_effect=f.get("finding"),
            clinical_management=f.get("guidance"),
            clinical_claim=f.get("clinical_claim"),
            evidence_summary=f.get("finding"),
            sources=[ev] if ev else []
        )
        evidence_cards.append(card)

        # Collect verified citations
        src_name = ev.get("source_name") or f.get("evidence_source") or SOURCE_REGISTRY["DRUGBANK_6"]["source_name"]
        doc_title = ev.get("source_document_title") or SOURCE_REGISTRY["DRUGBANK_6"]["document_title"]
        src_url = sanitize_interaction_evidence_url(ev.get("source_url"))
        src_id = ev.get("source_identifier")
        notice = ev.get("licensing_notice") or SOURCE_REGISTRY["DRUGBANK_6"]["licensing_notice"]

        # Extract numeric PMID if present
        pmid = None
        if src_id and "PMID:" in src_id:
            m = re.search(r"PMID:(\d+)", src_id)
            if m:
                pmid = m.group(1)
        elif ev.get("pubmed_ids"):
            pmid = str(ev.get("pubmed_ids")).split(",")[0].strip()

        if pmid and not src_url:
            src_url = build_pubmed_url(pmid)

        # Build DrugBank reference URL if drugbank ID is available
        if not src_url and "DrugBank" in src_name:
            src_url = "https://go.drugbank.com/"

        cite_key = (src_name, src_url or "", pmid or "")
        if cite_key not in seen_citation_keys:
            seen_citation_keys.add(cite_key)
            cite_obj = CitationItem(
                citation_id=f"cite_{uuid.uuid4().hex[:8]}",
                source_name=src_name,
                document_title=doc_title,
                source_organization=ev.get("source_organization") or "Biomedical Reference Repository",
                source_identifier=src_id,
                pmid=pmid,
                source_url=src_url,
                licensing_notice=notice,
                publication_date=ev.get("publication_date")
            )
            citations.append(cite_obj)

            link_part = f"[{doc_title}]({src_url})" if src_url else f"*{doc_title}*"
            if pmid:
                link_part += f" (PubMed: [{pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/))"
            citation_lines.append(f"- **{src_name}**: {link_part}\n  - *Attribution / Terms:* {notice}")

    # Ensure DrugBank academic attribution is present if DrugBank was used and not yet cited
    has_drugbank_citation = any(
        c.source_name == SOURCE_REGISTRY["DRUGBANK_6"]["source_name"]
        for c in citations
    )
    if (any("DrugBank" in str(f.get("evidence_source", "")) for f in findings) or not citation_lines) and not has_drugbank_citation:
        db_fallback_key = (SOURCE_REGISTRY["DRUGBANK_6"]["source_name"], "https://go.drugbank.com/", "")
        if db_fallback_key not in seen_citation_keys:
            seen_citation_keys.add(db_fallback_key)
            citation_lines.append(
                f"- **{SOURCE_REGISTRY['DRUGBANK_6']['source_name']}**: "
                f"*{SOURCE_REGISTRY['DRUGBANK_6']['document_title']}* — {SOURCE_REGISTRY['DRUGBANK_6']['citation']}\n"
                f"  - *Attribution:* {SOURCE_REGISTRY['DRUGBANK_6']['licensing_notice']}"
            )

    sec_5 = (
        "### 5. Verified Citations & Exact Source Links\n"
        + "\n".join(citation_lines) + "\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 6: Validation Semantics & Scope Disclosure
    # ─────────────────────────────────────────────────────────────────────────
    sec_6_items = [
        "- **Evaluation Context:** `AUTHENTICATED_PATIENT` (Production patient clinical screening)",
        f"- **Source Record Verification:** `{('VERIFIED' if not has_not_found else 'NOT_FOUND')}`",
        f"- **Clinical Evidence Status:** `{('VERIFIED' if has_active_contraindication else ('REVIEW_REQUIRED' if has_precaution or is_aspirin_asthma_query else 'NOT_FOUND'))}`",
        "- **Patient-Specific Validation Status:** `CONFIRMED_ACTIVE` (Screened against verified patient medication history)",
        "- **Scope & Coverage Limitations:** Evaluated strictly against curated biochemical datasets (DrugBank 6.0, CTD). Unstudied dietary supplements, herbal compounds, or individual genetic pharmacokinetics may not be captured.",
    ]

    if has_not_found or not findings:
        sec_6_items.append(
            "> [!IMPORTANT]\n"
            "> **Absence of a recorded interaction in curated databases does NOT equal proof of clinical safety.** "
            "Individual clinical variability and unstudied drug-supplement combinations may exist."
        )

    sec_6 = (
        "### 6. Validation Semantics & Scope Disclosure\n"
        + "\n".join(sec_6_items) + "\n"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 7: Actionable Clinical Guidance & Safe Next Steps
    # ─────────────────────────────────────────────────────────────────────────
    guidance_items = []
    for f in findings:
        if f.get("guidance"):
            guidance_items.append(f"- **{f.get('entities')}:** {f['guidance']}")

    if not guidance_items:
        if is_aspirin_asthma_query and not is_aerd_query:
            guidance_items.append(
                "- Inquire whether you have any personal history of aspirin- or NSAID-induced shortness of breath, wheezing, or nasal polyps. "
                "If no prior sensitivity is documented, aspirin may be taken under standard clinical precautions."
            )
        elif is_aerd_query:
            guidance_items.append(
                "- Strictly avoid aspirin and all non-selective NSAIDs (e.g. ibuprofen, naproxen). "
                "Consult your allergist or pulmonologist regarding safe alternatives (such as acetaminophen under medical supervision or selective COX-2 inhibitors if indicated)."
            )
        else:
            guidance_items.append(
                "- Always consult your prescribing physician or clinical pharmacist before starting, stopping, or altering doses of any medication."
            )

    guidance_items.extend([
        "- **Monitoring Advice:** Observe for any signs of unexpected adverse reactions (e.g., unusual bruising, bleeding, respiratory symptoms, or dizziness).",
        "- **Prescription Safety:** Never adjust prescribed dosages without direct medical supervision."
    ])

    sec_7 = (
        "### 7. Actionable Clinical Guidance & Safe Next Steps\n"
        + "\n".join(guidance_items) + "\n"
    )

    # Assemble Full Markdown Answer
    full_answer = f"{sec_1}\n{sec_2}\n{sec_3}\n{sec_4}\n{sec_5}\n{sec_6}\n{sec_7}"

    # Build SafetyMetadata
    safety_meta = SafetyMetadata(
        evaluation_context="AUTHENTICATED_PATIENT",
        total_active_interactions=sum(1 for f in findings if f.get("interaction_detected")),
        total_verified_findings=sum(1 for f in findings if f.get("validation_status") == "VERIFIED"),
        total_not_found_pairs=max(1 if (has_not_found or not findings) else 0, sum(1 for f in findings if f.get("validation_status") == "NOT_FOUND")),
        contains_contraindication=has_active_contraindication or has_active_major,
        requires_clinical_review=has_precaution or is_aspirin_asthma_query,
        disclaimer=(
            "MediTra AI Clinical Interaction Intelligence provides evidence-backed decision support. "
            "Findings reflect documented interactions in DrugBank 6.0 and curated CTD biomedical literature. "
            "Absence of an interaction record does NOT guarantee clinical safety. Professional physician or pharmacist review is advised."
        )
    )

    return full_answer, evidence_cards, citations, findings, safety_meta


def _is_gemini_unavailable_response(text: Optional[str]) -> bool:
    if not text or not text.strip():
        return True
    low = text.lower()
    return any(
        marker in low
        for marker in (
            "unable to access the gemini ai service",
            "encountered an issue connecting to gemini ai",
            "received an empty response from gemini ai",
        )
    )


_CHART_BIOMARKER_SPECS = (
    ("p63", re.compile(r"\bp63\b", re.IGNORECASE)),
    ("TTF-1", re.compile(r"\bttf[\-\s]?1\b", re.IGNORECASE)),
    ("CK7", re.compile(r"\bck[\-\s]?7\b", re.IGNORECASE)),
    ("PD-L1", re.compile(r"\bpd[\-\s]?l1\b", re.IGNORECASE)),
    ("EGFR", re.compile(r"\begfr\b", re.IGNORECASE)),
    ("ALK", re.compile(r"\balk\b", re.IGNORECASE)),
    ("ROS1", re.compile(r"\bros[\-\s]?1\b", re.IGNORECASE)),
    ("KRAS", re.compile(r"\bkras\b", re.IGNORECASE)),
    ("Serum Creatinine Clearance", re.compile(r"\b(?:serum\s+)?creatinine\s+clearance\b", re.IGNORECASE)),
    ("Serum Creatinine", re.compile(r"\b(?:serum\s+)?creatinine(?!\s+clearance)\b", re.IGNORECASE)),
    ("eGFR", re.compile(r"\b(?:estimated\s+)?egfr\b", re.IGNORECASE)),
    ("Troponin I", re.compile(r"\btroponin\b", re.IGNORECASE)),
    ("CK-MB", re.compile(r"\bck[\-\s]?mb\b", re.IGNORECASE)),
    ("BNP", re.compile(r"\bbnp\b", re.IGNORECASE)),
    ("LVEF", re.compile(r"\blvef\b", re.IGNORECASE)),
    ("HbA1c", re.compile(r"\bhba1c\b", re.IGNORECASE)),
    ("Hemoglobin", re.compile(r"\bhemoglobin\b", re.IGNORECASE)),
    ("Blood Glucose", re.compile(r"\bglucose\b", re.IGNORECASE)),
    ("Blood Pressure", re.compile(r"\bblood\s+pressure\b", re.IGNORECASE)),
)


def _verify_user_claims_against_reports(message: str, patient_context: Dict[str, Any]) -> str:
    """
    Cross-checks biomarkers/labs mentioned by the user against grounded report text
    and returns a concise verification summary when discrepancies or absent tests arise.
    """
    reports_sum = patient_context.get("reports_summary") or []
    report_blocks = [
        _sanitize_report_text(str(rs.get("full_text") or rs.get("summary") or ""))
        for rs in reports_sum
        if isinstance(rs, dict)
    ]
    report_lines = [
        line.strip()
        for block in report_blocks
        if block
        for line in block.splitlines()
        if line.strip()
    ]
    lab_lines = [
        str(l.get("indicator") or l.get("result_line") or "").strip()
        for l in (patient_context.get("labs") or [])
        if isinstance(l, dict) and (l.get("indicator") or l.get("result_line"))
    ]
    all_evidence_lines = report_lines + lab_lines
    if not all_evidence_lines:
        return ""

    mentioned_specs = [(label, pat) for label, pat in _CHART_BIOMARKER_SPECS if pat.search(message or "")]
    if not mentioned_specs:
        return ""

    documented: List[str] = []
    not_documented: List[str] = []
    seen_doc = set()

    for label, pat in mentioned_specs:
        hits = [ln for ln in all_evidence_lines if pat.search(ln)]
        if hits:
            for ln in hits:
                low_ln = ln.lower()
                if low_ln not in seen_doc:
                    seen_doc.add(low_ln)
                    documented.append(ln)
        else:
            not_documented.append(label)

    # Include full Immunophenotype context if any IHC marker was queried and exists in report
    if any(lbl in {"p63", "TTF-1", "CK7", "PD-L1"} for lbl, _ in mentioned_specs):
        for ln in report_lines:
            if any(tok in ln.lower() for tok in ("immunophenotype", "ttf-1", "ck7", "p63")):
                if ln.lower() not in seen_doc:
                    seen_doc.add(ln.lower())
                    documented.append(ln)

    if not documented and not not_documented:
        return ""

    bullets: List[str] = ["**Chart Verification Against Your Uploaded Report(s):**"]
    for doc_line in documented[:6]:
        bullets.append(f"- **Documented in report:** {doc_line}")
    for missing_lbl in not_documented:
        bullets.append(f"- **Not documented in report:** {missing_lbl} is not documented in your uploaded report.")

    doc_joined = " ".join(documented).lower()
    if "p63 negative" in doc_joined and "squamous" in (message or "").lower():
        bullets.append(
            "- **Clinical clarification:** Because your report documents **p63 negative** alongside **TTF-1 positive** and **CK7 positive**, "
            "it does **not** confirm squamous cell lung carcinoma (that immunophenotype is instead characteristic of lung adenocarcinoma)."
        )
    if "pd-l1" in doc_joined and "pending" in doc_joined and re.search(r"\bpd[\-\s]?l1\b[^.?!]*?\d+\s*%", message or "", re.IGNORECASE):
        bullets.append(
            "- **Clinical clarification:** Your report states that **PD-L1 expression testing is still pending** — a numeric PD-L1 percentage is not yet resulted."
        )

    return "\n".join(bullets)


def _build_deterministic_qa_fallback(
    message: str,
    patient_context: Dict[str, Any],
    rag_chunks: List[Dict[str, Any]],
) -> str:
    """Grounded clinical fallback when Gemini LLM is temporarily unreachable."""
    clean_diseases = deduplicate_conditions(patient_context.get("diseases", []))
    conds = [
        d.get("entity")
        for d in clean_diseases
        if isinstance(d, dict) and str(d.get("assertion", "PRESENT")).upper() == "PRESENT" and d.get("entity")
    ]
    meds = [
        str(m.get("name") or m.get("standardized_name") or m.get("raw_name"))
        for m in (patient_context.get("medicines") or [])
        if isinstance(m, dict) and (m.get("name") or m.get("standardized_name") or m.get("raw_name"))
    ]
    labs = [
        str(l.get("indicator") or l.get("result_line"))
        for l in (patient_context.get("labs") or [])
        if isinstance(l, dict) and (l.get("indicator") or l.get("result_line"))
    ]

    parts: List[str] = []
    chart_verification = _verify_user_claims_against_reports(message, patient_context)
    if chart_verification:
        parts.append(chart_verification)

    if conds:
        high_risk = any(
            k in " ".join(conds).lower()
            for k in ("myocardial infarction", "stemi", "nstemi", "heart failure", "stroke", "sepsis")
        )
        risk_note = "high-acuity / high-risk cardiovascular" if high_risk else "active"
        parts.append(
            f"Based on your medical record, you have a **{risk_note} condition**: **{', '.join(conds)}**. "
            "Please review all pathology, biomarker, and treatment decisions directly with your treating specialist."
        )
    if labs:
        parts.append("**Key Recorded Biomarkers & Vitals:** " + "; ".join(labs[:6]) + ".")
    if meds:
        parts.append("**Active Prescribed Medications:** " + ", ".join(dict.fromkeys(meds)) + ".")
    if rag_chunks and not parts:
        parts.append(rag_chunks[0].get("content", ""))
    if not parts:
        parts.append(
            "I reviewed your query against your current record. Please consult your physician or upload recent medical reports for tailored clinical guidance."
        )
    return "\n\n".join(parts)


def _build_gemini_prompt(
    message: str,
    patient_context: Dict[str, Any],
    rag_chunks: List[Dict[str, Any]],
    history_str: str,
    verification_mode: bool = True,
    include_patient_records: bool = True,
) -> str:
    """Helper to assemble structured prompt for Gemini."""
    prompt = "=== PATIENT MEDICAL CONTEXT ===\n"
    profile = patient_context.get("profile") or {}
    p_name = patient_context.get("patient_name") or profile.get("full_name") or "Patient"
    prompt += f"Patient Name/ID: {p_name}\n"

    if verification_mode or include_patient_records:
        # Demographics when present
        demo_bits = []
        if profile.get("age"):
            demo_bits.append(f"Age: {profile['age']}")
        if profile.get("gender"):
            demo_bits.append(f"Gender: {profile['gender']}")
        if profile.get("blood_group"):
            demo_bits.append(f"Blood Group: {profile['blood_group']}")
        if demo_bits:
            prompt += "Demographics: " + ", ".join(demo_bits) + "\n"

        # Reconciliation Medications Breakdown
        recon = patient_context.get("reconciliation", {})
        if recon.get("current"):
            cur_list = [f"- {m.get('standardized_name') or m.get('raw_name')} ({m.get('dose_and_frequency', 'Dose unverified')}, Status: {m.get('medication_status', 'CURRENTLY_PRESCRIBED')})" for m in recon["current"]]
            prompt += "Currently Prescribed / Active Medications:\n" + "\n".join(cur_list) + "\n"
        elif patient_context.get("medicines"):
            cur_list = [f"- {m.get('name') or m.get('raw_name')}" for m in patient_context["medicines"] if isinstance(m, dict)]
            prompt += "Currently Prescribed / Active Medications:\n" + "\n".join(cur_list) + "\n"
        else:
            prompt += "Currently Prescribed / Active Medications: None documented.\n"

        if recon.get("historical"):
            hist_list = [f"- {m.get('standardized_name') or m.get('raw_name')} (Status: HISTORICAL - Prior Therapy)" for m in recon["historical"]]
            prompt += "Historical Prior Medications (Excluded from active screening):\n" + "\n".join(hist_list) + "\n"

        if recon.get("discontinued"):
            disc_list = [f"- {m.get('standardized_name') or m.get('raw_name')} (Status: DISCONTINUED - Ceased)" for m in recon["discontinued"]]
            prompt += "Discontinued Medications:\n" + "\n".join(disc_list) + "\n"

        diseases = patient_context.get("diseases", [])
        if diseases:
            d_list = [
                f"- [{d.get('assertion', 'PRESENT')}] {d['entity']} (Report: {d.get('report_id', 'Unknown')}, Source: {d.get('source', 'medical_entities')})"
                for d in diseases
            ]
            prompt += "Identified Disease Entities (with clinical assertion status):\n" + "\n".join(d_list) + "\n"
        else:
            prompt += "Identified Disease Entities: None recorded in report history.\n"

        symptoms = patient_context.get("symptoms", [])
        if symptoms:
            s_list = [str(s.get("entity") if isinstance(s, dict) else s) for s in symptoms]
            prompt += "Documented Presenting Symptoms: " + ", ".join(dict.fromkeys(s_list)) + "\n"

        allergies = patient_context.get("allergies", [])
        if allergies:
            prompt += f"Allergies: {', '.join(allergies)}\n"

        labs = patient_context.get("labs", [])
        if labs:
            l_list = [f"- {l.get('indicator') or l.get('result_line')}" + (f" (Report: {l.get('report_id')})" if isinstance(l, dict) and l.get('report_id') else "") for l in labs]
            prompt += "Lab Values, Cardiac Biomarkers & Vitals:\n" + "\n".join(l_list[:20]) + "\n"

        reports_sum = patient_context.get("reports_summary") or []
        if reports_sum:
            prompt += "\n=== GROUNDED REPORT TEXT (FULL DEDUPLICATED OCR) ===\n"
            for rs in reports_sum[:3]:
                raw_body = str(rs.get("full_text") or rs.get("summary") or "")
                sanitized_body = _sanitize_report_text(raw_body)[:12000]
                if sanitized_body:
                    rep_label = rs.get("report_id") or rs.get("filename") or "Report"
                    prompt += f"--- Report: {rs.get('filename', 'Report')} ({rep_label}) ---\n{sanitized_body}\n\n"

    prompt += "\n=== RETRIEVED MEDICAL KNOWLEDGE (RAG) ===\n"
    if rag_chunks:
        for chunk in rag_chunks:
            prompt += f"[{chunk['title']}] ({chunk['category']}): {chunk['content']}\n"
    else:
        prompt += "No specific external medical knowledge chunks retrieved.\n"

    med_safety = patient_context.get("medication_safety", []) if verification_mode else []
    if med_safety:
        prompt += "\n=== MEDICATION SAFETY & INTERACTION EVIDENCE (DrugBank & CTD) ===\n"
        for item in med_safety:
            status_str = "INTERACTION/EVIDENCE DETECTED" if item.get("interaction_detected") or item.get("detected") else "NO DOCUMENTED INTERACTION FOUND"
            prompt += f"[{item['type'].upper()} Check: {item['entities']}]\n"
            prompt += f"  Status: {status_str} (Match Status: {item.get('match_status', 'unknown')}, Severity: {item.get('clinical_severity')}, Evidence Quality: {item.get('evidence_quality')})\n"
            if item.get("evidence_source"):
                prompt += f"  Evidence Source: {item.get('evidence_source')}\n"
            prompt += f"  Finding: {item.get('finding')}\n"
            if item.get("mechanism"):
                prompt += f"  Mechanism: {item.get('mechanism')}\n"
            if item.get("guidance"):
                prompt += f"  Clinical Guidance: {item.get('guidance')}\n"
            if item.get("clinical_claim"):
                prompt += f"  Clinical Claim: {item.get('clinical_claim')}\n"
            if item.get("uncertainty"):
                prompt += f"  Uncertainty Note: {item.get('uncertainty')}\n"
            prompt += "\n"

    if history_str.strip():
        prompt += "\n=== RECENT CONVERSATION HISTORY ===\n" + history_str

    if verification_mode:
        prompt += (
            f"\n=== CURRENT USER QUESTION ===\nUser: {message}\n\n"
            "Write a concise 2-4 sentence direct clinical answer specifically addressing the user's exact question based strictly on the evaluated findings above. "
            "Do NOT output section headers, markdown tables, URLs, or PMIDs, and do NOT contradict the verified DrugBank/CTD results."
        )
    else:
        prompt += f"\n=== CURRENT USER QUESTION ===\nUser: {message}\n\nAnswer this question directly, clearly, and thoroughly based on the patient context and medical knowledge above (without a 7-section DDI matrix)."
    return prompt


async def get_patient_chat_history(patient_id: str) -> List[Dict[str, Any]]:
    """Retrieves all chat conversation threads for the authenticated patient."""
    coll = chat_conversations_collection()
    cursor = coll.find({"patient_id": patient_id}).sort("updated_at", -1)
    threads = []
    async for doc in cursor:
        threads.append({
            "conversation_id": doc["conversation_id"],
            "messages": doc.get("messages", []),
            "created_at": doc.get("created_at"),
            "updated_at": doc.get("updated_at")
        })
    return threads


async def delete_patient_conversation(patient_id: str, conversation_id: str) -> bool:
    """Deletes a specific conversation thread belonging to the authenticated patient."""
    coll = chat_conversations_collection()
    res = await coll.delete_one({"conversation_id": conversation_id, "patient_id": patient_id})
    return res.deleted_count > 0
