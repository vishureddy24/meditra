import axios, { type AxiosError } from 'axios'
import { auth } from '@/lib/firebase'

/**
 * In development, use a relative base URL ('/api/v1') so the Vite dev server
 * forwards /api/* → http://127.0.0.1:8080/api/*.
 *
 * During development, we normalize any localhost or 127.0.0.1 base URL
 * to '/api/v1' so the browser talks to the Vite dev proxy.
 * In production, set VITE_API_BASE_URL to your backend origin (e.g. https://api.meditra.ai/api/v1).
 */
const rawEnvUrl = (import.meta.env.VITE_API_BASE_URL ?? '').trim()
const isDev = import.meta.env.DEV

const isLocalhostUrl = (url: string) =>
  url.startsWith('http://localhost') ||
  url.startsWith('http://127.0.0.1') ||
  url.startsWith('http://0.0.0.0')

export const BASE_URL =
  !rawEnvUrl || (isDev && isLocalhostUrl(rawEnvUrl)) || rawEnvUrl.startsWith('/api')
    ? (rawEnvUrl.startsWith('/api') ? rawEnvUrl : '/api/v1')
    : rawEnvUrl.endsWith('/api/v1')
      ? rawEnvUrl
      : rawEnvUrl.endsWith('/')
        ? `${rawEnvUrl}api/v1`
        : `${rawEnvUrl}/api/v1`

export const apiClient = axios.create({
  baseURL: BASE_URL,
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
})

// ─── Request: attach Firebase ID token ────────────────────────────────────────
apiClient.interceptors.request.use(
  async (config) => {
    await auth.authStateReady()
    const user = auth.currentUser
    if (user) {
      const token = await user.getIdToken(false)
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error),
)

// ─── Response: 401 → refresh token once, then retry ──────────────────────────
let isRefreshing = false
let pendingRequests: Array<(token: string) => void> = []

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as typeof error.config & { _retry?: boolean }

    if (!error.response) {
      const isTimeout = error.code === 'ECONNABORTED' || error.message?.includes('timeout')
      const msg = isTimeout
        ? 'Request timed out. Please check your connection and try again.'
        : 'Network error. Please check your connection and try again.'
      const networkError = new Error(msg)
      ;(networkError as any).isNetworkError = true
      ;(networkError as any).code = error.code || 'ERR_NETWORK'
      return Promise.reject(networkError)
    }

    if (error.response.status === 401 && !originalRequest?._retry) {
      if (isRefreshing) {
        return new Promise((resolve) => {
          pendingRequests.push((token) => {
            if (originalRequest) {
              originalRequest.headers!.Authorization = `Bearer ${token}`
              resolve(apiClient(originalRequest))
            }
          })
        })
      }

      originalRequest!._retry = true
      isRefreshing = true

      try {
        const user = auth.currentUser
        if (!user) throw new Error('No authenticated user')
        const freshToken = await user.getIdToken(true)
        originalRequest!.headers!.Authorization = `Bearer ${freshToken}`
        pendingRequests.forEach((cb) => cb(freshToken))
        pendingRequests = []
        return apiClient(originalRequest!)
      } catch {
        pendingRequests = []
        await auth.signOut()
        if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
          window.location.href = '/login'
        }
        return Promise.reject(error)
      } finally {
        isRefreshing = false
      }
    }

    const data = error.response?.data as any
    const detail = data?.detail || data?.error?.message || data?.message
    if (detail) {
      const enhancedError = new Error(detail)
      ;(enhancedError as any).response = error.response
      ;(enhancedError as any).data = data
      return Promise.reject(enhancedError)
    }

    return Promise.reject(error)
  },
)

export default apiClient
