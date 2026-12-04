import { cn } from '@/lib/utils'
import type { RiskLevel, InteractionSeverity } from '@/types/health'

type Level = RiskLevel | InteractionSeverity

const configs: Record<Level, { label: string; classes: string; dot: string }> = {
  low: {
    label: 'Low',
    classes: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    dot: 'bg-emerald-500 dark:bg-emerald-400',
  },
  moderate: {
    label: 'Moderate',
    classes: 'border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-yellow-300',
    dot: 'bg-amber-500 dark:bg-yellow-400',
  },
  high: {
    label: 'High',
    classes: 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300',
    dot: 'bg-rose-500 dark:bg-rose-400',
  },
  critical: {
    label: 'Critical',
    classes: 'border-red-600/40 bg-red-600/15 text-red-800 dark:text-red-200 font-bold',
    dot: 'bg-red-600 dark:bg-red-500',
  },
}

export const RiskBadge = ({
  level,
  className,
}: {
  level: Level
  className?: string
}) => {
  const cfg = configs[level] ?? configs.low
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold select-none',
        cfg.classes,
        className,
      )}
    >
      <span className={cn('h-1.5 w-1.5 rounded-full', cfg.dot)} />
      {cfg.label}
    </span>
  )
}
