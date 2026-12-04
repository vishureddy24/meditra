from datetime import datetime, timezone
import re
from typing import Any, List, Optional
from app.config import get_settings

def parse_lab_parameters(text: str) -> dict[str, Optional[float]]:
    """
    Extract structured lab results from raw text using regular expressions.
    Matches standard notations like 'glucose: 120', 'glucose level 95 mg/dL', etc.
    """
    text_lower = text.lower()
    
    # Matches patterns like: glucose followed by optional spaces, colon/dash/word, and an integer
    glucose_match = re.search(r"\bglucose\b[^0-9]*?(\d+)", text_lower)
    chol_match = re.search(r"\bcholesterol\b[^0-9]*?(\d+)", text_lower)
    hemo_match = re.search(r"\bhemoglobin\b[^0-9]*?(\d+(?:\.\d+)?)", text_lower)
    
    return {
        "glucose": float(glucose_match.group(1)) if glucose_match else None,
        "cholesterol": float(chol_match.group(1)) if chol_match else None,
        "hemoglobin": float(hemo_match.group(1)) if hemo_match else None,
    }

def rule_based_analysis(text: str) -> dict[str, Any]:
    """
    Clinical rule engine evaluating extracted parameters.
    Returns health score, risk indicators, summary, and recommendations.
    """
    labs = parse_lab_parameters(text)
    
    score = 95
    indicators: List[str] = []
    recommendations: List[str] = []
    
    # 1. Evaluate Cholesterol
    chol = labs["cholesterol"]
    if chol is not None:
        if chol > 200:
            indicators.append(f"Hyperlipidemia Risk (Cholesterol: {int(chol)} mg/dL)")
            recommendations.append("Adopt a low-saturated-fat, fiber-rich diet and repeat lipid panel in 3 months.")
            score -= 10
    elif "cholesterol" in text.lower() or "lipid" in text.lower():
        # Fallback if text mentions it but value parsing fails
        indicators.append("Potential Cholesterol Imbalance")
        recommendations.append("Discuss cholesterol level optimization with your primary care physician.")
        score -= 5

    # 2. Evaluate Glucose
    glu = labs["glucose"]
    if glu is not None:
        if glu > 100:  # Borderline / Elevated fasting glucose
            indicators.append(f"Elevated Glucose Risk (Glucose: {int(glu)} mg/dL)")
            recommendations.append("Limit simple carbohydrates and monitor blood sugar levels regularly.")
            score -= 15
    elif "glucose" in text.lower() or "sugar" in text.lower():
        indicators.append("Potential Glucose Dysregulation")
        recommendations.append("Track fasting blood glucose levels and review with your doctor.")
        score -= 10

    # 3. Evaluate Hemoglobin
    hemo = labs["hemoglobin"]
    if hemo is not None:
        if hemo < 12.0:
            indicators.append(f"Low Hemoglobin Risk (Hemoglobin: {hemo} g/dL)")
            recommendations.append("Increase dietary intake of iron-rich foods or consult a doctor regarding supplements.")
            score -= 10
    elif "hemoglobin" in text.lower() or "anemia" in text.lower():
        indicators.append("Potential Anemia Indication")
        recommendations.append("Check iron, vitamin B12, and folate levels to rule out deficiencies.")
        score -= 5

    score = max(60, min(100, score))
    
    if not indicators:
        summary = "General Wellness Check. The report indicates normal parameters with no clinical concerns detected."
        recommendations = [
            "Continue standard annual wellness checkups.",
            "Maintain regular physical activity and healthy nutrition."
        ]
    else:
        summary = f"Analysis detected potential findings: {', '.join(indicators)}. Please review lifestyle recommendations."

    return {
        "health_score": score,
        "risk_indicators": indicators,
        "summary": summary,
        "recommendations": recommendations,
        "labs": labs
    }

def gemini_analysis(text: str) -> dict[str, Any]:
    # Placeholder for Phase 2 integration
    return rule_based_analysis(text)

def openai_analysis(text: str) -> dict[str, Any]:
    # Placeholder for Phase 2 integration
    return rule_based_analysis(text)

def analyze_report(text: str) -> dict[str, Any]:
    """
    Extensible interface selector routing to the configured analysis provider.
    """
    settings = get_settings()
    provider = settings.analysis_provider.lower()
    
    if provider == "gemini":
        return gemini_analysis(text)
    elif provider == "openai":
        return openai_analysis(text)
    else:
        return rule_based_analysis(text)
