import React, { useEffect, useState } from 'react'
import { useParams, useLocation, useNavigate, Link } from 'react-router-dom'
import {
  ShieldAlert,
  ShieldCheck,
  Building2,
  Lock,
  Clock,
  Activity,
  Pill,
  FileText,
  FlaskConical,
  AlertTriangle,
  UserCheck,
  Send,
  ArrowLeft,
  CheckCircle2,
} from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  getHospitalPatientRecord,
  requestHospitalPatientAccess,
  type HospitalPatientRecordResponse,
} from '@/services/patientShareService'

const HOSPITAL_ROLES = new Set(['hospital_admin', 'hospital_management', 'clinician'])

const HospitalPatientRecordPage: React.FC = () => {
  const { patientSlug } = useParams<{ patientSlug: string }>()
  const { user, role, loading: authLoading, profileLoading } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const [record, setRecord] = useState<HospitalPatientRecordResponse | null>(null)
  const [pageState, setPageState] = useState<
    'loading' | 'unauthenticated' | 'forbidden_non_hospital' | 'approval_required' | 'not_found' | 'error' | 'authorized'
  >('loading')
  const [errorMessage, setErrorMessage] = useState<string>('')
  const [hasPendingRequest, setHasPendingRequest] = useState(false)
  const [hospitalNameInput, setHospitalNameInput] = useState('')
  const [reasonInput, setReasonInput] = useState('Clinical care coordination & inpatient review')
  const [submittingRequest, setSubmittingRequest] = useState(false)
  const [requestFeedback, setRequestFeedback] = useState<string | null>(null)

  useEffect(() => {
    if (authLoading || profileLoading) {
      setPageState('loading')
      return
    }

    if (!user) {
      setPageState('unauthenticated')
      return
    }

    const normalizedRole = (role || '').toLowerCase()
    if (!HOSPITAL_ROLES.has(normalizedRole)) {
      setPageState('forbidden_non_hospital')
      return
    }

    if (!patientSlug) {
      setPageState('not_found')
      return
    }

    let cancelled = false
    const loadRecord = async () => {
      setPageState('loading')
      setErrorMessage('')
      try {
        const data = await getHospitalPatientRecord(patientSlug)
        if (cancelled) return
        setRecord(data)
        setPageState('authorized')
      } catch (err: any) {
        if (cancelled) return
        const statusCode = err?.response?.status
        const payload = err?.response?.data || {}
        if (statusCode === 403 && payload.status === 'APPROVAL_REQUIRED') {
          setHasPendingRequest(!!payload.has_pending_request)
          setPageState('approval_required')
        } else if (statusCode === 403 || statusCode === 401) {
          setErrorMessage(payload.detail || 'Access restricted to verified Hospital Management personnel only.')
          setPageState('forbidden_non_hospital')
        } else if (statusCode === 404) {
          setErrorMessage(payload.detail || 'Patient clinical handle not found.')
          setPageState('not_found')
        } else {
          setErrorMessage(payload.detail || err?.message || 'Unable to load hospital patient summary.')
          setPageState('error')
        }
      }
    }

    loadRecord()
    return () => {
      cancelled = true
    }
  }, [patientSlug, user, role, authLoading, profileLoading])

  const handleRequestAccess = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!patientSlug) return
    setSubmittingRequest(true)
    setRequestFeedback(null)
    try {
      const res = await requestHospitalPatientAccess(patientSlug, {
        hospital_name: hospitalNameInput.trim() || undefined,
        reason: reasonInput.trim() || undefined,
      })
      if (res.status === 'ALREADY_APPROVED') {
        const fresh = await getHospitalPatientRecord(patientSlug)
        setRecord(fresh)
        setPageState('authorized')
      } else {
        setHasPendingRequest(true)
        setRequestFeedback(res.message || 'Access request sent to patient for approval.')
      }
    } catch (err: any) {
      setRequestFeedback(err?.response?.data?.detail || 'Failed to submit clinical access request.')
    } finally {
      setSubmittingRequest(false)
    }
  }

  if (pageState === 'loading') {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-6 text-foreground">
        <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-sm text-muted-foreground">Verifying hospital credentials & patient consent...</p>
      </div>
    )
  }

  if (pageState === 'unauthenticated') {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-3xl border border-border bg-card p-8 text-center shadow-xl space-y-5">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-amber-500/10 flex items-center justify-center border border-amber-500/20">
            <Lock className="w-7 h-7 text-amber-500" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-bold text-foreground">Restricted Clinical Profile</h1>
            <p className="text-sm text-muted-foreground">
              The record <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-muted">/p/{patientSlug}</span> is
              strictly restricted to verified <strong>Hospital Management</strong> personnel.
            </p>
          </div>
          <Button
            onClick={() => navigate('/login', { state: { from: location } })}
            className="w-full"
          >
            Sign In with Hospital Account
          </Button>
        </div>
      </div>
    )
  }

  if (pageState === 'forbidden_non_hospital') {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-lg w-full rounded-3xl border border-rose-500/30 bg-card p-8 text-center shadow-xl space-y-5">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-rose-500/10 flex items-center justify-center border border-rose-500/20">
            <ShieldAlert className="w-7 h-7 text-rose-500" />
          </div>
          <div className="space-y-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-600 dark:text-rose-400">
              HTTP 403 • Hospital Management Only
            </span>
            <h1 className="text-xl font-bold text-foreground">Restricted Access</h1>
            <p className="text-sm text-muted-foreground leading-relaxed">
              {errorMessage ||
                'Access to patient clinical URLs (/p/:patientSlug) is restricted to verified Hospital Management and authorized Clinician personnel only.'}
            </p>
          </div>
          <div className="flex justify-center gap-3 pt-2">
            <Button variant="outline" asChild>
              <Link to="/dashboard">
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back to Dashboard
              </Link>
            </Button>
          </div>
        </div>
      </div>
    )
  }

  if (pageState === 'approval_required') {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-lg w-full rounded-3xl border border-border bg-card p-8 shadow-xl space-y-6">
          <div className="flex items-start gap-4">
            <div className="w-12 h-12 rounded-2xl bg-blue-500/10 flex items-center justify-center border border-blue-500/20 shrink-0">
              <Building2 className="w-6 h-6 text-blue-500" />
            </div>
            <div>
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20">
                Patient Consent Required
              </span>
              <h1 className="text-xl font-bold text-foreground mt-1">Request Clinical Access</h1>
              <p className="text-xs text-muted-foreground mt-1">
                Target Profile: <span className="font-mono font-semibold text-foreground">/p/{patientSlug}</span>
              </p>
            </div>
          </div>

          {hasPendingRequest ? (
            <div className="rounded-2xl bg-amber-500/10 border border-amber-500/20 p-4 flex items-start gap-3">
              <Clock className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
              <div className="text-sm">
                <p className="font-semibold text-foreground">Pending Patient Authorization</p>
                <p className="text-xs text-muted-foreground mt-1">
                  Your hospital management request is awaiting approval in the patient's <strong>Settings & Security</strong> controls.
                </p>
              </div>
            </div>
          ) : (
            <form onSubmit={handleRequestAccess} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">Hospital / Department Name (Optional)</label>
                <Input
                  value={hospitalNameInput}
                  onChange={(e) => setHospitalNameInput(e.target.value)}
                  placeholder="e.g. CityCare Cardiology Hospital"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-foreground">Clinical Purpose</label>
                <Input
                  value={reasonInput}
                  onChange={(e) => setReasonInput(e.target.value)}
                  placeholder="e.g. Emergency care review or inpatient admission"
                />
              </div>
              <Button type="submit" disabled={submittingRequest} className="w-full gap-2">
                <Send className="w-4 h-4" />
                {submittingRequest ? 'Sending Request...' : 'Request Clinical Access'}
              </Button>
            </form>
          )}

          {requestFeedback && (
            <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{requestFeedback}</span>
            </div>
          )}
        </div>
      </div>
    )
  }

  if (pageState === 'not_found' || pageState === 'error' || !record) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-3xl border border-border bg-card p-8 text-center space-y-4">
          <AlertTriangle className="w-10 h-10 text-amber-500 mx-auto" />
          <h1 className="text-lg font-bold text-foreground">Clinical Profile Unavailable</h1>
          <p className="text-sm text-muted-foreground">{errorMessage || 'No clinical profile matches that handle.'}</p>
          <Button variant="outline" asChild>
            <Link to="/">Return Home</Link>
          </Button>
        </div>
      </div>
    )
  }

  const { demographics, active_medications, verified_conditions, lab_results, reports, safety_alerts, audit } = record

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6 pb-20 text-foreground">
      {/* Hospital Header & Immutable Audit Banner */}
      <div className="rounded-3xl border border-blue-500/30 bg-gradient-to-r from-slate-900 via-blue-950 to-slate-900 p-6 text-white shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-200 border border-emerald-400/30 text-xs font-semibold">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>Verified Hospital Management Access • Patient Authorized</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">{demographics.full_name}</h1>
            <p className="text-xs text-blue-200/80 font-mono">
              Handle: /p/{record.patient_slug} • Age: {demographics.age ?? 'N/A'} • Gender:{' '}
              {demographics.gender ?? 'N/A'} • Blood Group: {demographics.blood_group ?? 'N/A'}
            </p>
          </div>
          <div className="rounded-2xl bg-white/10 backdrop-blur border border-white/15 px-4 py-3 text-xs space-y-1">
            <div className="flex items-center gap-1.5 text-blue-100 font-semibold">
              <UserCheck className="w-3.5 h-3.5 text-emerald-300" />
              <span>Audit Log: {audit.audit_id}</span>
            </div>
            <div className="text-blue-200/80">Accessed by: {audit.accessed_by} ({audit.accessor_role})</div>
          </div>
        </div>
      </div>

      {/* Safety Alerts */}
      {safety_alerts.length > 0 && (
        <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-5 space-y-3">
          <div className="flex items-center gap-2 text-rose-600 dark:text-rose-400 font-bold text-sm">
            <AlertTriangle className="w-4 h-4" />
            <span>Clinical Safety Alerts ({safety_alerts.length})</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {safety_alerts.map((alert, i) => (
              <div key={i} className="rounded-xl bg-card/80 border border-rose-500/20 p-3 text-xs space-y-1">
                <div className="font-bold text-foreground flex items-center justify-between">
                  <span>{alert.title}</span>
                  <span className="uppercase text-[10px] px-2 py-0.5 rounded bg-rose-500/15 text-rose-500">{alert.severity}</span>
                </div>
                <p className="text-muted-foreground">{alert.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Conditions & Medications */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-3xl border border-border bg-card p-6 space-y-4 shadow-sm">
          <div className="flex items-center gap-2 font-bold text-base">
            <Activity className="w-5 h-5 text-blue-500" />
            <h2>Verified Medical Conditions ({verified_conditions.length})</h2>
          </div>
          {verified_conditions.length === 0 ? (
            <p className="text-xs text-muted-foreground">No verified conditions on record.</p>
          ) : (
            <div className="space-y-2">
              {verified_conditions.map((c, idx) => (
                <div key={idx} className="rounded-xl bg-muted/40 border border-border p-3 flex items-center justify-between text-sm">
                  <span className="font-semibold">{c.name}</span>
                  <span className="text-xs font-mono text-muted-foreground">{c.icd_code || c.severity}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-3xl border border-border bg-card p-6 space-y-4 shadow-sm">
          <div className="flex items-center gap-2 font-bold text-base">
            <Pill className="w-5 h-5 text-emerald-500" />
            <h2>Active Medications ({active_medications.length})</h2>
          </div>
          {active_medications.length === 0 ? (
            <p className="text-xs text-muted-foreground">No active medications on record.</p>
          ) : (
            <div className="space-y-2">
              {active_medications.map((m, idx) => (
                <div key={idx} className="rounded-xl bg-muted/40 border border-border p-3 flex items-center justify-between text-sm">
                  <div>
                    <div className="font-semibold">{m.name}</div>
                    <div className="text-xs text-muted-foreground">{m.dosage} • {m.frequency}</div>
                  </div>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-medium">
                    {m.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Labs & Reports */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-3xl border border-border bg-card p-6 space-y-4 shadow-sm">
          <div className="flex items-center gap-2 font-bold text-base">
            <FlaskConical className="w-5 h-5 text-indigo-500" />
            <h2>Lab Biomarkers ({lab_results.length})</h2>
          </div>
          {lab_results.length === 0 ? (
            <p className="text-xs text-muted-foreground">No lab biomarkers recorded.</p>
          ) : (
            <div className="space-y-2">
              {lab_results.map((lab, idx) => (
                <div key={idx} className="rounded-xl bg-muted/40 border border-border p-3 flex items-center justify-between text-xs">
                  <span className="font-semibold text-sm">{lab.test_name}</span>
                  <span className="font-mono font-bold">
                    {lab.latest_value} {lab.unit} ({lab.status})
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-3xl border border-border bg-card p-6 space-y-4 shadow-sm">
          <div className="flex items-center gap-2 font-bold text-base">
            <FileText className="w-5 h-5 text-amber-500" />
            <h2>Processed Clinical Reports ({reports.length})</h2>
          </div>
          {reports.length === 0 ? (
            <p className="text-xs text-muted-foreground">No processed reports found.</p>
          ) : (
            <div className="space-y-2">
              {reports.map((rep) => (
                <div key={rep.file_id} className="rounded-xl bg-muted/40 border border-border p-3 text-xs space-y-1">
                  <div className="font-semibold text-sm text-foreground">{rep.original_filename}</div>
                  {rep.summary && <p className="text-muted-foreground line-clamp-2">{rep.summary}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default HospitalPatientRecordPage
