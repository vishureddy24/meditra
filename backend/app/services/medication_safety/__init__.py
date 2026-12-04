"""
Medication Safety Package for MediTra AI.
"""

from app.services.medication_safety.schemas import (
    EntityMatchInfo,
    DDICheckRequest,
    DDIResult,
    DFICheckRequest,
    DFIResult,
    DFIFoodInstruction,
    DrugDiseaseCheckRequest,
    DrugDiseaseResult,
    CTDEvidenceItem,
    ComprehensiveSafetyCheckRequest,
    ComprehensiveSafetyResult,
)
from app.services.medication_safety.safety_engine import (
    MedicationSafetyEngine,
    get_safety_engine,
)
from app.services.medication_safety.ddi_service import check_drug_drug_interaction
from app.services.medication_safety.dfi_service import check_drug_food_interaction
from app.services.medication_safety.drug_disease_service import check_drug_disease_evidence
from app.services.medication_safety.persistence import (
    persist_analysis_to_mongo,
    sync_analysis_to_neo4j,
    persist_and_sync_analysis,
    get_latest_persisted_analysis,
    get_persisted_analysis_by_id,
)

__all__ = [
    "EntityMatchInfo",
    "DDICheckRequest",
    "DDIResult",
    "DFICheckRequest",
    "DFIResult",
    "DFIFoodInstruction",
    "DrugDiseaseCheckRequest",
    "DrugDiseaseResult",
    "CTDEvidenceItem",
    "ComprehensiveSafetyCheckRequest",
    "ComprehensiveSafetyResult",
    "MedicationSafetyEngine",
    "get_safety_engine",
    "check_drug_drug_interaction",
    "check_drug_food_interaction",
    "check_drug_disease_evidence",
    "persist_analysis_to_mongo",
    "sync_analysis_to_neo4j",
    "persist_and_sync_analysis",
    "get_latest_persisted_analysis",
    "get_persisted_analysis_by_id",
]
