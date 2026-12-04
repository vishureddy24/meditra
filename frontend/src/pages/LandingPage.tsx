import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ShieldCheck,
  Brain,
  Upload,
  BarChart3,
  Lock,
  Zap,
  ChevronDown,
  Star,
  CheckCircle2,
  ArrowRight,
  HeartPulse,
  Sparkles,
  HelpCircle,
  FileText,
  Activity,
  Plus,
  Minus
} from 'lucide-react'
import Navbar from '@/components/layout/Navbar'
import Footer from '@/components/layout/Footer'
import ClinicalMechanismExplainer from '@/components/explainer/ClinicalMechanismExplainer'
import { BrandLogo } from '@/components/common/BrandLogo'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { FadeUp } from '@/components/ui/FadeUp'

// ─── Hero ──────────────────────────────────────────────────────────────────────

const heroWords = ['TURN', 'MEDICAL', 'REPORTS', 'INTO', 'ACTIONABLE', 'INSIGHTS.']

const HeroSection = () => {
  const navigate = useNavigate()

  return (
    <section className="relative z-10 flex min-h-[85vh] flex-col justify-center px-6 pt-24 pb-16 sm:px-8 lg:px-12">
      <div className="mx-auto max-w-6xl grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
        <div className="lg:col-span-7">
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-4 inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/10 px-3.5 py-1.5 text-xs font-semibold text-primary"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Evidence-First Clinical AI Platform • DrugBank 6.0 & Bio_ClinicalBERT
          </motion.div>

          <h1 className="flex flex-wrap gap-x-3 gap-y-1 text-3xl font-black uppercase leading-[1.08] tracking-tight text-foreground sm:text-5xl lg:text-6xl">
            {heroWords.map((word, index) => (
              <FadeUp key={word} as="span" delay={0.1 + index * 0.07} y={28} duration={0.6} className="inline-flex">
                {word}
              </FadeUp>
            ))}
          </h1>

          <FadeUp as="p" delay={0.65} y={20} duration={0.6} className="mt-6 max-w-2xl text-base sm:text-lg leading-relaxed text-muted-foreground">
            MediTra AI transforms complex lab reports, radiology findings, and multi-medication prescriptions into verified clinical intelligence with real-time interaction screening.
          </FadeUp>

          <div className="mt-8 flex flex-col sm:flex-row items-center gap-4">
            <Button
              size="lg"
              variant="default"
              onClick={() => navigate('/signup')}
              className="w-full sm:w-auto gap-2 bg-primary text-primary-foreground font-semibold shadow-lg shadow-primary/20"
            >
              Start Clinical Screening
              <ArrowRight className="h-4 w-4" />
            </Button>

            <Button
              size="lg"
              variant="outline"
              onClick={() => {
                document.getElementById('clinical-explainer')?.scrollIntoView({ behavior: 'smooth' })
              }}
              className="w-full sm:w-auto gap-2 border-border text-foreground hover:bg-muted"
            >
              Explore Mechanism Visualizer
              <Activity className="h-4 w-4 text-primary" />
            </Button>
          </div>
        </div>

        <div className="hidden lg:flex lg:col-span-5 justify-center items-center">
          <motion.div
            initial={{ opacity: 0, scale: 0.92 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.7, delay: 0.2 }}
            className="w-full max-w-md rounded-3xl border border-border/80 bg-card/70 backdrop-blur-xl p-8 shadow-2xl shadow-primary/5 flex flex-col items-center text-center group hover:border-primary/40 transition-all duration-300"
          >
            <BrandLogo variant="full" size="hero" linkTo={null} className="w-full drop-shadow-md group-hover:scale-102 transition-transform duration-300" />
            <div className="mt-4 flex items-center gap-2 text-xs font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-3.5 py-1.5 rounded-full border border-emerald-500/20">
              <CheckCircle2 className="h-4 w-4" />
              Verified Clinical Intelligence Engine
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  )
}

