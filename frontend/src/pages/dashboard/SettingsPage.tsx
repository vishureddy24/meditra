import { useState, useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { motion } from 'framer-motion'
import {
  Lock,
  AlertTriangle,
  Save,
  LogOut,
  Copy,
  Check,
  ShieldAlert,
  UserCheck,
  UserX,
  Clock,
  Eye,
  EyeOff,
  CheckCircle2,
  Pencil,
  Building2,
  ShieldCheck,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import FormFeedbackBanner from '@/components/common/FormFeedbackBanner'
import ConfirmationModal from '@/components/common/ConfirmationModal'
import { getAuthErrorMessage } from '@/services/authService'
import type { AuthError } from 'firebase/auth'
import { apiClient } from '@/services/apiClient'
import {
  getPatientShareProfile,
  updatePatientShareSlug,
  approveHospitalShareRequest,
  declineHospitalShareRequest,
  revokeHospitalShareAccess,
  type HospitalShareRequestItem,
} from '@/services/patientShareService'

const passwordSchema = z
  .object({
    currentPassword: z.string().min(1, 'Current password is required'),
    newPassword: z
      .string()
      .min(8, 'Must be at least 8 characters')
      .regex(/[A-Z]/, 'Must contain an uppercase letter')
      .regex(/[0-9]/, 'Must contain a number'),
    confirmNew: z.string(),
  })
  .refine((d) => d.newPassword === d.confirmNew, {
    message: 'Passwords do not match',
    path: ['confirmNew'],
  })

type PasswordFormData = z.infer<typeof passwordSchema>

const SettingsPage = () => {
  const { changePassword, deleteAccount, logout, patientSlug, refreshUser, user } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()

  // Form feedback states
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  // Password visibility states
  const [showCurrent, setShowCurrent] = useState(false)
  const [showNew, setShowNew] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)

  // Account deletion states
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deletePassword, setDeletePassword] = useState('')
  const [showDeleteModal, setShowDeleteModal] = useState(false)

  // Sharing permissions states
  const [shareSlug, setShareSlug] = useState<string>('')
  const [editingSlug, setEditingSlug] = useState(false)
  const [slugInput, setSlugInput] = useState('')
  const [savingSlug, setSavingSlug] = useState(false)
  const [slugError, setSlugError] = useState<string | null>(null)
  const [hospitalPendingRequests, setHospitalPendingRequests] = useState<HospitalShareRequestItem[]>([])
  const [authorizedHospitals, setAuthorizedHospitals] = useState<HospitalShareRequestItem[]>([])
  const [accessRequests, setAccessRequests] = useState<any[]>([])
  const [activeAccess, setActiveAccess] = useState<any[]>([])
  const [loadingAccess, setLoadingAccess] = useState(false)
  const [copied, setCopied] = useState(false)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PasswordFormData>({ resolver: zodResolver(passwordSchema) })

  const fetchAccess = async () => {
    setLoadingAccess(true)
    try {
      const [shareProfile, reqRes, activeRes] = await Promise.allSettled([
        getPatientShareProfile(),
        apiClient.get('/access/requests'),
        apiClient.get('/access/active'),
      ])

      if (shareProfile.status === 'fulfilled') {
        const sp = shareProfile.value
        setShareSlug(sp.patient_slug || '')
        setSlugInput(sp.patient_slug || '')
        setHospitalPendingRequests(sp.pending_requests || [])
        setAuthorizedHospitals(sp.authorized_hospitals || [])
      }
      if (reqRes.status === 'fulfilled') {
        const all = reqRes.value.data || []
        setAccessRequests(all.filter((r: any) => r.status === 'pending' && r.patient_id === user?.uid))
      }
      if (activeRes.status === 'fulfilled') {
        setActiveAccess(activeRes.value.data || [])
      }
    } catch (err) {
      console.error('Failed to load sharing permissions:', err)
    } finally {
      setLoadingAccess(false)
    }
  }

  useEffect(() => {
    if (user && user.uid !== 'admin') {
      fetchAccess()
    }
  }, [user])

  const onChangePassword = async (data: PasswordFormData) => {
    setSuccessMessage(null)
    setErrorMessage(null)
    try {
      await changePassword(data.currentPassword, data.newPassword)
      setSuccessMessage('Your account password was updated successfully.')
      toast({ title: 'Password updated', description: 'Your security credentials have been refreshed.' })
      reset()
    } catch (err) {
      const msg = getAuthErrorMessage(err as AuthError)
      setErrorMessage(msg)
      toast({ variant: 'destructive', title: 'Failed to change password', description: msg })
    }
  }

  const handleApprove = async (id: string, duration: number) => {
    try {
      await apiClient.post(`/access/${id}/approve`, { duration_days: duration })
      toast({ title: 'Access Approved', description: 'Doctor is now authorized to view your clinical profile.' })
      fetchAccess()
    } catch (err) {
      toast({ variant: 'destructive', title: 'Action failed', description: 'Could not approve access request.' })
    }
  }

  const handleReject = async (id: string) => {
    try {
      await apiClient.post(`/access/${id}/reject`)
      toast({ title: 'Access Rejected', description: 'Doctor request was rejected.' })
      fetchAccess()
    } catch (err) {
      toast({ variant: 'destructive', title: 'Action failed', description: 'Could not reject request.' })
    }
  }

  const handleRevoke = async (id: string) => {
    try {
      await apiClient.post(`/consent/revoke/${id}`)
      toast({ title: 'Access Revoked', description: 'Doctor can no longer view your medical history.' })
      fetchAccess()
    } catch (err) {
      toast({ variant: 'destructive', title: 'Action failed', description: 'Could not revoke access.' })
    }
  }

  const effectiveSlug = shareSlug || patientSlug || ''
  const profileShareUrl = effectiveSlug ? `${window.location.origin}/p/${effectiveSlug}` : ''

  const copyUrl = () => {
    if (!profileShareUrl) return
    navigator.clipboard.writeText(profileShareUrl)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
    toast({ title: 'Clinical URL Copied', description: 'Share this restricted link with verified hospital personnel.' })
  }

  const handleSaveCustomSlug = async () => {
    const cleaned = slugInput.trim().toLowerCase()
    if (!/^[a-z0-9](?:[a-z0-9-]{1,46}[a-z0-9])?$/.test(cleaned) || cleaned.includes('--')) {
      setSlugError("Use 3–48 lowercase letters, numbers, and single hyphens (e.g. 'vishu-reddy').")
      return
    }
    setSavingSlug(true)
    setSlugError(null)
    try {
      const res = await updatePatientShareSlug(cleaned)
      setShareSlug(res.patient_slug)
      setSlugInput(res.patient_slug)
      setEditingSlug(false)
      await refreshUser()
      toast({ title: 'Custom Handle Saved', description: `Your clinical URL is now /p/${res.patient_slug}` })
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Could not update custom handle.'
      setSlugError(msg)
      toast({ variant: 'destructive', title: 'Handle Update Failed', description: msg })
    } finally {
      setSavingSlug(false)
    }
  }

  const handleApproveHospital = async (requestId: string) => {
    try {
      await approveHospitalShareRequest(requestId)
      toast({ title: 'Hospital Access Approved', description: 'Verified hospital personnel can now view your clinical summary.' })
      fetchAccess()
    } catch (err: any) {
      toast({ variant: 'destructive', title: 'Action failed', description: err?.response?.data?.detail || 'Could not approve hospital request.' })
    }
  }

  const handleDeclineHospital = async (requestId: string) => {
    try {
      await declineHospitalShareRequest(requestId)
      toast({ title: 'Request Declined', description: 'Hospital access request was declined.' })
      fetchAccess()
    } catch (err: any) {
      toast({ variant: 'destructive', title: 'Action failed', description: err?.response?.data?.detail || 'Could not decline request.' })
    }
  }

  const handleRevokeHospital = async (requestId: string) => {
    try {
      await revokeHospitalShareAccess(requestId)
      toast({ title: 'Hospital Access Revoked', description: 'Hospital access has been permanently revoked.' })
      fetchAccess()
    } catch (err: any) {
      toast({ variant: 'destructive', title: 'Action failed', description: err?.response?.data?.detail || 'Could not revoke access.' })
    }
  }

  const confirmDeleteAccount = async () => {
    if (deleteConfirm !== 'DELETE') return
    setDeleting(true)
    try {
      await deleteAccount(deletePassword)
      setShowDeleteModal(false)
      navigate('/', { replace: true })
    } catch (err) {
      toast({ variant: 'destructive', title: 'Deletion failed', description: getAuthErrorMessage(err as AuthError) })
    } finally {
      setDeleting(false)
    }
  }

  const handleLogout = async () => {
    await logout()
    navigate('/', { replace: true })
  }

  return (
    <div className="mx-auto max-w-2xl p-6 space-y-8 text-foreground transition-colors">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-2xl font-bold text-foreground">Settings & Security</h1>
        <p className="mt-1 text-sm text-muted-foreground">Manage your credentials, clinical sharing, and account privacy.</p>
      </motion.div>

      {/* Global Form Feedback Banners */}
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

      {/* Hospital & Clinical Sharing (LinkedIn-Style Unique URL) */}
      {user && user.uid !== 'admin' && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.05 }}
          className="rounded-3xl border border-border bg-card p-6 space-y-6 shadow-sm"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <Building2 className="h-5 w-5 text-primary" />
              <div>
                <h2 className="text-base font-semibold text-foreground">Hospital & Clinical Profile Sharing</h2>
                <p className="text-xs text-muted-foreground">
                  Protected by hospital-role verification & explicit patient consent.
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20 shrink-0">
              <ShieldCheck className="w-3.5 h-3.5" />
              Hospital-Only URL
            </span>
          </div>

          <div className="space-y-3">
            <Label>Your Unique Patient Clinical URL</Label>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                readOnly
                value={profileShareUrl || 'Generating unique profile URL...'}
                className="bg-muted/40 border-border text-foreground text-xs font-mono"
              />
              <div className="flex gap-2 shrink-0">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={copyUrl}
                  disabled={!profileShareUrl}
                  className="gap-2 border-border"
                >
                  {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
                  {copied ? 'Copied' : 'Copy'}
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setSlugInput(effectiveSlug)
                    setSlugError(null)
                    setEditingSlug((v) => !v)
                  }}
                  disabled={!effectiveSlug}
                  className="gap-1.5 border-border"
                >
                  <Pencil className="h-3.5 w-3.5" />
                  <span>{editingSlug ? 'Cancel' : 'Edit Handle'}</span>
                </Button>
              </div>
            </div>

            {editingSlug && (
              <div className="rounded-2xl bg-muted/40 border border-border p-4 space-y-3">
                <Label className="text-xs">Customize LinkedIn-style Handle ({window.location.origin}/p/&lt;handle&gt;)</Label>
                <div className="flex flex-col sm:flex-row gap-2">
                  <div className="flex items-center flex-1 rounded-xl border border-border bg-background px-3">
                    <span className="text-xs font-mono text-muted-foreground mr-1">/p/</span>
                    <input
                      type="text"
                      value={slugInput}
                      onChange={(e) => {
                        setSlugInput(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ''))
                        setSlugError(null)
                      }}
                      placeholder="vishu-reddy"
                      className="w-full py-2 bg-transparent text-xs font-mono text-foreground focus:outline-none"
                    />
                  </div>
                  <Button
                    size="sm"
                    onClick={handleSaveCustomSlug}
                    disabled={savingSlug}
                    className="gap-1.5 shrink-0"
                  >
                    <Save className="h-3.5 w-3.5" />
                    <span>{savingSlug ? 'Saving...' : 'Save Handle'}</span>
                  </Button>
                </div>
                {slugError && <p className="text-xs text-rose-500">{slugError}</p>}
              </div>
            )}

            <p className="text-xs text-muted-foreground">
              Only verified Hospital Management accounts (<span className="font-mono">hospital_admin</span> / <span className="font-mono">hospital_management</span> / <span className="font-mono">clinician</span>) can open this link, and only after you approve their request below.
            </p>
          </div>

          {/* Pending Hospital Access Requests */}
          {hospitalPendingRequests.length > 0 && (
            <div className="space-y-3 pt-4 border-t border-border">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-amber-500" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                  Pending Hospital Access Requests ({hospitalPendingRequests.length})
                </h3>
              </div>
              <div className="space-y-2">
                {hospitalPendingRequests.map((req) => (
                  <div
                    key={req.id}
                    className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 rounded-2xl bg-muted/40 border border-border p-4"
                  >
                    <div>
                      <div className="text-sm font-bold text-foreground">
                        {req.hospital_name || req.requester_name}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {req.requester_name} ({req.requester_role})
                        {req.requester_email ? ` • ${req.requester_email}` : ''}
                      </div>
                      {req.reason && (
                        <div className="text-[11px] text-muted-foreground mt-1">Reason: {req.reason}</div>
                      )}
                    </div>
                    <div className="flex items-center gap-2 w-full sm:w-auto">
                      <Button
                        onClick={() => handleApproveHospital(req.id)}
                        className="bg-teal-600 dark:bg-teal-500 text-white hover:bg-teal-700 text-xs py-1.5 px-3 h-auto"
                      >
                        Approve
                      </Button>
                      <Button
                        onClick={() => handleDeclineHospital(req.id)}
                        variant="destructive"
                        className="text-xs py-1.5 px-3 h-auto"
                      >
                        Decline
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Pending Doctor Requests */}
          {accessRequests.length > 0 && (
            <div className="space-y-3 pt-4 border-t border-border">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-amber-500" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                  Pending Doctor Authorization Requests ({accessRequests.length})
                </h3>
              </div>
              <div className="space-y-2">
                {accessRequests.map((req) => (
                  <div key={req.id} className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 rounded-2xl bg-muted/40 border border-border p-4">
                    <div>
                      <div className="text-sm font-bold text-foreground">{req.doctor_name}</div>
                      <div className="text-xs text-muted-foreground">{req.doctor_email}</div>
                    </div>
                    <div className="flex items-center gap-2 w-full sm:w-auto">
                      <Button
                        onClick={() => handleApprove(req.id, 30)}
                        className="bg-teal-600 dark:bg-teal-500 text-white hover:bg-teal-700 text-xs py-1.5 px-3 h-auto"
                      >
                        Approve (30 days)
                      </Button>
                      <Button
                        onClick={() => handleReject(req.id)}
                        variant="destructive"
                        className="text-xs py-1.5 px-3 h-auto"
                      >
                        Reject
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Active Authorized Hospitals & Clinicians */}
          <div className="space-y-3 pt-4 border-t border-border">
            <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              Currently Authorized Hospitals &amp; Clinicians
            </h3>
            {authorizedHospitals.length === 0 && activeAccess.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No hospitals or clinicians currently have authorized access to your clinical record.
              </p>
            ) : (
              <div className="space-y-2">
                {authorizedHospitals.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-3 rounded-2xl bg-muted/40 border border-border p-4"
                  >
                    <div>
                      <div className="text-sm font-bold text-foreground">
                        {item.hospital_name || item.requester_name}
                      </div>
                      <div className="text-[11px] text-muted-foreground mt-0.5">
                        {item.requester_name} ({item.requester_role})
                        {item.approved_at ? ` • Approved ${new Date(item.approved_at).toLocaleDateString()}` : ''}
                      </div>
                    </div>
                    <Button
                      onClick={() => handleRevokeHospital(item.id)}
                      variant="outline"
                      className="border-destructive/30 text-destructive hover:bg-destructive/10 text-xs py-1.5 px-3 h-auto shrink-0"
                    >
                      Revoke Access
                    </Button>
                  </div>
                ))}
                {activeAccess.map((auth) => (
                  <div key={auth.id} className="flex items-center justify-between rounded-2xl bg-muted/40 border border-border p-4">
                    <div>
                      <div className="text-sm font-bold text-foreground">{auth.doctor_name}</div>
                      {auth.expires_at && (
                        <div className="text-[10px] text-muted-foreground mt-0.5">
                          Expires: {new Date(auth.expires_at).toLocaleDateString()}
                        </div>
                      )}
                    </div>
                    <Button
                      onClick={() => handleRevoke(auth.id)}
                      variant="outline"
                      className="border-destructive/30 text-destructive hover:bg-destructive/10 text-xs py-1.5 px-3 h-auto"
                    >
                      Revoke Access
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </motion.div>
      )}

      {/* Change Password Form */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="rounded-3xl border border-border bg-card p-6 space-y-5 shadow-sm"
      >
        <div className="flex items-center gap-3">
          <Lock className="h-5 w-5 text-primary" />
          <h2 className="text-base font-semibold text-foreground">Change Password</h2>
        </div>
        <form onSubmit={handleSubmit(onChangePassword)} className="space-y-4" noValidate>
          {/* Current Password */}
          <div className="space-y-1.5">
            <Label htmlFor="currentPassword">Current Password</Label>
            <Input
              id="currentPassword"
              type={showCurrent ? 'text' : 'password'}
              autoComplete="current-password"
              leftIcon={<Lock className="h-4 w-4" />}
              rightIcon={
                <button
                  type="button"
                  onClick={() => setShowCurrent((v) => !v)}
                  className="text-muted-foreground hover:text-foreground"
                  aria-label={showCurrent ? 'Hide password' : 'Show password'}
                >
                  {showCurrent ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
              error={!!errors.currentPassword}
              {...register('currentPassword')}
            />
            {errors.currentPassword && <p className="text-xs text-rose-500">{errors.currentPassword.message}</p>}
          </div>

          {/* New Password */}
          <div className="space-y-1.5">
            <Label htmlFor="newPassword">New Password</Label>
            <Input
              id="newPassword"
              type={showNew ? 'text' : 'password'}
              autoComplete="new-password"
              leftIcon={<Lock className="h-4 w-4" />}
              rightIcon={
                <button
                  type="button"
                  onClick={() => setShowNew((v) => !v)}
                  className="text-muted-foreground hover:text-foreground"
                  aria-label={showNew ? 'Hide password' : 'Show password'}
                >
                  {showNew ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
              error={!!errors.newPassword}
              {...register('newPassword')}
            />
            {errors.newPassword && <p className="text-xs text-rose-500">{errors.newPassword.message}</p>}
          </div>

          {/* Confirm New Password */}
          <div className="space-y-1.5">
            <Label htmlFor="confirmNew">Confirm New Password</Label>
            <Input
              id="confirmNew"
              type={showConfirm ? 'text' : 'password'}
              autoComplete="new-password"
              leftIcon={<Lock className="h-4 w-4" />}
              rightIcon={
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  className="text-muted-foreground hover:text-foreground"
                  aria-label={showConfirm ? 'Hide password' : 'Show password'}
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
              error={!!errors.confirmNew}
              {...register('confirmNew')}
            />
            {errors.confirmNew && <p className="text-xs text-rose-500">{errors.confirmNew.message}</p>}
          </div>

          <Button type="submit" variant="default" loading={isSubmitting} className="gap-2 bg-primary text-primary-foreground font-semibold">
            <Save className="h-4 w-4" />
            Update Password
          </Button>
        </form>
      </motion.div>

      {/* Session Management */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="rounded-3xl border border-border bg-card p-6 space-y-4 shadow-sm"
      >
        <h2 className="text-base font-semibold text-foreground">Session Control</h2>
        <Button variant="outline" className="gap-2 border-border text-foreground hover:bg-muted" onClick={handleLogout}>
          <LogOut className="h-4 w-4" />
          Sign out of all devices
        </Button>
      </motion.div>

      {/* Danger Zone */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
        className="rounded-3xl border border-rose-500/20 bg-rose-500/[0.04] p-6 space-y-5"
      >
        <div className="flex items-center gap-3">
          <AlertTriangle className="h-5 w-5 text-rose-500" />
          <h2 className="text-base font-semibold text-rose-600 dark:text-rose-400">Danger Zone</h2>
        </div>
        <p className="text-sm text-muted-foreground leading-relaxed">
          Permanently delete your account and all associated medical reports, lab trends, and longitudinal reconciliation history. This action is irreversible.
        </p>
        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="deletePassword">Confirm your password</Label>
            <Input
              id="deletePassword"
              type="password"
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              placeholder="Your current password"
              leftIcon={<Lock className="h-4 w-4" />}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="deleteConfirm">Type <span className="font-mono text-rose-500 font-bold">DELETE</span> to confirm</Label>
            <Input
              id="deleteConfirm"
              type="text"
              value={deleteConfirm}
              onChange={(e) => setDeleteConfirm(e.target.value)}
              placeholder="DELETE"
              error={deleteConfirm.length > 0 && deleteConfirm !== 'DELETE'}
            />
          </div>
          <Button
            variant="destructive"
            className="gap-2 bg-destructive text-destructive-foreground font-semibold"
            disabled={deleteConfirm !== 'DELETE' || !deletePassword}
            onClick={() => setShowDeleteModal(true)}
          >
            <AlertTriangle className="h-4 w-4" />
            Delete Account Permanently
          </Button>
        </div>
      </motion.div>

      {/* Confirmation Modal for Account Deletion */}
      <ConfirmationModal
        isOpen={showDeleteModal}
        title="Delete Medical Account Permanently"
        description="Are you absolutely sure you want to permanently erase your entire MediTra AI health profile, uploaded lab PDFs, and medication reconciliation records? This cannot be recovered."
        confirmText="Confirm Permanent Deletion"
        cancelText="Keep My Account"
        variant="danger"
        loading={deleting}
        onConfirm={confirmDeleteAccount}
        onCancel={() => setShowDeleteModal(false)}
      />
    </div>
  )
}

export default SettingsPage
