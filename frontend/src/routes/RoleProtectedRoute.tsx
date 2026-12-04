import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { AlertCircle } from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'
import LoadingScreen from '@/components/ui/LoadingScreen'
import { Button } from '@/components/ui/button'

interface RoleProtectedRouteProps {
  allowedRoles: string[]
}

const RoleProtectedRoute = ({ allowedRoles }: RoleProtectedRouteProps) => {
  const {
    user,
    role,
    loading,
    profileLoading,
    profileError,
    isEmailVerified,
    doctorStatus,
    logout,
    refreshUser,
  } = useAuth()
  const location = useLocation()

  // 1. Loading state: while auth or profile data is resolving, render loading
  if (loading || profileLoading) return <LoadingScreen />

  // 2. Unauthenticated: redirect to login
  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  // 3. Profile synchronization error:
  // Render an in-place diagnostic card with Retry & Sign Out.
  // Never redirect to prevent navigation loops when the profile is inaccessible.
  if (profileError || !role) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 p-6 text-white text-center">
        <div className="max-w-md w-full rounded-2xl border border-white/10 bg-white/5 p-8 space-y-4">
          <AlertCircle className="w-12 h-12 text-amber-400 mx-auto" />
          <h2 className="text-xl font-bold">Profile Synchronization Error</h2>
          <p className="text-sm text-white/60">
            You are signed in as {user.email || user.phoneNumber || 'User'}, but your profile could not be loaded from the server.
          </p>
          {profileError && (
            <p className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/20 rounded p-2 text-left font-mono break-all">
              {profileError}
            </p>
          )}
          <div className="flex gap-3 justify-center pt-2">
            <Button variant="outline" onClick={() => refreshUser()}>
              Retry
            </Button>
            <Button variant="destructive" onClick={() => logout()}>
              Sign Out
            </Button>
          </div>
        </div>
      </div>
    )
  }

  // 4. Role Authorization: redirect to the appropriate home if current role isn't allowed
  if (!allowedRoles.includes(role)) {
    if (role === 'admin') {
      if (location.pathname !== '/admin/dashboard') {
        return <Navigate to="/admin/dashboard" replace />
      }
    } else if (role === 'doctor') {
      const target = doctorStatus === 'verified' ? '/doctor/dashboard' : `/doctor/${doctorStatus || 'pending'}`
      if (location.pathname !== target) {
        return <Navigate to={target} replace />
      }
    } else if (role === 'patient') {
      if (!location.pathname.startsWith('/dashboard')) {
        return <Navigate to="/dashboard" replace />
      }
    } else if (location.pathname !== '/login') {
      return <Navigate to="/login" state={{ from: location }} replace />
    }
  }

  // 5. Mandatory verification routing for doctors
  if (role === 'doctor' && doctorStatus !== 'verified') {
    const doctorTarget = `/doctor/${doctorStatus || 'pending'}`
    if (location.pathname !== doctorTarget) {
      return <Navigate to={doctorTarget} replace />
    }
  }

  // 6. Email verification for patients
  if (role === 'patient' && user.email && !isEmailVerified && location.pathname !== '/verify-email') {
    return <Navigate to="/verify-email" state={{ from: location }} replace />
  }

  return <Outlet />
}

export default RoleProtectedRoute
