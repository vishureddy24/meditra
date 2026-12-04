import React, { useEffect, useState } from 'react'
import { useAuth } from '@/hooks/useAuth'
import { apiClient } from '@/services/apiClient'
import {
  Shield,
  Users,
  CheckCircle,
  XCircle,
  AlertTriangle,
  History,
  LogOut,
  RefreshCw,
  Clock,
  UserCheck
} from 'lucide-react'

interface Doctor {
  uid: string
  display_name: string
  email: string
  status: string
  created_at: string
}

interface AuditLog {
  actor_user_id: string
  actor_role: string
  action: string
  timestamp: string
  ip_address?: string
}

const AdminDashboard = () => {
  const { logout } = useAuth()
  
  const [doctors, setDoctors] = useState<Doctor[]>([])
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([])
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<'verification' | 'audits'>('verification')
  const [feedback, setFeedback] = useState('')

  const fetchData = async () => {
    setLoading(true)
    try {
      const docsRes = await apiClient.get('/admin/doctors')
      setDoctors(docsRes.data)
      
      const logsRes = await apiClient.get('/admin/audit-logs')
      setAuditLogs(logsRes.data)
    } catch (err) {
      console.error('Failed to load admin data:', err)
      setFeedback('Error loading records.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const handleUpdateStatus = async (doctorUid: string, action: 'verify' | 'reject' | 'suspend') => {
    setFeedback('')
    try {
      await apiClient.patch(`/admin/doctors/${doctorUid}/${action}`)
      setFeedback(`Doctor application updated: ${action}ed.`)
      fetchData()
    } catch (err: any) {
      setFeedback(err.message || `Failed to ${action} doctor.`)
    }
  }

  const pendingDocs = doctors.filter((d) => d.status === 'pending')
  const activeDocs = doctors.filter((d) => d.status === 'verified')
  const otherDocs = doctors.filter((d) => d.status === 'rejected' || d.status === 'suspended')

  return (
    <div className="min-h-screen bg-[#0B1220] text-white">
      {/* Navbar */}
      <header className="border-b border-white/10 bg-[#121B2E] px-6 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-teal-500/10 p-2 text-teal-400">
              <Shield size={24} />
            </div>
            <div>
              <h1 className="text-lg font-bold">MediTra AI Admin</h1>
              <p className="text-xs text-white/50">Management & Security Console</p>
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
        {feedback && (
          <div className="mb-6 rounded-xl bg-teal-500/10 border border-teal-500/20 px-4 py-3 text-sm text-teal-400">
            {feedback}
          </div>
        )}

        {/* Tab Controls */}
        <div className="mb-8 flex border-b border-white/10">
          <button
            onClick={() => setActiveTab('verification')}
            className={`flex items-center gap-2 border-b-2 px-6 py-3 text-sm font-medium transition-all ${
              activeTab === 'verification'
                ? 'border-teal-400 text-teal-400'
                : 'border-transparent text-white/60 hover:text-white'
            }`}
          >
            <UserCheck size={16} /> Doctor Verifications
          </button>
          <button
            onClick={() => setActiveTab('audits')}
            className={`flex items-center gap-2 border-b-2 px-6 py-3 text-sm font-medium transition-all ${
              activeTab === 'audits'
                ? 'border-teal-400 text-teal-400'
                : 'border-transparent text-white/60 hover:text-white'
            }`}
          >
            <History size={16} /> Security Audit Logs
          </button>
        </div>

        {loading ? (
          <div className="flex h-64 items-center justify-center">
            <RefreshCw className="animate-spin text-teal-400" size={32} />
          </div>
        ) : activeTab === 'verification' ? (
          <div className="space-y-8">
            {/* Pending Verifications */}
            <div>
              <div className="mb-4 flex items-center gap-2">
                <Clock className="text-yellow-400" size={18} />
                <h2 className="text-md font-semibold">Pending Approvals ({pendingDocs.length})</h2>
              </div>
              
              {pendingDocs.length === 0 ? (
                <div className="rounded-xl border border-white/5 bg-[#121B2E] p-8 text-center text-white/40 text-sm">
                  No applications awaiting verification.
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {pendingDocs.map((doc) => (
                    <div key={doc.uid} className="rounded-xl border border-white/10 bg-[#121B2E] p-5">
                      <h3 className="font-bold text-white">{doc.display_name}</h3>
                      <p className="text-xs text-white/50 mt-1">{doc.email}</p>
                      <div className="mt-4 flex gap-2">
                        <button
                          onClick={() => handleUpdateStatus(doc.uid, 'verify')}
                          className="flex flex-1 items-center justify-center gap-1 rounded-lg bg-teal-500 py-2 text-xs font-medium text-white hover:bg-teal-600 transition-colors"
                        >
                          <CheckCircle size={14} /> Approve
                        </button>
                        <button
                          onClick={() => handleUpdateStatus(doc.uid, 'reject')}
                          className="flex flex-1 items-center justify-center gap-1 rounded-lg bg-red-500/20 py-2 text-xs font-medium text-red-400 hover:bg-red-500/30 border border-red-500/10 transition-colors"
                        >
                          <XCircle size={14} /> Reject
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Verified Doctors */}
            <div>
              <div className="mb-4 flex items-center gap-2">
                <CheckCircle className="text-teal-400" size={18} />
                <h2 className="text-md font-semibold">Verified Doctors ({activeDocs.length})</h2>
              </div>
              
              {activeDocs.length === 0 ? (
                <div className="rounded-xl border border-white/5 bg-[#121B2E] p-8 text-center text-white/40 text-sm">
                  No verified doctor accounts.
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {activeDocs.map((doc) => (
                    <div key={doc.uid} className="rounded-xl border border-white/10 bg-[#121B2E] p-5">
                      <h3 className="font-bold text-white">{doc.display_name}</h3>
                      <p className="text-xs text-white/50 mt-1">{doc.email}</p>
                      <div className="mt-4">
                        <button
                          onClick={() => handleUpdateStatus(doc.uid, 'suspend')}
                          className="flex w-full items-center justify-center gap-1 rounded-lg bg-yellow-500/10 py-2 text-xs font-medium text-yellow-400 hover:bg-yellow-500/20 border border-yellow-500/10 transition-colors"
                        >
                          <AlertTriangle size={14} /> Suspend Account
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Inactive / Suspended / Rejected */}
            {otherDocs.length > 0 && (
              <div>
                <div className="mb-4 flex items-center gap-2">
                  <AlertTriangle className="text-white/40" size={18} />
                  <h2 className="text-md font-semibold text-white/60">Suspended / Rejected Accounts</h2>
                </div>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {otherDocs.map((doc) => (
                    <div key={doc.uid} className="rounded-xl border border-white/5 bg-[#121B2E]/60 p-5 opacity-70">
                      <h3 className="font-bold text-white/80">{doc.display_name}</h3>
                      <p className="text-xs text-white/40 mt-1">{doc.email}</p>
                      <div className="mt-2 text-xs font-semibold uppercase tracking-wider text-red-400">
                        Status: {doc.status}
                      </div>
                      <div className="mt-4 flex gap-2">
                        <button
                          onClick={() => handleUpdateStatus(doc.uid, 'verify')}
                          className="flex w-full items-center justify-center gap-1 rounded-lg bg-teal-500/20 py-2 text-xs font-medium text-teal-400 hover:bg-teal-500/30 border border-teal-500/10 transition-colors"
                        >
                          Verify Again
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          /* Audit Logs Tab */
          <div className="rounded-xl border border-white/10 bg-[#121B2E] overflow-hidden">
            <div className="border-b border-white/10 bg-[#18253E] px-6 py-4">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-white/60">System Audit Trail</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-white/10 bg-[#0B1220]/40 text-xs font-semibold uppercase tracking-wider text-white/40">
                    <th className="px-6 py-4">Timestamp</th>
                    <th className="px-6 py-4">Actor</th>
                    <th className="px-6 py-4">Role</th>
                    <th className="px-6 py-4">Action Event</th>
                    <th className="px-6 py-4">IP Address</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 text-sm">
                  {auditLogs.map((log, idx) => (
                    <tr key={idx} className="hover:bg-white/5">
                      <td className="px-6 py-4 whitespace-nowrap text-white/50">
                        {new Date(log.timestamp).toLocaleString()}
                      </td>
                      <td className="px-6 py-4 font-mono text-teal-400">{log.actor_user_id}</td>
                      <td className="px-6 py-4">
                        <span className={`rounded px-2 py-0.5 text-xs font-medium uppercase ${
                          log.actor_role === 'admin' ? 'bg-red-500/20 text-red-400' :
                          log.actor_role === 'doctor' ? 'bg-teal-500/20 text-teal-400' :
                          'bg-blue-500/20 text-blue-400'
                        }`}>
                          {log.actor_role}
                        </span>
                      </td>
                      <td className="px-6 py-4 font-medium text-white/80">{log.action}</td>
                      <td className="px-6 py-4 text-white/40">{log.ip_address || 'Internal'}</td>
                    </tr>
                  ))}
                  {auditLogs.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-6 py-12 text-center text-white/30 text-sm">
                        No system audit records found.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

export default AdminDashboard
