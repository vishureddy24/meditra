import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  HelpCircle,
  Phone,
  Mail,
  Bot,
  AlertTriangle,
  X,
  Clock,
  ShieldCheck
} from 'lucide-react'
import { Link } from 'react-router-dom'

export const FloatingContactButton: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <>
      {/* Floating Action Pill */}
      <div className="fixed bottom-6 right-6 z-40">
        <button
          onClick={() => setIsOpen((prev) => !prev)}
          className="flex h-12 items-center gap-2 rounded-full border border-primary/30 bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground shadow-xl shadow-primary/25 hover:opacity-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 transition-transform active:scale-95"
          aria-label="Clinical Support and Contact"
          aria-expanded={isOpen}
        >
          {isOpen ? (
            <X className="h-5 w-5" />
          ) : (
            <HelpCircle className="h-5 w-5" />
          )}
          <span className="hidden sm:inline">Clinical Help</span>
        </button>
      </div>

      {/* Popover Card */}
      <AnimatePresence>
        {isOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsOpen(false)}
              className="fixed inset-0 z-40 bg-black/40 backdrop-blur-xs sm:bg-transparent"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.92, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.92, y: 20 }}
              transition={{ duration: 0.2, ease: 'easeOut' }}
              className="fixed bottom-20 right-6 z-50 w-[calc(100vw-3rem)] sm:w-96 rounded-3xl border border-border bg-card p-5 shadow-2xl text-card-foreground"
              role="dialog"
              aria-modal="true"
              aria-label="Clinical Support Options"
            >
              <div className="flex items-start justify-between border-b border-border pb-3">
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-foreground">Clinical Support Desk</h3>
                    <p className="text-xs text-muted-foreground flex items-center gap-1">
                      <Clock className="h-3 w-3" /> Mon–Sun 24/7 Triaged Response
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setIsOpen(false)}
                  className="rounded-lg p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                  aria-label="Close support dialog"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* Emergency Banner */}
              <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-rose-500/20 bg-rose-500/10 p-3 text-xs text-rose-700 dark:text-rose-300">
                <AlertTriangle className="h-4 w-4 shrink-0 text-rose-500 mt-0.5" />
                <span>
                  <strong>Medical Notice:</strong> For immediate, life-threatening symptoms, dial <strong>911 / 112</strong> or your local emergency department immediately.
                </span>
              </div>

              {/* Contact Options List */}
              <div className="mt-4 space-y-2.5">
                <a
                  href="tel:+18005550199"
                  className="flex items-center gap-3 rounded-2xl border border-border bg-muted/30 p-3 text-sm hover:bg-muted transition-colors group"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sky-500/10 text-sky-600 dark:text-sky-400">
                    <Phone className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-foreground group-hover:text-primary transition-colors">
                      +1 (800) 555-0199
                    </div>
                    <div className="text-xs text-muted-foreground">Toll-free clinical phone line</div>
                  </div>
                </a>

                <a
                  href="mailto:clinical@meditra.ai"
                  className="flex items-center gap-3 rounded-2xl border border-border bg-muted/30 p-3 text-sm hover:bg-muted transition-colors group"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                    <Mail className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-foreground group-hover:text-primary transition-colors">
                      clinical@meditra.ai
                    </div>
                    <div className="text-xs text-muted-foreground">Direct clinician query inbox</div>
                  </div>
                </a>

                <Link
                  to="/dashboard/chat"
                  onClick={() => setIsOpen(false)}
                  className="flex items-center gap-3 rounded-2xl border border-primary/20 bg-primary/5 p-3 text-sm hover:bg-primary/10 transition-colors group"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/20 text-primary">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-primary">Launch AI Clinical Assistant</div>
                    <div className="text-xs text-muted-foreground">Instant evidence-first interaction check</div>
                  </div>
                </Link>
              </div>

              <div className="mt-3 text-center text-[11px] text-muted-foreground">
                All inquiries handled under HIPAA-inspired privacy protocols.
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  )
}

export default FloatingContactButton
