from datetime import datetime
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class DashboardUserProfile(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: List[str] = Field(default_factory=list)
    chronic_conditions: List[str] = Field(default_factory=list)
    emergency_contact: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DashboardUser(BaseModel):
    uid: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    email_verified: bool = False
    provider: str = "password"
    is_active: bool = True
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    profile: Optional[DashboardUserProfile] = None


class DashboardStats(BaseModel):
    total_reports: int = 0
    reports_this_month: int = 0
    processing_reports: int = 0
    health_score: Optional[int] = None


class DashboardReportItem(BaseModel):
    file_id: str
    original_filename: str = "report.pdf"
    mime_type: str = "application/pdf"
    file_size: int = 0
    status: str = "uploaded"
    medication_count: int = 0
    condition_count: int = 0
    health_score: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DashboardHealthSummary(BaseModel):
    available: bool = False
    health_score: Optional[int] = None
    risk_indicators: List[str] = Field(default_factory=list)
    latest_summary: Optional[str] = None
    recommendations: List[str] = Field(default_factory=list)
    source_report_id: Optional[str] = None


class NotificationItem(BaseModel):
    id: str
    title: str = "Notification"
    message: str = ""
    category: Optional[str] = None
    read: bool = False
    created_at: Optional[datetime] = None


class FeatureItem(BaseModel):
    id: str
    title: str = "Feature"
    description: str = ""
    status: Optional[str] = None
    created_at: Optional[datetime] = None


class DashboardResponse(BaseModel):
    user: DashboardUser
    stats: DashboardStats
    recent_reports: List[DashboardReportItem] = Field(default_factory=list)
    health_summary: DashboardHealthSummary
    notifications: List[NotificationItem] = Field(default_factory=list)
    features: List[FeatureItem] = Field(default_factory=list)


# ─── Full Clinical Dashboard Models ──────────────────────────────────────────

class MedicalConditionItem(BaseModel):
    name: str
    icd_code: Optional[str] = None
    severity: str = "moderate"  # low | moderate | high | critical
    diagnosed_at: Optional[str] = None


class MedicationItem(BaseModel):
    name: str
    dosage: str
    frequency: str
    status: str = "active"  # active | paused | completed | discontinued
    prescribed_by: Optional[str] = None
    start_date: Optional[str] = None


class DrugInteractionItem(BaseModel):
    drug_a: str
    drug_b: str
    severity: str = "moderate"  # low | moderate | high
    description: str


class DiseaseInteractionItem(BaseModel):
    drug: str
    condition: str
    severity: str = "moderate"
    description: str


class FoodInteractionItem(BaseModel):
    drug: str
    food: str
    severity: str = "moderate"
    description: str


class MedicationSafetyResponse(BaseModel):
    drug_drug: List[DrugInteractionItem] = Field(default_factory=list)
    drug_disease: List[DiseaseInteractionItem] = Field(default_factory=list)
    drug_food: List[FoodInteractionItem] = Field(default_factory=list)


class ClinicalRecommendationsResponse(BaseModel):
    overall_risk: str = "moderate"  # low | moderate | high | critical
    risk_explanation: str
    precautions: List[str] = Field(default_factory=list)
    self_care: List[str] = Field(default_factory=list)
    diet: List[str] = Field(default_factory=list)
    lifestyle: List[str] = Field(default_factory=list)
    medication_alerts: List[str] = Field(default_factory=list)
    consult_doctor: List[str] = Field(default_factory=list)


class LabDataPointItem(BaseModel):
    date: str
    value: float


class LabResultItem(BaseModel):
    name: str
    unit: str
    latest_value: float
    normal_min: float
    normal_max: float
    trend: List[LabDataPointItem] = Field(default_factory=list)
    status: str = "normal"  # normal | low | high | critical


class ReminderItem(BaseModel):
    id: str
    type: str = "medicine"  # medicine | appointment | health_alert
    title: str
    description: str
    due_at: str
    completed: bool = False


class FullDashboardResponse(BaseModel):
    conditions: List[MedicalConditionItem] = Field(default_factory=list)
    medications: List[MedicationItem] = Field(default_factory=list)
    medication_safety: MedicationSafetyResponse
    clinical_recommendations: Optional[ClinicalRecommendationsResponse] = None
    lab_results: List[LabResultItem] = Field(default_factory=list)
    reminders: List[ReminderItem] = Field(default_factory=list)


class GraphNodeItem(BaseModel):
    id: str
    label: str
    name: str
    category: str  # "patient" | "condition" | "medication" | "interaction" | "evidence"
    status: Optional[str] = None
    severity: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class GraphEdgeItem(BaseModel):
    id: str
    source: str
    target: str
    label: str
    severity: Optional[str] = None


class KnowledgeGraphResponse(BaseModel):
    patient_id: str
    nodes: List[GraphNodeItem] = Field(default_factory=list)
    edges: List[GraphEdgeItem] = Field(default_factory=list)
    total_nodes: int = 0
    total_edges: int = 0
    source: str = "neo4j_hybrid"


