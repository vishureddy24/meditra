import React, { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Search,
  FileText,
  Pill,
  HelpCircle,
  LayoutDashboard,
  Upload,
  MessageSquare,
  User,
  Settings,
  Shield,
  Stethoscope,
  X,
  ArrowRight,
  Sparkles
} from 'lucide-react'

export interface SearchResultItem {
  id: string
  title: string
  subtitle: string
  category: 'page' | 'medication' | 'interaction' | 'faq'
  path?: string
  action?: () => void
  badge?: string
}

const SEARCH_DATABASE: SearchResultItem[] = [
  // Pages
  {
    id: 'p-home',
    title: 'Home & Overview',
    subtitle: 'Main landing page and features',
    category: 'page',
    path: '/',
    badge: 'Overview'
  },
  {
    id: 'p-dashboard',
    title: 'Clinical Dashboard',
    subtitle: 'Active health summary & recent report analysis',
    category: 'page',
    path: '/dashboard',
    badge: 'Patient'
  },
  {
    id: 'p-upload',
    title: 'Upload Medical Report',
    subtitle: 'Submit PDF / image for Bio_ClinicalBERT OCR and analysis',
    category: 'page',
    path: '/dashboard/upload',
    badge: 'Upload'
  },
  {
    id: 'p-history',
    title: 'Report History',
    subtitle: 'Longitudinal medical records, biomarkers, and lab findings',
    category: 'page',
    path: '/dashboard/history',
    badge: 'Records'
  },
  {
    id: 'p-pharmacy',
    title: 'Pharmacy Store',
    subtitle: 'Automated prescription verification, 3D packaging & OTC store',
    category: 'page',
    path: '/dashboard/pharmacy',
    badge: 'Store'
  },
  {
    id: 'p-chat',
    title: 'AI Clinical Assistant',
    subtitle: 'Evidence-first medication safety and interaction screening',
    category: 'page',
    path: '/dashboard/chat',
    badge: 'AI Chat'
  },
  {
    id: 'p-profile',
    title: 'Patient Profile',
    subtitle: 'Demographics, confirmed conditions, and known allergies',
    category: 'page',
    path: '/dashboard/profile',
    badge: 'Account'
  },
  {
    id: 'p-settings',
    title: 'Settings & Privacy',
    subtitle: 'MFA configuration, data retention, and export records',
    category: 'page',
    path: '/dashboard/settings',
    badge: 'Security'
  },
  {
    id: 'p-doctor',
    title: 'Doctor Portal',
    subtitle: 'Clinician workspace and patient panel review',
    category: 'page',
    path: '/doctor/login',
    badge: 'Clinician'
  },
  {
    id: 'p-admin',
    title: 'Administrator Console',
    subtitle: 'System compliance, audit logs, and pipeline monitoring',
    category: 'page',
    path: '/admin/login',
    badge: 'Admin'
  },

  // Medications & Interactions
  {
    id: 'm-asp-warf',
    title: 'Aspirin + Warfarin Interaction',
    subtitle: 'Major bleeding hazard via platelet COX-1 + VKORC1 dual inhibition',
    category: 'interaction',
    path: '/dashboard/chat',
    badge: 'Major Bleeding'
  },
  {
    id: 'm-grap-ator',
    title: 'Grapefruit + Atorvastatin Interaction',
    subtitle: 'Intestinal CYP3A4 suicide inhibition & rhabdomyolysis risk',
    category: 'interaction',
    path: '/dashboard/chat',
    badge: 'Food-Drug'
  },
  {
    id: 'm-aerd-asp',
    title: 'Aspirin-Exacerbated Respiratory Disease (AERD)',
    subtitle: 'Asthma contraindication with cysteinyl leukotriene surge',
    category: 'interaction',
    path: '/dashboard/chat',
    badge: 'AERD Asthma'
  },
  {
    id: 'm-triple-whammy',
    title: 'ACEi + Diuretic + NSAID (Triple Whammy)',
    subtitle: 'Hemodynamic collapse of glomerular filtration and acute kidney injury',
    category: 'interaction',
    path: '/dashboard/chat',
    badge: 'Renal Hazard'
  },
  {
    id: 'm-vitc-para',
    title: 'Vitamin C + Paracetamol Evaluation',
    subtitle: 'Verified safe combination with minimal pharmacokinetic interference',
    category: 'interaction',
    path: '/dashboard/chat',
    badge: 'Safe Pair'
  },

  // FAQs
  {
    id: 'faq-security',
    title: 'How does MediTra protect my healthcare data?',
    subtitle: 'AES-256 encryption at rest, TLS 1.3 in transit, and HIPAA-inspired security',
    category: 'faq',
    path: '/#security',
    badge: 'Security FAQ'
  },
  {
    id: 'faq-reports',
    title: 'Which medical document formats can I upload?',
    subtitle: 'PDF, JPG, PNG laboratory results, radiology scans, and pathology notes',
    category: 'faq',
    path: '/#faq',
    badge: 'Upload FAQ'
  },
  {
    id: 'faq-evidence',
    title: 'Where do medication interaction findings come from?',
    subtitle: 'Canonical DrugBank 6.0, PubMed Central, and primary clinical guidelines',
    category: 'faq',
    path: '/#clinical-explainer',
    badge: 'Clinical Evidence'
  }
]

