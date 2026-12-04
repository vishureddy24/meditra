/**
 * MediTra AI — UTM Tracking Utility
 * Captures campaign attribution parameters from the current URL query string,
 * caches them in sessionStorage across page navigation, and attaches them to analytics/leads.
 */

export interface UtmData {
  utm_source?: string
  utm_medium?: string
  utm_campaign?: string
  utm_term?: string
  utm_content?: string
  referrer?: string
  landing_url?: string
  timestamp?: string
}

const UTM_STORAGE_KEY = 'meditra_utm_parameters'

/**
 * Parses query params from window.location and saves any detected UTM values into sessionStorage.
 * Safe to call on every route change or app load.
 */
export function initUtmTracking(): UtmData {
  if (typeof window === 'undefined') return {}

  try {
    const searchParams = new URLSearchParams(window.location.search)
    const existingRaw = sessionStorage.getItem(UTM_STORAGE_KEY)
    const existing: UtmData = existingRaw ? JSON.parse(existingRaw) : {}

    const source = searchParams.get('utm_source')
    const medium = searchParams.get('utm_medium')
    const campaign = searchParams.get('utm_campaign')
    const term = searchParams.get('utm_term')
    const content = searchParams.get('utm_content')

    // If any new UTM parameter is present in current URL, merge and update
    if (source || medium || campaign || term || content) {
      const updated: UtmData = {
        ...existing,
        utm_source: source || existing.utm_source,
        utm_medium: medium || existing.utm_medium,
        utm_campaign: campaign || existing.utm_campaign,
        utm_term: term || existing.utm_term,
        utm_content: content || existing.utm_content,
        referrer: document.referrer || existing.referrer || 'direct',
        landing_url: window.location.href,
        timestamp: new Date().toISOString(),
      }
      sessionStorage.setItem(UTM_STORAGE_KEY, JSON.stringify(updated))
      return updated
    }

    // If none in current URL but already cached, return existing
    if (existing.utm_source) {
      return existing
    }

    // Default attribution record
    const initial: UtmData = {
      referrer: document.referrer || 'direct',
      landing_url: window.location.href,
      timestamp: new Date().toISOString(),
    }
    sessionStorage.setItem(UTM_STORAGE_KEY, JSON.stringify(initial))
    return initial
  } catch (err) {
    console.warn('[UTM Tracker] Error capturing UTM parameters:', err)
    return {}
  }
}

/**
 * Retrieves the currently stored UTM and attribution metadata.
 */
export function getUtmData(): UtmData {
  if (typeof window === 'undefined') return {}
  try {
    const raw = sessionStorage.getItem(UTM_STORAGE_KEY)
    return raw ? JSON.parse(raw) : {}
  } catch {
    return {}
  }
}

/**
 * Decorates an event payload with current UTM attribution data.
 */
export function attachUtmToPayload<T extends Record<string, any>>(payload: T): T & { attribution: UtmData } {
  return {
    ...payload,
    attribution: getUtmData(),
  }
}
