import React, { useState } from 'react'
import {
  AlertTriangle,
  ShieldAlert,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  BookOpen,
  Info,
  Layers,
  Activity,
  CheckCircle2,
  FileCheck2,
  AlertOctagon,
  Clock,
  Sparkles,
  Search,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { EvidenceCardItem, CitationItem } from '@/services/chatService'

interface EvidenceCardProps {
  card: EvidenceCardItem
  matchingCitations?: CitationItem[]
}

export const EvidenceCard: React.FC<EvidenceCardProps> = ({ card, matchingCitations = [] }) => {
  const [expanded, setExpanded] = useState(false)

  const sev = (card.clinical_severity || 'unknown').toLowerCase()
  const quality = (card.evidence_quality || 'INSUFFICIENT').toUpperCase()
  const clinStatus = (card.clinical_evidence_status || 'VERIFIED').toUpperCase()
  const srcStatus = (card.source_record_status || 'VERIFIED').toUpperCase()
  const patStatus = (card.patient_specific_validation_status || 'CONFIRMED_ACTIVE').toUpperCase()
  const exposureStatus = (card.patient_exposure_status || '').toUpperCase()
  const etype = (card.evidence_type || '').toLowerCase()
  const detected = Boolean(card.interaction_detected)

  // 4-Tier Aspirin + Asthma Check
  const entitiesStr = card.entities.join(' ').toLowerCase()
  const isAspirinQuery = entitiesStr.includes('aspirin') || entitiesStr.includes('asa')
  const isAsthmaQuery = entitiesStr.includes('asthma') || entitiesStr.includes('aerd') || entitiesStr.includes('samter')
  const isAerdSpecific =
    etype === 'clinical_contraindication' ||
    entitiesStr.includes('aerd') ||
    entitiesStr.includes('samter') ||
    entitiesStr.includes('aspirin-exacerbated') ||
    entitiesStr.includes('aspirin-induced')
  const isSuspectedAspirin = etype === 'suspected_sensitivity_precaution' || entitiesStr.includes('suspected')
  const isHistoricalAspirin = etype === 'historical_sensitivity_precaution' || entitiesStr.includes('historical')
  const isOrdinaryAsthma = isAspirinQuery && isAsthmaQuery && !isAerdSpecific && !isSuspectedAspirin && !isHistoricalAspirin

  // Severity styling (Decoupled from evidence quality)
  const getSeverityBadge = () => {
    switch (sev) {
      case 'major':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/20 px-2 py-0.5 text-xs font-bold text-rose-300">
            <AlertOctagon className="h-3 w-3 text-rose-400" />
            Major Severity
          </span>
        )
      case 'moderate':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/20 px-2 py-0.5 text-xs font-semibold text-amber-300">
            <AlertTriangle className="h-3 w-3 text-amber-400" />
            Moderate Severity
          </span>
        )
      case 'minor':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-blue-500/40 bg-blue-500/20 px-2 py-0.5 text-xs font-medium text-blue-300">
            <Info className="h-3 w-3 text-blue-400" />
            Minor Severity
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-slate-600/40 bg-slate-700/20 px-2 py-0.5 text-xs text-slate-300">
            Unknown Severity
          </span>
        )
    }
  }

  // Evidence Quality styling
  const getQualityBadge = () => {
    switch (quality) {
      case 'HIGH':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/20 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
            <CheckCircle2 className="h-3 w-3 text-emerald-400" />
            High Quality Evidence
          </span>
        )
      case 'MODERATE':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-cyan-500/40 bg-cyan-500/20 px-2 py-0.5 text-[11px] font-medium text-cyan-300">
            <Activity className="h-3 w-3 text-cyan-400" />
            Moderate Quality
          </span>
        )
      case 'LOW':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-purple-500/40 bg-purple-500/20 px-2 py-0.5 text-[11px] font-medium text-purple-300">
            Low Quality
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-slate-600/40 bg-slate-700/20 px-2 py-0.5 text-[11px] text-slate-400">
            Insufficient Evidence
          </span>
        )
    }
  }

  // Clinical Evidence Status Badge
  const getClinicalStatusBadge = () => {
    switch (clinStatus) {
      case 'VERIFIED':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-teal-500/40 bg-teal-500/15 px-2 py-0.5 text-[11px] font-medium text-teal-300">
            <FileCheck2 className="h-3 w-3 text-teal-400" />
            Status: Verified
          </span>
        )
      case 'REVIEW_REQUIRED':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-300">
            <Clock className="h-3 w-3 text-amber-400" />
            Status: Review Required
          </span>
        )
      case 'UNCERTAIN':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-yellow-500/40 bg-yellow-500/15 px-2 py-0.5 text-[11px] font-medium text-yellow-300">
            Status: Uncertain
          </span>
        )
      case 'NOT_FOUND':
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-zinc-600/40 bg-zinc-700/20 px-2 py-0.5 text-[11px] text-zinc-400">
            <Search className="h-3 w-3 text-zinc-400" />
            Status: Not Found
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-md border border-slate-600/40 bg-slate-700/20 px-2 py-0.5 text-[11px] text-slate-400">
            Status: {clinStatus}
          </span>
        )
    }
  }

  // Patient Exposure Status
  const getExposureStatusBadge = () => {
    if (!exposureStatus && !patStatus) return null
    const displayStatus = exposureStatus || patStatus
    let colorClass = 'border-slate-500/40 bg-slate-600/15 text-slate-300'
    if (displayStatus.includes('CURRENT') || displayStatus.includes('CONFIRMED_ACTIVE')) {
      colorClass = 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300 font-semibold'
    } else if (displayStatus.includes('REPORTED')) {
      colorClass = 'border-blue-500/40 bg-blue-500/15 text-blue-300'
    } else if (displayStatus.includes('HISTORICAL')) {
      colorClass = 'border-purple-500/40 bg-purple-500/15 text-purple-300'
    } else if (displayStatus.includes('DISCONTINUED') || displayStatus.includes('EXCLUDED')) {
      colorClass = 'border-rose-500/40 bg-rose-500/15 text-rose-300'
    } else if (displayStatus.includes('PROPOSED')) {
      colorClass = 'border-amber-500/40 bg-amber-500/15 text-amber-300'
    }

    return (
      <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] ${colorClass}`}>
        <Layers className="h-3 w-3" />
        Exposure: {displayStatus}
      </span>
    )
  }

  // Determine Citations list
  const allCitations: CitationItem[] = [...matchingCitations]
  if (card.sources && card.sources.length > 0) {
    card.sources.forEach((s, idx) => {
      const citeId = `src_inline_${card.card_id}_${idx}`
      if (!allCitations.some((c) => c.pmid === s.pmid || c.source_url === s.source_url)) {
        allCitations.push({
          citation_id: citeId,
          source_name: s.source_name || s.source_organization || 'Clinical Database',
          document_title: s.document_title || s.title || 'Curated Interaction Monograph',
          source_organization: s.source_organization,
          source_identifier: s.source_identifier,
          pmid: s.pmid,
          source_url: s.source_url,
        })
      }
    })
  }

  return (
    <div
      className={`my-3 overflow-hidden rounded-xl border backdrop-blur-md transition shadow-md ${
        isAerdSpecific
          ? 'border-rose-500/50 bg-rose-950/20'
          : isOrdinaryAsthma
          ? 'border-blue-500/40 bg-slate-900/80'
          : detected
          ? sev === 'major'
            ? 'border-rose-500/40 bg-slate-900/90'
            : 'border-amber-500/40 bg-slate-900/90'
          : 'border-white/15 bg-slate-900/70'
      }`}
    >
      {/* 4-Tier Aspirin + Asthma Distinct Alert Banner */}
      {isAerdSpecific && (
        <div className="border-b border-rose-500/30 bg-rose-500/20 px-4 py-2.5 text-xs text-rose-200">
          <div className="flex items-center gap-2 font-bold text-rose-300">
            <AlertOctagon className="h-4 w-4 shrink-0 text-rose-400" />
            <span>STRICT CLINICAL CONTRAINDICATION: Aspirin-Exacerbated Respiratory Disease (AERD)</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-rose-200/90">
            Aspirin and non-selective NSAIDs are <strong>absolutely contraindicated</strong>. Unchecked shunting of arachidonic acid to the 5-lipoxygenase pathway triggers severe, potentially life-threatening bronchoconstriction. Avoid all non-selective COX-1 inhibitors.
          </p>
        </div>
      )}

      {isOrdinaryAsthma && (
        <div className="border-b border-blue-500/30 bg-blue-500/15 px-4 py-2.5 text-xs text-blue-200">
          <div className="flex items-center gap-2 font-bold text-blue-300">
            <Info className="h-4 w-4 shrink-0 text-blue-400" />
            <span>PRECAUTIONARY MONITORING: Ordinary Asthma (AERD Contraindication Negated)</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-blue-200/90">
            Ordinary asthma alone does <strong>NOT</strong> establish an AERD contraindication. Approximately 90–95% of asthmatic patients tolerate aspirin safely in the absence of AERD or documented aspirin hypersensitivity. Routine clinical inquiry is advised before administration.
          </p>
        </div>
      )}

      {isSuspectedAspirin && (
        <div className="border-b border-amber-500/30 bg-amber-500/15 px-4 py-2.5 text-xs text-amber-200">
          <div className="flex items-center gap-2 font-bold text-amber-300">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
            <span>SUSPECTED SENSITIVITY PRECAUTION: Specialist Challenge Required</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-amber-200/90">
            Suspected aspirin sensitivity requires precautionary withholding pending formal allergy evaluation or monitored oral provocation challenge. Do not classify as confirmed contraindication without specialist diagnosis.
          </p>
        </div>
      )}

      {isHistoricalAspirin && (
        <div className="border-b border-purple-500/30 bg-purple-500/15 px-4 py-2.5 text-xs text-purple-200">
          <div className="flex items-center gap-2 font-bold text-purple-300">
            <Clock className="h-4 w-4 shrink-0 text-purple-400" />
            <span>HISTORICAL ADVERSE REACTION: Clinician Chart Review Required</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-purple-200/90">
            Documented prior adverse reaction: requires clinician chart review to differentiate true respiratory hypersensitivity from pharmacological dyspepsia/gastritis.
          </p>
        </div>
      )}

      {/* Card Header & Entity Title */}
      <div className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              <Sparkles className="h-3.5 w-3.5" />
            </span>
            <h4 className="text-sm font-bold text-white">
              {card.entities.join(' ⟷ ') || 'Clinical Exposure Pair'}
            </h4>
          </div>

          <Badge
            variant="outline"
            className="border-white/20 bg-white/5 text-[10px] uppercase tracking-wider text-white/70"
          >
            {card.interaction_type.replace('_', ' ')}
          </Badge>
        </div>

        {/* Decoupled Badges Grid */}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {getSeverityBadge()}
          {getQualityBadge()}
          {getClinicalStatusBadge()}
          {getExposureStatusBadge()}
        </div>

        {/* Clinical Effects & Management */}
        <div className="mt-3.5 space-y-2 text-xs">
          {card.clinical_effect && (
            <div className="rounded-lg bg-white/5 p-2.5 border border-white/5">
              <span className="font-semibold text-white/90">Clinical Effect: </span>
              <span className="text-white/80 leading-relaxed">{card.clinical_effect}</span>
            </div>
          )}

          {card.mechanism && (
            <div className="rounded-lg bg-white/5 p-2.5 border border-white/5">
              <span className="font-semibold text-emerald-300">Pharmacological Mechanism: </span>
              <span className="text-white/80 leading-relaxed">{card.mechanism}</span>
            </div>
          )}

          {card.clinical_management && (
            <div className="rounded-lg bg-emerald-950/20 p-2.5 border border-emerald-500/20">
              <span className="font-semibold text-emerald-400">Clinical Management Guidance: </span>
              <span className="text-emerald-200/90 leading-relaxed">{card.clinical_management}</span>
            </div>
          )}

          {card.clinical_claim && (
            <div className="text-[11px] text-white/60 italic px-1">
              Claim: {card.clinical_claim}
            </div>
          )}
        </div>

        {/* Citations Expandable Section */}
        {allCitations.length > 0 && (
          <div className="mt-3.5 pt-3 border-t border-white/10">
            <button
              type="button"
              onClick={() => setExpanded(!expanded)}
              className="flex w-full items-center justify-between text-xs font-semibold text-white/70 hover:text-emerald-300 transition"
            >
              <span className="flex items-center gap-1.5">
                <BookOpen className="h-3.5 w-3.5 text-emerald-400" />
                Verified Clinical Citations & Literature ({allCitations.length})
              </span>
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5 text-white/50" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5 text-white/50" />
              )}
            </button>

            {expanded && (
              <div className="mt-2.5 space-y-2 rounded-lg bg-slate-950/50 p-3 border border-white/10 text-xs">
                {allCitations.map((cite, cIdx) => (
                  <div
                    key={cite.citation_id || cIdx}
                    className="border-b border-white/5 pb-2.5 last:border-0 last:pb-0"
                  >
                    <div className="flex flex-wrap items-baseline justify-between gap-1">
                      <span className="font-bold text-white/90">
                        {cIdx + 1}. {cite.source_name}
                      </span>
                      {cite.pmid && (
                        <span className="rounded bg-teal-500/10 px-1.5 py-0.2 text-[10px] font-mono text-teal-300 border border-teal-500/30">
                          PMID: {cite.pmid}
                        </span>
                      )}
                    </div>

                    <div className="text-[11px] text-white/70 mt-0.5">{cite.document_title}</div>

                    {cite.source_url ? (
                      <a
                        href={cite.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-1 inline-flex items-center gap-1 text-[11px] text-emerald-400 hover:text-emerald-300 hover:underline transition"
                      >
                        <span>View verified evidence source</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : (
                      <div className="text-[10px] text-white/40 italic mt-0.5">
                        Curated database monograph (Primary literature citation not indexed)
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
