import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import LoadingScreen from '@/components/ui/LoadingScreen'

/**
 * Requires authenticated user.
 * Requires email to be verified before accessing the dashboard.
 */
const ProtectedRoute = () => {
  const { user, loading, isEmailVerified } = useAuth()
  const location = useLocation()

  if (loading) return <LoadingScreen />

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  // Phone-auth users do not have an email, skip verification check
  if (user.email && !isEmailVerified && location.pathname !== '/verify-email') {
    return <Navigate to="/verify-email" state={{ from: location }} replace />
  }

  return <Outlet />
}

export default ProtectedRoute
