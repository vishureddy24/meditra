"""
Schemas for MediTra Clinical Pharmacy & Dispensing Verification API.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class MedicationImageSchema(BaseModel):
    type: str  # "front_pack" | "composition_label" | "dosage_unit" | "safety_card"
    url: str
    caption: str
    source: str = "DailyMed / MediTra Verified"


class CatalogItemResponse(BaseModel):
    medication_id: str
    generic_name: str
    brand_name: str
    strength: str
    dosage_form: str
    category: str
    package_theme_color: str
    accent_color: str
    price_inr: float
    rxnorm_code: Optional[str] = ""
    active_ingredients: List[str] = Field(default_factory=list)
    normalized_salts: List[str] = Field(default_factory=list)
    manufacturer: Optional[str] = None
    pack_size: Optional[str] = None
    dosage_instructions: str
    storage_instructions: str
    requires_prescription: bool
    is_discontinued: bool = False
    eligibility_status: str  # "ELIGIBLE_OTC" | "ELIGIBLE_PRESCRIBED" | "REQUIRES_PRESCRIPTION_UPLOAD"
    eligibility_message: str
    matched_report: Optional[Dict[str, Any]] = None
    images: List[MedicationImageSchema] = Field(default_factory=list)
    clinical_precautions: List[str] = Field(default_factory=list)


class CatalogListResponse(BaseModel):
    total: int
    page: int = 1
    limit: int = 24
    total_pages: int = 1
    items: List[CatalogItemResponse] = Field(default_factory=list)


class VerifyItemRequest(BaseModel):
    medication_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class InteractionWarningSchema(BaseModel):
    type: str  # "DRUG_DRUG" | "DRUG_DISEASE" | "CRITICAL_CONTRAINDICATION"
    drug_a: Optional[str] = None
    drug_b: Optional[str] = None
    drug: Optional[str] = None
    condition: Optional[str] = None
    severity: str = "moderate"
    description: str


class VerifyItemResponse(BaseModel):
    medication_id: str
    generic_name: str
    brand_name: str
    strength: str
    dosage_form: str
    package_theme_color: str
    accent_color: str
    price_inr: float
    quantity: int
    item_subtotal_inr: float
    requires_prescription: bool
    is_discontinued: bool = False
    approval_status: str  # "AUTO_APPROVED" | "AUTO_REJECTED"
    decision_reason: str
    matched_report: Optional[Dict[str, Any]] = None
    manufacturer: Optional[str] = None
    pack_size: Optional[str] = None
    normalized_salts: List[str] = Field(default_factory=list)
    interaction_warnings: List[InteractionWarningSchema] = Field(default_factory=list)
    requires_clinical_acknowledgment: bool = False
    images: List[MedicationImageSchema] = Field(default_factory=list)


class OrderItemRequest(BaseModel):
    medication_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class CreateOrderRequest(BaseModel):
    items: List[OrderItemRequest]
    delivery_address: str
    patient_notes: Optional[str] = None


class PharmacyOrderResponse(BaseModel):
    order_id: str
    owner_user_id: str
    patient_id: str
    status: str  # "CONFIRMED" | "REJECTED"
    items: List[Dict[str, Any]] = Field(default_factory=list)
    total_items: int
    approved_items_count: int
    rejected_items_count: int
    total_amount_inr: float
    delivery_address: str
    patient_notes: Optional[str] = ""
    created_at: str
    updated_at: str


class OrderHistoryResponse(BaseModel):
    total_orders: int
    orders: List[PharmacyOrderResponse] = Field(default_factory=list)
