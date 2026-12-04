import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import type { ReactNode } from 'react'
import { BrandLogo } from '@/components/common/BrandLogo'

interface AuthLayoutProps {
  children: ReactNode
  /** Left-panel illustration / gradient content */
  leftPanel?: ReactNode
}

const AuthLayout = ({ children, leftPanel }: AuthLayoutProps) => {
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-300">
      <div className="flex min-h-screen">
        {/* ── Left decorative panel (hidden on mobile) ── */}
        <div className="relative hidden overflow-hidden lg:flex lg:w-1/2">
          {/* Deep gradient base */}
          <div className="absolute inset-0 bg-gradient-to-br from-[#0B1220] via-[#0c1a2e] to-[#091525]" />

          {/* Animated orbs */}
          <motion.div
            animate={{ scale: [1, 1.15, 1], opacity: [0.4, 0.6, 0.4] }}
            transition={{ duration: 8, repeat: Infinity, ease: 'easeInOut' }}
            className="absolute -left-32 -top-32 h-96 w-96 rounded-full bg-meditra-500/20 blur-3xl"
          />
          <motion.div
            animate={{ scale: [1, 1.2, 1], opacity: [0.3, 0.5, 0.3] }}
            transition={{ duration: 10, repeat: Infinity, ease: 'easeInOut', delay: 2 }}
            className="absolute -bottom-32 -right-16 h-80 w-80 rounded-full bg-cyan-400/15 blur-3xl"
          />
          <motion.div
            animate={{ y: [-10, 10, -10], opacity: [0.2, 0.35, 0.2] }}
            transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut', delay: 1 }}
            className="absolute left-1/2 top-1/2 h-64 w-64 -translate-x-1/2 -translate-y-1/2 rounded-full bg-violet-500/10 blur-3xl"
          />

          {/* Grid overlay */}
          <div
            className="absolute inset-0 opacity-[0.03]"
            style={{
              backgroundImage:
                'linear-gradient(rgba(255,255,255,0.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.5) 1px, transparent 1px)',
              backgroundSize: '40px 40px',
            }}
          />

          {/* Custom left panel content or default */}
          <div className="relative z-10 flex flex-1 flex-col items-center justify-center p-12">
            {leftPanel ?? <DefaultLeftContent />}
          </div>
        </div>

        {/* ── Right form panel ── */}
        <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-4 py-12 sm:px-8 lg:px-12">
          {/* Mobile logo */}
          <div className="mb-8 flex lg:hidden">
            <BrandLogo variant="horizontal" size="md" showTagline={true} linkTo="/" />
          </div>

          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
            className="w-full max-w-md"
          >
            {children}
          </motion.div>
        </div>
      </div>
    </div>
  )
}

const DefaultLeftContent = () => (
  <div className="text-center flex flex-col items-center">
    {/* Official Illustrated Logo */}
    <div className="mb-8 flex justify-center">
      <BrandLogo variant="full" size="hero" forceTheme="dark" linkTo="/" className="drop-shadow-xl" />
    </div>

    <h2 className="mb-4 text-3xl font-bold leading-snug text-white">
      Your health data,{' '}
      <span className="bg-gradient-to-r from-meditra-400 to-cyan-400 bg-clip-text text-transparent">
        intelligently understood.
      </span>
    </h2>
    <p className="mb-12 text-base leading-relaxed text-white/50">
      Upload reports. Get insights. Take control of your health journey with AI.
    </p>

    {/* Stats */}
    <div className="grid grid-cols-3 gap-6">
      {[
        { value: '50K+', label: 'Patients' },
        { value: '1M+', label: 'Reports analyzed' },
        { value: '99.9%', label: 'Uptime' },
      ].map((stat) => (
        <div key={stat.label} className="rounded-2xl border border-white/10 bg-white/5 p-4">
          <div className="text-2xl font-bold text-white">{stat.value}</div>
          <div className="mt-1 text-xs text-white/40">{stat.label}</div>
        </div>
      ))}
    </div>
  </div>
)

export default AuthLayout
