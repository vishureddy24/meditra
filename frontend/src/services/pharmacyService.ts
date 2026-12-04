import { apiClient } from '@/services/apiClient'
import type {
  MedicationCatalogItem,
  VerifiedCartItem,
  PharmacyOrder,
} from '@/types/pharmacy'

export interface CatalogFilterParams {
  q?: string
  filter?: 'all' | 'eligible' | 'otc' | 'rx'
  category?: string
  page?: number
  limit?: number
  patient_id?: string
  include_discontinued?: boolean
}

export interface CatalogResponse {
  items: MedicationCatalogItem[]
  total: number
  page: number
  limit: number
  total_pages: number
  patient_id?: string
}

export interface VerifyItemRequest {
  medication_id: string
  quantity?: number
}

export interface CreateOrderRequest {
  items: Array<{
    medication_id: string
    quantity: number
    clinical_acknowledgment?: boolean
  }>
  delivery_address: string
  patient_notes?: string
}

export interface OrderHistoryResponse {
  orders: PharmacyOrder[]
  total: number
}

export const fetchPharmacyCatalog = async (
  params?: CatalogFilterParams,
  signal?: AbortSignal,
): Promise<CatalogResponse> => {
  const response = await apiClient.get<CatalogResponse>('/pharmacy/catalog', {
    params,
    signal,
  })
  return response.data
}

export const verifyPharmacyItem = async (
  req: VerifyItemRequest,
): Promise<VerifiedCartItem> => {
  const response = await apiClient.post<VerifiedCartItem>('/pharmacy/verify-item', req)
  return response.data
}

export const createPharmacyOrder = async (
  payload: CreateOrderRequest,
): Promise<PharmacyOrder> => {
  const response = await apiClient.post<PharmacyOrder>('/pharmacy/orders', payload)
  return response.data
}

export const fetchPharmacyOrderHistory = async (
  skip = 0,
  limit = 20,
): Promise<OrderHistoryResponse> => {
  const response = await apiClient.get<OrderHistoryResponse>('/pharmacy/orders/history', {
    params: { skip, limit },
  })
  return response.data
}
