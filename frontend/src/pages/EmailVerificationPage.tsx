import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { MailOpen, RefreshCw, LogOut, CheckCircle2, AlertCircle } from 'lucide-react'
import { applyActionCode, onAuthStateChanged, type User, type AuthError } from 'firebase/auth'
import { auth } from '@/lib/firebase'
import AuthLayout from '@/layouts/AuthLayout'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { getAuthErrorMessage } from '@/services/authService'

const EmailVerificationPage = () => {
  const { user, role, isEmailVerified, resendVerificationEmail, logout, refreshUser } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const [resending, setResending] = useState(false)
  const [cooldown, setCooldown] = useState(0)
  const [checking, setChecking] = useState(false)
  const [verified, setVerified] = useState(false)
  const completingRef = useRef(false)

  const targetRouteForRole = useCallback(
    (resolvedRole?: string | null) => {
      if (resolvedRole === 'admin') return '/admin/dashboard'
      if (resolvedRole === 'doctor') return '/doctor/dashboard'
      return '/dashboard'
    },
    [],
  )

  const completeVerificationAndRedirect = useCallback(
    async (firebaseUser: User) => {
      if (completingRef.current) return
      completingRef.current = true
      setVerified(true)
      try {
        await firebaseUser.getIdToken(true)
        await refreshUser()
      } catch (err) {
        console.warn('Token/profile sync warning after email verification:', err)
      }
      setTimeout(() => {
        navigate(targetRouteForRole(role), { replace: true })
      }, 900)
    },
    [navigate, refreshUser, role, targetRouteForRole],
  )

  // Countdown timer for resend cooldown
  useEffect(() => {
    if (cooldown <= 0) return
    const id = setInterval(() => setCooldown((c) => c - 1), 1000)
    return () => clearInterval(id)
  }, [cooldown])

  // Redirect immediately if AuthContext already resolves isEmailVerified = true
  useEffect(() => {
    if (isEmailVerified && !completingRef.current && auth.currentUser) {
      void completeVerificationAndRedirect(auth.currentUser)
    }
  }, [isEmailVerified, completeVerificationAndRedirect])

  // Handle Firebase email-action links (?mode=verifyEmail&oobCode=...) if landed here directly
  useEffect(() => {
    const mode = searchParams.get('mode')
    const oobCode = searchParams.get('oobCode')
    if (mode === 'verifyEmail' && oobCode) {
      applyActionCode(auth, oobCode)
        .then(async () => {
          if (auth.currentUser) {
            await auth.currentUser.reload()
            if (auth.currentUser.emailVerified) {
              await completeVerificationAndRedirect(auth.currentUser)
            }
          } else {
            toast({
              title: 'Email verified',
              description: 'Please sign in to access your dashboard.',
            })
            navigate('/login', { replace: true })
          }
        })
        .catch(() => {
          // Ignore expired/already-used codes and fall through to standard status polling
        })
    }
  }, [searchParams, completeVerificationAndRedirect, navigate, toast])

  // Poll Firebase for email verification (every 3 seconds) and stop once verified
  useEffect(() => {
    let active = true
    let intervalId: ReturnType<typeof setInterval> | null = null

    const checkUserVerified = async (firebaseUser: User | null) => {
      if (!active || !firebaseUser || completingRef.current) return
      try {
        await firebaseUser.reload()
        if (firebaseUser.emailVerified) {
          if (intervalId) clearInterval(intervalId)
          await completeVerificationAndRedirect(firebaseUser)
        }
      } catch {
        // Ignore transient reload failures during polling
      }
    }

    const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
      if (!active) return
      if (!firebaseUser) {
        navigate('/login', { replace: true })
        return
      }
      await checkUserVerified(firebaseUser)
    })

    intervalId = setInterval(() => {
      void checkUserVerified(auth.currentUser)
    }, 3000)

    return () => {
      active = false
      unsubscribe()
      if (intervalId) clearInterval(intervalId)
    }
  }, [navigate, completeVerificationAndRedirect])

  const handleResend = async () => {
    if (cooldown > 0) return
    setResending(true)
    try {
      await resendVerificationEmail()
      toast({
        title: 'Verification email sent',
        description: 'Please check your inbox and spam folder.',
      })
      setCooldown(60)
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

  const handleCheckNow = async () => {
    setChecking(true)
    try {
      const currentUser = auth.currentUser
      if (currentUser) {
        await currentUser.reload()
        if (currentUser.emailVerified) {
          await completeVerificationAndRedirect(currentUser)
        } else {
          toast({
            title: 'Not verified yet',
            description: 'Please click the link in your email and try again.',
          })
        }
      } else {
        navigate('/login', { replace: true })
      }
    } finally {
      setChecking(false)
    }
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  if (verified) {
    return (
      <AuthLayout>
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="flex flex-col items-center space-y-6 text-center"
        >
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ type: 'spring', stiffness: 200, damping: 12, delay: 0.1 }}
            className="flex h-24 w-24 items-center justify-center rounded-full bg-green-500/10 ring-2 ring-green-500/40"
          >
            <CheckCircle2 className="h-12 w-12 text-green-400" />
          </motion.div>
          <div>
            <h1 className="text-2xl font-bold text-foreground">Email verified!</h1>
            <p className="mt-2 text-sm text-muted-foreground">
              Redirecting you to the dashboard...
            </p>
          </div>
          <div className="flex gap-1.5">
            {[0, 1, 2].map((i) => (
              <motion.span
                key={i}
                animate={{ opacity: [0.3, 1, 0.3] }}
                transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
                className="h-2 w-2 rounded-full bg-meditra-400"
              />
            ))}
          </div>
        </motion.div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="space-y-8"
      >
        {/* Icon */}
        <div className="flex justify-center">
          <motion.div
            animate={{ y: [0, -8, 0] }}
            transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
            className="flex h-20 w-20 items-center justify-center rounded-2xl bg-meditra-500/10 ring-1 ring-meditra-500/30"
          >
            <MailOpen className="h-10 w-10 text-meditra-400" />
          </motion.div>
        </div>

        {/* Copy */}
        <div className="text-center">
          <h1 className="text-2xl font-bold text-foreground">Verify your email</h1>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            We sent a verification link to{' '}
            <span className="font-medium text-foreground">
              {user?.email ?? 'your email address'}
            </span>
            . Click the link to activate your account.
          </p>
        </div>

        {/* Info card */}
        <div className="rounded-2xl border border-amber-500/20 bg-amber-500/5 p-4">
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-400" />
            <p className="text-xs leading-relaxed text-amber-600 dark:text-amber-300/80">
              Check your spam or junk folder if you don't see the email. The link
              is valid for 24 hours.
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-col gap-3">
          <Button
            variant="gradient"
            className="w-full"
            onClick={handleCheckNow}
            loading={checking}
          >
            I've verified — continue
          </Button>

          <Button
            variant="outline"
            className="w-full gap-2"
            onClick={handleResend}
            disabled={cooldown > 0 || resending}
            loading={resending}
          >
            <RefreshCw className="h-4 w-4" />
            {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend verification email'}
          </Button>

          <Button
            variant="ghost"
            className="w-full gap-2 text-muted-foreground hover:text-foreground"
            onClick={handleLogout}
          >
            <LogOut className="h-4 w-4" />
            Sign out and use a different account
          </Button>
        </div>
      </motion.div>
    </AuthLayout>
  )
}

export default EmailVerificationPage
