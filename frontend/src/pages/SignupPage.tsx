import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { motion } from 'framer-motion'
import {
  Eye,
  EyeOff,
  Mail,
  Lock,
  User,
  Phone,
  ArrowRight,
  CheckCircle2,
  XCircle,
} from 'lucide-react'
import AuthLayout from '@/layouts/AuthLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { getAuthErrorMessage } from '@/services/authService'
import type { AuthError } from 'firebase/auth'
import { BrandLogo } from '@/components/common/BrandLogo'

// ─── Schema ───────────────────────────────────────────────────────────────────

const signupSchema = z
  .object({
    fullName: z.string().min(2, 'Full name must be at least 2 characters'),
    email: z.string().email('Enter a valid email address'),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[A-Z]/, 'Must contain at least one uppercase letter')
      .regex(/[0-9]/, 'Must contain at least one number'),
    confirmPassword: z.string(),
    age: z
      .string()
      .refine((v) => !isNaN(Number(v)) && Number(v) >= 1 && Number(v) <= 120, {
        message: 'Enter a valid age between 1 and 120',
      }),
    gender: z.enum(['male', 'female', 'non-binary', 'prefer-not-to-say'], {
      required_error: 'Please select a gender',
    }),
    phone: z
      .string()
      .regex(/^\+?[1-9]\d{6,14}$/, 'Enter a valid phone number with country code')
      .optional()
      .or(z.literal('')),
    acceptTerms: z.literal(true, {
      errorMap: () => ({ message: 'You must accept the Terms of Service' }),
    }),
  })
  .refine((d) => d.password === d.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  })

type SignupFormData = z.infer<typeof signupSchema>

// ─── Password strength ────────────────────────────────────────────────────────

const getPasswordStrength = (password: string) => {
  let score = 0
  if (password.length >= 8) score++
  if (/[A-Z]/.test(password)) score++
  if (/[0-9]/.test(password)) score++
  if (/[^A-Za-z0-9]/.test(password)) score++
  if (password.length >= 12) score++
  return score
}

const strengthConfig = [
  { label: 'Very Weak', color: 'bg-red-500' },
  { label: 'Weak', color: 'bg-orange-500' },
  { label: 'Fair', color: 'bg-yellow-500' },
  { label: 'Good', color: 'bg-blue-500' },
  { label: 'Strong', color: 'bg-green-500' },
]

const PasswordStrengthBar = ({ password }: { password: string }) => {
  if (!password) return null
  const score = Math.min(getPasswordStrength(password), 4)
  const { label, color } = strengthConfig[score]
  return (
    <div className="mt-2 space-y-1.5">
      <div className="flex gap-1">
        {Array.from({ length: 5 }).map((_, i) => (
          <div
            key={i}
            className={`h-1 flex-1 rounded-full transition-all duration-300 ${
              i <= score ? color : 'bg-white/10'
            }`}
          />
        ))}
      </div>
      <p className="text-xs text-white/40">
        Password strength: <span className="text-white/70">{label}</span>
      </p>
    </div>
  )
}

// ─── Password Requirements ────────────────────────────────────────────────────

const PasswordRequirements = ({ password }: { password: string }) => {
  const reqs = [
    { label: 'At least 8 characters', met: password.length >= 8 },
    { label: 'One uppercase letter', met: /[A-Z]/.test(password) },
    { label: 'One number', met: /[0-9]/.test(password) },
  ]
  if (!password) return null
  return (
    <ul className="mt-2 space-y-1">
      {reqs.map((r) => (
        <li key={r.label} className="flex items-center gap-2 text-xs">
          {r.met ? (
            <CheckCircle2 className="h-3.5 w-3.5 text-green-400" />
          ) : (
            <XCircle className="h-3.5 w-3.5 text-red-400/60" />
          )}
          <span className={r.met ? 'text-white/60' : 'text-white/30'}>{r.label}</span>
        </li>
      ))}
    </ul>
  )
}

// ─── Google Icon ──────────────────────────────────────────────────────────────

const GoogleIcon = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
    <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05" />
    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
  </svg>
)

// ─── Component ────────────────────────────────────────────────────────────────

