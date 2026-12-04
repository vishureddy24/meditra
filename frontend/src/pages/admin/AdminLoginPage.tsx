import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import { apiClient } from '@/services/apiClient'
import { Shield, Key, ArrowRight, RefreshCw, AlertCircle } from 'lucide-react'

const AdminLoginPage = () => {
  const navigate = useNavigate()
  const { verifyAdminOtp } = useAuth()
  
  const [email, setEmail] = useState('')
  const [otp, setOtp] = useState('')
  const [step, setStep] = useState(1) // 1 = enter email, 2 = enter otp
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [countdown, setCountdown] = useState(59)
  const [canResend, setCanResend] = useState(false)

  // Countdown timer for OTP resend
  useEffect(() => {
    let timer: NodeJS.Timeout
    if (step === 2 && countdown > 0) {
      timer = setInterval(() => {
        setCountdown((prev) => prev - 1)
      }, 1000)
    } else if (countdown === 0) {
      setCanResend(true)
    }
    return () => clearInterval(timer)
  }, [step, countdown])

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    
    try {
      await apiClient.post('/admin/request-otp', { email })
      setStep(2)
      setCountdown(59)
      setCanResend(false)
    } catch (err: any) {
      setError(err.message || 'Failed to request code. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    
    try {
      await verifyAdminOtp(email, otp)
      navigate('/admin/dashboard')
    } catch (err: any) {
      setError(err.message || 'Invalid or expired verification code.')
    } finally {
      setLoading(false)
    }
  }

  const handleResendOtp = async () => {
    if (!canResend) return
    setError('')
    setLoading(true)
    
    try {
      await apiClient.post('/admin/resend-otp', { email })
      setCountdown(59)
      setCanResend(false)
      setOtp('')
    } catch (err: any) {
      setError(err.message || 'Failed to resend code.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0B1220] px-4">
      <div className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121B2E] p-8 shadow-2xl">
        <div className="flex flex-col items-center text-center">
          <div className="mb-4 rounded-full bg-teal-500/10 p-4 text-teal-400">
            <Shield size={36} />
          </div>
          <h1 className="text-2xl font-bold text-white">Administrator Login</h1>
          <p className="mt-2 text-sm text-white/50">
            Access the MediTra AI security and management console
          </p>
        </div>

        {error && (
          <div className="mt-6 flex items-start gap-3 rounded-xl bg-red-500/10 p-4 text-sm text-red-400 border border-red-500/20">
            <AlertCircle className="shrink-0 mt-0.5" size={16} />
            <div>{error}</div>
          </div>
        )}

        {step === 1 ? (
          <form onSubmit={handleRequestOtp} className="mt-8 space-y-6">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                Email Address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@meditra.ai"
                className="mt-2 w-full rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-sm text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 py-3 text-sm font-medium text-white hover:bg-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20 transition-all disabled:opacity-50"
            >
              {loading ? <RefreshCw className="animate-spin" size={16} /> : 'Send Verification Code'}
              {!loading && <ArrowRight size={16} />}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="mt-8 space-y-6">
            <div>
              <div className="flex justify-between items-baseline">
                <label className="block text-xs font-semibold uppercase tracking-wider text-white/40">
                  Verification Code
                </label>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="text-xs text-teal-400 hover:underline"
                >
                  Change Email
                </button>
              </div>
              <input
                type="text"
                required
                maxLength={6}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                placeholder="000000"
                className="mt-2 w-full text-center tracking-widest text-lg font-bold rounded-xl border border-white/10 bg-[#0B1220] px-4 py-3 text-white placeholder-white/20 focus:border-teal-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading || otp.length !== 6}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 py-3 text-sm font-medium text-white hover:bg-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20 transition-all disabled:opacity-50"
            >
              {loading ? <RefreshCw className="animate-spin" size={16} /> : 'Verify & Login'}
            </button>

            <div className="flex justify-between items-center text-xs text-white/40 mt-4">
              <span>Expires in 5 minutes</span>
              {canResend ? (
                <button
                  type="button"
                  onClick={handleResendOtp}
                  className="flex items-center gap-1 text-teal-400 hover:underline"
                >
                  Resend Code
                </button>
              ) : (
                <span>Resend Code in {countdown.toString().padStart(2, '0')}s</span>
              )}
            </div>
          </form>
        )}
      </div>
    </div>
  )
}

export default AdminLoginPage
