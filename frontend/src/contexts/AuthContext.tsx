import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  type ReactNode,
} from 'react'
import { onAuthStateChanged, type User } from 'firebase/auth'
import { auth } from '@/lib/firebase'
import * as authService from '@/services/authService'
import type { AuthContextValue } from '@/types/auth'
import { apiClient } from '@/services/apiClient'

const AuthContext = createContext<AuthContextValue | null>(null)

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [profileLoading, setProfileLoading] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [role, setRole] = useState<string | null>(null)
  const [username, setUsername] = useState<string | null>(null)
  const [publicProfileId, setPublicProfileId] = useState<string | null>(null)
  const [patientSlug, setPatientSlug] = useState<string | null>(null)
  const [doctorStatus, setDoctorStatus] = useState<string | null>(null)
  const [emailVerified, setEmailVerified] = useState(false)

  const fetchProfile = useCallback(async () => {
    setProfileLoading(true)
    setProfileError(null)
    try {
      const response = await apiClient.get('/auth/me')
      const data = response.data
      setRole(data.role)
      setUsername(data.username)
      setPublicProfileId(data.public_profile_id)
      setPatientSlug(data.patient_slug || null)
      setDoctorStatus(data.status)
      setProfileError(null)
      return data
    } catch (err: any) {
      console.error('Error fetching user profile:', err)
      const message =
        err?.response?.data?.detail ||
        err?.message ||
        'Failed to connect to profile service. Please verify your connection.'
      setProfileError(message)
      setRole(null)
      setUsername(null)
      setPublicProfileId(null)
      setPatientSlug(null)
      setDoctorStatus(null)
      throw err
    } finally {
      setProfileLoading(false)
    }
  }, [])

  // Fetch role and details from backend
  const refreshUser = useCallback(async () => {
    if (user && user.uid === 'admin') {
      try {
        const response = await apiClient.get('/admin/doctors/pending')
        if (response.status === 200) {
          setRole('admin')
          setUsername('admin')
          setPublicProfileId('admin')
          setDoctorStatus('active')
          setProfileError(null)
        }
      } catch (err) {
        setUser(null)
        setRole(null)
      }
      return
    }

    const firebaseUser = auth.currentUser
    if (firebaseUser) {
      try {
        await firebaseUser.reload()
        const verifiedNow = Boolean(firebaseUser.emailVerified)
        setEmailVerified(verifiedNow)
        if (verifiedNow) {
          await firebaseUser.getIdToken(true)
        }
        setUser(firebaseUser)
        await fetchProfile()
      } catch {
        // profileError is set inside fetchProfile
      }
    } else {
      setEmailVerified(false)
      setRole(null)
      setUsername(null)
      setPublicProfileId(null)
      setDoctorStatus(null)
      setProfileError(null)
    }
  }, [user, fetchProfile])

  // Sync role and details on auth change
  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
      setLoading(true)
      if (firebaseUser) {
        try {
          await firebaseUser.reload()
        } catch {
          // Proceed with cached auth user if offline
        }
        const verifiedNow = Boolean(firebaseUser.emailVerified)
        setEmailVerified(verifiedNow)
        setUser(firebaseUser)
        if (verifiedNow) {
          try {
            await firebaseUser.getIdToken(true)
          } catch {
            // Non-fatal
          }
        }
        try {
          await fetchProfile()
        } catch {
          // Handled inside fetchProfile
        }
      } else {
        setUser(null)
        setEmailVerified(false)
        // If there's an admin token in cookie, check if we can restore session
        const sessionActive = document.cookie.includes('admin_session')
        if (sessionActive) {
          try {
            setUser({
              uid: 'admin',
              email: 'Vishureddy2401@gmail.com',
              displayName: 'MediTra Admin',
              emailVerified: true,
            } as any)
            setEmailVerified(true)
            setRole('admin')
            setUsername('admin')
            setPublicProfileId('admin')
            setDoctorStatus('active')
            setProfileError(null)
          } catch (err) {
            console.error('Admin session restore failed:', err)
          }
        } else {
          setRole(null)
          setUsername(null)
          setPublicProfileId(null)
          setDoctorStatus(null)
          setProfileError(null)
        }
      }
      setLoading(false)
    })
    return unsubscribe
  }, [fetchProfile])

  const signInWithGoogle = useCallback(async () => {
    const cred = await authService.signInWithGoogle()
    setEmailVerified(Boolean(cred.user.emailVerified))
  }, [])

  const signInWithEmail = useCallback(
    async (email: string, password: string) => {
      const cred = await authService.loginWithEmail(email, password)
      try {
        await cred.user.reload()
        const verifiedNow = Boolean(cred.user.emailVerified)
        setEmailVerified(verifiedNow)
        if (verifiedNow) {
          await cred.user.getIdToken(true)
        }
        setUser(cred.user)
        await fetchProfile()
      } catch {
        // Fallback to onAuthStateChanged listener
      }
    },
    [fetchProfile],
  )

  const signUpWithEmail = useCallback(
    async (email: string, password: string, displayName: string) => {
      await authService.registerWithEmail(email, password, displayName)
    },
    [],
  )

  const verifyAdminOtp = useCallback(async (email: string, otp: string) => {
    const response = await apiClient.post('/admin/verify-otp', { email, otp })
    const data = response.data
    setUser({
      uid: 'admin',
      email: data.user.email,
      displayName: 'MediTra Admin',
      emailVerified: true,
      phoneNumber: null,
      photoURL: null,
    } as any)
    setRole('admin')
    setUsername('admin')
    setPublicProfileId('admin')
    setDoctorStatus('active')
    return data
  }, [])

  const sendPhoneOtp = useCallback(
    (phoneNumber: string, containerId: string) =>
      authService.sendPhoneOtp(phoneNumber, containerId),
    [],
  )

  const sendPasswordReset = useCallback(async (email: string) => {
    await authService.sendPasswordReset(email)
  }, [])

  const resendVerificationEmail = useCallback(async () => {
    if (!user) throw new Error('No authenticated user.')
    await authService.resendVerificationEmail(user)
  }, [user])

  const updateDisplayName = useCallback(
    async (name: string) => {
      if (!user) throw new Error('No authenticated user.')
      await authService.updateDisplayName(user, name)
      setUser({ ...user, displayName: name } as User)
    },
    [user],
  )

  const updateUserEmail = useCallback(
    async (currentPassword: string, newEmail: string) => {
      if (!user) throw new Error('No authenticated user.')
      await authService.updateUserEmail(user, currentPassword, newEmail)
    },
    [user],
  )

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string) => {
      if (!user) throw new Error('No authenticated user.')
      await authService.changePassword(user, currentPassword, newPassword)
    },
    [user],
  )

  const deleteAccount = useCallback(
    async (currentPassword: string) => {
      if (!user) throw new Error('No authenticated user.')
      await authService.deleteAccount(user, currentPassword)
    },
    [user],
  )

  const logout = useCallback(async () => {
    try {
      if (role === 'admin' || document.cookie.includes('admin_session')) {
        await apiClient.post('/admin/logout')
      }
    } catch (err) {
      console.error('Error during admin logout:', err)
    }
    authService.clearRecaptcha()
    await authService.logout()
    setUser(null)
    setEmailVerified(false)
    setRole(null)
    setUsername(null)
    setPublicProfileId(null)
    setDoctorStatus(null)
    setProfileError(null)
    setProfileLoading(false)
  }, [role])

  const getIdToken = useCallback(
    (forceRefresh = false) => authService.getIdToken(forceRefresh),
    [],
  )

  const value: AuthContextValue = {
    user,
    loading,
    profileLoading,
    profileError,
    isEmailVerified: emailVerified || Boolean(user?.emailVerified),
    role,
    isAdmin: role === 'admin',
    isPatient: role === 'patient',
    isDoctor: role === 'doctor',
    doctorStatus,
    username,
    publicProfileId,
    patientSlug,
    signInWithGoogle,
    signInWithEmail,
    signUpWithEmail,
    verifyAdminOtp,
    sendPhoneOtp,
    sendPasswordReset,
    resendVerificationEmail,
    updateDisplayName,
    updateUserEmail,
    changePassword,
    deleteAccount,
    logout,
    getIdToken,
    refreshUser,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuthContext = (): AuthContextValue => {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuthContext must be used inside <AuthProvider>')
  }
  return ctx
}

export default AuthContext
