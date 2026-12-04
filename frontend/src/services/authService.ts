import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signInWithPopup,
  signInWithPhoneNumber,
  GoogleAuthProvider,
  RecaptchaVerifier,
  sendPasswordResetEmail,
  sendEmailVerification,
  updateProfile,
  updateEmail,
  updatePassword,
  deleteUser,
  signOut,
  reauthenticateWithCredential,
  EmailAuthProvider,
  type User,
  type ConfirmationResult,
  type AuthError,
} from 'firebase/auth'
import { auth } from '@/lib/firebase'

// ─── Google Auth ──────────────────────────────────────────────────────────────

const googleProvider = new GoogleAuthProvider()
googleProvider.setCustomParameters({ prompt: 'select_account' })

export const signInWithGoogle = () => signInWithPopup(auth, googleProvider)

// ─── Email / Password ─────────────────────────────────────────────────────────

export const registerWithEmail = async (
  email: string,
  password: string,
  displayName: string,
) => {
  const credential = await createUserWithEmailAndPassword(auth, email, password)
  await updateProfile(credential.user, { displayName })
  await sendEmailVerification(credential.user)
  return credential
}

export const loginWithEmail = (email: string, password: string) =>
  signInWithEmailAndPassword(auth, email, password)

// ─── Password Management ──────────────────────────────────────────────────────

export const sendPasswordReset = (email: string) =>
  sendPasswordResetEmail(auth, email)

export const changePassword = async (
  user: User,
  currentPassword: string,
  newPassword: string,
) => {
  const credential = EmailAuthProvider.credential(user.email!, currentPassword)
  await reauthenticateWithCredential(user, credential)
  await updatePassword(user, newPassword)
}

// ─── Email Verification ───────────────────────────────────────────────────────

export const resendVerificationEmail = (user: User) =>
  sendEmailVerification(user)

// ─── Phone Auth ───────────────────────────────────────────────────────────────

let recaptchaVerifier: RecaptchaVerifier | null = null
let currentRecaptchaContainerId: string | null = null

const clearContainer = (containerId: string) => {
  const container = document.getElementById(containerId)
  if (container) {
    container.innerHTML = ''
  }
}

const clearStoredRecaptcha = () => {
  if (recaptchaVerifier) {
    recaptchaVerifier.clear()
    recaptchaVerifier = null
    currentRecaptchaContainerId = null
  }
}

export const setupInvisibleRecaptcha = async (
  containerId: string,
): Promise<RecaptchaVerifier> => {
  if (recaptchaVerifier && currentRecaptchaContainerId === containerId) {
    return recaptchaVerifier
  }

  if (recaptchaVerifier && currentRecaptchaContainerId !== containerId) {
    clearStoredRecaptcha()
    if (currentRecaptchaContainerId) {
      clearContainer(currentRecaptchaContainerId)
    }
  }

  clearContainer(containerId)

  recaptchaVerifier = new RecaptchaVerifier(auth, containerId, {
    size: 'invisible',
    callback: () => {
      // reCAPTCHA solved
    },
    'expired-callback': () => {
      clearStoredRecaptcha()
    },
  })
  currentRecaptchaContainerId = containerId

  await recaptchaVerifier.render()
  return recaptchaVerifier
}

export const sendPhoneOtp = async (
  phoneNumber: string,
  containerId: string,
): Promise<ConfirmationResult> => {
  const verifier = await setupInvisibleRecaptcha(containerId)
  return signInWithPhoneNumber(auth, phoneNumber, verifier)
}

export const clearRecaptcha = (containerId?: string) => {
  clearStoredRecaptcha()

  if (containerId) {
    clearContainer(containerId)
  }
}

// ─── Profile Management ───────────────────────────────────────────────────────

export const updateDisplayName = (user: User, displayName: string) =>
  updateProfile(user, { displayName })

export const updateUserEmail = async (
  user: User,
  currentPassword: string,
  newEmail: string,
) => {
  const credential = EmailAuthProvider.credential(user.email!, currentPassword)
  await reauthenticateWithCredential(user, credential)
  await updateEmail(user, newEmail)
  await sendEmailVerification(user)
}

export const deleteAccount = async (user: User, currentPassword: string) => {
  const credential = EmailAuthProvider.credential(user.email!, currentPassword)
  await reauthenticateWithCredential(user, credential)
  await deleteUser(user)
}

// ─── Session ──────────────────────────────────────────────────────────────────

export const logout = () => signOut(auth)

export const getIdToken = async (forceRefresh = false): Promise<string | null> => {
  const user = auth.currentUser
  if (!user) return null
  return user.getIdToken(forceRefresh)
}

// ─── Error Messages ───────────────────────────────────────────────────────────

export const getAuthErrorMessage = (error: AuthError): string => {
  const messages: Record<string, string> = {
    'auth/email-already-in-use': 'This email address is already in use.',
    'auth/invalid-email': 'Please enter a valid email address.',
    'auth/weak-password': 'Password must be at least 6 characters.',
    'auth/user-not-found': 'No account found with this email address.',
    'auth/wrong-password': 'Incorrect password. Please try again.',
    'auth/too-many-requests': 'Too many attempts. Please try again later.',
    'auth/network-request-failed': 'Network error. Please check your connection.',
    'auth/popup-closed-by-user': 'Sign-in popup was closed before completing.',
    'auth/cancelled-popup-request': 'Sign-in was cancelled.',
    'auth/account-exists-with-different-credential':
      'An account already exists with a different sign-in method.',
    'auth/invalid-phone-number': 'Please enter a valid phone number with country code.',
    'auth/invalid-verification-code': 'Invalid verification code. Please try again.',
    'auth/code-expired': 'Verification code has expired. Please request a new one.',
    'auth/requires-recent-login':
      'This action requires recent authentication. Please log in again.',
    'auth/user-disabled': 'This account has been disabled.',
    'auth/unauthorized-domain':
      'Domain unauthorized for Google OAuth. Please access MediTra AI via http://localhost:5173 or add this domain in Firebase Console > Authentication > Settings > Authorized Domains.',
  }
  return messages[error.code] ?? error.message ?? 'An unexpected error occurred.'
}