// ─── Features ─────────────────────────────────────────────────────────────────

const features = [
  {
    icon: Upload,
    title: 'Multimodal Report Ingestion',
    description: 'Securely upload PDFs and medical scans with automated OCR, paddle validation, and entity normalization.',
  },
  {
    icon: Brain,
    title: 'Evidence-First Clinical AI',
    description: 'Bio_ClinicalBERT and DrugBank 6.0 ground every interaction and disease finding with primary literature citations.',
  },
  {
    icon: BarChart3,
    title: 'Longitudinal Lab Tracking',
    description: 'Track biomarker trends over time, compare historical baselines, and flag acute physiological deviations.',
  },
  {
    icon: Lock,
    title: 'Enterprise Patient Privacy',
    description: 'Tenant-scoped AES-256 encrypted records and fail-closed security guards ensure your data stays private.',
  },
]

const FeaturesSection = () => (
  <section id="features" className="relative py-20 sm:py-28">
    <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="mb-14 text-center">
        <Badge variant="outline" className="mb-3 border-primary/30 bg-primary/10 text-primary">
          Core Capabilities
        </Badge>
        <h2 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
          Everything you need for safer clinical decisions.
        </h2>
        <p className="mx-auto mt-3 max-w-2xl text-base text-muted-foreground">
          Engineered for patients and clinicians who demand medical rigor, verifiable evidence, and clear plain-language clarity.
        </p>
      </div>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {features.map((feature, index) => (
          <motion.div
            key={feature.title}
            initial={{ opacity: 0, y: 25 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5, delay: index * 0.08 }}
            className="rounded-3xl border border-border bg-card p-6 shadow-sm hover:shadow-md hover:border-primary/40 transition-all duration-200"
          >
            <div className="mb-5 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary shadow-xs">
              <feature.icon className="h-6 w-6" />
            </div>
            <h3 className="mb-2 text-lg font-bold text-foreground">{feature.title}</h3>
            <p className="text-sm leading-relaxed text-muted-foreground">{feature.description}</p>
          </motion.div>
        ))}
      </div>
    </div>
  </section>
)

// ─── Flagship Clinical & Mechanism Explainer Section ──────────────────────────

const ClinicalMechanismSection = () => (
  <section className="relative py-16 sm:py-24">
    <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <ClinicalMechanismExplainer />
    </div>
  </section>
)

// ─── How It Works ─────────────────────────────────────────────────────────────

const steps = [
  {
    step: '01',
    title: 'Upload Medical Report',
    description: 'Submit PDF lab results, imaging scans, or prescriptions with instant cryptographic verification.',
  },
  {
    step: '02',
    title: 'Clinical NER & Graph Sync',
    description: 'Bio_ClinicalBERT extracts diseases and medications, cross-referenced against DrugBank 6.0 and Neo4j.',
  },
  {
    step: '03',
    title: 'Interaction Screening',
    description: 'Identifies drug-drug, drug-food, and AERD disease contraindications with explicit severity tiers.',
  },
  {
    step: '04',
    title: 'Evidence-First Insights',
    description: 'Review interactive mechanism cards, PubMed citations, and plain-language action steps to discuss with your doctor.',
  },
]

const HowItWorksSection = () => (
  <section id="how-it-works" className="relative py-20 sm:py-28">
    <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="mb-14 text-center">
        <Badge variant="outline" className="mb-3 border-border bg-muted/60 text-muted-foreground">
          Step-by-Step Workflow
        </Badge>
        <h2 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
          Four Simple Steps from Report to Clinical Safety
        </h2>
      </div>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map((step, index) => (
          <motion.div
            key={step.step}
            initial={{ opacity: 0, y: 25 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5, delay: index * 0.08 }}
            className="rounded-3xl border border-border bg-card p-6 shadow-sm hover:border-primary/40 transition-all duration-200"
          >
            <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-2xl bg-primary text-primary-foreground text-sm font-bold shadow-md shadow-primary/20">
              {step.step}
            </div>
            <h3 className="mb-2 text-lg font-bold text-foreground">{step.title}</h3>
            <p className="text-sm leading-relaxed text-muted-foreground">{step.description}</p>
          </motion.div>
        ))}
      </div>
    </div>
  </section>
)

