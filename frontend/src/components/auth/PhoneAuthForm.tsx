import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { motion, AnimatePresence } from 'framer-motion'
import { Phone, ArrowRight, RefreshCw } from 'lucide-react'
import type { ConfirmationResult } from 'firebase/auth'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { clearRecaptcha, getAuthErrorMessage } from '@/services/authService'
import type { AuthError } from 'firebase/auth'

// ─── Schemas ──────────────────────────────────────────────────────────────────

const phoneSchema = z.object({
  phone: z
    .string()
    .regex(/^\+[1-9]\d{6,14}$/, 'Enter a valid phone number with country code (e.g. +1 555 000 0000)'),
})

const otpSchema = z.object({
  otp: z.string().length(6, 'Enter the 6-digit code'),
})

type PhoneFormData = z.infer<typeof phoneSchema>
type OtpFormData = z.infer<typeof otpSchema>

// ─── OTP input ────────────────────────────────────────────────────────────────

const OtpInput = ({
  value,
  onChange,
  error,
}: {
  value: string
  onChange: (val: string) => void
  error?: boolean
}) => {
  const inputs = useRef<Array<HTMLInputElement | null>>([])

  const handleChange = (i: number, char: string) => {
    const digit = char.replace(/\D/g, '').slice(-1)
    const arr = value.padEnd(6, ' ').split('')
    arr[i] = digit || ' '
    const next = arr.join('').replace(/ /g, '')
    onChange(next)
    if (digit && i < 5) inputs.current[i + 1]?.focus()
  }

  const handleKeyDown = (i: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      const arr = value.padEnd(6, ' ').split('')
      if (arr[i] && arr[i].trim()) {
        arr[i] = ' '
        onChange(arr.join('').replace(/ /g, ''))
      } else if (i > 0) {
        inputs.current[i - 1]?.focus()
      }
    }
  }

  const handlePaste = (e: React.ClipboardEvent) => {
    e.preventDefault()
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6)
    onChange(pasted)
    if (pasted.length === 6) inputs.current[5]?.focus()
    else inputs.current[pasted.length]?.focus()
  }

  return (
    <div className="flex gap-3" onPaste={handlePaste}>
      {Array.from({ length: 6 }).map((_, i) => (
        <input
          key={i}
          ref={(el) => { inputs.current[i] = el }}
          type="text"
          inputMode="numeric"
          maxLength={1}
          value={value[i] ?? ''}
          onChange={(e) => handleChange(i, e.target.value)}
          onKeyDown={(e) => handleKeyDown(i, e)}
          className={`h-12 w-12 rounded-xl border text-center text-lg font-bold text-white transition-all
            bg-white/5 focus:outline-none focus:ring-2
            ${
              error
                ? 'border-red-500/50 focus:ring-red-500/40'
                : 'border-white/10 hover:border-white/20 focus:ring-meditra-500/40 focus:border-transparent'
            }`}
          aria-label={`OTP digit ${i + 1}`}
        />
      ))}
    </div>
  )
}

// ─── PhoneAuthForm ─────────────────────────────────────────────────────────────

interface PhoneAuthFormProps {
  redirectTo?: string
}

