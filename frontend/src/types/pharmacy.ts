export type DosageFormType = 'tablet_box' | 'capsule_bottle' | 'blister_strip' | 'inhaler'

export type EligibilityStatus = 'ELIGIBLE_OTC' | 'ELIGIBLE_PRESCRIBED' | 'REQUIRES_PRESCRIPTION_UPLOAD'

export type ApprovalStatus = 'AUTO_APPROVED' | 'AUTO_REJECTED'

export interface MedicationImage {
  type: 'front_pack' | 'composition_label' | 'dosage_unit' | 'safety_card' | string
  url: string
  caption: string
  source: string
}

export interface MedicationCatalogItem {
  medication_id: string
  generic_name: string
  brand_name: string
  strength: string
  dosage_form: DosageFormType
  category: string
  package_theme_color: string
  accent_color: string
  price_inr: number
  rxnorm_code?: string
  active_ingredients: string[]
  normalized_salts?: string[]
  manufacturer?: string | null
  pack_size?: string | null
  dosage_instructions: string
  storage_instructions: string
  requires_prescription: boolean
  is_discontinued?: boolean
  eligibility_status: EligibilityStatus
  eligibility_message: string
  matched_report?: {
    matched_report_id: string
    reconciliation_status: string
    verified_at: string
    report_name: string
  } | null
  images: MedicationImage[]
  clinical_precautions: string[]
}

export interface InteractionWarning {
  type: string
  drug_a?: string
  drug_b?: string
  drug?: string
  condition?: string
  severity: 'low' | 'moderate' | 'high'
  description: string
}

export interface VerifiedCartItem {
  medication_id: string
  generic_name: string
  brand_name: string
  strength: string
  dosage_form: DosageFormType
  package_theme_color: string
  accent_color: string
  price_inr: number
  quantity: number
  item_subtotal_inr: number
  requires_prescription: boolean
  is_discontinued?: boolean
  approval_status: ApprovalStatus
  decision_reason: string
  matched_report?: {
    matched_report_id: string
    reconciliation_status: string
    verified_at: string
    report_name: string
  } | null
  interaction_warnings: InteractionWarning[]
  requires_clinical_acknowledgment: boolean
  manufacturer?: string | null
  pack_size?: string | null
  normalized_salts?: string[]
  images: MedicationImage[]
}

export interface PharmacyOrder {
  order_id: string
  owner_user_id: string
  patient_id: string
  status: 'CONFIRMED' | 'REJECTED'
  items: VerifiedCartItem[]
  total_items: number
  approved_items_count: number
  rejected_items_count: number
  total_amount_inr: number
  delivery_address: string
  patient_notes?: string
  created_at: string
  updated_at: string
}
