import React, { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import { Stethoscope, Lock, Mail, ArrowRight, RefreshCw, AlertCircle, Eye, EyeOff } from 'lucide-react'
import { BrandLogo } from '@/components/common/BrandLogo'

const DoctorLoginPage = () => {
  const navigate = useNavigate()
  const { signInWithEmail } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      await signInWithEmail(email, password)
      setTimeout(() => {
        navigate('/doctor/dashboard')
      }, 500)
    } catch (err: any) {
      setError(err.message || 'Login failed. Please verify credentials.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 text-foreground transition-colors">
      <div className="w-full max-w-md rounded-2xl border border-border bg-card p-8 shadow-2xl">
        <div className="flex flex-col items-center text-center">
          <BrandLogo variant="full" size="lg" linkTo="/" className="mb-4" />
          <h1 className="text-2xl font-bold text-foreground">Doctor Portal</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Sign in to access patient records and requests
          </p>
        </div>

        {error && (
          <div className="mt-6 flex items-start gap-3 rounded-xl bg-red-500/10 p-4 text-sm text-red-600 dark:text-red-400 border border-red-500/20">
            <AlertCircle className="shrink-0 mt-0.5" size={16} />
            <div>{error}</div>
          </div>
        )}

        <form onSubmit={handleLogin} className="mt-8 space-y-5">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Email Address
            </label>
            <div className="relative mt-2">
              <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-muted-foreground">
                <Mail size={18} />
              </span>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="doctor@hospital.org"
                autoComplete="email"
                className="w-full rounded-xl border border-border bg-muted/30 py-3 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:border-teal-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Password
            </label>
            <div className="relative mt-2">
              <span className="absolute inset-y-0 left-0 flex items-center pl-3 text-muted-foreground">
                <Lock size={18} />
              </span>
              <input
                type={showPassword ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter doctor password"
                autoComplete="current-password"
                className="w-full rounded-xl border border-border bg-muted/30 py-3 pl-10 pr-11 text-sm text-foreground placeholder:text-muted-foreground focus:border-teal-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute inset-y-0 right-0 flex items-center pr-3 text-muted-foreground hover:text-foreground"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 dark:bg-teal-500 py-3 text-sm font-semibold text-white hover:bg-teal-700 dark:hover:bg-teal-600 focus:outline-none transition-all disabled:opacity-50 shadow-md"
          >
            {loading ? <RefreshCw className="animate-spin" size={16} /> : 'Sign In'}
            {!loading && <ArrowRight size={16} />}
          </button>
        </form>

        <div className="mt-6 text-center text-xs text-muted-foreground">
          <span>Are you a patient? </span>
          <Link to="/login" className="text-teal-600 dark:text-teal-400 hover:underline font-medium">
            Go to Patient Login
          </Link>
        </div>
      </div>
    </div>
  )
}

export default DoctorLoginPage