const PhoneAuthForm = ({ redirectTo = '/dashboard' }: PhoneAuthFormProps) => {
  const recaptchaId = useMemo(
    () => `recaptcha-${Math.random().toString(36).slice(2, 10)}`,
    [],
  )
  const { sendPhoneOtp } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()

  const [step, setStep] = useState<'phone' | 'otp'>('phone')
  const [confirmationResult, setConfirmationResult] = useState<ConfirmationResult | null>(null)
  const [phoneNumber, setPhoneNumber] = useState('')
  const [otpValue, setOtpValue] = useState('')
  const [otpError, setOtpError] = useState('')
  const [verifying, setVerifying] = useState(false)
  const [cooldown, setCooldown] = useState(0)
  const [resending, setResending] = useState(false)

  // Cooldown countdown
  useEffect(() => {
    if (cooldown <= 0) return
    const id = setInterval(() => setCooldown((c) => c - 1), 1000)
    return () => clearInterval(id)
  }, [cooldown])

  // Cleanup reCAPTCHA on unmount
  useEffect(() => () => clearRecaptcha(recaptchaId), [recaptchaId])

  const {
    register: registerPhone,
    handleSubmit: handlePhoneSubmit,
    formState: { errors: phoneErrors, isSubmitting: phoneSending },
  } = useForm<PhoneFormData>({ resolver: zodResolver(phoneSchema) })

  const onSendOtp = async (data: PhoneFormData) => {
    try {
      const result = await sendPhoneOtp(data.phone, recaptchaId)
      setConfirmationResult(result)
      setPhoneNumber(data.phone)
      setStep('otp')
      setCooldown(60)
      toast({ title: 'Code sent', description: `OTP sent to ${data.phone}` })
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Failed to send OTP',
        description: getAuthErrorMessage(err as AuthError),
      })
    }
  }

  const onVerifyOtp = async () => {
    if (otpValue.length !== 6) {
      setOtpError('Please enter all 6 digits')
      return
    }
    if (!confirmationResult) return
    setVerifying(true)
    setOtpError('')
    try {
      await confirmationResult.confirm(otpValue)
      toast({ title: 'Phone verified!', description: 'Welcome to MediTra AI.' })
      navigate(redirectTo, { replace: true })
    } catch (err) {
      setOtpError(getAuthErrorMessage(err as AuthError))
    } finally {
      setVerifying(false)
    }
  }

  const onResend = async () => {
    if (cooldown > 0) return
    setResending(true)
    setOtpValue('')
    setOtpError('')
    try {
      const result = await sendPhoneOtp(phoneNumber, recaptchaId)
      setConfirmationResult(result)
      setCooldown(60)
      toast({ title: 'Code resent', description: `New OTP sent to ${phoneNumber}` })
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Failed to resend',
        description: getAuthErrorMessage(err as AuthError),
      })
    } finally {
      setResending(false)
    }
  }

  return (
    <div>
      {/* Invisible reCAPTCHA anchor */}
      <div id={recaptchaId} />

      <AnimatePresence mode="wait">
        {step === 'phone' ? (
          <motion.div
            key="phone"
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.3 }}
          >
            <form onSubmit={handlePhoneSubmit(onSendOtp)} className="space-y-5" noValidate>
              <div className="space-y-1.5">
                <Label htmlFor="phone">Phone number</Label>
                <Input
                  id="phone"
                  type="tel"
                  placeholder="+1 555 000 0000"
                  autoComplete="tel"
                  autoFocus
                  leftIcon={<Phone className="h-4 w-4" />}
                  error={!!phoneErrors.phone}
                  {...registerPhone('phone')}
                />
                {phoneErrors.phone && (
                  <p className="text-xs text-red-400">{phoneErrors.phone.message}</p>
                )}
                <p className="text-xs text-white/30">
                  Include country code, e.g. +1 for US, +44 for UK
                </p>
              </div>

              <Button
                type="submit"
                variant="gradient"
                className="w-full group"
                loading={phoneSending}
              >
                Send verification code
                <ArrowRight className="ml-2 h-4 w-4 transition-transform group-hover:translate-x-1" />
              </Button>
            </form>
          </motion.div>
        ) : (
          <motion.div
            key="otp"
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.3 }}
            className="space-y-6"
          >
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <p className="text-sm text-white/50">
                We sent a 6-digit code to{' '}
                <span className="font-semibold text-white">{phoneNumber}</span>
              </p>
            </div>

            <div className="space-y-3">
              <Label>Verification code</Label>
              <OtpInput
                value={otpValue}
                onChange={(v) => { setOtpValue(v); setOtpError('') }}
                error={!!otpError}
              />
              {otpError && <p className="text-xs text-red-400">{otpError}</p>}
            </div>

            <Button
              type="button"
              variant="gradient"
              className="w-full"
              loading={verifying}
              onClick={onVerifyOtp}
            >
              Verify &amp; Sign In
            </Button>

            <div className="flex items-center justify-between text-sm">
              <button
                type="button"
                onClick={() => { setStep('phone'); setOtpValue(''); setOtpError('') }}
                className="text-white/40 hover:text-white transition-colors"
              >
                Change number
              </button>
              <button
                type="button"
                onClick={onResend}
                disabled={cooldown > 0 || resending}
                className="flex items-center gap-1.5 text-meditra-400 hover:text-meditra-300 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${resending ? 'animate-spin' : ''}`} />
                {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend code'}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default PhoneAuthForm
