import React, { useState, useEffect, useMemo, useRef } from 'react'
import axios from 'axios'
import { Link } from 'react-router-dom'
import {
  fetchPharmacyCatalog,
  verifyPharmacyItem,
  createPharmacyOrder,
  fetchPharmacyOrderHistory,
} from '@/services/pharmacyService'
import type {
  MedicationCatalogItem,
  VerifiedCartItem,
  PharmacyOrder,
  EligibilityStatus,
} from '@/types/pharmacy'
import { Medicine3DViewer } from '@/components/pharmacy/Medicine3DViewer'
import { MedicationGalleryModal } from '@/components/pharmacy/MedicationGalleryModal'
import {
  Search,
  ShoppingCart,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Eye,
  Box,
  ArrowRight,
  UploadCloud,
  FileText,
  Printer,
  Check,
  X,
  Plus,
  Minus,
  Trash2,
  ShieldCheck,
  Sparkles,
  Layers,
  History,
} from 'lucide-react'

export const PharmacyStorePage: React.FC = () => {
  // State
  const [catalog, setCatalog] = useState<MedicationCatalogItem[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Filters & Pagination
  const PAGE_SIZE = 24
  const [searchQuery, setSearchQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [activeTab, setActiveTab] = useState<'all' | 'eligible' | 'otc' | 'rx'>('all')
  const [selectedCategory, setSelectedCategory] = useState<string>('all')
  const [currentPage, setCurrentPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [totalPages, setTotalPages] = useState(1)

  // Modals & Drawers
  const [selected3DItem, setSelected3DItem] = useState<MedicationCatalogItem | null>(null)
  const [selectedGalleryItem, setSelectedGalleryItem] = useState<MedicationCatalogItem | null>(null)
  const [isCartOpen, setIsCartOpen] = useState(false)
  const [isOrdersOpen, setIsOrdersOpen] = useState(false)

  // Cart State (map of medication_id -> quantity)
  const [cartQuantities, setCartQuantities] = useState<Record<string, number>>({})
  const [verifiedCart, setVerifiedCart] = useState<VerifiedCartItem[]>([])
  const [isVerifyingCart, setIsVerifyingCart] = useState(false)
  const [deliveryAddress, setDeliveryAddress] = useState('Flat 402, Green Glen Layout, Bellandur, Bengaluru, Karnataka 560103')
  const [patientNotes, setPatientNotes] = useState('')
  const [acknowledgedRisks, setAcknowledgedRisks] = useState<Record<string, boolean>>({})
  const [isSubmittingOrder, setIsSubmittingOrder] = useState(false)
  const [orderSuccess, setOrderSuccess] = useState<PharmacyOrder | null>(null)

  // Orders History
  const [orders, setOrders] = useState<PharmacyOrder[]>([])
  const [isLoadingOrders, setIsLoadingOrders] = useState(false)
  const catalogRequestSeq = useRef(0)

  // Handle immediate search input changes & page reset
  const handleSearchChange = (value: string) => {
    setSearchQuery(value)
    setCurrentPage(1)
  }

  // Debounce search query so rapid keystrokes coalesce cleanly
  useEffect(() => {
    const trimmed = searchQuery.trim()
    if (trimmed === debouncedQuery) return
    const timer = setTimeout(() => {
      setDebouncedQuery(trimmed)
    }, 300)
    return () => clearTimeout(timer)
  }, [searchQuery, debouncedQuery])

  // Load paginated catalog from backend API with AbortController & stale-response guard
  const loadCatalog = async (signal?: AbortSignal) => {
    const reqId = ++catalogRequestSeq.current
    setIsLoading(true)
    setError(null)
    try {
      const data = await fetchPharmacyCatalog(
        {
          q: debouncedQuery || undefined,
          filter: activeTab,
          category: selectedCategory !== 'all' ? selectedCategory : undefined,
          page: currentPage,
          limit: PAGE_SIZE,
        },
        signal,
      )
      if (reqId !== catalogRequestSeq.current) return
      setCatalog(data.items || [])
      setTotalCount(data.total ?? (data.items?.length || 0))
      setTotalPages(Math.max(1, data.total_pages || 1))
    } catch (err: any) {
      if (axios.isCancel(err) || err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED') {
        return
      }
      if (reqId !== catalogRequestSeq.current) return
      const statusCode = err?.response?.status
      const detail = err?.response?.data?.detail || err?.message
      console.error('Failed to load pharmacy catalog:', statusCode, detail, err)
      setError(
        statusCode === 401
          ? 'Your session expired (401). Please sign in again to browse the clinical pharmacy catalog.'
          : detail || 'Unable to connect to clinical pharmacy service. Please try again.',
      )
    } finally {
      if (reqId === catalogRequestSeq.current) {
        setIsLoading(false)
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    loadCatalog(controller.signal)
    return () => controller.abort()
  }, [debouncedQuery, activeTab, selectedCategory, currentPage])

  // Sync and verify cart whenever quantities change
  useEffect(() => {
    const itemIds = Object.keys(cartQuantities).filter((id) => cartQuantities[id] > 0)
    if (itemIds.length === 0) {
      setVerifiedCart([])
      return
    }

    let isMounted = true
    const runVerification = async () => {
      setIsVerifyingCart(true)
      try {
        const verifiedItems = await Promise.all(
          itemIds.map((medId) =>
            verifyPharmacyItem({
              medication_id: medId,
              quantity: cartQuantities[medId],
            }),
          ),
        )
        if (isMounted) {
          setVerifiedCart(verifiedItems)
        }
      } catch (err) {
        console.error('Verification error:', err)
      } finally {
        if (isMounted) {
          setIsVerifyingCart(false)
        }
      }
    }

    const timer = setTimeout(runVerification, 250)
    return () => {
      isMounted = false
      clearTimeout(timer)
    }
  }, [cartQuantities])

  // Load order history
  const loadOrders = async () => {
    setIsLoadingOrders(true)
    try {
      const res = await fetchPharmacyOrderHistory()
      setOrders(res.orders || [])
    } catch (err) {
      console.error('Failed to load orders:', err)
    } finally {
      setIsLoadingOrders(false)
    }
  }

  // Therapeutic categories list (standardized Indian + clinical formulary categories)
  const categories = useMemo(() => {
    const base = [
      'Antibiotics',
      'Cardiology',
      'Diabetes Care',
      'Allergy & Respiratory',
      'Gastric & Acid Relief',
      'Pain & Fever',
      'Vitamins & Electrolytes',
      'Neuro & Psychiatry',
      'OTC & Wellness',
      'Prescription Therapeutics',
    ]
    const cats = new Set<string>(base)
    catalog.forEach((item) => {
      if (item.category) cats.add(item.category)
    })
    return Array.from(cats)
  }, [catalog])

  // Catalog items are filtered and paginated server-side
  const filteredCatalog = catalog

  // Cart helper functions
  const addToCart = (medicationId: string) => {
    setCartQuantities((prev) => ({
      ...prev,
      [medicationId]: (prev[medicationId] || 0) + 1,
    }))
    setIsCartOpen(true)
  }

  const updateQuantity = (medicationId: string, delta: number) => {
    setCartQuantities((prev) => {
      const current = prev[medicationId] || 0
      const next = current + delta
      if (next <= 0) {
        const clone = { ...prev }
        delete clone[medicationId]
        return clone
      }
      return { ...prev, [medicationId]: next }
    })
  }

  const removeFromCart = (medicationId: string) => {
    setCartQuantities((prev) => {
      const clone = { ...prev }
      delete clone[medicationId]
      return clone
    })
  }

  // Submit order
  const handlePlaceOrder = async () => {
    const orderItems = verifiedCart
      .filter((i) => i.approval_status === 'AUTO_APPROVED')
      .map((i) => ({
        medication_id: i.medication_id,
        quantity: i.quantity,
        clinical_acknowledgment: !!acknowledgedRisks[i.medication_id],
      }))

    if (orderItems.length === 0) return

    setIsSubmittingOrder(true)
    try {
      const order = await createPharmacyOrder({
        items: orderItems,
        delivery_address: deliveryAddress,
        patient_notes: patientNotes,
      })
      setOrderSuccess(order)
      setCartQuantities({})
      setVerifiedCart([])
      loadOrders()
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to submit order.')
    } finally {
      setIsSubmittingOrder(false)
    }
  }

  const totalCartCount = Object.values(cartQuantities).reduce((acc, q) => acc + q, 0)
  const approvedTotal = verifiedCart
    .filter((i) => i.approval_status === 'AUTO_APPROVED')
    .reduce((acc, i) => acc + i.item_subtotal_inr, 0)

  const rejectedItems = verifiedCart.filter((i) => i.approval_status === 'AUTO_REJECTED')
  const approvedItems = verifiedCart.filter((i) => i.approval_status === 'AUTO_APPROVED')

  // Render badge helper
  const renderEligibilityBadge = (
    status: EligibilityStatus,
    matchedReport?: any,
    isDiscontinued?: boolean,
  ) => {
    if (isDiscontinued) {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-300 dark:border-slate-700">
          <AlertCircle className="w-3.5 h-3.5 text-slate-500 dark:text-slate-400" />
          <span>Discontinued</span>
        </span>
      )
    }
    switch (status) {
      case 'ELIGIBLE_OTC':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
            <span>OTC • Auto-Approved</span>
          </span>
        )
      case 'ELIGIBLE_PRESCRIBED':
        return (
          <span
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800"
            title={matchedReport ? `Verified in report: ${matchedReport.report_name}` : 'Prescription Verified'}
          >
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
            <span>Rx • Verified in Report</span>
          </span>
        )
      case 'REQUIRES_PRESCRIPTION_UPLOAD':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
            <span>Rx • Prescription Required</span>
          </span>
        )
      default:
        return null
    }
  }

  return (
    <div className="space-y-6 pb-20">
      {/* Header Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-blue-700 via-indigo-700 to-slate-900 p-6 sm:p-8 text-white shadow-lg border border-blue-600/30">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 backdrop-blur-md text-xs font-semibold text-blue-100 border border-white/20">
              <Sparkles className="w-3.5 h-3.5 text-amber-300" />
              <span>
                Automated Clinical Dispensing •{' '}
                {activeTab === 'all' && selectedCategory === 'all' && !debouncedQuery && totalCount > 0
                  ? `${totalCount.toLocaleString()} Indexed Formulations`
                  : 'Indian Formulary & 3D Packaging'}
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              MediTra Clinical Pharmacy Store
            </h1>
            <p className="text-sm sm:text-base text-blue-100/90 leading-relaxed">
              Order verified over-the-counter medications instantly, or dispense doctor-prescribed medications
              automatically validated against your processed clinical history with zero manual paperwork.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => {
                setIsOrdersOpen(true)
                loadOrders()
              }}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white font-medium text-sm backdrop-blur border border-white/20 transition-all shadow-sm"
            >
              <History className="w-4 h-4 text-blue-200" />
              <span>Order History</span>
            </button>

            <button
              type="button"
              onClick={() => setIsCartOpen(true)}
              className="relative inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-500 hover:bg-blue-400 text-white font-bold text-sm transition-all shadow-md active:scale-95"
            >
              <ShoppingCart className="w-4 h-4" />
              <span>Dispensing Cart</span>
              {totalCartCount > 0 && (
                <span className="ml-1 inline-flex items-center justify-center w-5 h-5 text-xs font-bold bg-white text-blue-700 rounded-full shadow">
                  {totalCartCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Ambient background decoration */}
        <div className="absolute -right-10 -bottom-10 w-72 h-72 bg-blue-500/20 rounded-full blur-3xl pointer-events-none" />
      </div>

      {/* Search, Filter Tabs & Category Bar */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 sm:p-5 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row gap-4 items-stretch md:items-center justify-between">
          {/* Search Input */}
          <form
            className="relative flex-1"
            onSubmit={(e) => {
              e.preventDefault()
              setCurrentPage(1)
              setDebouncedQuery(searchQuery.trim())
            }}
          >
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search by brand name, generic formulation, active ingredients, or category..."
              value={searchQuery}
              onChange={(e) => handleSearchChange(e.target.value)}
              className="w-full pl-10 pr-9 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm"
            />
            {searchQuery && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  handleSearchChange('')
                  setDebouncedQuery('')
                }}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </form>

          {/* Tab Filter */}
          <div className="flex items-center gap-1.5 p-1 bg-slate-100 dark:bg-slate-800 rounded-xl overflow-x-auto shrink-0">
            <button
              type="button"
              onClick={() => {
                setActiveTab('all')
                setCurrentPage(1)
              }}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === 'all'
                  ? 'bg-white dark:bg-slate-900 text-blue-600 dark:text-blue-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              All Medications {activeTab === 'all' && selectedCategory === 'all' && !debouncedQuery && totalCount > 0 ? `(${totalCount.toLocaleString()})` : ''}
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('eligible')
                setCurrentPage(1)
              }}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === 'eligible'
                  ? 'bg-white dark:bg-slate-900 text-emerald-600 dark:text-emerald-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              Eligible Now
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('otc')
                setCurrentPage(1)
              }}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === 'otc'
                  ? 'bg-white dark:bg-slate-900 text-blue-600 dark:text-blue-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              OTC Basics
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('rx')
                setCurrentPage(1)
              }}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === 'rx'
                  ? 'bg-white dark:bg-slate-900 text-amber-600 dark:text-amber-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              Prescription Required
            </button>
          </div>
        </div>

        {/* Categories Chips */}
        {categories.length > 0 && (
          <div className="flex items-center gap-2 overflow-x-auto pt-1 pb-1">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 shrink-0">
              Filter Category:
            </span>
            <button
              type="button"
              onClick={() => {
                setSelectedCategory('all')
                setCurrentPage(1)
              }}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium shrink-0 transition-colors ${
                selectedCategory === 'all'
                  ? 'bg-blue-600 text-white font-semibold'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              All
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => {
                  setSelectedCategory(cat)
                  setCurrentPage(1)
                }}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium shrink-0 transition-colors ${
                  selectedCategory === cat
                    ? 'bg-blue-600 text-white font-semibold'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Main Catalog Grid */}
      {isLoading ? (
        <div className="py-20 flex flex-col items-center justify-center text-slate-500 dark:text-slate-400 gap-3">
          <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
          <p className="text-sm font-medium">Verifying patient reconciliation and loading catalog...</p>
        </div>
      ) : error ? (
        <div className="p-8 text-center bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 rounded-2xl">
          <AlertCircle className="w-10 h-10 text-rose-500 mx-auto mb-3" />
          <h3 className="text-base font-bold text-rose-800 dark:text-rose-200 mb-1">Catalog Connection Issue</h3>
          <p className="text-xs text-rose-600 dark:text-rose-400 max-w-md mx-auto mb-4">{error}</p>
          <button
            type="button"
            onClick={() => loadCatalog()}
            className="px-4 py-2 bg-rose-600 text-white rounded-xl text-xs font-semibold hover:bg-rose-700 transition-colors"
          >
            Retry Connection
          </button>
        </div>
      ) : filteredCatalog.length === 0 ? (
        <div className="py-16 text-center bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-8">
          <Box className="w-12 h-12 text-slate-400 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-800 dark:text-slate-200">No medications found</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto mt-1 mb-4">
            Try adjusting your search query, clearing category filters, or selecting the "All Medications" tab.
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchQuery('')
              setDebouncedQuery('')
              setActiveTab('all')
              setSelectedCategory('all')
              setCurrentPage(1)
            }}
            className="px-4 py-2 bg-blue-600 text-white rounded-xl text-xs font-semibold hover:bg-blue-700 transition-colors"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredCatalog.map((item) => (
            <div
              key={item.medication_id}
              className="flex flex-col bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm hover:shadow-md transition-all overflow-hidden group"
            >
              {/* Card Header & Color Bar */}
              <div
                className="h-2 w-full"
                style={{ backgroundColor: item.package_theme_color || '#2563EB' }}
              />

              <div className="p-5 flex-1 flex flex-col justify-between space-y-4">
                {/* Status & Category */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                      {item.category}
                    </span>
                    {renderEligibilityBadge(item.eligibility_status, item.matched_report, item.is_discontinued)}
                  </div>

                  {/* Brand & Strength */}
                  <div>
                    <h3 className="text-lg font-bold text-slate-900 dark:text-white group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors flex items-baseline gap-2">
                      <span>{item.brand_name}</span>
                      <span className="text-xs font-mono px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-blue-600 dark:text-blue-400 font-semibold">
                        {item.strength}
                      </span>
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                      {item.generic_name}
                    </p>
                  </div>
                </div>

                {/* Form & Dosage snippet */}
                <div className="space-y-1.5 bg-slate-50 dark:bg-slate-800/50 p-3 rounded-xl border border-slate-100 dark:border-slate-800 text-xs">
                  <div className="flex items-center justify-between text-slate-600 dark:text-slate-300">
                    <span className="font-medium">Dosage Form:</span>
                    <span className="capitalize font-semibold text-slate-800 dark:text-slate-200">
                      {item.dosage_form.replace('_', ' ')}
                    </span>
                  </div>
                  {(item.pack_size || item.manufacturer) && (
                    <div className="flex items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="truncate">{item.pack_size || ''}</span>
                      {item.manufacturer && (
                        <span className="truncate font-medium text-slate-600 dark:text-slate-300 text-right">
                          {item.manufacturer}
                        </span>
                      )}
                    </div>
                  )}
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-2">
                    {item.dosage_instructions}
                  </p>
                </div>

                {/* Report provenance callout if prescribed */}
                {item.matched_report && (
                  <div className="flex items-center gap-2 p-2 rounded-lg bg-blue-50/70 dark:bg-blue-950/40 border border-blue-200/60 dark:border-blue-900/40 text-[11px] text-blue-800 dark:text-blue-300">
                    <ShieldCheck className="w-3.5 h-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                    <span className="truncate">
                      Verified from report: <strong>{item.matched_report.report_name}</strong>
                    </span>
                  </div>
                )}

                {/* Inspection Actions: 3D Studio & 4-View Gallery */}
                <div className="grid grid-cols-2 gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setSelected3DItem(item)}
                    className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 text-xs font-semibold transition-colors border border-slate-200 dark:border-slate-700"
                  >
                    <Box className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
                    <span>3D Studio</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setSelectedGalleryItem(item)}
                    className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 text-xs font-semibold transition-colors border border-slate-200 dark:border-slate-700"
                  >
                    <Layers className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
                    <span>4-View Pack</span>
                  </button>
                </div>

                {/* Price and Add to Cart */}
                <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between gap-3">
                  <div>
                    <span className="text-[10px] text-slate-400 block font-medium">Retail Price</span>
                    <span className="text-lg font-bold text-slate-900 dark:text-white">
                      ₹{item.price_inr.toFixed(2)}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    {item.is_discontinued ? (
                      <button
                        type="button"
                        disabled
                        title="This brand formulation is marked discontinued in the Indian retail registry"
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border border-slate-200 dark:border-slate-700 cursor-not-allowed"
                      >
                        <AlertCircle className="w-3.5 h-3.5" />
                        <span>Discontinued</span>
                      </button>
                    ) : cartQuantities[item.medication_id] ? (
                      <div className="flex items-center gap-2 bg-blue-50 dark:bg-blue-950/40 p-1 rounded-xl border border-blue-200 dark:border-blue-800">
                        <button
                          type="button"
                          onClick={() => updateQuantity(item.medication_id, -1)}
                          className="p-1 rounded-lg hover:bg-blue-200 dark:hover:bg-blue-900 text-blue-700 dark:text-blue-300"
                        >
                          <Minus className="w-3.5 h-3.5" />
                        </button>
                        <span className="text-xs font-bold text-blue-900 dark:text-blue-100 px-1">
                          {cartQuantities[item.medication_id]}
                        </span>
                        <button
                          type="button"
                          onClick={() => updateQuantity(item.medication_id, 1)}
                          className="p-1 rounded-lg hover:bg-blue-200 dark:hover:bg-blue-900 text-blue-700 dark:text-blue-300"
                        >
                          <Plus className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => addToCart(item.medication_id)}
                        className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold transition-all shadow-sm ${
                          item.eligibility_status === 'REQUIRES_PRESCRIPTION_UPLOAD'
                            ? 'bg-slate-800 hover:bg-slate-700 text-white dark:bg-slate-700 dark:hover:bg-slate-600'
                            : 'bg-blue-600 hover:bg-blue-500 text-white'
                        }`}
                      >
                        <ShoppingCart className="w-3.5 h-3.5" />
                        <span>Add & Verify</span>
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Server-Side Catalog Pagination */}
      {!isLoading && !error && totalCount > 0 && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl px-5 py-4 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-sm">
          <div className="text-xs text-slate-600 dark:text-slate-400">
            Showing{' '}
            <span className="font-semibold text-slate-900 dark:text-white">
              {((currentPage - 1) * PAGE_SIZE + 1).toLocaleString()}–
              {Math.min(currentPage * PAGE_SIZE, totalCount).toLocaleString()}
            </span>{' '}
            of{' '}
            <span className="font-semibold text-slate-900 dark:text-white">
              {totalCount.toLocaleString()}
            </span>{' '}
            verified medications
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={currentPage <= 1}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              className="px-3.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              Previous
            </button>

            <span className="px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-semibold text-slate-800 dark:text-slate-200">
              Page {currentPage.toLocaleString()} of {totalPages.toLocaleString()}
            </span>

            <button
              type="button"
              disabled={currentPage >= totalPages}
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              className="px-3.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* 3D Inspection Modal */}
      {selected3DItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-slate-950/80 backdrop-blur-md animate-fadeIn">
          <div className="relative w-full max-w-4xl bg-slate-900 border border-slate-800 rounded-3xl shadow-2xl overflow-hidden flex flex-col">
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900/90">
              <div className="flex items-center gap-3">
                <div
                  className="w-3.5 h-3.5 rounded-full"
                  style={{ backgroundColor: selected3DItem.package_theme_color || '#3B82F6' }}
                />
                <div>
                  <h3 className="text-lg font-bold text-white flex items-center gap-2">
                    {selected3DItem.brand_name}
                    <span className="text-xs font-mono text-blue-400 font-semibold">
                      {selected3DItem.strength}
                    </span>
                  </h3>
                  <p className="text-xs text-slate-400">
                    {selected3DItem.generic_name} • Parametric 3D Packaging Digital Twin
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setSelected3DItem(null)}
                className="p-2 text-slate-400 hover:text-white rounded-xl hover:bg-slate-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 3D Viewport */}
            <div className="p-4 bg-slate-950">
              <Medicine3DViewer
                item={selected3DItem}
                height="500px"
                allowFullscreen={true}
              />
            </div>

            {/* Footer with Details */}
            <div className="px-6 py-4 border-t border-slate-800 bg-slate-900 flex flex-wrap items-center justify-between gap-4">
              <div className="text-xs text-slate-400">
                <span>Active Ingredients: </span>
                <span className="text-slate-200 font-medium">
                  {selected3DItem.active_ingredients.join(', ') || selected3DItem.generic_name}
                </span>
              </div>

              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    const itm = selected3DItem
                    setSelected3DItem(null)
                    setSelectedGalleryItem(itm)
                  }}
                  className="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition-colors flex items-center gap-1.5"
                >
                  <Eye className="w-3.5 h-3.5" />
                  <span>Inspect Photos</span>
                </button>

                <button
                  type="button"
                  disabled={!!selected3DItem.is_discontinued}
                  onClick={() => {
                    if (selected3DItem.is_discontinued) return
                    addToCart(selected3DItem.medication_id)
                    setSelected3DItem(null)
                  }}
                  className={`px-4 py-1.5 rounded-xl text-xs font-bold transition-all shadow ${
                    selected3DItem.is_discontinued
                      ? 'bg-slate-700 text-slate-400 cursor-not-allowed'
                      : 'bg-blue-600 hover:bg-blue-500 text-white'
                  }`}
                >
                  {selected3DItem.is_discontinued
                    ? 'Discontinued Formulation'
                    : `Add to Cart (₹${selected3DItem.price_inr.toFixed(2)})`}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 4-View Gallery Modal */}
      <MedicationGalleryModal
        item={selectedGalleryItem}
        isOpen={!!selectedGalleryItem}
        onClose={() => setSelectedGalleryItem(null)}
      />

      {/* Slide-over Cart & Verification Drawer */}
      {isCartOpen && (
        <div className="fixed inset-0 z-50 overflow-hidden bg-slate-950/70 backdrop-blur-sm animate-fadeIn">
          <div className="absolute inset-y-0 right-0 max-w-full flex pl-10">
            <div className="w-screen max-w-md bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col">
              {/* Drawer Header */}
              <div className="p-5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-800/50">
                <div className="flex items-center gap-2">
                  <div className="p-2 rounded-xl bg-blue-500/10 text-blue-600 dark:text-blue-400">
                    <ShoppingCart className="w-5 h-5" />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-slate-900 dark:text-white">
                      Clinical Dispensing Cart
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Automated Prescription & Safety Screening
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setIsCartOpen(false)}
                  className="p-2 text-slate-400 hover:text-slate-700 dark:hover:text-white rounded-xl hover:bg-slate-200 dark:hover:bg-slate-800 transition-colors"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Drawer Body */}
              <div className="flex-1 overflow-y-auto p-5 space-y-5">
                {isVerifyingCart && (
                  <div className="flex items-center gap-2 p-3 rounded-xl bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 text-xs border border-blue-200 dark:border-blue-800 animate-pulse">
                    <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                    <span>Verifying items against patient clinical history...</span>
                  </div>
                )}

                {verifiedCart.length === 0 ? (
                  <div className="py-16 text-center text-slate-400 space-y-3">
                    <ShoppingCart className="w-12 h-12 mx-auto stroke-[1.5] text-slate-300 dark:text-slate-600" />
                    <p className="text-sm font-medium text-slate-600 dark:text-slate-300">Your dispensing cart is empty</p>
                    <p className="text-xs text-slate-400 max-w-xs mx-auto">
                      Add medications from the catalog to run automated prescription verification and prospective interaction screening.
                    </p>
                  </div>
                ) : (
                  <>
                    {/* Cart Items List */}
                    <div className="space-y-3">
                      {verifiedCart.map((item) => {
                        const isApproved = item.approval_status === 'AUTO_APPROVED'
                        return (
                          <div
                            key={item.medication_id}
                            className={`p-4 rounded-2xl border transition-all ${
                              isApproved
                                ? 'bg-emerald-50/50 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-800/80'
                                : 'bg-rose-50/50 dark:bg-rose-950/20 border-rose-200 dark:border-rose-800/80'
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <div className="flex items-center gap-2">
                                  <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                                    {item.brand_name}
                                  </h4>
                                  <span className="text-xs font-mono px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                                    {item.strength}
                                  </span>
                                </div>
                                <p className="text-xs text-slate-500 dark:text-slate-400">
                                  {item.generic_name}
                                </p>
                              </div>

                              <button
                                type="button"
                                onClick={() => removeFromCart(item.medication_id)}
                                className="text-slate-400 hover:text-rose-500 p-1 rounded-lg transition-colors"
                              >
                                <Trash2 className="w-4 h-4" />
                              </button>
                            </div>

                            {/* Decision & Reason Badge */}
                            <div className="mt-2.5 pt-2.5 border-t border-slate-200/60 dark:border-slate-800/60 space-y-1.5">
                              <div className="flex items-center gap-1.5">
                                {isApproved ? (
                                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-400">
                                    <CheckCircle2 className="w-3.5 h-3.5" />
                                    AUTO-APPROVED DISPENSING
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-rose-700 dark:text-rose-400">
                                    <AlertCircle className="w-3.5 h-3.5" />
                                    AUTO-REJECTED: PRESCRIPTION REQUIRED
                                  </span>
                                )}
                              </div>
                              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                                {item.decision_reason}
                              </p>

                              {/* If rejected, show link to Upload Prescription */}
                              {!isApproved && (
                                <div className="pt-1">
                                  <Link
                                    to="/dashboard/upload"
                                    className="inline-flex items-center gap-1 text-xs font-bold text-rose-600 dark:text-rose-400 hover:underline"
                                  >
                                    <UploadCloud className="w-3.5 h-3.5" />
                                    <span>+ Upload Prescription Report to Verify</span>
                                  </Link>
                                </div>
                              )}
                            </div>

                            {/* Prospective Interaction Safety Warnings */}
                            {item.interaction_warnings && item.interaction_warnings.length > 0 && (
                              <div className="mt-3 p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs space-y-2">
                                <div className="flex items-center gap-1.5 text-amber-800 dark:text-amber-300 font-bold">
                                  <AlertTriangle className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
                                  <span>Prospective Safety Warning</span>
                                </div>
                                {item.interaction_warnings.map((w, wIdx) => (
                                  <p key={wIdx} className="text-[11px] text-amber-700 dark:text-amber-300/90 leading-snug">
                                    • {w.description}
                                  </p>
                                ))}

                                <label className="flex items-start gap-2 pt-1 cursor-pointer">
                                  <input
                                    type="checkbox"
                                    checked={!!acknowledgedRisks[item.medication_id]}
                                    onChange={(e) =>
                                      setAcknowledgedRisks((prev) => ({
                                        ...prev,
                                        [item.medication_id]: e.target.checked,
                                      }))
                                    }
                                    className="mt-0.5 rounded border-amber-400 text-amber-600 focus:ring-amber-500"
                                  />
                                  <span className="text-[11px] text-amber-900 dark:text-amber-200 font-semibold">
                                    I acknowledge this prospective interaction risk and have discussed it with my clinician.
                                  </span>
                                </label>
                              </div>
                            )}

                            {/* Quantity Controls and Subtotal */}
                            <div className="mt-3 flex items-center justify-between text-xs pt-2 border-t border-slate-200/40 dark:border-slate-800/40">
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => updateQuantity(item.medication_id, -1)}
                                  className="p-1 rounded bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                                >
                                  <Minus className="w-3 h-3" />
                                </button>
                                <span className="font-bold text-slate-900 dark:text-white">
                                  {item.quantity}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => updateQuantity(item.medication_id, 1)}
                                  className="p-1 rounded bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                                >
                                  <Plus className="w-3 h-3" />
                                </button>
                              </div>

                              <span className="font-bold text-slate-900 dark:text-white">
                                ₹{item.item_subtotal_inr.toFixed(2)}
                              </span>
                            </div>
                          </div>
                        )
                      })}
                    </div>

                    {/* Delivery & Address Details */}
                    <div className="space-y-3 pt-2">
                      <div>
                        <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                          Delivery Address
                        </label>
                        <textarea
                          rows={2}
                          value={deliveryAddress}
                          onChange={(e) => setDeliveryAddress(e.target.value)}
                          className="w-full text-xs p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                          Clinical Notes / Delivery Instructions (Optional)
                        </label>
                        <input
                          type="text"
                          placeholder="e.g. Please ring bell on 4th floor"
                          value={patientNotes}
                          onChange={(e) => setPatientNotes(e.target.value)}
                          className="w-full text-xs p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>
                    </div>
                  </>
                )}
              </div>

              {/* Drawer Footer */}
              {verifiedCart.length > 0 && (
                <div className="p-5 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 space-y-3">
                  {rejectedItems.length > 0 && (
                    <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2 border border-rose-200 dark:border-rose-900">
                      <AlertCircle className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400" />
                      <span>
                        {rejectedItems.length} item(s) cannot be dispensed without an active prescription report. Only approved items will be fulfilled.
                      </span>
                    </div>
                  )}

                  <div className="flex items-center justify-between text-sm">
                    <span className="text-slate-500 dark:text-slate-400">
                      Approved Total ({approvedItems.length} items):
                    </span>
                    <span className="text-xl font-extrabold text-slate-900 dark:text-white">
                      ₹{approvedTotal.toFixed(2)}
                    </span>
                  </div>

                  <button
                    type="button"
                    disabled={approvedItems.length === 0 || isSubmittingOrder}
                    onClick={handlePlaceOrder}
                    className="w-full py-3 px-4 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold text-sm transition-all shadow-md flex items-center justify-center gap-2"
                  >
                    {isSubmittingOrder ? (
                      <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    ) : (
                      <>
                        <ShieldCheck className="w-4 h-4" />
                        <span>Place Verified Pharmacy Order</span>
                        <ArrowRight className="w-4 h-4" />
                      </>
                    )}
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Order Success Modal */}
      {orderSuccess && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-md animate-fadeIn">
          <div className="relative w-full max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-2xl text-center space-y-4">
            <div className="w-16 h-16 rounded-full bg-emerald-100 dark:bg-emerald-950/80 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mx-auto shadow-sm">
              <Check className="w-8 h-8" />
            </div>

            <div>
              <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                Prescription Order Confirmed!
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Order ID: <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{orderSuccess.order_id}</span>
              </p>
            </div>

            <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-left text-xs space-y-2">
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>Items Approved & Dispensed:</span>
                <span className="font-bold text-slate-900 dark:text-white">{orderSuccess.approved_items_count}</span>
              </div>
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>Total Amount Charged:</span>
                <span className="font-bold text-slate-900 dark:text-white">₹{orderSuccess.total_amount_inr.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>Delivery Destination:</span>
                <span className="font-medium text-slate-800 dark:text-slate-200 truncate max-w-[220px]">
                  {orderSuccess.delivery_address}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 font-semibold text-xs transition-colors flex items-center justify-center gap-2"
              >
                <Printer className="w-4 h-4" />
                <span>Print Receipt</span>
              </button>
              <button
                type="button"
                onClick={() => setOrderSuccess(null)}
                className="flex-1 py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs transition-colors"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Orders History Drawer / Modal */}
      {isOrdersOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-slate-950/80 backdrop-blur-md animate-fadeIn">
          <div className="relative w-full max-w-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
            <div className="p-5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-800/50">
              <div className="flex items-center gap-2">
                <History className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Dispensing Order History & Receipts
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setIsOrdersOpen(false)}
                className="p-2 text-slate-400 hover:text-slate-700 dark:hover:text-white rounded-xl hover:bg-slate-200 dark:hover:bg-slate-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-5 flex-1 overflow-y-auto space-y-4">
              {isLoadingOrders ? (
                <div className="py-12 flex justify-center">
                  <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
                </div>
              ) : orders.length === 0 ? (
                <div className="py-12 text-center text-slate-400">
                  <FileText className="w-12 h-12 mx-auto stroke-[1.5] mb-2 text-slate-400" />
                  <p className="text-sm font-medium">No previous pharmacy orders found.</p>
                </div>
              ) : (
                orders.map((order) => (
                  <div
                    key={order.order_id}
                    className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <span className="font-mono font-bold text-xs text-blue-600 dark:text-blue-400">
                          {order.order_id}
                        </span>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          {new Date(order.created_at).toLocaleString()}
                        </p>
                      </div>
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
                        {order.status}
                      </span>
                    </div>

                    <div className="space-y-1 text-xs">
                      {order.items.map((itm, itmIdx) => (
                        <div key={itmIdx} className="flex justify-between text-slate-700 dark:text-slate-300">
                          <span>
                            {itm.quantity}x {itm.brand_name} ({itm.strength})
                          </span>
                          <span className="font-mono">₹{itm.item_subtotal_inr.toFixed(2)}</span>
                        </div>
                      ))}
                    </div>

                    <div className="pt-2 border-t border-slate-200 dark:border-slate-700/60 flex items-center justify-between text-xs font-bold text-slate-900 dark:text-white">
                      <span>Total Amount:</span>
                      <span className="text-sm font-extrabold text-blue-600 dark:text-blue-400">
                        ₹{order.total_amount_inr.toFixed(2)}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
export default PharmacyStorePage
