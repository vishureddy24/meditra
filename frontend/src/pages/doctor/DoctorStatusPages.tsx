import { useAuth } from '@/hooks/useAuth'
import { Link } from 'react-router-dom'
import { AlertCircle, Clock, ShieldAlert, LogOut } from 'lucide-react'

export const DoctorPendingPage = () => {
  const { logout } = useAuth()

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B1220] px-4 text-center text-white">
      <div className="mb-6 rounded-full bg-teal-500/10 p-5 text-teal-400">
        <Clock size={48} />
      </div>
      <h1 className="mb-3 text-2xl font-bold md:text-3xl">Verification Pending</h1>
      <p className="mb-8 max-w-md text-white/60">
        Your application is currently being reviewed by our administrators. You will receive an email once your profile is verified.
      </p>
      <div className="flex gap-4">
        <button
          onClick={logout}
          className="flex items-center gap-2 rounded-xl bg-white/10 px-5 py-3 text-sm font-medium hover:bg-white/15 transition-colors"
        >
          <LogOut size={16} /> Sign Out
        </button>
      </div>
    </div>
  )
}

export const DoctorRejectedPage = () => {
  const { logout } = useAuth()

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B1220] px-4 text-center text-white">
      <div className="mb-6 rounded-full bg-red-500/10 p-5 text-red-400">
        <AlertCircle size={48} />
      </div>
      <h1 className="mb-3 text-2xl font-bold md:text-3xl">Application Rejected</h1>
      <p className="mb-8 max-w-md text-white/60">
        Unfortunately, your medical credentials could not be verified. If you believe this is an error, please contact support.
      </p>
      <button
        onClick={logout}
        className="flex items-center gap-2 rounded-xl bg-white/10 px-5 py-3 text-sm font-medium hover:bg-white/15 transition-colors"
      >
        <LogOut size={16} /> Sign Out
      </button>
    </div>
  )
}

export const DoctorSuspendedPage = () => {
  const { logout } = useAuth()

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B1220] px-4 text-center text-white">
      <div className="mb-6 rounded-full bg-yellow-500/10 p-5 text-yellow-400">
        <ShieldAlert size={48} />
      </div>
      <h1 className="mb-3 text-2xl font-bold md:text-3xl">Account Suspended</h1>
      <p className="mb-8 max-w-md text-white/60">
        Your doctor access has been temporarily suspended. Please contact the administrator for further details.
      </p>
      <button
        onClick={logout}
        className="flex items-center gap-2 rounded-xl bg-white/10 px-5 py-3 text-sm font-medium hover:bg-white/15 transition-colors"
      >
        <LogOut size={16} /> Sign Out
      </button>
    </div>
  )
}
