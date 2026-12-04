import { apiClient } from '@/services/apiClient'
import type { DashboardResponse } from '@/types/dashboard'

// baseURL is already '/api/v1' — just use the relative path
export const fetchDashboard = async (): Promise<DashboardResponse> => {
  const response = await apiClient.get<DashboardResponse>('/dashboard')
  return response.data
}
