import { Routes, Route, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'

// Route guards
import ProtectedRoute from '@/routes/ProtectedRoute'
import PublicRoute from '@/routes/PublicRoute'
import RoleProtectedRoute from '@/routes/RoleProtectedRoute'

// Layout & Global Floating Controls
import BackgroundVideo from '@/components/layout/BackgroundVideo'
import BackToTopButton from '@/components/common/BackToTopButton'
import FloatingContactButton from '@/components/common/FloatingContactButton'
import CookieConsentBanner from '@/components/common/CookieConsentBanner'
import { usePageMetadata } from '@/hooks/usePageMetadata'

// Public pages
import LandingPage from '@/pages/LandingPage'
import LoginPage from '@/pages/LoginPage'
import SignupPage from '@/pages/SignupPage'
import ForgotPasswordPage from '@/pages/ForgotPasswordPage'
import EmailVerificationPage from '@/pages/EmailVerificationPage'
import PhoneAuthPage from '@/pages/PhoneAuthPage'
import NotFoundPage from '@/pages/NotFoundPage'

// Dashboard layout + sub-pages
import DashboardLayout from '@/layouts/DashboardLayout'
import DashboardHome from '@/pages/dashboard/DashboardHome'
import UploadReport from '@/pages/dashboard/UploadReport'
import ReportHistory from '@/pages/dashboard/ReportHistory'
import ProfilePage from '@/pages/dashboard/ProfilePage'
import SettingsPage from '@/pages/dashboard/SettingsPage'
import ChatPage from '@/pages/dashboard/ChatPage'
import PharmacyStorePage from '@/pages/dashboard/PharmacyStorePage'

// Admin / Doctor Pages
import AdminLoginPage from '@/pages/admin/AdminLoginPage'
import AdminDashboard from '@/pages/admin/AdminDashboard'
import DoctorLoginPage from '@/pages/doctor/DoctorLoginPage'
import DoctorRegisterPage from '@/pages/doctor/DoctorRegisterPage'
import DoctorDashboard from '@/pages/doctor/DoctorDashboard'
import DoctorPatientProfile from '@/pages/doctor/DoctorPatientProfile'
import HospitalPatientRecordPage from '@/pages/hospital/HospitalPatientRecordPage'
import {
  DoctorPendingPage,
  DoctorRejectedPage,
  DoctorSuspendedPage
} from '@/pages/doctor/DoctorStatusPages'

// Page transition wrapper
const PageTransition = ({ children }: { children: React.ReactNode }) => (
  <motion.div
    initial={{ opacity: 0, y: 8 }}
    animate={{ opacity: 1, y: 0 }}
    exit={{ opacity: 0, y: -8 }}
    transition={{ duration: 0.25, ease: 'easeInOut' }}
  >
    {children}
  </motion.div>
)

const App = () => {
  const location = useLocation()
  usePageMetadata()

  return (
    <>
      {/* ── Accessibility: Skip to Content Link ── */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-[100] focus:px-4 focus:py-2.5 focus:bg-primary focus:text-primary-foreground focus:rounded-xl focus:shadow-2xl focus:font-semibold focus:outline-none focus:ring-2 focus:ring-primary-foreground"
      >
        Skip to main content
      </a>

      <BackgroundVideo />

      <div className="relative z-10 min-h-screen">
        <AnimatePresence mode="wait">
          <Routes location={location} key={location.pathname}>
            {/* ── Landing ── */}
            <Route
              path="/"
              element={
                <PageTransition>
                  <LandingPage />
                </PageTransition>
              }
            />

            {/* ── Public-only auth routes (redirect to /dashboard if logged in) ── */}
            <Route element={<PublicRoute />}>
              <Route
                path="/login"
                element={
                  <PageTransition>
                    <LoginPage />
                  </PageTransition>
                }
              />
              <Route
                path="/signup"
                element={
                  <PageTransition>
                    <SignupPage />
                  </PageTransition>
                }
              />
              <Route
                path="/forgot-password"
                element={
                  <PageTransition>
                    <ForgotPasswordPage />
                  </PageTransition>
                }
              />
              <Route
                path="/phone-auth"
                element={
                  <PageTransition>
                    <PhoneAuthPage />
                  </PageTransition>
                }
              />
              {/* Admin Login */}
              <Route
                path="/admin/login"
                element={
                  <PageTransition>
                    <AdminLoginPage />
                  </PageTransition>
                }
              />
              {/* Doctor Login */}
              <Route
                path="/doctor/login"
                element={
                  <PageTransition>
                    <DoctorLoginPage />
                  </PageTransition>
                }
              />
            </Route>

            {/* ── Email verification — requires auth, email unverified ── */}
            <Route
              path="/verify-email"
              element={
                <PageTransition>
                  <EmailVerificationPage />
                </PageTransition>
              }
            />

            {/* ── Protected doctor status routes — requires general auth ── */}
            <Route element={<ProtectedRoute />}>
              <Route
                path="/doctor/register"
                element={
                  <PageTransition>
                    <DoctorRegisterPage />
                  </PageTransition>
                }
              />
              <Route
                path="/doctor/pending"
                element={
                  <PageTransition>
                    <DoctorPendingPage />
                  </PageTransition>
                }
              />
              <Route
                path="/doctor/rejected"
                element={
                  <PageTransition>
                    <DoctorRejectedPage />
                  </PageTransition>
                }
              />
              <Route
                path="/doctor/suspended"
                element={
                  <PageTransition>
                    <DoctorSuspendedPage />
                  </PageTransition>
                }
              />
            </Route>

            {/* ── Protected patient dashboard routes ── */}
            <Route element={<ProtectedRoute />}>
              <Route element={<RoleProtectedRoute allowedRoles={["patient"]} />}>
                <Route path="/dashboard" element={<DashboardLayout />}>
                  <Route index element={<DashboardHome />} />
                  <Route path="upload" element={<UploadReport />} />
                  <Route path="history" element={<ReportHistory />} />
                  <Route path="pharmacy" element={<PharmacyStorePage />} />
                  <Route path="chat" element={<ChatPage />} />
                  <Route path="profile" element={<ProfilePage />} />
                  <Route path="settings" element={<SettingsPage />} />
                </Route>
              </Route>
            </Route>

            {/* ── Protected admin routes ── */}
            <Route element={<RoleProtectedRoute allowedRoles={["admin"]} />}>
              <Route
                path="/admin/dashboard"
                element={
                  <PageTransition>
                    <AdminDashboard />
                  </PageTransition>
                }
              />
            </Route>

            {/* ── Protected doctor dashboard and clinical profile routes ── */}
            <Route element={<RoleProtectedRoute allowedRoles={["doctor"]} />}>
              <Route
                path="/doctor/dashboard"
                element={
                  <PageTransition>
                    <DoctorDashboard />
                  </PageTransition>
                }
              />
              <Route
                path="/doctor/patient/:username"
                element={
                  <PageTransition>
                    <DoctorPatientProfile />
                  </PageTransition>
                }
              />
            </Route>

            {/* ── LinkedIn-style Restricted Hospital Patient Profile (/p/:patientSlug) ── */}
            <Route
              path="/p/:patientSlug"
              element={
                <PageTransition>
                  <HospitalPatientRecordPage />
                </PageTransition>
              }
            />

            {/* ── 404 Catch-All ── */}
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </AnimatePresence>
      </div>

      {/* Global Accessibility & User Control Widgets */}
      <BackToTopButton />
      <FloatingContactButton />
      <CookieConsentBanner />
    </>
  )
}

export default App
