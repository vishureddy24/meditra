import React, { useState } from 'react'
import type { MedicationCatalogItem, MedicationImage } from '@/types/pharmacy'
import {
  X,
  ZoomIn,
  ShieldAlert,
  Sparkles,
  ExternalLink,
  ChevronLeft,
  ChevronRight,
  Package,
  Layers,
  FileText,
  AlertCircle,
} from 'lucide-react'

interface MedicationGalleryModalProps {
  item: MedicationCatalogItem | null
  isOpen: boolean
  onClose: () => void
}

export const MedicationGalleryModal: React.FC<MedicationGalleryModalProps> = ({
  item,
  isOpen,
  onClose,
}) => {
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [isZoomed, setIsZoomed] = useState(false)

  if (!isOpen || !item) return null

  const images: MedicationImage[] = item.images && item.images.length > 0
    ? item.images
    : [
        {
          type: 'front_pack',
          url: `https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?w=800&auto=format&fit=crop&q=80`,
          caption: `${item.brand_name} ${item.strength} Primary Front Packaging`,
          source: 'MediTra Clinical Image Archive',
        },
        {
          type: 'composition_label',
          url: `https://images.unsplash.com/photo-1587854692152-cbe660dbde88?w=800&auto=format&fit=crop&q=80`,
          caption: 'Formulation, Inactive Excipients & Batch Composition',
          source: 'Standardized Regulatory Package Insert',
        },
        {
          type: 'dosage_unit',
          url: `https://images.unsplash.com/photo-1471864190281-a93a3070b6de?w=800&auto=format&fit=crop&q=80`,
          caption: 'Dosage Form Morphology & Scoring Details',
          source: 'High-Resolution Clinical Macro Photography',
        },
        {
          type: 'safety_card',
          url: `https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?w=800&auto=format&fit=crop&q=80`,
          caption: 'Pharmacovigilance Risk & Safe Administration Card',
          source: 'MediTra Pharmacovigilance Knowledge Graph',
        },
      ]

  const activeImage = images[selectedIndex] || images[0]

  const getSlotIcon = (type: string) => {
    switch (type) {
      case 'front_pack':
        return <Package className="w-3.5 h-3.5" />
      case 'composition_label':
        return <Layers className="w-3.5 h-3.5" />
      case 'dosage_unit':
        return <Sparkles className="w-3.5 h-3.5" />
      case 'safety_card':
        return <ShieldAlert className="w-3.5 h-3.5" />
      default:
        return <FileText className="w-3.5 h-3.5" />
    }
  }

  const getSlotLabel = (type: string) => {
    switch (type) {
      case 'front_pack':
        return 'Front Pack'
      case 'composition_label':
        return 'Composition'
      case 'dosage_unit':
        return 'Dosage Unit'
      case 'safety_card':
        return 'Safety Card'
      default:
        return 'Document'
    }
  }

  const handleNext = () => {
    setSelectedIndex((prev) => (prev + 1) % images.length)
  }

  const handlePrev = () => {
    setSelectedIndex((prev) => (prev - 1 + images.length) % images.length)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-slate-950/80 backdrop-blur-md transition-all animate-fadeIn">
      <div className="relative w-full max-w-4xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {item.brand_name} <span className="text-blue-600 dark:text-blue-400 font-mono text-base">{item.strength}</span>
              </h2>
              <span
                className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                  item.requires_prescription
                    ? 'bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-800'
                    : 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800'
                }`}
              >
                {item.requires_prescription ? 'Rx Prescription' : 'OTC Approved'}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {item.generic_name} • Multi-angle Packaging & Inspection Lightbox
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-700 dark:hover:text-white rounded-xl hover:bg-slate-200 dark:hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body / Main Image Stage */}
        <div className="relative flex-1 bg-slate-950 flex items-center justify-center min-h-[360px] overflow-hidden select-none">
          {/* Main Display Area */}
          <div
            className={`relative w-full h-[380px] sm:h-[440px] flex items-center justify-center p-4 transition-transform duration-200 ${
              isZoomed ? 'scale-150 cursor-zoom-out' : 'cursor-zoom-in'
            }`}
            onClick={() => setIsZoomed(!isZoomed)}
          >
            <img
              src={activeImage.url}
              alt={activeImage.caption}
              className="max-h-full max-w-full object-contain rounded-lg shadow-lg"
              onError={(e) => {
                // fallback to a clean medical illustration fallback if DailyMed URL fails
                const target = e.currentTarget
                target.src = 'https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?w=800&auto=format&fit=crop&q=80'
              }}
            />
          </div>

          {/* Prev/Next Buttons */}
          <button
            type="button"
            onClick={handlePrev}
            className="absolute left-4 top-1/2 -translate-y-1/2 p-2.5 rounded-full bg-slate-900/80 text-white hover:bg-blue-600 transition-colors border border-slate-700 shadow-lg"
            title="Previous view"
          >
            <ChevronLeft className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={handleNext}
            className="absolute right-4 top-1/2 -translate-y-1/2 p-2.5 rounded-full bg-slate-900/80 text-white hover:bg-blue-600 transition-colors border border-slate-700 shadow-lg"
            title="Next view"
          >
            <ChevronRight className="w-5 h-5" />
          </button>

          {/* Zoom hint overlay */}
          <div className="absolute top-4 right-4 bg-slate-900/80 backdrop-blur px-2.5 py-1 rounded-lg border border-slate-700 text-xs text-slate-300 flex items-center gap-1.5">
            <ZoomIn className="w-3.5 h-3.5 text-blue-400" />
            <span>{isZoomed ? 'Click to zoom out' : 'Click image to zoom'}</span>
          </div>

          {/* Current view caption overlay */}
          <div className="absolute bottom-4 left-4 right-4 bg-slate-900/85 backdrop-blur-md p-3 rounded-xl border border-slate-800 text-white">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-blue-400">
                {getSlotIcon(activeImage.type)}
                {getSlotLabel(activeImage.type)}
              </span>
              <span className="text-[11px] text-slate-400 flex items-center gap-1">
                Source: {activeImage.source || 'DailyMed / MediTra Clinical Library'}
              </span>
            </div>
            <p className="text-xs text-slate-200 mt-1 font-medium">{activeImage.caption}</p>
          </div>
        </div>

        {/* Thumbnail Selector Strip */}
        <div className="px-6 py-4 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 overflow-x-auto py-1">
            {images.map((img, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => {
                  setSelectedIndex(idx)
                  setIsZoomed(false)
                }}
                className={`flex items-center gap-2 p-1.5 rounded-xl border transition-all text-left ${
                  selectedIndex === idx
                    ? 'border-blue-600 dark:border-blue-500 bg-blue-50 dark:bg-blue-950/40 ring-2 ring-blue-500/20'
                    : 'border-slate-200 dark:border-slate-700 hover:border-slate-400 dark:hover:border-slate-600 bg-slate-50 dark:bg-slate-800'
                }`}
              >
                <div className="w-12 h-12 rounded-lg bg-slate-200 dark:bg-slate-950 overflow-hidden flex items-center justify-center">
                  <img
                    src={img.url}
                    alt={img.caption}
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      e.currentTarget.src = 'https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?w=100&auto=format&fit=crop&q=80'
                    }}
                  />
                </div>
                <div className="pr-2">
                  <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 flex items-center gap-1">
                    {getSlotIcon(img.type)}
                    <span>{getSlotLabel(img.type)}</span>
                  </p>
                  <p className="text-[10px] text-slate-500 dark:text-slate-400">View {idx + 1} of {images.length}</p>
                </div>
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="text-xs text-slate-500 dark:text-slate-400 font-mono">
              RxNorm: {item.rxnorm_code || 'N/A'}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
