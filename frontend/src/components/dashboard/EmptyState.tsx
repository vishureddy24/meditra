import { type ReactNode } from 'react'
import { Upload } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'

interface EmptyStateProps {
  icon?: ReactNode
  title: string
  description: string
  action?: boolean
  actionLabel?: string
  actionHref?: string
}

export const EmptyState = ({
  icon,
  title,
  description,
  action = false,
  actionLabel = 'Upload Report',
  actionHref = '/dashboard/upload',
}: EmptyStateProps) => {
  const navigate = useNavigate()
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-10 text-center">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 dark:bg-slate-800/60 border border-slate-200/60 dark:border-slate-700/50">
        {icon ?? <Upload className="h-7 w-7 text-slate-400 dark:text-slate-500" />}
      </div>
      <div>
        <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-xs">{description}</p>
      </div>
      {action && (
        <Button
          size="sm"
          variant="outline"
          onClick={() => navigate(actionHref)}
          className="mt-2 border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
        >
          {actionLabel}
        </Button>
      )}
    </div>
  )
}
