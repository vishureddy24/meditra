import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'

interface RouteMetadata {
  title: string
  description: string
}

const ROUTE_META_MAP: Record<string, RouteMetadata> = {
  '/': {
    title: 'Turn Medical Reports Into Actionable Insights',
    description: 'MediTra AI provides clinical drug-drug interaction intelligence, medical report interpretation, and evidence-first safety screening for patients and clinicians.',
  },
  '/login': {
    title: 'Sign In to Your Account',
    description: 'Access your secure MediTra AI patient and clinical intelligence portal.',
  },
  '/signup': {
    title: 'Create Your Account',
    description: 'Join MediTra AI for personalized medical report analysis, longitudinal medication tracking, and interaction safety checks.',
  },
  '/forgot-password': {
    title: 'Reset Your Password',
    description: 'Recover access to your MediTra AI healthcare account securely.',
  },
  '/phone-auth': {
    title: 'Phone Authentication',
    description: 'Secure one-time passcode sign-in for your MediTra AI account.',
  },
  '/verify-email': {
    title: 'Verify Your Email',
    description: 'Confirm your email address to activate your MediTra AI patient account.',
  },
  '/dashboard': {
    title: 'Clinical Dashboard',
    description: 'View your health summary, active medication reconciliation status, and recent medical report analyses.',
  },
  '/dashboard/upload': {
    title: 'Upload Medical Report',
    description: 'Securely upload laboratory results, pathology reports, radiology imaging notes, and prescriptions for Bio_ClinicalBERT entity extraction.',
  },
  '/dashboard/history': {
    title: 'Report History & Lab Trends',
    description: 'Review longitudinal medical reports, disease biomarkers, and medication history across time.',
  },
  '/dashboard/chat': {
    title: 'Clinical Interaction AI Assistant',
    description: 'Chat with your evidence-first AI assistant to screen for drug-drug interactions, food contraindications, and AERD sensitivities.',
  },
  '/dashboard/profile': {
    title: 'Patient Health Profile',
    description: 'Manage personal demographics, emergency contacts, confirmed health conditions, and known drug allergies.',
  },
  '/dashboard/settings': {
    title: 'Account Settings & Privacy',
    description: 'Configure multi-factor authentication, data retention preferences, export clinical records, and manage security settings.',
  },
  '/doctor/login': {
    title: 'Doctor Portal Login',
    description: 'Clinician sign-in for licensed medical practitioners to review patient records and interaction intelligence.',
  },
  '/doctor/register': {
    title: 'Doctor Registration',
    description: 'Register as a licensed medical provider with NPI / medical license verification.',
  },
  '/doctor/dashboard': {
    title: 'Doctor Clinical Dashboard',
    description: 'Review assigned patient panels, laboratory analyses, and interaction intelligence alerts.',
  },
  '/admin/login': {
    title: 'Administrator Console Login',
    description: 'Secure MFA-protected administrative access for system compliance and tenant management.',
  },
  '/admin/dashboard': {
    title: 'Administrator Console',
    description: 'System telemetry, user access audits, and pipeline orchestration controls.',
  },
}

const DEFAULT_META: RouteMetadata = {
  title: 'Turn Medical Reports Into Actionable Insights',
  description: 'MediTra AI delivers AI-powered clinical intelligence, medication safety screening, and clear plain-language health reports.',
}

export function usePageMetadata(customTitle?: string, customDescription?: string) {
  const location = useLocation()

  useEffect(() => {
    const matched = ROUTE_META_MAP[location.pathname] || DEFAULT_META
    const activeTitle = customTitle || matched.title
    const activeDescription = customDescription || matched.description

    document.title = `${activeTitle} — MediTra AI`

    // Update meta description
    let metaDesc = document.querySelector('meta[name="description"]')
    if (!metaDesc) {
      metaDesc = document.createElement('meta')
      metaDesc.setAttribute('name', 'description')
      document.head.appendChild(metaDesc)
    }
    metaDesc.setAttribute('content', activeDescription)

    // Update OpenGraph meta
    let ogTitle = document.querySelector('meta[property="og:title"]')
    if (ogTitle) {
      ogTitle.setAttribute('content', `${activeTitle} — MediTra AI`)
    }
    let ogDesc = document.querySelector('meta[property="og:description"]')
    if (ogDesc) {
      ogDesc.setAttribute('content', activeDescription)
    }
  }, [location.pathname, customTitle, customDescription])
}
