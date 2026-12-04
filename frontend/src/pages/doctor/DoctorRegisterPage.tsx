import React, { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import { apiClient } from '@/services/apiClient'
import { FileText, ClipboardList, Briefcase, Phone, RefreshCw, AlertCircle, ArrowLeft } from 'lucide-react'

const DoctorRegisterPage = () => {
  const navigate = useNavigate()
  const { user, refreshUser } = useAuth()

  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [specialization, setSpecialization] = useState('')
  const [licenseNumber, setLicenseNumber] = useState('')
  const [hospital, setHospital] = useState('')
  const [bio, setBio] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      await apiClient.post('/doctors/apply', {
        legal_name: name,
        phone,
        specialty: specialization,
        registration_number: licenseNumber,
        hospital_or_clinic_name: hospital,
        bio
      })
      await refreshUser()
      navigate('/doctor/pending')
    } catch (err: any) {
      setError(err.message || 'Failed to submit application. Please verify details.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0B1220] py-12 px-4">
      <div className="w-full max-w-lg rounded-2xl border border-white/10 bg-[#121B2E] p-8 shadow-2xl">
        <div className="flex flex-col items-center text-center">
          <div className="mb-4 rounded-full bg-teal-500/10 p-4 text-teal-400">
            <ClipboardList size={36} />
          </div>
          <h1 className="text-2xl font-bold text-white">Doctor Application</h1>
          <p className="mt-2 text-sm text-white/50">
            Submit your professional medical details to join MediTra AI
          </p>
        </div>

        {error && (
          <div className="mt-6 flex items-start gap-3 rounded-xl bg-red-500/10 p-4 text-sm text-red-400 border border-red-500/20">
            <AlertCircle className="shrink-0 mt-0.5" size={16} />
            <div>{error}</div>
          </div>
        )}

        <form onSubmit={handleRegister} className="mt-8 space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                Full Name
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Dr. John Doe"
                className="mt-2 w-full rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
              />
            </div>
            
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                Phone Number
              </label>
              <div className="relative mt-2">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-white/30">
                  <Phone size={16} />
                </span>
                <input
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+1 (555) 019-2834"
                  className="w-full rounded-xl border border-white/10 bg-[#0B1220] py-3 pl-10 pr-4 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                Medical Specialization
              </label>
              <div className="relative mt-2">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-white/30">
                  <Briefcase size={16} />
                </span>
                <input
                  type="text"
                  required
                  value={specialization}
                  onChange={(e) => setSpecialization(e.target.value)}
                  placeholder="Cardiologist, Endocrinologist"
                  className="w-full rounded-xl border border-white/10 bg-[#0B1220] py-3 pl-10 pr-4 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                Medical License/Registration No.
              </label>
              <div className="relative mt-2">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-white/30">
                  <FileText size={16} />
                </span>
                <input
                  type="text"
                  required
                  value={licenseNumber}
                  onChange={(e) => setLicenseNumber(e.target.value)}
                  placeholder="LIC-1827364"
                  className="w-full rounded-xl border border-white/10 bg-[#0B1220] py-3 pl-10 pr-4 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
              Hospital / Organization Name
            </label>
            <input
              type="text"
              required
              value={hospital}
              onChange={(e) => setHospital(e.target.value)}
              placeholder="City General Hospital"
              className="mt-2 w-full rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
              Professional Bio
            </label>
            <textarea
              required
              rows={4}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="Summary of experience, research details, clinical background..."
              className="mt-2 w-full rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none resize-none"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 py-3 text-sm font-medium text-white hover:bg-teal-600 focus:outline-none transition-all disabled:opacity-50"
          >
            {loading ? <RefreshCw className="animate-spin" size={16} /> : 'Submit Application'}
          </button>
        </form>

        <div className="mt-6 flex justify-center">
          <Link to="/doctor/login" className="flex items-center gap-1.5 text-xs text-white/40 hover:text-teal-400 transition-colors">
            <ArrowLeft size={14} /> Back to Doctor Login
          </Link>
        </div>
      </div>
    </div>
  )
}

export default DoctorRegisterPage
