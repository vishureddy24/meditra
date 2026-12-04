import { apiClient } from '@/services/apiClient'

export interface HospitalShareRequestItem {
  id: string
  patient_uid: string
  requester_uid: string
  requester_name: string
  requester_email?: string | null
  requester_role: string
  hospital_id?: string | null
  hospital_name: string
  reason?: string
  status: 'pending' | 'approved' | 'rejected' | 'revoked' | string
  requested_at: string
  approved_at?: string | null
  revoked_at?: string | null
}

export interface PatientShareProfileResponse {
  patient_slug: string
  share_url: string
  authorized_hospitals: HospitalShareRequestItem[]
  authorized_hospital_ids?: string[]
  authorized_clinicians?: string[]
  pending_requests: HospitalShareRequestItem[]
}

export interface HospitalPatientRecordResponse {
  patient_slug: string
  patient_uid: string
  demographics: {
    full_name: string
    age?: number | null
    gender?: string | null
    blood_group?: string | null
    allergies: string[]
    chronic_conditions: string[]
    emergency_contact?: string | null
    email?: string | null
    phone_number?: string | null
  }
  active_medications: Array<{
    name: string
    dosage: string
    frequency: string
    status: string
    prescribed_by?: string | null
    start_date?: string | null
  }>
  verified_conditions: Array<{
    name: string
    icd_code?: string | null
    severity: string
    diagnosed_at?: string | null
  }>
  lab_results: Array<{
    test_name: string
    latest_value: string
    unit: string
    reference_range: string
    status: string
  }>
  reports: Array<{
    file_id: string
    original_filename: string
    status: string
    report_date: string
    summary?: string
  }>
  safety_alerts: Array<{
    type: string
    severity: string
    title: string
    description: string
  }>
  audit: {
    audit_id: string
    accessed_by: string
    accessor_role: string
    accessed_at: string
  }
}

export const getPatientShareProfile = async (): Promise<PatientShareProfileResponse> => {
  const response = await apiClient.get<PatientShareProfileResponse>('/patient/share-profile')
  return response.data
}

export const updatePatientShareSlug = async (
  patientSlug: string,
): Promise<{ patient_slug: string; share_url: string; message: string }> => {
  const response = await apiClient.patch('/patient/share-slug', { patient_slug: patientSlug })
  return response.data
}

export const approveHospitalShareRequest = async (requestId: string): Promise<void> => {
  await apiClient.post(`/patient/share-requests/${requestId}/approve`)
}

export const declineHospitalShareRequest = async (requestId: string): Promise<void> => {
  await apiClient.post(`/patient/share-requests/${requestId}/decline`)
}

export const revokeHospitalShareAccess = async (requestId: string): Promise<void> => {
  await apiClient.post(`/patient/share-requests/${requestId}/revoke`)
}

export const getHospitalPatientRecord = async (
  patientSlug: string,
): Promise<HospitalPatientRecordResponse> => {
  const response = await apiClient.get<HospitalPatientRecordResponse>(
    `/hospital/patients/${encodeURIComponent(patientSlug)}`,
  )
  return response.data
}

export const requestHospitalPatientAccess = async (
  patientSlug: string,
  payload?: { hospital_name?: string; reason?: string },
): Promise<{ status: string; message: string; request: HospitalShareRequestItem }> => {
  const response = await apiClient.post(
    `/hospital/patients/${encodeURIComponent(patientSlug)}/request-access`,
    payload || {},
  )
  return response.data
}
