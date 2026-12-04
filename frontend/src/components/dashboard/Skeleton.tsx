import { cn } from '@/lib/utils'

interface SkeletonProps {
  className?: string
  style?: React.CSSProperties
}

export const Skeleton = ({ className, style }: SkeletonProps) => (
  <div
    className={cn(
      'animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800/60',
      className,
    )}
    style={style}
  />
)

export const CardSkeleton = ({ rows = 3 }: { rows?: number }) => (
  <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4 shadow-sm">
    <Skeleton className="h-5 w-1/3" />
    {Array.from({ length: rows }).map((_, i) => (
      <Skeleton key={i} className="h-4 w-full" style={{ width: `${70 + (i % 3) * 10}%` }} />
    ))}
  </div>
)

export const StatSkeleton = () => (
  <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3 shadow-sm">
    <Skeleton className="h-10 w-10 rounded-xl" />
    <Skeleton className="h-7 w-16 mt-4" />
    <Skeleton className="h-4 w-24" />
  </div>
)
