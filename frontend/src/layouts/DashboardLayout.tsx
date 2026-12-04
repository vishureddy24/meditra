import { useState, useEffect } from 'react'
import { NavLink, Outlet, useNavigate, Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard,
  Upload,
  FileText,
  User,
  Settings,
  Bell,
  Search,
  LogOut,
  Menu,
  X,
  ChevronDown,
  Bot,
  Sun,
  Moon,
  Shield,
  ShoppingBag,
} from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'
import { useToast } from '@/hooks/useToast'
import { useTheme } from '@/hooks/useTheme'
import { getInitials } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import GlobalSearchModal from '@/components/common/GlobalSearchModal'
import ConfirmationModal from '@/components/common/ConfirmationModal'
import { BrandLogo } from '@/components/common/BrandLogo'

// ─── Nav items ────────────────────────────────────────────────────────────────

const navItems = [
  { label: 'Home', href: '/dashboard', icon: LayoutDashboard, end: true },
  { label: 'Upload Report', href: '/dashboard/upload', icon: Upload },
  { label: 'History & Labs', href: '/dashboard/history', icon: FileText },
  { label: 'Pharmacy Store', href: '/dashboard/pharmacy', icon: ShoppingBag },
  { label: 'AI Clinical Assistant', href: '/dashboard/chat', icon: Bot },
  { label: 'Patient Profile', href: '/dashboard/profile', icon: User },
  { label: 'Settings & Security', href: '/dashboard/settings', icon: Settings },
]

// ─── Sidebar ──────────────────────────────────────────────────────────────────

interface SidebarProps {
  open: boolean
  onClose: () => void
  onOpenLogout: () => void
}

