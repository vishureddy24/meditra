import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { motion } from 'framer-motion'
import { User, Mail, Camera, Save, CheckCircle2 } from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import FormFeedbackBanner from '@/components/common/FormFeedbackBanner'
import { getInitials } from '@/lib/utils'
import type { AuthError } from 'firebase/auth'
import { getAuthErrorMessage } from '@/services/authService'

const profileSchema = z.object({
  displayName: z.string().min(2, 'Name must be at least 2 characters'),
})
type ProfileFormData = z.infer<typeof profileSchema>

const ProfilePage = () => {
  const { user, updateDisplayName } = useAuth()
  const { toast } = useToast()
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    defaultValues: { displayName: user?.displayName ?? '' },
  })

  const onSubmit = async (data: ProfileFormData) => {
    setSuccessMessage(null)
    setErrorMessage(null)
    try {
      await updateDisplayName(data.displayName)
      setSuccessMessage('Profile name updated successfully.')
      toast({ title: 'Profile updated', description: 'Your display name has been saved.' })
    } catch (err) {
      const msg = getAuthErrorMessage(err as AuthError)
      setErrorMessage(msg)
      toast({ variant: 'destructive', title: 'Update failed', description: msg })
    }
  }

  return (
    <div className="mx-auto max-w-2xl p-6 space-y-8 text-foreground transition-colors">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-2xl font-bold text-foreground">Patient Profile</h1>
        <p className="mt-1 text-sm text-muted-foreground">Manage your identity and medical record contact information.</p>
      </motion.div>

      {/* Form Feedback Banners */}
      {successMessage && (
        <FormFeedbackBanner
          type="success"
          message={successMessage}
          onDismiss={() => setSuccessMessage(null)}
        />
      )}
      {errorMessage && (
        <FormFeedbackBanner
          type="error"
          message={errorMessage}
          onDismiss={() => setErrorMessage(null)}
        />
      )}

      {/* Avatar Card */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="flex items-center gap-6 rounded-3xl border border-border bg-card p-6 shadow-sm"
      >
        <div className="relative">
          <div className="flex h-20 w-20 items-center justify-center rounded-full bg-gradient-to-br from-meditra-500 to-cyan-400 text-2xl font-bold text-white shadow-xl shadow-meditra-500/20">
            {user?.photoURL ? (
              <img src={user.photoURL} alt="avatar" className="h-full w-full rounded-full object-cover" />
            ) : (
              getInitials(user?.displayName)
            )}
          </div>
          <button
            className="absolute -bottom-1 -right-1 flex h-7 w-7 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-md hover:opacity-90 transition-opacity"
            aria-label="Upload profile photo"
          >
            <Camera className="h-3.5 w-3.5" />
          </button>
        </div>
        <div>
          <p className="text-lg font-bold text-foreground">{user?.displayName ?? 'Patient'}</p>
          <p className="text-sm text-muted-foreground">{user?.email ?? user?.phoneNumber}</p>
          <div className="mt-2 flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400 font-semibold">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            {user?.emailVerified ? 'Verified Email Account' : user?.phoneNumber ? 'Verified Phone Account' : 'Standard Verification'}
          </div>
        </div>
      </motion.div>

      {/* Personal Info Form */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="rounded-3xl border border-border bg-card p-6 space-y-5 shadow-sm"
      >
        <h2 className="text-xs font-bold uppercase tracking-widest text-muted-foreground">
          Personal Information
        </h2>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="displayName">Full Display Name</Label>
            <Input
              id="displayName"
              type="text"
              autoComplete="name"
              leftIcon={<User className="h-4 w-4" />}
              error={!!errors.displayName}
              {...register('displayName')}
            />
            {errors.displayName && (
              <p className="text-xs text-rose-500">{errors.displayName.message}</p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label>Registered Email Address</Label>
            <Input
              type="email"
              value={user?.email ?? ''}
              leftIcon={<Mail className="h-4 w-4" />}
              disabled
              className="opacity-60 bg-muted/30"
            />
            <p className="text-xs text-muted-foreground">
              Primary email address bound to your multi-tenant authentication record.
            </p>
          </div>

          <Button
            type="submit"
            variant="default"
            loading={isSubmitting}
            disabled={!isDirty}
            className="gap-2 bg-primary text-primary-foreground font-semibold"
          >
            <Save className="h-4 w-4" />
            Save Profile Changes
          </Button>
        </form>
      </motion.div>
    </div>
  )
}

export default ProfilePage
