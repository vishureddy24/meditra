import type { User } from 'firebase/auth'

export interface AuthContextValue {
  user: User | null
  loading: boolean
  profileLoading: boolean
  profileError: string | null
  isEmailVerified: boolean
  role: string | null
  isAdmin: boolean
  isPatient: boolean
  isDoctor: boolean
  doctorStatus: string | null
  username: string | null
  publicProfileId: string | null
  patientSlug: string | null
  signInWithGoogle: () => Promise<void>
  signInWithEmail: (email: string, password: string) => Promise<void>
  signUpWithEmail: (
    email: string,
    password: string,
    displayName: string,
  ) => Promise<void>
  verifyAdminOtp: (email: string, otp: string) => Promise<any>
  sendPhoneOtp: (phoneNumber: string, containerId: string) => Promise<import('firebase/auth').ConfirmationResult>
  sendPasswordReset: (email: string) => Promise<void>
  resendVerificationEmail: () => Promise<void>
  updateDisplayName: (name: string) => Promise<void>
  updateUserEmail: (currentPassword: string, newEmail: string) => Promise<void>
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  deleteAccount: (currentPassword: string) => Promise<void>
  logout: () => Promise<void>
  getIdToken: (forceRefresh?: boolean) => Promise<string | null>
  refreshUser: () => Promise<void>
}

export interface UserProfile {
  uid: string
  email: string | null
  displayName: string | null
  photoURL: string | null
  phoneNumber: string | null
  emailVerified: boolean
  role: string
  username: string | null
  public_profile_id: string | null
  status: string
  createdAt: string
}
