import { apiClient } from '@/services/apiClient'
import type { DashboardReportItem } from '@/types/dashboard'

export interface ReportListResponse {
  reports: DashboardReportItem[]
  total: number
}

export interface DiseaseEntity {
  entity: string
  type: string
  confidence: number
  start: number
  end: number
}

export interface DiseaseEntitiesResponse {
  patient_id: string
  report_id: string
  workflow: string
  model: string
  task: string
  entities: DiseaseEntity[]
}

export const fetchReports = async (
  skip = 0,
  limit = 20,
): Promise<ReportListResponse> => {
  const response = await apiClient.get<ReportListResponse>('/reports', {
    params: { skip, limit },
  })
  return response.data
}

export const uploadReport = async (
  file: File,
  onProgress?: (pct: number) => void,
) => {
  const formData = new FormData()
  formData.append('file', file)
  const response = await apiClient.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
  return response.data
}

export interface ReportDetails extends DashboardReportItem {
  page_count: number
  ocr_confidence: number | null
  processing_time: number | null
  clean_text: string | null
  raw_text: string | null
  disease_entities?: DiseaseEntity[]
  analysis_result: {
    health_score: number
    risk_indicators: string[]
    summary: string
    recommendations: string[]
    labs?: {
      glucose: number | null
      cholesterol: number | null
      hemoglobin: number | null
    }
  } | null
  processing_history: Array<{ stage: string; time: string }>
  layout_results: any[]
  tables: any[]
}

export const fetchReportDetails = async (reportId: string): Promise<ReportDetails> => {
  const response = await apiClient.get<ReportDetails>(`/report/${reportId}`)
  return response.data
}

export const fetchDiseaseEntities = async (reportId: string): Promise<DiseaseEntitiesResponse> => {
  const response = await apiClient.get<DiseaseEntitiesResponse>(`/reports/${reportId}/entities`)
  return response.data
}

export const deleteReport = async (reportId: string): Promise<{ message: string }> => {
  const response = await apiClient.delete<{ message: string }>(`/report/${reportId}`)
  return response.data
}

