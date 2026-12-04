import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import LoadingScreen from '@/components/ui/LoadingScreen'

/**
 * Only accessible when NOT authenticated.
 * Redirects logged-in users to their role-appropriate dashboard.
 */
const PublicRoute = () => {
  const { user, loading, profileLoading, profileError, role, isEmailVerified } = useAuth()

  // Wait until auth and initial profile state are resolved
  if (loading || profileLoading) return <LoadingScreen />

  if (user) {
    // If profile fetch failed and role is unknown, do not blindly redirect to /dashboard
    // to avoid ping-pong loops between PublicRoute and RoleProtectedRoute.
    if (profileError && !role) {
      return <Outlet />
    }

    // If email exists but is not verified, send to verification page
    if (user.email && !isEmailVerified) {
      return <Navigate to="/verify-email" replace />
    }

    // Route based on authenticated role
    if (role === 'admin') {
      return <Navigate to="/admin/dashboard" replace />
    }
    if (role === 'doctor') {
      return <Navigate to="/doctor/dashboard" replace />
    }
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}

export default PublicRoute
