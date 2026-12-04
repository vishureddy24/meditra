import { apiClient } from '@/services/apiClient'

export interface ChatSource {
  type: 'patient_record' | 'medical_knowledge' | 'medication_safety' | string
  report_id?: string
  title?: string
  category?: string
}

export type ClinicalSeverity = 'major' | 'moderate' | 'minor' | 'unknown'
export type EvidenceQuality = 'HIGH' | 'MODERATE' | 'LOW' | 'INSUFFICIENT'
export type SourceRecordStatus = 'VERIFIED' | 'NOT_FOUND' | 'INVALID'
export type ClinicalEvidenceStatus =
  | 'VERIFIED'
  | 'REVIEW_REQUIRED'
  | 'INSUFFICIENT_EVIDENCE'
  | 'CONFLICTING_EVIDENCE'
  | 'OUTDATED'
  | 'NOT_FOUND'
export type PatientValidationStatus =
  | 'CONFIRMED_ACTIVE'
  | 'HISTORICAL_EXPOSURE'
  | 'PROPOSED_EXPOSURE'
  | 'EXCLUDED'
  | 'UNCERTAIN'
  | 'NOT_EVALUATED'
export type MedicationExposureStatus =
  | 'CURRENTLY_PRESCRIBED'
  | 'PATIENT_REPORTED'
  | 'HISTORICAL'
  | 'DISCONTINUED'
  | 'PROPOSED'
  | 'UNCERTAIN'

export interface EvidenceSourceDetail {
  source_name?: string
  source_organization?: string
  source_url?: string | null
  source_identifier?: string
  pmid?: string
  title?: string
  document_title?: string
  evidence_summary?: string
  clinical_claim?: string
}

export interface EvidenceCardItem {
  card_id: string
  interaction_type: 'drug_drug' | 'drug_food' | 'drug_disease' | string
  entities: string[]
  interaction_detected: boolean
  clinical_severity: ClinicalSeverity
  evidence_quality: EvidenceQuality
  source_record_status: SourceRecordStatus
  clinical_evidence_status: ClinicalEvidenceStatus
  patient_specific_validation_status: PatientValidationStatus
  patient_exposure_status?: MedicationExposureStatus | string | null
  evidence_type?: string | null
  mechanism?: string | null
  clinical_effect?: string | null
  clinical_management?: string | null
  clinical_claim?: string | null
  evidence_summary?: string | null
  sources?: EvidenceSourceDetail[]
}

export interface CitationItem {
  citation_id: string
  source_name: string
  document_title: string
  source_organization?: string | null
  source_identifier?: string | null
  pmid?: string | null
  source_url?: string | null
  licensing_notice?: string | null
  publication_date?: string | null
}

export interface SafetyMetadata {
  evaluation_context: 'AUTHENTICATED_PATIENT' | 'SYNTHETIC_FIXTURE' | string
  total_active_interactions: number
  total_verified_findings: number
  total_not_found_pairs: number
  contains_contraindication: boolean
  requires_clinical_review: boolean
  disclaimer: string
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: ChatSource[]
  evidence_cards?: EvidenceCardItem[]
  citations?: CitationItem[]
  interaction_findings?: any[]
  safety_metadata?: SafetyMetadata | null
  created_at?: string
}

export interface ChatResponse {
  answer: string
  response?: string
  sources: ChatSource[]
  conversation_id: string
  evidence_cards?: EvidenceCardItem[]
  citations?: CitationItem[]
  interaction_findings?: any[]
  safety_metadata?: SafetyMetadata | null
}

export interface ChatThread {
  conversation_id: string
  messages: ChatMessage[]
  title?: string
  created_at?: string
  updated_at?: string
}

export const sendChatMessage = async (
  message: string,
  conversation_id?: string
): Promise<ChatResponse> => {
  const response = await apiClient.post<ChatResponse>(
    '/chat',
    {
      message,
      conversation_id,
    },
    { timeout: 60_000 },
  )
  return response.data
}

export const fetchChatHistory = async (): Promise<ChatThread[]> => {
  const response = await apiClient.get<{ conversations: ChatThread[] }>('/chat/history')
  return response.data.conversations
}

export const deleteChatConversation = async (conversation_id: string): Promise<void> => {
  await apiClient.delete(`/chat/history/${conversation_id}`)
}
