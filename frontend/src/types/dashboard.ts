export interface DashboardUserProfile {
  full_name: string | null
  age: number | null
  gender: string | null
  blood_group: string | null
  allergies: string[]
  chronic_conditions: string[]
  emergency_contact: string | null
  created_at: string
  updated_at: string
}

export interface DashboardUser {
  uid: string
  email: string | null
  phone_number: string | null
  display_name: string | null
  photo_url: string | null
  email_verified: boolean
  provider: string
  is_active: boolean
  created_at: string
  last_login_at: string
  profile: DashboardUserProfile
}

export interface DashboardStats {
  total_reports: number
  reports_this_month: number
  processing_reports: number
  health_score: number | null
}

export interface DashboardReportItem {
  file_id: string
  original_filename: string
  mime_type: string
  file_size: number
  status: string
  medication_count?: number
  condition_count?: number
  health_score?: number | null
  created_at: string
  updated_at: string
}

export interface DashboardHealthSummary {
  available: boolean
  health_score: number | null
  risk_indicators: string[]
  latest_summary: string | null
  recommendations: string[]
  source_report_id: string | null
}

export interface NotificationItem {
  id: string
  title: string
  message: string
  category: string | null
  read: boolean
  created_at: string
}

export interface FeatureItem {
  id: string
  title: string
  description: string
  status: string | null
  created_at: string
}

export interface DashboardResponse {
  user: DashboardUser
  stats: DashboardStats
  recent_reports: DashboardReportItem[]
  health_summary: DashboardHealthSummary
  notifications: NotificationItem[]
  features: FeatureItem[]
}
