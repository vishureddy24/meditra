import React from 'react'
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react'

export interface FormFeedbackBannerProps {
  type: 'success' | 'error' | 'info'
  message: string
  details?: string
  onDismiss?: () => void
  className?: string
}

export const FormFeedbackBanner: React.FC<FormFeedbackBannerProps> = ({
  type,
  message,
  details,
  onDismiss,
  className = ''
}) => {
  if (!message) return null

  const isSuccess = type === 'success'
  const isError = type === 'error'

  return (
    <div
      role={isError ? 'alert' : 'status'}
      className={`flex items-start gap-3 rounded-xl p-3.5 text-sm transition-all ${
        isSuccess
          ? 'border border-emerald-500/20 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300'
          : isError
          ? 'border border-rose-500/20 bg-rose-500/10 text-rose-800 dark:text-rose-300'
          : 'border border-sky-500/20 bg-sky-500/10 text-sky-800 dark:text-sky-300'
      } ${className}`}
    >
      <div className="shrink-0 mt-0.5">
        {isSuccess ? (
          <CheckCircle2 className="h-4 w-4 text-emerald-500" />
        ) : isError ? (
          <AlertCircle className="h-4 w-4 text-rose-500" />
        ) : (
          <Info className="h-4 w-4 text-sky-500" />
        )}
      </div>

      <div className="flex-1 min-w-0">
        <p className="font-semibold leading-snug">{message}</p>
        {details && <p className="mt-0.5 text-xs opacity-90 leading-relaxed">{details}</p>}
      </div>

      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="shrink-0 rounded p-1 opacity-70 hover:opacity-100 transition-opacity"
          aria-label="Dismiss banner"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  )
}

export default FormFeedbackBanner
