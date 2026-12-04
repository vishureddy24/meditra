import React from 'react'
import { AlertCircle, HelpCircle, ShieldAlert } from 'lucide-react'

interface NotFoundDisclosureBannerProps {
  customMessage?: string
}

export const NotFoundDisclosureBanner: React.FC<NotFoundDisclosureBannerProps> = ({
  customMessage,
}) => {
  return (
    <div className="my-3 rounded-xl border border-amber-500/30 bg-amber-950/20 p-3.5 backdrop-blur-md">
      <div className="flex items-start gap-3">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-amber-500/20 text-amber-400 border border-amber-500/30">
          <ShieldAlert className="h-4 w-4" />
        </div>
        <div className="space-y-1 text-xs">
          <div className="flex items-center gap-1.5 font-bold text-amber-300">
            <span>Mandatory Clinical Scope Disclosure: Absence of Evidence ≠ Proof of Safety</span>
          </div>
          <p className="leading-relaxed text-amber-200/80">
            {customMessage ||
              'No documented interaction was recorded in DrugBank 6.0 or CTD reference databases for the queried substances. Absence of an interaction record does NOT guarantee clinical safety. Rare idiosyncratic responses, individual genetic polymorphisms, and unstudied combinations may still pose clinical risks. Please consult your physician or pharmacist.'}
          </p>
        </div>
      </div>
    </div>
  )
}
