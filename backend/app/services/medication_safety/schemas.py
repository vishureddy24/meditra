"""
Pydantic Schemas for Medication Safety Engine.
Supports:
  1. Drug-Drug Interactions (DDI)
  2. Drug-Food Interactions (DFI)
  3. Drug-Disease Evidence (Drug-Condition Safety)
  4. Comprehensive Medication Safety Analysis
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class EntityMatchInfo(BaseModel):
    raw_name: str = Field(..., description="Original query name entered by the user")
    normalized_name: str = Field(..., description="Canonical cleaned name used for database lookup")
    code: Optional[str] = Field(None, description="Standardized code (e.g. RxCUI for drug, MeSH/ICD for disease)")
    system: Optional[str] = Field(None, description="Coding system (RxNorm, ICD-11, MeSH)")
    is_combination: bool = Field(False, description="True if drug is a multi-ingredient combination product")
    constituents: List[str] = Field(default_factory=list, description="Constituent active ingredients if combination")
    resolution_status: str = Field("resolved", description="resolved, combination, ambiguous, unverified")
    ambiguity_reason: Optional[str] = Field(None, description="Explanation when entity cannot be confidently resolved")

class DDICheckRequest(BaseModel):
    drug_a: str = Field(..., description="First medication name (e.g. Aspirin, Warfarin)")
    drug_b: str = Field(..., description="Second medication name (e.g. Ibuprofen, Clopidogrel)")

class DDIResult(BaseModel):
    interaction_type: str = "drug_drug"
    drug_a: EntityMatchInfo
    drug_b: EntityMatchInfo
    match_status: str = Field(..., description="known_interaction, no_matching_record, ambiguous_entity, insufficient_evidence, service_error")
    interaction_detected: bool
    mechanism_category: Optional[str] = None
    description: Optional[str] = None
    secondary_descriptions: List[str] = Field(default_factory=list)
    evidence_source: str = "DrugBank 6.0 Knowledgebase"
    model_name: Optional[str] = "TF-IDF + Multinomial Logistic Regression DDI Classifier v1.0"
    model_confidence: Optional[float] = None
    safety_guidance: str
    uncertainty_note: Optional[str] = None

class DFICheckRequest(BaseModel):
    drug: str = Field(..., description="Medication name (e.g. Atorvastatin, Warfarin)")
    food: Optional[str] = Field(None, description="Optional specific food, beverage, or nutrient (e.g. Grapefruit, Alcohol, Milk)")

class DFIFoodInstruction(BaseModel):
    instruction: str
    categories: List[str]
    reference: Optional[str] = None

class DFIResult(BaseModel):
    interaction_type: str = "drug_food"
    drug: EntityMatchInfo
    queried_food: Optional[str] = None
    match_status: str = Field(..., description="known_interaction, no_matching_record, ambiguous_entity, insufficient_evidence, service_error")
    interaction_detected: bool
    instructions: List[DFIFoodInstruction] = Field(default_factory=list)
    relevant_instructions: List[DFIFoodInstruction] = Field(default_factory=list)
    evidence_source: str = "DrugBank 6.0 Food Interactions Corpus"
    safety_guidance: str
    uncertainty_note: Optional[str] = None

class DrugDiseaseCheckRequest(BaseModel):
    drug: str = Field(..., description="Medication name (e.g. Metformin, Ibuprofen)")
    disease: str = Field(..., description="Medical condition or disease name (e.g. Chronic Kidney Disease, Asthma)")

class CTDEvidenceItem(BaseModel):
    chemical_name: str
    chemical_id: Optional[str] = None
    disease_name: str
    disease_id: Optional[str] = None
    evidence_type: str = Field(..., description="therapeutic, marker/mechanism, or inferred_high_confidence")
    inference_gene: Optional[str] = None
    inference_score: Optional[float] = None
    pubmed_ids: Optional[str] = None

class DrugDiseaseResult(BaseModel):
    interaction_type: str = "drug_disease"
    drug: EntityMatchInfo
    disease: EntityMatchInfo
    match_status: str = Field(..., description="known_interaction, no_matching_record, ambiguous_entity, insufficient_evidence, service_error")
    association_found: bool
    is_therapeutic_indication: bool = False
    is_biomarker_or_mechanism: bool = False
    evidence_items: List[CTDEvidenceItem] = Field(default_factory=list)
    evidence_source: str = "Comparative Toxicogenomics Database (CTD)"
    clinical_interpretation: str
    safety_guidance: str
    uncertainty_note: str

class ComprehensiveSafetyCheckRequest(BaseModel):
    medicines: List[str] = Field(default_factory=list, description="List of medications to check together")
    conditions: List[str] = Field(default_factory=list, description="Patient medical conditions")
    foods: List[str] = Field(default_factory=list, description="Foods or dietary substances")

class ComprehensiveSafetyResult(BaseModel):
    summary: str
    total_ddi_found: int = 0
    total_dfi_found: int = 0
    total_disease_evidence_found: int = 0
    ddi_results: List[DDIResult] = Field(default_factory=list)
    dfi_results: List[DFIResult] = Field(default_factory=list)
    drug_disease_results: List[DrugDiseaseResult] = Field(default_factory=list)
    overall_safety_disclaimer: str

class PatientInteractionAnalysisResult(BaseModel):
    analysis_id: str = Field(..., description="Deterministic unique identifier for this analysis run")
    owner_user_id: str
    patient_id: str
    analysis_timestamp: str
    evaluation_context: str = Field("AUTHENTICATED_PATIENT", description="AUTHENTICATED_PATIENT or SYNTHETIC_FIXTURE")
    reconciliation_id: Optional[str] = None
    evaluated_exposure_ids: List[str] = Field(default_factory=list)
    active_medications_evaluated: List[Dict[str, Any]] = Field(default_factory=list)
    excluded_medications: List[Dict[str, Any]] = Field(default_factory=list)
    confirmed_diseases_evaluated: List[Dict[str, Any]] = Field(default_factory=list)
    excluded_diseases: List[Dict[str, Any]] = Field(default_factory=list)
    foods_evaluated: List[str] = Field(default_factory=list)
    ddi_findings: List[Dict[str, Any]] = Field(default_factory=list)
    dfi_findings: List[Dict[str, Any]] = Field(default_factory=list)
    drug_disease_findings: List[Dict[str, Any]] = Field(default_factory=list)
    simulated_findings: List[Dict[str, Any]] = Field(default_factory=list)
    uncertain_medications_flagged: List[Dict[str, Any]] = Field(default_factory=list)
    total_active_interactions_detected: int = 0
    total_verified_findings: int = 0
    total_not_found_pairs: int = 0
    overall_safety_disclaimer: str
    determinism_hash: str


class EvidenceCardItem(BaseModel):
    card_id: str
    interaction_type: str = Field(..., description="drug_drug, drug_food, or drug_disease")
    entities: List[str]
    interaction_detected: bool
    clinical_severity: str = Field("unknown", description="major, moderate, minor, unknown")
    evidence_quality: str = Field("INSUFFICIENT", description="HIGH, MODERATE, LOW, INSUFFICIENT")
    source_record_status: str = Field("VERIFIED", description="VERIFIED, NOT_FOUND, or INVALID")
    clinical_evidence_status: str = Field("VERIFIED", description="VERIFIED, REVIEW_REQUIRED, INSUFFICIENT_EVIDENCE, CONFLICTING_EVIDENCE, OUTDATED, NOT_FOUND")
    patient_specific_validation_status: str = Field("CONFIRMED_ACTIVE", description="CONFIRMED_ACTIVE, HISTORICAL_EXPOSURE, PROPOSED_EXPOSURE, EXCLUDED, UNCERTAIN, NOT_EVALUATED")
    patient_exposure_status: Optional[str] = Field(None, description="CURRENTLY_PRESCRIBED, PATIENT_REPORTED, HISTORICAL, DISCONTINUED, PROPOSED, UNCERTAIN")
    evidence_type: Optional[str] = None
    mechanism: Optional[str] = None
    clinical_effect: Optional[str] = None
    clinical_management: Optional[str] = None
    clinical_claim: Optional[str] = None
    evidence_summary: Optional[str] = None
    sources: List[Dict[str, Any]] = Field(default_factory=list)


class CitationItem(BaseModel):
    citation_id: str
    source_name: str
    document_title: str
    source_organization: Optional[str] = None
    source_identifier: Optional[str] = None
    pmid: Optional[str] = None
    source_url: Optional[str] = None
    licensing_notice: Optional[str] = None
    publication_date: Optional[str] = None


class SafetyMetadata(BaseModel):
    evaluation_context: str = Field("AUTHENTICATED_PATIENT", description="AUTHENTICATED_PATIENT or SYNTHETIC_FIXTURE")
    total_active_interactions: int = 0
    total_verified_findings: int = 0
    total_not_found_pairs: int = 0
    contains_contraindication: bool = False
    requires_clinical_review: bool = False
    disclaimer: str