// ─── Security Section ─────────────────────────────────────────────────────────

const SecuritySection = () => (
  <section id="security" className="relative py-20 sm:py-28">
    <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="grid gap-12 lg:grid-cols-2 lg:items-center">
        <motion.div
          initial={{ opacity: 0, x: -30 }}
          whileInView={{ opacity: 1, x: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6 }}
        >
          <Badge variant="outline" className="mb-3 border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
            Patient Security & Governance
          </Badge>
          <h2 className="mb-5 text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            Healthcare data protected by enterprise safeguards.
          </h2>
          <p className="mb-8 text-base leading-relaxed text-muted-foreground">
            MediTra AI enforces strict multi-tenant boundaries, cryptographic session validation, and HIPAA-inspired privacy controls. Synthetic test fixtures are strictly prevented from touching production records.
          </p>

          <div className="grid gap-3 sm:grid-cols-2">
            {[
              'AES-256 rest & transit encryption',
              'Deterministic analysis hashing',
              'Multi-Factor Authentication (MFA)',
              'Fail-closed synthetic guard'
            ].map((point) => (
              <div key={point} className="flex items-center gap-2.5 rounded-2xl border border-border bg-card p-4 text-xs font-semibold text-foreground shadow-2xs">
                <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                <span>{point}</span>
              </div>
            ))}
          </div>
        </motion.div>

        <div className="grid gap-4">
          {[
            {
              title: 'Multi-Tenant Isolation',
              desc: 'Every patient interaction analysis is strictly pinned to authenticated owner_user_id and patient_id.'
            },
            {
              title: 'Canonical Evidence Traceability',
              desc: 'Every finding is backed by explicit DrugBank 6.0 accessions and PubMed PMC BioC identifiers.'
            },
            {
              title: 'HIPAA-Inspired Audit Logging',
              desc: 'All access events, report uploads, and clinical queries are immutably logged for audit readiness.'
            }
          ].map((item, index) => (
            <motion.div
              key={item.title}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.5, delay: index * 0.08 }}
              className="rounded-3xl border border-border bg-card p-6 shadow-sm"
            >
              <div className="flex items-center gap-2.5 text-primary font-bold text-base mb-2">
                <ShieldCheck className="h-5 w-5" />
                <h3 className="text-foreground">{item.title}</h3>
              </div>
              <p className="text-sm text-muted-foreground leading-relaxed">{item.desc}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </div>
  </section>
)

// ─── FAQ Section with Smooth Accordions ────────────────────────────────────────

const faqs = [
  {
    q: 'How does MediTra detect dangerous drug interactions?',
    a: 'MediTra AI combines canonical pharmacological rules from DrugBank 6.0 with a Bio_ClinicalBERT mechanism classifier. When you upload a prescription or ask a question, it checks both primary pharmacokinetic pathways (such as CYP450 liver enzymes) and pharmacodynamic effects (such as dual antiplatelet bleeding hazards).'
  },
  {
    q: 'What is AERD and why does MediTra evaluate it?',
    a: 'AERD (Aspirin-Exacerbated Respiratory Disease) is a clinical triad of asthma, nasal polyps, and severe aspirin/NSAID sensitivity. In patients with AERD, blocking COX-1 causes arachidonic acid to shunt into leukotrienes, triggering sudden bronchospasm. MediTra uses a 4-tier evaluation algorithm to clearly distinguish confirmed AERD contraindications from general historical sensitivities.'
  },
  {
    q: 'Which medical document formats are supported?',
    a: 'You can securely upload PDFs, JPGs, and PNGs of laboratory panels (CBC, metabolic panel, lipid panel), radiology imaging reports, discharge summaries, and prescription medication lists.'
  },
  {
    q: 'Is my personal health data kept private?',
    a: 'Yes. All health data is encrypted using AES-256 at rest and TLS 1.3 in transit. Patient records are strictly isolated by authenticated user IDs, and we never share or sell personal health data.'
  },
  {
    q: 'Can I print or export my clinical interaction findings?',
    a: 'Yes! MediTra AI includes a dedicated print stylesheet. Pressing Print or saving as PDF in your browser will automatically format your medication list and interaction warnings into a clean, clinician-ready clinical briefing.'
  }
]

const FAQSection = () => {
  const [openIndex, setOpenIndex] = useState<number | null>(0)

  return (
    <section id="faq" className="relative py-20 sm:py-28">
      <div className="relative mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="mb-14 text-center">
          <Badge variant="outline" className="mb-3 border-primary/30 bg-primary/10 text-primary">
            Frequently Asked Questions
          </Badge>
          <h2 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            Common Patient & Clinician Questions
          </h2>
        </div>

        <div className="space-y-3.5">
          {faqs.map((faq, index) => {
            const isOpen = openIndex === index
            return (
              <div
                key={faq.q}
                className="rounded-2xl border border-border bg-card p-5 shadow-xs transition-all"
              >
                <button
                  type="button"
                  onClick={() => setOpenIndex(isOpen ? null : index)}
                  className="flex w-full items-center justify-between gap-4 text-left font-bold text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-lg py-1"
                  aria-expanded={isOpen}
                >
                  <span className="text-base sm:text-lg">{faq.q}</span>
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-muted text-foreground">
                    {isOpen ? <Minus className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
                  </div>
                </button>

                <AnimatePresence>
                  {isOpen && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden"
                    >
                      <p className="mt-3 text-sm leading-relaxed text-muted-foreground border-t border-border/50 pt-3">
                        {faq.a}
                      </p>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

// ─── Final CTA Section ────────────────────────────────────────────────────────

const CTASection = () => {
  const navigate = useNavigate()

  return (
    <section className="relative py-20 sm:py-28">
      <div className="relative mx-auto max-w-4xl px-4 sm:px-6 text-center">
        <div className="rounded-3xl border border-primary/20 bg-gradient-to-b from-primary/10 via-card to-card p-8 sm:p-14 shadow-xl">
          <Badge variant="outline" className="mb-4 border-primary/30 bg-primary/10 text-primary">
            Ready to Take Control of Your Health?
          </Badge>
          <h2 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            Start Your Medical Report Analysis Today
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-base text-muted-foreground leading-relaxed">
            Join thousands of patients and clinicians who trust MediTra AI for verified medication safety, drug interaction screening, and clear clinical insights.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3.5">
            <Button
              size="lg"
              variant="default"
              onClick={() => navigate('/signup')}
              className="w-full sm:w-auto gap-2 bg-primary text-primary-foreground font-semibold shadow-lg shadow-primary/25"
            >
              Create Free Account
              <ArrowRight className="h-4 w-4" />
            </Button>
            <Button
              size="lg"
              variant="outline"
              onClick={() => navigate('/login')}
              className="w-full sm:w-auto border-border text-foreground hover:bg-muted"
            >
              Sign In to Existing Portal
            </Button>
          </div>
        </div>
      </div>
    </section>
  )
}

export const LandingPage: React.FC = () => (
  <div className="relative min-h-screen bg-transparent text-foreground transition-colors duration-300">
    <Navbar />
    <main id="main-content" className="relative z-10">
      <HeroSection />
      <FeaturesSection />
      <ClinicalMechanismSection />
      <HowItWorksSection />
      <SecuritySection />
      <FAQSection />
      <CTASection />
      <Footer />
    </main>
  </div>
)

export default LandingPage
