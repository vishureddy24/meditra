import React from 'react'
import { Link } from 'react-router-dom'
import { Phone, Mail, Shield, Heart, Sparkles, ExternalLink } from 'lucide-react'
import { BrandLogo } from '@/components/common/BrandLogo'

export const Footer: React.FC = () => {
  const currentYear = new Date().getFullYear()

  const handleScrollTo = (id: string) => {
    const el = document.querySelector(id)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' })
    }
  }

  return (
    <footer className="border-t border-border bg-card/60 backdrop-blur-md text-card-foreground print:hidden">
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-10 md:grid-cols-5">
          {/* Brand & Mission (2 cols) */}
          <div className="md:col-span-2">
            <BrandLogo variant="horizontal" size="md" showTagline={true} linkTo="/" />

            <p className="mt-4 text-sm leading-relaxed text-muted-foreground max-w-sm">
              Clinical medication safety intelligence and multimodal health report analysis. Decodes lab findings and drug-drug interactions with evidence-first rigor.
            </p>

            {/* Direct Contact Links */}
            <div className="mt-6 flex flex-col gap-2.5 text-xs text-muted-foreground">
              <a
                href="tel:+18005550199"
                className="flex items-center gap-2 hover:text-primary transition-colors font-medium text-foreground"
              >
                <Phone className="h-3.5 w-3.5 text-primary" />
                <span>+1 (800) 555-0199 (Clinical Support Hotline)</span>
              </a>

              <a
                href="mailto:support@meditra.ai"
                className="flex items-center gap-2 hover:text-primary transition-colors font-medium text-foreground"
              >
                <Mail className="h-3.5 w-3.5 text-primary" />
                <span>support@meditra.ai</span>
              </a>
            </div>
          </div>

          {/* Product & Solutions */}
          <div>
            <h4 className="mb-4 text-xs font-bold uppercase tracking-widest text-muted-foreground">
              Product & Care
            </h4>
            <ul className="space-y-2.5 text-sm">
              <li>
                <button
                  onClick={() => handleScrollTo('#features')}
                  className="text-muted-foreground hover:text-foreground transition-colors"
                >
                  Platform Features
                </button>
              </li>
              <li>
                <button
                  onClick={() => handleScrollTo('#how-it-works')}
                  className="text-muted-foreground hover:text-foreground transition-colors"
                >
                  How It Works
                </button>
              </li>
              <li>
                <button
                  onClick={() => handleScrollTo('#clinical-explainer')}
                  className="text-muted-foreground hover:text-foreground transition-colors"
                >
                  Mechanism Explainer
                </button>
              </li>
              <li>
                <Link to="/dashboard/chat" className="text-muted-foreground hover:text-foreground transition-colors">
                  AI Interaction Screening
                </Link>
              </li>
              <li>
                <Link to="/dashboard/upload" className="text-muted-foreground hover:text-foreground transition-colors">
                  Report Upload
                </Link>
              </li>
            </ul>
          </div>

          {/* Clinicians & Portals */}
          <div>
            <h4 className="mb-4 text-xs font-bold uppercase tracking-widest text-muted-foreground">
              Clinical Portals
            </h4>
            <ul className="space-y-2.5 text-sm">
              <li>
                <Link to="/doctor/login" className="text-muted-foreground hover:text-foreground transition-colors">
                  Doctor Login
                </Link>
              </li>
              <li>
                <Link to="/doctor/register" className="text-muted-foreground hover:text-foreground transition-colors">
                  Clinician Registration
                </Link>
              </li>
              <li>
                <Link to="/admin/login" className="text-muted-foreground hover:text-foreground transition-colors">
                  Administrator Console
                </Link>
              </li>
              <li>
                <Link to="/dashboard/profile" className="text-muted-foreground hover:text-foreground transition-colors">
                  Patient Health Profile
                </Link>
              </li>
              <li>
                <button
                  onClick={() => handleScrollTo('#faq')}
                  className="text-muted-foreground hover:text-foreground transition-colors"
                >
                  Clinical FAQ
                </button>
              </li>
            </ul>
          </div>

          {/* Compliance & Trust */}
          <div>
            <h4 className="mb-4 text-xs font-bold uppercase tracking-widest text-muted-foreground">
              Trust & Security
            </h4>
            <ul className="space-y-2.5 text-sm">
              <li>
                <button
                  onClick={() => handleScrollTo('#security')}
                  className="text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1.5"
                >
                  <Shield className="h-3.5 w-3.5 text-emerald-500" />
                  Security Protocols
                </button>
              </li>
              <li>
                <span className="text-xs text-muted-foreground block">
                  AES-256 Storage Encryption
                </span>
              </li>
              <li>
                <span className="text-xs text-muted-foreground block">
                  HIPAA-Inspired Guardrails
                </span>
              </li>
              <li>
                <span className="text-xs text-muted-foreground block">
                  DrugBank 6.0 Verified
                </span>
              </li>
              <li>
                <span className="text-xs text-muted-foreground block">
                  PubMed PMC BioC Grounded
                </span>
              </li>
            </ul>
          </div>
        </div>

        {/* Bottom Bar with Dynamic Year */}
        <div className="mt-12 flex flex-col items-center justify-between gap-4 border-t border-border pt-8 sm:flex-row text-xs text-muted-foreground">
          <p>
            © {currentYear} MediTra AI Inc. All rights reserved. Built with medical rigor and patient privacy first.
          </p>
          <div className="flex items-center gap-4">
            <span className="inline-flex items-center gap-1">
              Engineered with care for your health <Heart className="h-3.5 w-3.5 text-rose-500 inline fill-rose-500" />
            </span>
          </div>
        </div>
      </div>
    </footer>
  )
}

export default Footer
