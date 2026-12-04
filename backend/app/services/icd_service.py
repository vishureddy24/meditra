"""
ICD Disease Normalization Service Wrapper.
Delegates to WHO ICD-11 service module.
"""

from app.services.icd11_service import search_icd11_disease, normalize_disease

__all__ = ["search_icd11_disease", "normalize_disease"]