const Sidebar = ({ open, onClose, onOpenLogout }: SidebarProps) => {
  const { user } = useAuth()

  const sidebarContent = (
    <div className="flex h-full flex-col bg-card text-card-foreground">
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 border-b border-border px-6">
        <div onClick={onClose}>
          <BrandLogo variant="horizontal" size="md" showTagline={true} linkTo="/" />
        </div>
        {/* Mobile close */}
        <button
          onClick={onClose}
          className="ml-auto rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground lg:hidden"
          aria-label="Close menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto px-3 py-4" role="navigation" aria-label="Dashboard Sidebar">
        <div className="mb-2 px-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          Clinical Workspace
        </div>
        <ul className="space-y-1">
          {navItems.map((item) => (
            <li key={item.href}>
              <NavLink
                to={item.href}
                end={item.end}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
                    isActive
                      ? 'bg-primary/10 text-primary font-semibold shadow-xs'
                      : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <item.icon
                      className={`h-4.5 w-4.5 ${isActive ? 'text-primary' : 'text-muted-foreground'}`}
                      size={18}
                    />
                    <span>{item.label}</span>
                    {isActive && (
                      <motion.div
                        layoutId="activeNavIndicator"
                        className="ml-auto h-1.5 w-1.5 rounded-full bg-primary"
                      />
                    )}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* User section with Confirmation Modal Trigger */}
      <div className="border-t border-border p-4">
        <div className="flex items-center gap-3 rounded-xl p-2 bg-muted/30 border border-border/50">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-meditra-500 to-cyan-400 text-sm font-bold text-white shadow-xs">
            {getInitials(user?.displayName)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-foreground">
              {user?.displayName ?? 'Patient'}
            </p>
            <p className="truncate text-xs text-muted-foreground">
              {user?.email ?? user?.phoneNumber ?? ''}
            </p>
          </div>
          <button
            onClick={onOpenLogout}
            className="shrink-0 rounded-lg p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive transition-colors"
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden h-screen w-64 shrink-0 border-r border-border bg-card lg:flex lg:flex-col">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      <AnimatePresence>
        {open && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
              onClick={onClose}
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ duration: 0.25, ease: 'easeOut' }}
              className="fixed inset-y-0 left-0 z-50 w-64 border-r border-border bg-card lg:hidden shadow-2xl"
            >
              {sidebarContent}
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  )
}

// ─── Top Navbar ───────────────────────────────────────────────────────────────

interface TopNavbarProps {
  onMenuClick: () => void
  onOpenSearch: () => void
  onOpenLogout: () => void
}

const TopNavbar = ({ onMenuClick, onOpenSearch, onOpenLogout }: TopNavbarProps) => {
  const { user } = useAuth()
  const { theme, toggleTheme, isDark } = useTheme()
  const navigate = useNavigate()
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)

  return (
    <header className="flex h-16 shrink-0 items-center gap-4 border-b border-border bg-background/80 px-4 backdrop-blur-xl sm:px-6 z-20">
      {/* Mobile hamburger */}
      <button
        onClick={onMenuClick}
        className="rounded-lg p-2 text-muted-foreground hover:bg-muted hover:text-foreground transition-colors lg:hidden"
        aria-label="Open menu"
      >
        <Menu className="h-5 w-5" />
      </button>

      {/* Global Search Bar (Click opens Search Modal or press Cmd+K) */}
      <div className="flex flex-1 items-center">
        <button
          onClick={onOpenSearch}
          className="relative hidden max-w-sm flex-1 items-center gap-2 rounded-xl border border-border bg-muted/40 px-3 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground transition-all sm:flex"
        >
          <Search className="h-4 w-4 text-muted-foreground" />
          <span className="truncate">Search reports, medications, interactions...</span>
          <kbd className="ml-auto rounded bg-card px-1.5 py-0.5 text-[10px] font-mono border border-border">
            ⌘K
          </kbd>
        </button>
      </div>

      {/* Right actions */}
      <div className="flex items-center gap-2">
        {/* Mobile Search Button */}
        <button
          onClick={onOpenSearch}
          className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-muted/40 text-muted-foreground hover:text-foreground sm:hidden"
          aria-label="Search"
        >
          <Search className="h-4 w-4" />
        </button>

        {/* Theme Toggle */}
        <button
          onClick={toggleTheme}
          className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-muted/40 text-foreground hover:bg-muted transition-colors"
          aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
          title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          {isDark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-sky-600" />}
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            onClick={() => setNotifOpen((v) => !v)}
            className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-muted/40 text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
            aria-label="Notifications"
          >
            <Bell className="h-4.5 w-4.5" size={18} />
            <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary ring-2 ring-background" />
          </button>
          <AnimatePresence>
            {notifOpen && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 top-12 z-50 w-80 rounded-2xl border border-border bg-card p-4 shadow-2xl text-card-foreground"
              >
                <div className="flex items-center justify-between mb-3 border-b border-border pb-2">
                  <p className="text-xs font-bold uppercase tracking-widest text-muted-foreground">
                    Notifications
                  </p>
                  <span className="text-[10px] bg-primary/10 text-primary px-2 py-0.5 rounded-full font-semibold">
                    1 New
                  </span>
                </div>
                <div className="flex flex-col gap-2">
                  <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-3 text-xs text-emerald-800 dark:text-emerald-300">
                    <p className="font-semibold">Safety Engine Active</p>
                    <p className="mt-0.5 text-muted-foreground">Longitudinal medication sync is up-to-date and verified.</p>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Avatar dropdown */}
        <div className="relative">
          <button
            onClick={() => setDropdownOpen((v) => !v)}
            className="flex items-center gap-2 rounded-xl border border-border bg-muted/40 p-1.5 pl-2 pr-3 text-sm text-foreground hover:bg-muted transition-colors"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-meditra-500 to-cyan-400 text-xs font-bold text-white shadow-2xs">
              {getInitials(user?.displayName)}
            </div>
            <span className="hidden max-w-[100px] truncate sm:block font-medium">
              {user?.displayName?.split(' ')[0] ?? 'Patient'}
            </span>
            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
          </button>

          <AnimatePresence>
            {dropdownOpen && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 top-12 z-50 w-52 rounded-2xl border border-border bg-card py-1 shadow-2xl text-card-foreground"
              >
                <div className="border-b border-border px-4 py-3">
                  <p className="truncate text-sm font-semibold text-foreground">
                    {user?.displayName ?? 'Patient'}
                  </p>
                  <p className="truncate text-xs text-muted-foreground">
                    {user?.email ?? user?.phoneNumber}
                  </p>
                </div>
                {[
                  { label: 'Profile', icon: User, href: '/dashboard/profile' },
                  { label: 'Settings', icon: Settings, href: '/dashboard/settings' },
                ].map((item) => (
                  <button
                    key={item.label}
                    onClick={() => { navigate(item.href); setDropdownOpen(false) }}
                    className="flex w-full items-center gap-3 px-4 py-2.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </button>
                ))}
                <div className="border-t border-border pt-1">
                  <button
                    onClick={() => { setDropdownOpen(false); onOpenLogout() }}
                    className="flex w-full items-center gap-3 px-4 py-2.5 text-sm text-destructive hover:bg-destructive/10 transition-colors"
                  >
                    <LogOut className="h-4 w-4" />
                    Sign out
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* Click-away overlay for dropdowns */}
      {(dropdownOpen || notifOpen) && (
        <div
          className="fixed inset-0 z-40"
          onClick={() => { setDropdownOpen(false); setNotifOpen(false) }}
        />
      )}
    </header>
  )
}

// ─── DashboardLayout ──────────────────────────────────────────────────────────

export const DashboardLayout = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [logoutModalOpen, setLogoutModalOpen] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)

  const { logout } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()

  // Listen for global Cmd/Ctrl + K in dashboard
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setSearchOpen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  const handleConfirmLogout = async () => {
    try {
      setLoggingOut(true)
      await logout()
      setLogoutModalOpen(false)
      navigate('/', { replace: true })
    } catch {
      toast({ variant: 'destructive', title: 'Sign out failed', description: 'Please try again.' })
    } finally {
      setLoggingOut(false)
    }
  }

  return (
    <div className="flex h-screen overflow-hidden bg-background text-foreground transition-colors duration-300">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onOpenLogout={() => setLogoutModalOpen(true)}
      />

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopNavbar
          onMenuClick={() => setSidebarOpen(true)}
          onOpenSearch={() => setSearchOpen(true)}
          onOpenLogout={() => setLogoutModalOpen(true)}
        />
        <main className="flex-1 overflow-y-auto" id="main-content">
          <Outlet />
        </main>
      </div>

      {/* Global Search Dialog Modal */}
      <GlobalSearchModal isOpen={searchOpen} onClose={() => setSearchOpen(false)} />

      {/* Logout Confirmation Dialog Modal */}
      <ConfirmationModal
        isOpen={logoutModalOpen}
        title="Sign Out of MediTra AI"
        description="Are you sure you want to end your current clinical session? Your active report analyses and reconciliation snapshots are safely preserved."
        confirmText="Sign Out"
        cancelText="Stay Signed In"
        variant="danger"
        loading={loggingOut}
        onConfirm={handleConfirmLogout}
        onCancel={() => setLogoutModalOpen(false)}
      />
    </div>
  )
}

export default DashboardLayout
