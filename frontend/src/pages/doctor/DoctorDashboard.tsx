import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import { apiClient } from '@/services/apiClient'
import {
  Stethoscope,
  Users,
  Search,
  PlusCircle,
  Clock,
  ArrowRight,
  User,
  LogOut,
  RefreshCw,
  AlertCircle,
  FileText
} from 'lucide-react'

interface Patient {
  uid: string
  name: string
  username: string
  public_profile_id: string
  photo_url?: string
  access_id: string
  access_type: string
  approved_at: string
  expires_at?: string
}

interface RequestItem {
  id: string
  patient_id: string
  patient_name: string
  patient_username: string
  patient_public_id: string
  status: string
  created_at: string
}

const DoctorDashboard = () => {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  
  const [patients, setPatients] = useState<Patient[]>([])
  const [requests, setRequests] = useState<RequestItem[]>([])
  const [patientIdInput, setPatientIdInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [feedback, setFeedback] = useState('')
  const [requestLoading, setRequestLoading] = useState(false)

  const fetchData = async () => {
    setLoading(true)
    try {
      const patsRes = await apiClient.get('/doctors/patients')
      setPatients(patsRes.data)
      
      const reqsRes = await apiClient.get('/access/requests')
      setRequests(reqsRes.data)
    } catch (err) {
      console.error('Failed to load doctor dashboard:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const handleRequestAccess = async (e: React.FormEvent) => {
    e.preventDefault()
    setFeedback('')
    setError('')
    
    // Extract public_profile_id from URL if complete URL is pasted
    let identifier = patientIdInput.trim()
    if (identifier.includes('/patient/')) {
      const parts = identifier.split('/patient/')
      identifier = parts[parts.length - 1]
    }
    
    if (!identifier) return

    setRequestLoading(true)
    try {
      const response = await apiClient.post(`/access/request/${identifier}`)
      setFeedback(response.data.message || 'Access request sent successfully.')
      setPatientIdInput('')
      fetchData()
    } catch (err: any) {
      setFeedback(err.message || 'Failed to submit access request. Verify profile ID.')
    } finally {
      setRequestLoading(false)
    }
  }

  const [error, setError] = useState('')

  const pendingRequests = requests.filter((r) => r.status === 'pending')

  return (
    <div className="min-h-screen bg-[#0B1220] text-white">
      {/* Navbar */}
      <header className="border-b border-white/10 bg-[#121B2E] px-6 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-teal-500/10 p-2 text-teal-400">
              <Stethoscope size={24} />
            </div>
            <div>
              <h1 className="text-lg font-bold">MediTra Doctor Portal</h1>
              <p className="text-xs text-white/50">Welcome, {user?.displayName || 'Doctor'}</p>
            </div>
          </div>
          <button
            onClick={logout}
            className="flex items-center gap-2 rounded-xl bg-white/5 px-4 py-2.5 text-sm font-medium hover:bg-white/10 transition-colors"
          >
            <LogOut size={16} /> Sign Out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="grid gap-8 lg:grid-cols-3">
          {/* Main Patient List (2 columns wide) */}
          <div className="space-y-6 lg:col-span-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Users className="text-teal-400" size={20} />
                <h2 className="text-lg font-bold">Authorized Patients ({patients.length})</h2>
              </div>
              <button
                onClick={fetchData}
                className="rounded-lg p-2 text-white/60 hover:bg-white/5 hover:text-white"
              >
                <RefreshCw size={16} />
              </button>
            </div>

            {loading ? (
              <div className="flex h-48 items-center justify-center">
                <RefreshCw className="animate-spin text-teal-400" size={28} />
              </div>
            ) : patients.length === 0 ? (
              <div className="rounded-xl border border-white/5 bg-[#121B2E] p-12 text-center text-white/40 text-sm">
                No active patients. Request clinical access to a patient profile using the sidebar option.
              </div>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {patients.map((pat) => (
                  <div
                    key={pat.uid}
                    className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#121B2E] p-5 hover:border-teal-500/30 transition-all"
                  >
                    <div className="flex items-center gap-3">
                      <div className="rounded-full bg-teal-500/10 p-2.5 text-teal-400">
                        <User size={20} />
                      </div>
                      <div>
                        <h3 className="font-bold text-white">{pat.name}</h3>
                        <p className="text-xs text-white/50">Username: {pat.username}</p>
                      </div>
                    </div>
                    
                    <div className="mt-4 flex items-center justify-between border-t border-white/5 pt-4">
                      <span className="rounded bg-teal-500/20 px-2 py-0.5 text-xs font-semibold text-teal-400 uppercase">
                        {pat.access_type} Access
                      </span>
                      <Link
                        to={`/doctor/patient/${pat.public_profile_id}`}
                        className="flex items-center gap-1 text-xs text-teal-400 hover:underline"
                      >
                        Clinical Profile <ArrowRight size={14} />
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Sidebar controls (1 column wide) */}
          <div className="space-y-6">
            {/* Request Access Box */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="flex items-center gap-2 text-md font-bold text-white mb-4">
                <PlusCircle size={18} className="text-teal-400" />
                Request Patient Access
              </h3>
              
              {feedback && (
                <div className="mb-4 rounded-xl bg-teal-500/10 border border-teal-500/20 px-3 py-2 text-xs text-teal-400">
                  {feedback}
                </div>
              )}

              <form onSubmit={handleRequestAccess} className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                    Patient URL or Public ID
                  </label>
                  <input
                    type="text"
                    required
                    value={patientIdInput}
                    onChange={(e) => setPatientIdInput(e.target.value)}
                    placeholder="e.g. pt_7Kx92LmQ4"
                    className="mt-2 w-full rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
                  />
                  <p className="mt-1 text-xs text-white/30">
                    Enter the identifier suffix or paste their full MediTra URL.
                  </p>
                </div>
                <button
                  type="submit"
                  disabled={requestLoading || !patientIdInput}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 py-3 text-sm font-medium text-white hover:bg-teal-600 focus:outline-none transition-all disabled:opacity-50"
                >
                  {requestLoading ? <RefreshCw className="animate-spin" size={16} /> : 'Request Access'}
                </button>
              </form>
            </div>

            {/* Access Requests Progress */}
            <div className="rounded-xl border border-white/10 bg-[#121B2E] p-6">
              <h3 className="flex items-center gap-2 text-md font-bold text-white mb-4">
                <Clock size={18} className="text-teal-400" />
                Access Requests Sent
              </h3>
              
              {loading ? (
                <div className="flex py-4 justify-center">
                  <RefreshCw className="animate-spin text-teal-400" size={20} />
                </div>
              ) : requests.length === 0 ? (
                <div className="text-center text-xs text-white/30 py-4">
                  No requests sent.
                </div>
              ) : (
                <div className="space-y-3 max-h-60 overflow-y-auto divide-y divide-white/5 pr-1">
                  {requests.map((req) => (
                    <div key={req.id} className="pt-3 first:pt-0">
                      <div className="flex justify-between items-start">
                        <span className="font-bold text-xs text-white">{req.patient_name}</span>
                        <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                          req.status === 'pending' ? 'bg-yellow-500/20 text-yellow-400' :
                          req.status === 'active' ? 'bg-teal-500/20 text-teal-400' :
                          'bg-red-500/20 text-red-400'
                        }`}>
                          {req.status}
                        </span>
                      </div>
                      <p className="text-[10px] text-white/40 mt-1">ID: {req.patient_public_id}</p>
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

export default DoctorDashboard
