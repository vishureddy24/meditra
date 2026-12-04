import React, { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Shield, Check, X } from 'lucide-react'
import { Button } from '@/components/ui/button'

const COOKIE_STORAGE_KEY = 'meditra_cookie_consent_v1'

export const CookieConsentBanner: React.FC = () => {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    try {
      const consent = localStorage.getItem(COOKIE_STORAGE_KEY)
      if (!consent) {
        // Small delay so it animates in gracefully
        const timer = setTimeout(() => setVisible(true), 1200)
        return () => clearTimeout(timer)
      }
    } catch {
      // Ignore localStorage errors
    }
  }, [])

  const handleAcceptAll = () => {
    try {
      localStorage.setItem(COOKIE_STORAGE_KEY, JSON.stringify({ choice: 'all', timestamp: new Date().toISOString() }))
    } catch {}
    setVisible(false)
  }

  const handleEssentialOnly = () => {
    try {
      localStorage.setItem(COOKIE_STORAGE_KEY, JSON.stringify({ choice: 'essential', timestamp: new Date().toISOString() }))
    } catch {}
    setVisible(false)
  }

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          initial={{ opacity: 0, y: 40 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 40 }}
          transition={{ duration: 0.3, ease: 'easeOut' }}
          className="fixed bottom-0 inset-x-0 z-50 p-4 sm:p-6 pointer-events-none print:hidden"
        >
          <div className="mx-auto max-w-4xl rounded-2xl border border-border bg-card/95 backdrop-blur-xl p-4 sm:p-5 shadow-2xl pointer-events-auto text-card-foreground">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <Shield className="h-5 w-5" />
                </div>
                <div>
                  <h4 className="text-sm font-semibold text-foreground">
                    Healthcare Privacy & Local Storage Notice
                  </h4>
                  <p className="mt-1 text-xs text-muted-foreground leading-relaxed">
                    MediTra AI uses essential authentication tokens and privacy-preserving local storage to safeguard your medical analyses. We never monetize or sell personal health records.
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2.5 shrink-0 self-end sm:self-center">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleEssentialOnly}
                  className="text-xs border-border"
                >
                  Essential Only
                </Button>
                <Button
                  size="sm"
                  variant="default"
                  onClick={handleAcceptAll}
                  className="text-xs bg-primary hover:bg-primary/90 text-primary-foreground font-semibold"
                >
                  <Check className="mr-1.5 h-3.5 w-3.5" />
                  Accept All
                </Button>
              </div>
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export default CookieConsentBanner
