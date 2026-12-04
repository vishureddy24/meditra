import { apiClient } from '@/services/apiClient'
import type { FullDashboardData, KnowledgeGraphData } from '@/types/health'

/**
 * Returns a fallback FullDashboardData object.
 */
export const emptyFullDashboard = (): FullDashboardData => ({
  conditions: [],
  medications: [],
  medication_safety: { drug_drug: [], drug_disease: [], drug_food: [] },
  clinical_recommendations: null,
  lab_results: [],
  reminders: [],
})

/**
 * Fetches synthesized patient clinical data:
 * Conditions, Medications, Medication Safety, Recommendations, Lab Trends, and Reminders.
 */
export const fetchFullDashboard = async (): Promise<FullDashboardData> => {
  const response = await apiClient.get<FullDashboardData>('/dashboard/full')
  return response.data
}

/**
 * Fetches the 2-hop clinical knowledge graph:
 * (:Patient) -> (:Disease) / (:Medication) -> (:Interaction) -> (:EvidenceSource)
 */
export const fetchKnowledgeGraph = async (): Promise<KnowledgeGraphData> => {
  const response = await apiClient.get<KnowledgeGraphData>('/dashboard/knowledge-graph')
  return response.data
}

