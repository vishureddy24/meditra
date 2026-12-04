"""
Modular RAG (Retrieval-Augmented Generation) Service for MediTra AI.

Architecture:
  Medical Knowledge Corpus -> Document Chunking -> Local Vector Index -> Cosine Similarity -> Relevant Chunks

Exposes similarity retrieval for medical knowledge without external cloud vector DBs.
"""

import math
import re
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)

# Sample approved medical knowledge base corpus
MEDICAL_KNOWLEDGE_BASE = [
    {
        "id": "med_kb_01",
        "title": "Diabetes Mellitus Clinical Overview",
        "category": "Endocrinology",
        "content": (
            "Diabetes mellitus is a chronic metabolic disorder characterized by elevated levels of blood glucose. "
            "Type 1 diabetes results from autoimmune destruction of pancreatic beta cells leading to absolute insulin deficiency. "
            "Type 2 diabetes involves insulin resistance combined with progressive secretional defect. "
            "Management includes dietary modifications, glycemic monitoring, oral hypoglycemic agents (e.g. Metformin), and insulin therapy."
        )
    },
    {
        "id": "med_kb_02",
        "title": "Essential Hypertension Management",
        "category": "Cardiology",
        "content": (
            "Hypertension (high blood pressure) is defined as persistent systolic blood pressure >= 130 mmHg or diastolic >= 80 mmHg. "
            "Primary (essential) hypertension accounts for 90-95% of cases. "
            "First-line pharmacological treatments include ACE inhibitors, ARBs, calcium channel blockers, and thiazide diuretics. "
            "Lifestyle interventions include sodium reduction, regular aerobic exercise, and weight control."
        )
    },
    {
        "id": "med_kb_03",
        "title": "Chronic Kidney Disease (CKD)",
        "category": "Nephrology",
        "content": (
            "Chronic kidney disease (CKD) is defined as abnormalities of kidney structure or function present for > 3 months. "
            "Staging is based on Estimated Glomerular Filtration Rate (eGFR) and albuminuria levels. "
            "Common causes include diabetes mellitus and hypertension. "
            "Management focuses on blood pressure control, glycemic control, avoiding nephrotoxic agents, and monitoring electrolytes."
        )
    },
    {
        "id": "med_kb_04",
        "title": "Rheumatoid Arthritis Overview",
        "category": "Rheumatology",
        "content": (
            "Rheumatoid arthritis is a systemic autoimmune disease affecting synovial joints leading to chronic inflammatory synovitis. "
            "Diagnosis involves clinical criteria, rheumatoid factor (RF), and anti-CCP antibodies. "
            "Disease-modifying antirheumatic drugs (DMARDs) like methotrexate are primary treatments."
        )
    },
    {
        "id": "med_kb_05",
        "title": "Acute Appendicitis Guidelines",
        "category": "Surgery",
        "content": (
            "Acute appendicitis is inflammation of the appendix, typically presenting with peri-umbilical pain migrating to the right lower quadrant (McBurney's point). "
            "Associated symptoms include anorexia, nausea, fever, and leukocytosis. Treatment is surgical appendectomy."
        )
    }
]


def _text_to_vector(text: str) -> Dict[str, float]:
    """Simple term-frequency vector representation for local RAG similarity search."""
    words = re.findall(r'\w+', text.lower())
    tf: Dict[str, float] = {}
    for w in words:
        if len(w) > 2:
            tf[w] = tf.get(w, 0.0) + 1.0
    # Normalize length
    norm = math.sqrt(sum(v * v for v in tf.values())) or 1.0
    return {k: v / norm for k, v in tf.items()}


def _cosine_similarity(vec1: Dict[str, float], vec2: Dict[str, float]) -> float:
    """Computes cosine similarity score between two TF vectors."""
    dot_product = sum(val * vec2.get(key, 0.0) for key, val in vec1.items())
    return dot_product


async def retrieve_medical_knowledge(query: str, top_k: int = 2) -> List[Dict[str, Any]]:
    """
    Modular RAG retrieval interface.
    Given a user question, retrieves the top_k most relevant medical knowledge chunks.
    """
    if not query or not query.strip():
        return []

    query_vec = _text_to_vector(query)
    scored_chunks: List[Tuple[float, Dict[str, Any]]] = []

    for item in MEDICAL_KNOWLEDGE_BASE:
        doc_vec = _text_to_vector(item["title"] + " " + item["content"])
        score = _cosine_similarity(query_vec, doc_vec)
        if score > 0.05:
            scored_chunks.append((score, item))

    # Sort descending by similarity score
    scored_chunks.sort(key=lambda x: x[0], reverse=True)

    results: List[Dict[str, Any]] = []
    for score, item in scored_chunks[:top_k]:
        results.append({
            "type": "medical_knowledge",
            "id": item["id"],
            "title": item["title"],
            "category": item["category"],
            "content": item["content"],
            "similarity_score": round(score, 4)
        })

    return results