const SignupPage = () => {
  const { signUpWithEmail, signInWithGoogle } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()

  const [showPassword, setShowPassword] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<SignupFormData>({ resolver: zodResolver(signupSchema) })

  const passwordValue = watch('password', '')

  const onSubmit = async (data: SignupFormData) => {
    try {
      await signUpWithEmail(data.email, data.password, data.fullName)
      toast({
        title: 'Account created!',
        description: 'Check your email to verify your account.',
      })
      navigate('/verify-email')
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Sign-up failed',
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
      navigate('/dashboard')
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

  return (
    <AuthLayout>
      <div className="space-y-6">
        {/* Header */}
        <div>
          <div className="mb-4 flex items-center justify-start">
            <BrandLogo variant="horizontal" size="md" showTagline={true} linkTo="/" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">Create your account</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Join MediTra AI and take control of your health.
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
            onClick={() => navigate('/phone-auth')}
          >
            <svg viewBox="0 0 24 24" className="h-5 w-5 text-white/60" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M22 16.92v3a2 2 0 01-2.18 2 19.79 19.79 0 01-8.63-3.07A19.5 19.5 0 013.07 9.81 19.79 19.79 0 01.01 1.18 2 2 0 012 0h3a2 2 0 012 1.72c.127.96.361 1.903.7 2.81a2 2 0 01-.45 2.11L6.09 7.91a16 16 0 006 6l1.27-1.27a2 2 0 012.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0122 14.92v2z" />
            </svg>
            Continue with Phone
          </Button>
        </div>

        <div className="flex items-center gap-4">
          <Separator className="flex-1" />
          <span className="text-xs text-white/30">or sign up with email</span>
          <Separator className="flex-1" />
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          {/* Full Name */}
          <div className="space-y-1.5">
            <Label htmlFor="fullName">Full Name</Label>
            <Input
              id="fullName"
              type="text"
              placeholder="Alex Morgan"
              autoComplete="name"
              leftIcon={<User className="h-4 w-4" />}
              error={!!errors.fullName}
              {...register('fullName')}
            />
            {errors.fullName && (
              <p className="text-xs text-red-400">{errors.fullName.message}</p>
            )}
          </div>

          {/* Email */}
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

          {/* Age + Gender row */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label htmlFor="age">Age</Label>
              <Input
                id="age"
                type="number"
                placeholder="28"
                min={1}
                max={120}
                error={!!errors.age}
                {...register('age')}
              />
              {errors.age && (
                <p className="text-xs text-red-400">{errors.age.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="gender">Gender</Label>
              <select
                id="gender"
                className="flex h-11 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white transition-all hover:border-white/20 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-meditra-500/40"
                {...register('gender')}
              >
                <option value="" className="bg-[#0B1220]">Select</option>
                <option value="male" className="bg-[#0B1220]">Male</option>
                <option value="female" className="bg-[#0B1220]">Female</option>
                <option value="non-binary" className="bg-[#0B1220]">Non-binary</option>
                <option value="prefer-not-to-say" className="bg-[#0B1220]">Prefer not to say</option>
              </select>
              {errors.gender && (
                <p className="text-xs text-red-400">{errors.gender.message}</p>
              )}
            </div>
          </div>

          {/* Phone */}
          <div className="space-y-1.5">
            <Label htmlFor="phone">
              Phone Number{' '}
              <span className="text-white/30">(optional)</span>
            </Label>
            <Input
              id="phone"
              type="tel"
              placeholder="+1 555 000 0000"
              autoComplete="tel"
              leftIcon={<Phone className="h-4 w-4" />}
              error={!!errors.phone}
              {...register('phone')}
            />
            {errors.phone && (
              <p className="text-xs text-red-400">{errors.phone.message}</p>
            )}
          </div>

          {/* Password */}
          <div className="space-y-1.5">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type={showPassword ? 'text' : 'password'}
              placeholder="Create a strong password"
              autoComplete="new-password"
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
            <PasswordStrengthBar password={passwordValue} />
            <PasswordRequirements password={passwordValue} />
            {errors.password && (
              <p className="text-xs text-red-400">{errors.password.message}</p>
            )}
          </div>

          {/* Confirm Password */}
          <div className="space-y-1.5">
            <Label htmlFor="confirmPassword">Confirm Password</Label>
            <Input
              id="confirmPassword"
              type={showConfirm ? 'text' : 'password'}
              placeholder="Repeat your password"
              autoComplete="new-password"
              leftIcon={<Lock className="h-4 w-4" />}
              error={!!errors.confirmPassword}
              rightIcon={
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  className="text-white/40 hover:text-white/70 transition-colors"
                  aria-label={showConfirm ? 'Hide password' : 'Show password'}
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
              {...register('confirmPassword')}
            />
            {errors.confirmPassword && (
              <p className="text-xs text-red-400">{errors.confirmPassword.message}</p>
            )}
          </div>

          {/* Accept Terms */}
          <div className="flex items-start gap-3">
            <input
              id="acceptTerms"
              type="checkbox"
              className="mt-0.5 h-4 w-4 rounded border-white/20 bg-white/5 accent-meditra-500"
              {...register('acceptTerms')}
            />
            <label htmlFor="acceptTerms" className="text-sm leading-relaxed text-white/50">
              I agree to the{' '}
              <a href="#" className="text-meditra-400 hover:text-meditra-300">
                Terms of Service
              </a>{' '}
              and{' '}
              <a href="#" className="text-meditra-400 hover:text-meditra-300">
                Privacy Policy
              </a>
            </label>
          </div>
          {errors.acceptTerms && (
            <p className="text-xs text-red-400">{errors.acceptTerms.message}</p>
          )}

          <Button
            type="submit"
            variant="gradient"
            className="w-full group"
            loading={isSubmitting}
          >
            Create Account
            <ArrowRight className="ml-2 h-4 w-4 transition-transform group-hover:translate-x-1" />
          </Button>
        </form>

        <p className="text-center text-sm text-white/40">
          Already have an account?{' '}
          <Link
            to="/login"
            className="font-medium text-meditra-400 transition-colors hover:text-meditra-300"
          >
            Sign in
          </Link>
        </p>
      </div>
    </AuthLayout>
  )
}

export default SignupPage
