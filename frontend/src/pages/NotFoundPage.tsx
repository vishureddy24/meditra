import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Home, LayoutDashboard, ArrowLeft, Search, HelpCircle, ShieldAlert } from 'lucide-react'
import { Button } from '@/components/ui/button'
import Navbar from '@/components/layout/Navbar'
import Footer from '@/components/layout/Footer'
import { usePageMetadata } from '@/hooks/usePageMetadata'
import { BrandLogo } from '@/components/common/BrandLogo'

export const NotFoundPage: React.FC = () => {
  usePageMetadata('Page Not Found (404)', 'The requested clinical resource or page does not exist.')
  const navigate = useNavigate()

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground transition-colors duration-300">
      <Navbar />

      <main className="flex-1 flex items-center justify-center px-4 py-24 sm:py-32" id="main-content">
        <div className="mx-auto max-w-xl text-center">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.4 }}
          >
            {/* Visual Brand Mark */}
            <div className="mx-auto mb-6 flex justify-center">
              <BrandLogo variant="mark" size="hero" linkTo="/" />
            </div>

            <span className="text-sm font-bold uppercase tracking-widest text-primary">
              Error 404 • Resource Unindexed
            </span>

            <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl text-foreground">
              Clinical Page Not Found
            </h1>

            <p className="mt-4 text-base text-muted-foreground leading-relaxed">
              The clinical pathway, report snapshot, or page URL you requested is not currently indexed in this medical workspace. It may have been moved, renamed, or expired.
            </p>

            {/* Quick Action Navigation Buttons */}
            <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
              <Button
                variant="default"
                size="lg"
                onClick={() => navigate('/')}
                className="w-full sm:w-auto gap-2 bg-primary text-primary-foreground font-semibold"
              >
                <Home className="h-4 w-4" />
                Return to Home
              </Button>

              <Button
                variant="outline"
                size="lg"
                onClick={() => navigate('/dashboard')}
                className="w-full sm:w-auto gap-2 border-border text-foreground hover:bg-muted"
              >
                <LayoutDashboard className="h-4 w-4" />
                Open Dashboard
              </Button>
            </div>

            {/* Helpful Quick Links */}
            <div className="mt-12 rounded-2xl border border-border bg-card/60 p-5 text-left text-xs text-muted-foreground shadow-sm">
              <div className="font-semibold text-foreground mb-2 flex items-center gap-1.5">
                <HelpCircle className="h-3.5 w-3.5 text-primary" />
                Common Healthcare Destinations:
              </div>
              <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <li>
                  <Link to="/dashboard/upload" className="hover:text-primary transition-colors flex items-center gap-1">
                    → Upload New Medical Report
                  </Link>
                </li>
                <li>
                  <Link to="/dashboard/chat" className="hover:text-primary transition-colors flex items-center gap-1">
                    → AI Medication Interaction Chat
                  </Link>
                </li>
                <li>
                  <Link to="/dashboard/history" className="hover:text-primary transition-colors flex items-center gap-1">
                    → Longitudinal Lab History
                  </Link>
                </li>
                <li>
                  <Link to="/login" className="hover:text-primary transition-colors flex items-center gap-1">
                    → Sign In / Switch Account
                  </Link>
                </li>
              </ul>
            </div>
          </motion.div>
        </div>
      </main>

      <Footer />
    </div>
  )
}

export default NotFoundPage
