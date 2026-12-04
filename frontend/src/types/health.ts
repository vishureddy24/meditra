// ─── Extended health types for the full dashboard ────────────────────────────

export type RiskLevel = 'low' | 'moderate' | 'high' | 'critical'
export type InteractionSeverity = 'low' | 'moderate' | 'high'
export type MedicationStatus = 'active' | 'paused' | 'completed' | 'discontinued'
export type ReminderType = 'medicine' | 'appointment' | 'health_alert'

export interface MedicalCondition {
  name: string
  icd_code?: string | null
  severity: RiskLevel
  diagnosed_at?: string | null
}

export interface Medication {
  name: string
  dosage: string
  frequency: string
  status: MedicationStatus
  prescribed_by?: string | null
  start_date?: string | null
}

export interface DrugInteraction {
  drug_a: string
  drug_b: string
  severity: InteractionSeverity
  description: string
}

export interface DiseaseInteraction {
  drug: string
  condition: string
  severity: InteractionSeverity
  description: string
}

export interface FoodInteraction {
  drug: string
  food: string
  severity: InteractionSeverity
  description: string
}

export interface MedicationSafety {
  drug_drug: DrugInteraction[]
  drug_disease: DiseaseInteraction[]
  drug_food: FoodInteraction[]
}

export interface ClinicalRecommendations {
  overall_risk: RiskLevel
  risk_explanation: string
  precautions: string[]
  self_care: string[]
  diet: string[]
  lifestyle: string[]
  medication_alerts: string[]
  consult_doctor: string[]
}

export interface LabDataPoint {
  date: string
  value: number
}

export interface LabResult {
  name: string
  unit: string
  latest_value: number
  normal_min: number
  normal_max: number
  trend: LabDataPoint[]
  status: 'normal' | 'low' | 'high' | 'critical'
}

export interface Reminder {
  id: string
  type: ReminderType
  title: string
  description: string
  due_at: string
  completed: boolean
}

export interface FullDashboardData {
  conditions: MedicalCondition[]
  medications: Medication[]
  medication_safety: MedicationSafety
  clinical_recommendations: ClinicalRecommendations | null
  lab_results: LabResult[]
  reminders: Reminder[]
}

export type GraphNodeCategory = 'patient' | 'condition' | 'medication' | 'interaction' | 'evidence'

export interface GraphNodeItem {
  id: string
  label: string
  name: string
  category: GraphNodeCategory
  status?: string | null
  severity?: string | null
  details: Record<string, any>
}

export interface GraphEdgeItem {
  id: string
  source: string
  target: string
  label: string
  severity?: string | null
}

export interface KnowledgeGraphData {
  patient_id: string
  nodes: GraphNodeItem[]
  edges: GraphEdgeItem[]
  total_nodes: number
  total_edges: number
  source: string
}


export interface ErrorWorkflowInfo {
  name: string
  id?: string
}

export interface ErrorNodeInfo {
  name: string
  type?: string
}

export interface ProcessingErrorDetail {
  code: string
  message: string
  workflow?: ErrorWorkflowInfo
  node?: ErrorNodeInfo
  stage: string
  details?: string
  retryable?: boolean
  timestamp?: string
}

export interface ReportStatusResponse {
  file_id: string
  status: 'uploaded' | 'processing' | 'processed' | 'failed'
  stage: string
  progress: number
  processing_time?: number | null
  health_score?: number | null
  completed_at?: string | null
  error?: string | null
  error_details?: ProcessingErrorDetail | null
  updated_at: string
}

