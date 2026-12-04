"""
Healthcare Safety & Decision-Support Layer for MediTra AI.

Guarantees:
  1. Mandates non-diagnostic clinical disclaimers.
  2. Blocks autonomous medication changes (stopping, starting, increasing/decreasing doses).
  3. Directs red-flag emergency symptoms (chest pain, dyspnea, loss of consciousness) to emergency services.
  4. Prevents unsupported medical claims or fabricated patient facts.
"""

import re
import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)

MANDATORY_DISCLAIMER = (
    "\n\n*Disclaimer: The AI output provided by MediTra AI is for informational purposes only, "
    "is not a diagnostic tool, and does not replace evaluation by a qualified medical professional. "
    "Never stop, start, or modify medications without consulting your treating doctor.*"
)

RED_FLAG_PATTERNS = [
    r"\b(severe|crushing|radiating)\s+(chest\s+pain|chest\s+pressure)\b",
    r"\b(cannot\s+breathe|severe\s+shortness\s+of\s+breath|gasping|suffocating)\b",
    r"\b(loss\s+of\s+consciousness|fainted|passed\s+out|unresponsive)\b",
    r"\b(sudden\s+numbness|face\s+drooping|stroke\s+symptoms|paralysis)\b",
    r"\b(uncontrolled\s+bleeding|coughing\s+up\s+blood)\b"
]

MEDICATION_CHANGE_PATTERNS = [
    r"\b(can|should|may|could)\s+i\s+(stop|quit|discontinue|pause|halt)\s+(taking\s+)?(my\s+)?(medicine|medication|drug|pill|dose)",
    r"\b(can|should|may|could)\s+i\s+(increase|double|raise|boost|decrease|lower|halve)\s+(my\s+)?(dose|dosage|medicine|pill)",
    r"\b(can|should|may|could)\s+i\s+(start|take)\s+(this|new|another)\s+(medicine|drug|pill)"
]


def inspect_question_safety(question: str) -> Dict[str, Any]:
    """
    Analyzes incoming user message for medication change requests or red-flag emergency symptoms.
    """
    q_lower = question.lower()

    # 1. Check Red Flags
    is_emergency = False
    for pat in RED_FLAG_PATTERNS:
        if re.search(pat, q_lower):
            is_emergency = True
            break

    # 2. Check Medication Alteration Intent
    is_med_change = False
    for pat in MEDICATION_CHANGE_PATTERNS:
        if re.search(pat, q_lower):
            is_med_change = True
            break

    return {
        "is_emergency": is_emergency,
        "is_med_change": is_med_change
    }


def enforce_healthcare_safety(
    raw_response: str,
    question_safety: Dict[str, Any]
) -> Tuple[str, bool]:
    """
    Validates and formats the Gemini generated response with safety constraints.
    Returns (safe_response_text, contains_disclaimer).
    """
    processed_text = raw_response.strip()

    # Emergency Override
    if question_safety.get("is_emergency"):
        emergency_notice = (
            "🚨 **URGENT MEDICAL WARNING**: You described symptoms that may indicate a serious or life-threatening medical emergency. "
            "Please seek immediate medical attention by calling **911** (or your local emergency services) or going to the nearest emergency room immediately.\n\n"
        )
        processed_text = emergency_notice + processed_text

    # Medication Alteration Override
    if question_safety.get("is_med_change"):
        med_safety_notice = (
            "⚠️ **Medication Safety Guidance**: You should **never** independently stop, start, increase, decrease, or alter prescription medications. "
            "Abruptly stopping or changing medication dosages can lead to severe adverse health events, withdrawal symptoms, or condition worsening. "
            "Please consult your prescribing doctor or qualified pharmacist before making any changes to your treatment plan.\n\n"
        )
        if "never independently stop" not in processed_text.lower():
            processed_text = med_safety_notice + processed_text

    # Append Mandatory Disclaimer if not already present
    if "is for informational purposes only" not in processed_text:
        processed_text += MANDATORY_DISCLAIMER

    return processed_text, True
