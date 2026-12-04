import { ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import AuthLayout from '@/layouts/AuthLayout'
import PhoneAuthForm from '@/components/auth/PhoneAuthForm'

const PhoneAuthPage = () => {
  const navigate = useNavigate()
  return (
    <AuthLayout>
      <div className="space-y-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white">Phone sign-in</h1>
          <p className="mt-2 text-sm text-white/50">
            We'll send a one-time verification code to your mobile number.
          </p>
        </div>

        <PhoneAuthForm redirectTo="/dashboard" />

        <p className="text-center text-sm text-white/40">
          Prefer email?{' '}
          <button
            onClick={() => navigate('/login')}
            className="font-medium text-meditra-400 hover:text-meditra-300 transition-colors"
          >
            Sign in with email
          </button>
        </p>
      </div>
    </AuthLayout>
  )
}

export default PhoneAuthPage
