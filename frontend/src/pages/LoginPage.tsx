import { useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Eye, EyeOff, Mail, Lock, ArrowRight } from 'lucide-react'
import type { AuthError } from 'firebase/auth'
import AuthLayout from '@/layouts/AuthLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import PhoneAuthForm from '@/components/auth/PhoneAuthForm'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { getAuthErrorMessage } from '@/services/authService'
import { BrandLogo } from '@/components/common/BrandLogo'

// ─── Schema ───────────────────────────────────────────────────────────────────

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
})

type LoginFormData = z.infer<typeof loginSchema>

// ─── Google Icon ──────────────────────────────────────────────────────────────

const GoogleIcon = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
    <path
      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      fill="#4285F4"
    />
    <path
      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      fill="#34A853"
    />
    <path
      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      fill="#FBBC05"
    />
    <path
      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      fill="#EA4335"
    />
  </svg>
)

// ─── Inline Phone Auth wrapper ────────────────────────────────────────────────

interface PhoneAuthInlineProps {
  onBack: () => void
  redirectTo: string
}

const PhoneAuthInline = ({ onBack, redirectTo }: PhoneAuthInlineProps) => (
  <div className="space-y-6">
    <div>
      <button
        onClick={onBack}
        className="mb-4 flex items-center gap-2 text-sm text-white/40 hover:text-white transition-colors"
      >
        <ArrowRight className="h-4 w-4 rotate-180" />
        Back to login options
      </button>
      <h1 className="text-3xl font-bold tracking-tight text-white">Phone sign-in</h1>
      <p className="mt-2 text-sm text-white/50">
        We'll send a one-time code to your phone number.
      </p>
    </div>
    <PhoneAuthForm redirectTo={redirectTo} />
  </div>
)

// ─── Login Page ───────────────────────────────────────────────────────────────

const LoginPage = () => {
  const { signInWithEmail, signInWithGoogle } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: Location })?.from?.pathname ?? '/dashboard'

  const [showPassword, setShowPassword] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)
  const [showPhoneAuth, setShowPhoneAuth] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({ resolver: zodResolver(loginSchema) })

  const onSubmit = async (data: LoginFormData) => {
    try {
      await signInWithEmail(data.email, data.password)
      navigate(from, { replace: true })
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Login failed',
        description: getAuthErrorMessage(err as AuthError),
      })
    }
  }

  const handleGoogleSignIn = async () => {
    // If user is accessing via 127.0.0.1, switch to localhost so domain matches Firebase authorized OAuth list
    if (typeof window !== 'undefined' && window.location.hostname === '127.0.0.1') {
      window.location.hostname = 'localhost'
      return
    }
    setGoogleLoading(true)
    try {
      await signInWithGoogle()
      navigate(from, { replace: true })
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Google sign-in failed',
        description: getAuthErrorMessage(err as AuthError),
      })
    } finally {
      setGoogleLoading(false)
    }
  }

  if (showPhoneAuth) {
    return (
      <AuthLayout>
        <PhoneAuthInline onBack={() => setShowPhoneAuth(false)} redirectTo={from} />
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <div className="space-y-8">
        {/* Header */}
        <div>
          <div className="mb-4 flex items-center justify-start">
            <BrandLogo variant="horizontal" size="md" showTagline={true} linkTo="/" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">Welcome back</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Sign in to your MediTra AI account to continue.
          </p>
        </div>

        {/* Social auth */}
        <div className="space-y-3">
          <Button
            type="button"
            variant="outline"
            className="w-full gap-3"
            onClick={handleGoogleSignIn}
            loading={googleLoading}
          >
            <GoogleIcon />
            Continue with Google
          </Button>
          <Button
            type="button"
            variant="outline"
            className="w-full gap-3"
            onClick={() => setShowPhoneAuth(true)}
          >
            <svg
              viewBox="0 0 24 24"
              className="h-5 w-5 text-white/60"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M22 16.92v3a2 2 0 01-2.18 2 19.79 19.79 0 01-8.63-3.07A19.5 19.5 0 013.07 9.81 19.79 19.79 0 01.01 1.18 2 2 0 012 0h3a2 2 0 012 1.72c.127.96.361 1.903.7 2.81a2 2 0 01-.45 2.11L6.09 7.91a16 16 0 006 6l1.27-1.27a2 2 0 012.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0122 14.92v2z" />
            </svg>
            Continue with Phone
          </Button>
        </div>

        <div className="flex items-center gap-4">
          <Separator className="flex-1" />
          <span className="text-xs text-white/30">or continue with email</span>
          <Separator className="flex-1" />
        </div>

        {/* Email / password form */}
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="email">Email address</Label>
            <Input
              id="email"
              type="email"
              placeholder="you@example.com"
              autoComplete="email"
              leftIcon={<Mail className="h-4 w-4" />}
              error={!!errors.email}
              {...register('email')}
            />
            {errors.email && (
              <p className="text-xs text-red-400">{errors.email.message}</p>
            )}
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label htmlFor="password">Password</Label>
              <Link
                to="/forgot-password"
                className="text-xs text-meditra-400 transition-colors hover:text-meditra-300"
              >
                Forgot password?
              </Link>
            </div>
            <Input
              id="password"
              type={showPassword ? 'text' : 'password'}
              placeholder="Enter your password"
              autoComplete="current-password"
              leftIcon={<Lock className="h-4 w-4" />}
              error={!!errors.password}
              rightIcon={
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="text-white/40 hover:text-white/70 transition-colors"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
              {...register('password')}
            />
            {errors.password && (
              <p className="text-xs text-red-400">{errors.password.message}</p>
            )}
          </div>

          <Button
            type="submit"
            variant="gradient"
            className="w-full group"
            loading={isSubmitting}
          >
            Sign In
            <ArrowRight className="ml-2 h-4 w-4 transition-transform group-hover:translate-x-1" />
          </Button>
        </form>

        <p className="text-center text-sm text-white/40">
          Don't have an account?{' '}
          <Link
            to="/signup"
            className="font-medium text-meditra-400 transition-colors hover:text-meditra-300"
          >
            Create account
          </Link>
        </p>
      </div>
    </AuthLayout>
  )
}

export default LoginPage
