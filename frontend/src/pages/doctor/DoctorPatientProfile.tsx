import React, { useEffect, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { apiClient } from '@/services/apiClient'
import {
  ArrowLeft,
  User,
  Activity,
  Heart,
  FileText,
  TrendingUp,
  BrainCircuit,
  Clock,
  RefreshCw,
  AlertTriangle,
  Lock,
  PlusCircle,
  Calendar,
  AlertCircle,
  ClipboardList
} from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'

interface PatientInfo {
  uid: string
  display_name: string
  photo_url?: string
  username: string
  public_profile_id: string
  email?: string
  phone_number?: string
  age?: number
  gender?: string
  blood_group?: string
  emergency_contact?: string
  chronic_conditions: string[]
  allergies: string[]
}

interface ReportItem {
  file_id: string
  original_filename: string
  mime_type: string
  status: string
  stage: string
  created_at: string
}

interface Medication {
  name: string
  original_text: string
  report_id: string
  rxnorm?: string
}

interface LabResult {
  test_name: string
  original_text: string
  report_id: string
  value?: string
  unit?: string
  reference_range?: string
  loinc?: string
}

interface Diagnosis {
  name: string
  original_text: string
  report_id: string
  icd?: string
}

interface TimelineItem {
  date: string
  event: string
  type: string
  details: string
}

interface AIInsight {
  id: string
  summary: string
  recommendation: string
  risk_score?: string
  created_at: string
}

const DoctorPatientProfile = () => {
  const { username } = useParams<{ username: string }>()
  const navigate = useNavigate()
  
  const [patient, setPatient] = useState<PatientInfo | null>(null)
  const [reports, setReports] = useState<ReportItem[]>([])
  const [medications, setMedications] = useState<Medication[]>([])
  const [labResults, setLabResults] = useState<LabResult[]>([])
  const [diagnoses, setDiagnoses] = useState<Diagnosis[]>([])
  const [timeline, setTimeline] = useState<TimelineItem[]>([])
  const [aiInsights, setAiInsights] = useState<AIInsight[]>([])
  
  const [loading, setLoading] = useState(true)
  const [accessError, setAccessError] = useState<string | null>(null)
  const [requestFeedback, setRequestFeedback] = useState('')
  const [requestLoading, setRequestLoading] = useState(false)

  const fetchProfile = async () => {
    setLoading(true)
    setAccessError(null)
    try {
      const res = await apiClient.get(`/doctors/patients/${username}`)
      const data = res.data
      setPatient(data.patient)
      setReports(data.reports)
      setMedications(data.medications)
      setLabResults(data.lab_results)
      setDiagnoses(data.diagnoses)
      setTimeline(data.timeline)
      setAiInsights(data.ai_insights)
    } catch (err: any) {
      if (err.response && err.response.status === 403) {
        setAccessError(err.response.data.detail || 'Access Denied')
      } else {
        setAccessError('Patient clinical profile could not be resolved.')
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (username) {
      fetchProfile()
    }
  }, [username])

  const handleRequestAccess = async () => {
    if (!username) return
    setRequestFeedback('')
    setRequestLoading(true)
    try {
      const response = await apiClient.post(`/access/request/${username}`)
      setRequestFeedback(response.data.message || 'Access request sent successfully.')
    } catch (err: any) {
      setRequestFeedback(err.message || 'Failed to submit access request.')
    } finally {
      setRequestLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0B1220] text-white">
        <RefreshCw className="animate-spin text-teal-400" size={32} />
      </div>
    )
  }

  // Access Denied Screen / Request Access UI
  if (accessError) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B1220] px-4 text-center text-white">
        <div className="mb-6 rounded-full bg-red-500/10 p-5 text-red-400">
          <Lock size={48} />
        </div>
        <h1 className="mb-3 text-2xl font-bold md:text-3xl">Access Required</h1>
        <p className="mb-6 max-w-md text-sm text-white/50">
          This patient's medical profile is private. You need explicit authorization from the patient to view their clinical information.
        </p>
        
        {requestFeedback ? (
          <div className="mb-6 rounded-xl bg-teal-500/10 border border-teal-500/20 px-4 py-3 text-sm text-teal-400 max-w-sm">
            {requestFeedback}
          </div>
        ) : (
          <button
            onClick={handleRequestAccess}
            disabled={requestLoading}
            className="flex items-center gap-2 rounded-xl bg-teal-500 px-6 py-3 text-sm font-semibold hover:bg-teal-600 transition-colors disabled:opacity-50"
          >
            {requestLoading ? <RefreshCw className="animate-spin" size={16} /> : <PlusCircle size={18} />}
            Request Access
          </button>
        )}

        <Link to="/doctor/dashboard" className="mt-8 flex items-center gap-1 text-xs text-white/40 hover:text-white transition-colors">
          <ArrowLeft size={12} /> Back to Doctor Dashboard
        </Link>
      </div>
    )
  }

  // Extract blood sugars or HbA1c values for graphing if any exist
  const loincData = labResults
    .filter((l) => l.value && !isNaN(Number(l.value)))
    .map((l) => ({
      name: l.test_name,
      value: Number(l.value),
      unit: l.unit
    }))

  return (
    <div className="min-h-screen bg-[#0B1220] pb-12 text-white">
      {/* Top Banner */}
      <div className="border-b border-white/10 bg-[#121B2E] px-6 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <Link
            to="/doctor/dashboard"
            className="flex items-center gap-1.5 text-sm text-white/60 hover:text-white transition-colors"
          >
            <ArrowLeft size={16} /> Back to Dashboard
          </Link>
          <span className="rounded bg-teal-500/20 px-2.5 py-1 text-xs font-semibold text-teal-400">
            Active Session Verified
          </span>
        </div>
      </div>

      <main className="mx-auto max-w-7xl px-6 py-8">
        {/* Patient Header Block */}
        <div className="mb-8 rounded-2xl border border-white/10 bg-[#121B2E] p-6 md:p-8">
          <div className="flex flex-col gap-6 md:flex-row md:items-center">
            <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full bg-teal-500/10 text-teal-400 text-3xl font-bold">
              {patient?.display_name ? patient.display_name[0] : <User />}
            </div>
            
            <div className="flex-1">
              <h2 className="text-xl font-bold md:text-2xl">{patient?.display_name}</h2>
              <p className="text-sm text-white/50">ID: {patient?.public_profile_id}</p>
              
              <div className="mt-4 grid gap-4 text-sm md:grid-cols-3 lg:grid-cols-4">
                <div>
                  <span className="text-white/40">Age:</span> {patient?.age || 'N/A'}
                </div>
                <div>
                  <span className="text-white/40">Gender:</span> {patient?.gender || 'N/A'}
                </div>
                <div>
                  <span className="text-white/40">Blood Group:</span> {patient?.blood_group || 'N/A'}
                </div>
                {patient?.phone_number && (
                  <div>
                    <span className="text-white/40">Phone:</span> {patient.phone_number}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Clinical Tabs Grid */}
        <div className="grid gap-8 md:grid-cols-3">
          {/* Medical History, Diagnoses, Medications & Allergies (2 cols) */}
          <div className="space-y-8 md:col-span-2">
            {/* Overview / Clinical Summary */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <Heart className="text-teal-400" size={18} /> Medical Overview
              </h3>
              
              <div className="grid gap-6 md:grid-cols-2">
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-white/40">Chronic Conditions</h4>
                  {patient?.chronic_conditions && patient.chronic_conditions.length > 0 ? (
                    <ul className="mt-2 space-y-1.5">
                      {patient.chronic_conditions.map((cond, idx) => (
                        <li key={idx} className="rounded-lg bg-[#0B1220] px-3 py-2 text-sm">{cond}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-sm text-white/30">None declared.</p>
                  )}
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-white/40">Allergies</h4>
                  {patient?.allergies && patient.allergies.length > 0 ? (
                    <ul className="mt-2 space-y-1.5">
                      {patient.allergies.map((alg, idx) => (
                        <li key={idx} className="rounded-lg bg-red-500/10 border border-red-500/10 px-3 py-2 text-sm text-red-400">{alg}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-sm text-white/30">No known allergies.</p>
                  )}
                </div>
              </div>
            </div>

            {/* Extracted Diagnoses */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <Activity className="text-teal-400" size={18} /> Extracted Diagnoses (ICD mapping)
              </h3>
              {diagnoses.length === 0 ? (
                <p className="text-sm text-white/30">No clinical diagnoses identified in uploaded reports.</p>
              ) : (
                <div className="overflow-hidden rounded-xl border border-white/5 bg-[#0B1220]/40">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-white/10 bg-[#0B1220]/80 text-xs font-semibold text-white/40 uppercase">
                        <th className="px-4 py-3">Detected Term</th>
                        <th className="px-4 py-3">Normalized Diagnosis</th>
                        <th className="px-4 py-3">ICD Reference</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 text-sm">
                      {diagnoses.map((diag, idx) => (
                        <tr key={idx}>
                          <td className="px-4 py-3 font-medium">{diag.original_text}</td>
                          <td className="px-4 py-3 text-teal-400">{diag.name}</td>
                          <td className="px-4 py-3 font-mono text-xs text-white/40">{diag.icd || 'Pending'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Extracted Medications */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <ClipboardList className="text-teal-400" size={18} /> Medications (RxNorm mapping)
              </h3>
              {medications.length === 0 ? (
                <p className="text-sm text-white/30">No medications identified in uploaded reports.</p>
              ) : (
                <div className="overflow-hidden rounded-xl border border-white/5 bg-[#0B1220]/40">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-white/10 bg-[#0B1220]/80 text-xs font-semibold text-white/40 uppercase">
                        <th className="px-4 py-3">Prescribed Term</th>
                        <th className="px-4 py-3">Normalized Drug</th>
                        <th className="px-4 py-3">RxNorm ID</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 text-sm">
                      {medications.map((med, idx) => (
                        <tr key={idx}>
                          <td className="px-4 py-3 font-medium">{med.original_text}</td>
                          <td className="px-4 py-3 text-teal-400">{med.name}</td>
                          <td className="px-4 py-3 font-mono text-xs text-white/40">{med.rxnorm || 'Pending'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Longitudinal Labs and Charts */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <TrendingUp className="text-teal-400" size={18} /> Lab Results & Longitudinal Trends
              </h3>
              {labResults.length === 0 ? (
                <p className="text-sm text-white/30">No lab values extracted.</p>
              ) : (
                <div className="space-y-6">
                  {loincData.length > 1 && (
                    <div className="h-64 rounded-xl bg-[#0B1220]/40 p-4">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={loincData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#ffffff0d" />
                          <XAxis dataKey="name" stroke="#ffffff4d" fontSize={11} />
                          <YAxis stroke="#ffffff4d" fontSize={11} />
                          <Tooltip contentStyle={{ backgroundColor: '#121B2E', border: '1px solid #ffffff1a' }} />
                          <Line type="monotone" dataKey="value" stroke="#319795" strokeWidth={2} dot={{ r: 4 }} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                  
                  <div className="overflow-hidden rounded-xl border border-white/5 bg-[#0B1220]/40">
                    <table className="w-full text-left">
                      <thead>
                        <tr className="border-b border-white/10 bg-[#0B1220]/80 text-xs font-semibold text-white/40 uppercase">
                          <th className="px-4 py-3">Lab Test</th>
                          <th className="px-4 py-3">Value</th>
                          <th className="px-4 py-3">Reference Range</th>
                          <th className="px-4 py-3">LOINC ID</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5 text-sm">
                        {labResults.map((lab, idx) => (
                          <tr key={idx}>
                            <td className="px-4 py-3 font-medium">{lab.test_name}</td>
                            <td className="px-4 py-3 text-teal-400 font-bold">{lab.value} {lab.unit}</td>
                            <td className="px-4 py-3 text-white/50">{lab.reference_range || 'N/A'}</td>
                            <td className="px-4 py-3 font-mono text-xs text-white/40">{lab.loinc || 'Pending'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Reports History, Timeline, AI Insights (1 col) */}
          <div className="space-y-8">
            {/* AI Insights & Summaries */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <BrainCircuit className="text-teal-400" size={18} /> AI Insights & Risk Assessments
              </h3>
              
              <div className="mb-4 rounded-lg bg-teal-500/10 border border-teal-500/20 p-3 text-xs text-teal-400 flex gap-2">
                <AlertCircle className="shrink-0" size={16} />
                <span>
                  <strong>Note:</strong> All summaries and recommendations below are AI-generated. They must be reviewed by a certified practitioner and do not constitute absolute medical diagnosis.
                </span>
              </div>

              {aiInsights.length === 0 ? (
                <p className="text-xs text-white/30 py-4 text-center">No AI assessments found.</p>
              ) : (
                <div className="space-y-4">
                  {aiInsights.map((ins) => (
                    <div key={ins.id} className="rounded-lg bg-[#0B1220] p-4">
                      {ins.risk_score && (
                        <div className="mb-2 inline-block rounded bg-red-500/20 px-2 py-0.5 text-xs font-bold text-red-400">
                          Risk Level: {ins.risk_score}
                        </div>
                      )}
                      <h4 className="font-semibold text-sm text-teal-400">Clinical Summary</h4>
                      <p className="text-xs text-white/70 mt-1 leading-relaxed">{ins.summary}</p>
                      
                      <h4 className="font-semibold text-sm text-teal-400 mt-3">Treatment/Safety Alert</h4>
                      <p className="text-xs text-white/70 mt-1 leading-relaxed">{ins.recommendation}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Medical Timeline */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <Clock className="text-teal-400" size={18} /> Clinical History Timeline
              </h3>
              
              {timeline.length === 0 ? (
                <p className="text-xs text-white/30 text-center py-4">Timeline is empty.</p>
              ) : (
                <div className="relative border-l border-white/10 ml-2 pl-4 space-y-6">
                  {timeline.map((event, idx) => (
                    <div key={idx} className="relative">
                      {/* Timeline Dot */}
                      <span className="absolute -left-[21px] top-1.5 flex h-2 w-2 rounded-full bg-teal-400 ring-4 ring-[#121B2E]" />
                      <div className="text-[11px] text-white/40 flex items-center gap-1">
                        <Calendar size={10} />
                        {new Date(event.date).toLocaleDateString()}
                      </div>
                      <h4 className="font-semibold text-xs text-white mt-0.5">{event.event}</h4>
                      <p className="text-[11px] text-white/50 leading-relaxed mt-0.5">{event.details}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Document Reports Archive */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="mb-4 flex items-center gap-2 text-md font-bold">
                <FileText className="text-teal-400" size={18} /> Uploaded Medical Reports
              </h3>
              {reports.length === 0 ? (
                <p className="text-xs text-white/30 text-center py-4">No uploaded documents.</p>
              ) : (
                <div className="space-y-3">
                  {reports.map((rep) => (
                    <div key={rep.file_id} className="rounded-lg bg-[#0B1220] p-3 flex justify-between items-center">
                      <div>
                        <h4 className="font-bold text-xs text-white truncate max-w-xs">{rep.original_filename}</h4>
                        <p className="text-[10px] text-white/40 mt-0.5">Uploaded: {new Date(rep.created_at).toLocaleDateString()}</p>
                      </div>
                      <span className={`rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                        rep.status === 'processed' ? 'bg-teal-500/20 text-teal-400' :
                        rep.status === 'processing' ? 'bg-yellow-500/20 text-yellow-400' :
                        'bg-red-500/20 text-red-400'
                      }`}>
                        {rep.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}

export default DoctorPatientProfile
