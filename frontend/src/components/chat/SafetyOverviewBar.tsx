import React from 'react'
import { ShieldCheck, ShieldAlert, AlertTriangle, CheckCircle2, Search, Database } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { SafetyMetadata } from '@/services/chatService'

interface SafetyOverviewBarProps {
  metadata: SafetyMetadata
}

export const SafetyOverviewBar: React.FC<SafetyOverviewBarProps> = ({ metadata }) => {
  const isAuth = metadata.evaluation_context === 'AUTHENTICATED_PATIENT'
  const hasContraindication = metadata.contains_contraindication
  const activeCount = metadata.total_active_interactions
  const notFoundCount = metadata.total_not_found_pairs
  const verifiedCount = metadata.total_verified_findings

  return (
    <div className="mb-4 rounded-xl border border-white/10 bg-slate-950/60 p-3 shadow-inner">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2">
          {hasContraindication ? (
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-rose-500/20 text-rose-400 border border-rose-500/30">
              <AlertTriangle className="h-3.5 w-3.5" />
            </span>
          ) : activeCount > 0 ? (
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-amber-500/20 text-amber-400 border border-amber-500/30">
              <ShieldAlert className="h-3.5 w-3.5" />
            </span>
          ) : (
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              <ShieldCheck className="h-3.5 w-3.5" />
            </span>
          )}
          <span className="text-xs font-bold uppercase tracking-wider text-white/90">
            Clinical Safety Intelligence
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Badge
            variant="outline"
            className={`text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 border ${
              isAuth
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                : 'border-amber-500/40 bg-amber-500/10 text-amber-300'
            }`}
          >
            {isAuth ? 'Authenticated Patient Context' : 'Synthetic Engineering Fixture'}
          </Badge>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs">
        {hasContraindication && (
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 font-bold text-rose-300">
            <AlertTriangle className="h-3.5 w-3.5 text-rose-400" />
            Contraindication Flagged
          </span>
        )}

        <span
          className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 ${
            activeCount > 0
              ? 'border-amber-500/30 bg-amber-500/10 text-amber-300 font-semibold'
              : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
          }`}
        >
          {activeCount > 0 ? (
            <>
              <ShieldAlert className="h-3 w-3 text-amber-400" />
              {activeCount} Active Interaction{activeCount !== 1 ? 's' : ''}
            </>
          ) : (
            <>
              <CheckCircle2 className="h-3 w-3 text-emerald-400" />
              0 Active Interactions
            </>
          )}
        </span>

        {verifiedCount > 0 && (
          <span className="inline-flex items-center gap-1 rounded-lg border border-teal-500/30 bg-teal-500/10 px-2 py-1 text-teal-300">
            <Database className="h-3 w-3 text-teal-400" />
            {verifiedCount} Verified Finding{verifiedCount !== 1 ? 's' : ''}
          </span>
        )}

        {notFoundCount > 0 && (
          <span className="inline-flex items-center gap-1 rounded-lg border border-zinc-500/30 bg-zinc-500/10 px-2 py-1 text-zinc-300">
            <Search className="h-3 w-3 text-zinc-400" />
            {notFoundCount} Database Pair{notFoundCount !== 1 ? 's' : ''} Not Found
          </span>
        )}
      </div>
    </div>
  )
}