export const GlobalSearchModal: React.FC<{
  isOpen: boolean
  onClose: () => void
}> = ({ isOpen, onClose }) => {
  const [query, setQuery] = useState('')
  const [activeCategory, setActiveCategory] = useState<'all' | 'page' | 'interaction' | 'faq'>('all')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()

  useEffect(() => {
    if (isOpen) {
      setQuery('')
      setSelectedIndex(0)
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }, [isOpen])

  // Filter items
  const filteredItems = SEARCH_DATABASE.filter((item) => {
    const matchesCat = activeCategory === 'all' || item.category === activeCategory
    const q = query.toLowerCase().trim()
    if (!q) return matchesCat

    const matchesQuery =
      item.title.toLowerCase().includes(q) ||
      item.subtitle.toLowerCase().includes(q) ||
      (item.badge && item.badge.toLowerCase().includes(q))
    return matchesCat && matchesQuery
  })

  // Keyboard navigation
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setSelectedIndex((prev) => (prev + 1) % (filteredItems.length || 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setSelectedIndex((prev) => (prev - 1 + filteredItems.length) % (filteredItems.length || 1))
    } else if (e.key === 'Enter' && filteredItems[selectedIndex]) {
      e.preventDefault()
      handleSelect(filteredItems[selectedIndex])
    } else if (e.key === 'Escape') {
      e.preventDefault()
      onClose()
    }
  }

  const handleSelect = (item: SearchResultItem) => {
    onClose()
    if (item.action) {
      item.action()
    } else if (item.path) {
      if (item.path.startsWith('/#')) {
        const anchor = item.path.substring(2)
        navigate('/')
        setTimeout(() => {
          document.getElementById(anchor)?.scrollIntoView({ behavior: 'smooth' })
        }, 150)
      } else {
        navigate(item.path)
      }
    }
  }

  const getCategoryIcon = (cat: SearchResultItem['category']) => {
    switch (cat) {
      case 'page':
        return <LayoutDashboard className="h-4 w-4 text-sky-500" />
      case 'interaction':
        return <Pill className="h-4 w-4 text-rose-500" />
      case 'faq':
        return <HelpCircle className="h-4 w-4 text-amber-500" />
      default:
        return <Search className="h-4 w-4 text-muted-foreground" />
    }
  }

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-16 sm:pt-24 px-4">
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
          />

          {/* Modal Container */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -10 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            className="relative w-full max-w-2xl rounded-2xl border border-border bg-card shadow-2xl overflow-hidden text-card-foreground z-10"
            role="dialog"
            aria-modal="true"
            aria-label="Site Search"
          >
            {/* Input Header */}
            <div className="flex items-center gap-3 border-b border-border px-4 py-3 sm:px-6">
              <Search className="h-5 w-5 text-muted-foreground shrink-0" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value)
                  setSelectedIndex(0)
                }}
                onKeyDown={handleKeyDown}
                placeholder="Search pages, medications, clinical interactions, FAQs..."
                className="w-full bg-transparent text-foreground placeholder:text-muted-foreground text-sm sm:text-base focus:outline-none"
              />
              {query && (
                <button
                  onClick={() => setQuery('')}
                  className="rounded-lg p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                  aria-label="Clear search input"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
              <kbd className="hidden sm:inline-flex items-center gap-1 rounded bg-muted px-2 py-0.5 text-[11px] font-mono text-muted-foreground border border-border">
                ESC
              </kbd>
            </div>

            {/* Category Filter Pills */}
            <div className="flex items-center gap-1.5 px-4 py-2 border-b border-border bg-muted/30 overflow-x-auto text-xs">
              {[
                { id: 'all', label: 'All Results' },
                { id: 'page', label: 'Navigation & Pages' },
                { id: 'interaction', label: 'Medications & Safety' },
                { id: 'faq', label: 'Help & FAQs' }
              ].map((cat) => (
                <button
                  key={cat.id}
                  onClick={() => {
                    setActiveCategory(cat.id as any)
                    setSelectedIndex(0)
                  }}
                  className={`px-3 py-1 rounded-full font-medium transition-colors shrink-0 ${
                    activeCategory === cat.id
                      ? 'bg-primary text-primary-foreground font-semibold'
                      : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            {/* Results List */}
            <div className="max-h-[360px] overflow-y-auto p-2">
              {filteredItems.length === 0 ? (
                <div className="py-12 text-center text-sm text-muted-foreground">
                  <Search className="mx-auto mb-3 h-8 w-8 text-muted-foreground/50" />
                  No results found for "{query}". Try checking keywords like "Aspirin", "Warfarin", "Upload", or "Privacy".
                </div>
              ) : (
                <ul className="space-y-1" role="listbox">
                  {filteredItems.map((item, index) => {
                    const isSelected = selectedIndex === index

                    return (
                      <li
                        key={item.id}
                        role="option"
                        aria-selected={isSelected}
                        onClick={() => handleSelect(item)}
                        onMouseEnter={() => setSelectedIndex(index)}
                        className={`flex items-center justify-between gap-3 rounded-xl px-3 py-2.5 cursor-pointer transition-colors ${
                          isSelected ? 'bg-primary/10 text-primary' : 'hover:bg-muted text-foreground'
                        }`}
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted">
                            {getCategoryIcon(item.category)}
                          </div>
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold text-foreground">
                              {item.title}
                            </p>
                            <p className="truncate text-xs text-muted-foreground">
                              {item.subtitle}
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {item.badge && (
                            <span className="text-[11px] font-medium bg-muted text-muted-foreground px-2 py-0.5 rounded-md">
                              {item.badge}
                            </span>
                          )}
                          <ArrowRight className={`h-4 w-4 ${isSelected ? 'text-primary' : 'text-muted-foreground/30'}`} />
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>

            {/* Footer Navigation Hints */}
            <div className="flex items-center justify-between border-t border-border px-4 py-2.5 bg-muted/40 text-[11px] text-muted-foreground">
              <div className="flex items-center gap-3">
                <span className="flex items-center gap-1">
                  <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono border border-border">↑</kbd>
                  <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono border border-border">↓</kbd> Navigate
                </span>
                <span className="flex items-center gap-1">
                  <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono border border-border">↵</kbd> Select
                </span>
              </div>
              <span>MediTra Search Intelligence</span>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

export default GlobalSearchModal
