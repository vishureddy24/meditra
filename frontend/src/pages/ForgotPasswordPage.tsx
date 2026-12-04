import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { motion, AnimatePresence } from 'framer-motion'
import { Mail, ArrowRight, CheckCircle2 } from 'lucide-react'
import AuthLayout from '@/layouts/AuthLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { getAuthErrorMessage } from '@/services/authService'
import type { AuthError } from 'firebase/auth'

const schema = z.object({
  email: z.string().email('Enter a valid email address'),
})
type FormData = z.infer<typeof schema>

const ForgotPasswordPage = () => {
  const { sendPasswordReset } = useAuth()
  const { toast } = useToast()
  const [sent, setSent] = useState(false)
  const [sentEmail, setSentEmail] = useState('')

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  const onSubmit = async (data: FormData) => {
    try {
      await sendPasswordReset(data.email)
      setSentEmail(data.email)
      setSent(true)
    } catch (err) {
      toast({
        variant: 'destructive',
        title: 'Failed to send reset email',
        description: getAuthErrorMessage(err as AuthError),
      })
    }
  }

  return (
    <AuthLayout>
      <AnimatePresence mode="wait">
        {sent ? (
          <motion.div
            key="success"
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
            className="space-y-6 text-center"
          >
            <div className="flex justify-center">
              <div className="flex h-20 w-20 items-center justify-center rounded-full bg-green-500/10 ring-1 ring-green-500/30">
                <CheckCircle2 className="h-10 w-10 text-green-400" />
              </div>
            </div>

            <div>
              <h1 className="text-2xl font-bold text-white">Check your inbox</h1>
              <p className="mt-3 text-sm leading-relaxed text-white/50">
                We sent a password reset link to{' '}
                <span className="font-medium text-white">{sentEmail}</span>. It
                expires in 1 hour.
              </p>
            </div>

            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 text-left space-y-2">
              <p className="text-xs font-semibold uppercase tracking-widest text-white/30">
                Next steps
              </p>
              {[
                'Open the email from MediTra AI',
                'Click the "Reset Password" link',
                'Choose a new strong password',
                'Log in with your new password',
              ].map((step, i) => (
                <div key={step} className="flex items-center gap-3 text-sm text-white/60">
                  <span className="flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full bg-meditra-500/20 text-xs font-bold text-meditra-400">
                    {i + 1}
                  </span>
                  {step}
                </div>
              ))}
            </div>

            <div className="flex flex-col gap-3">
              <Button
                variant="outline"
                className="w-full"
                onClick={() => setSent(false)}
              >
                Try a different email
              </Button>
              <Link
                to="/login"
                className="text-center text-sm font-medium text-meditra-400 hover:text-meditra-300 transition-colors"
              >
                Back to sign in
              </Link>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="form"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
            className="space-y-8"
          >
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-white">
                Reset your password
              </h1>
              <p className="mt-2 text-sm text-white/50">
                Enter your account email and we'll send a reset link.
              </p>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
              <div className="space-y-1.5">
                <Label htmlFor="email">Email address</Label>
                <Input
                  id="email"
                  type="email"
                  placeholder="you@example.com"
                  autoComplete="email"
                  autoFocus
                  leftIcon={<Mail className="h-4 w-4" />}
                  error={!!errors.email}
                  {...register('email')}
                />
                {errors.email && (
                  <p className="text-xs text-red-400">{errors.email.message}</p>
                )}
              </div>

              <Button
                type="submit"
                variant="gradient"
                className="w-full group"
                loading={isSubmitting}
              >
                Send Reset Link
                <ArrowRight className="ml-2 h-4 w-4 transition-transform group-hover:translate-x-1" />
              </Button>
            </form>

            <p className="text-center text-sm text-white/40">
              Remember your password?{' '}
              <Link
                to="/login"
                className="font-medium text-meditra-400 hover:text-meditra-300 transition-colors"
              >
                Sign in
              </Link>
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </AuthLayout>
  )
}

export default ForgotPasswordPage
