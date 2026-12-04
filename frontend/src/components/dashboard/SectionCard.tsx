import { type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { cn } from '@/lib/utils'

interface SectionCardProps {
  title: string
  subtitle?: string
  icon?: ReactNode
  children: ReactNode
  className?: string
  delay?: number
  action?: ReactNode
}

export const SectionCard = ({
  title,
  subtitle,
  icon,
  children,
  className,
  delay = 0,
  action,
}: SectionCardProps) => (
  <motion.div
    initial={{ opacity: 0, y: 18 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.45, delay, ease: 'easeOut' }}
    className={cn(
      'rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 shadow-sm backdrop-blur-sm transition-colors',
      className,
    )}
  >
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800/80 px-6 py-4">
      <div className="flex items-center gap-3">
        {icon && (
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-meditra-500/10 dark:bg-meditra-500/15 text-meditra-600 dark:text-meditra-400">
            {icon}
          </div>
        )}
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{title}</h3>
          {subtitle && (
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>
          )}
        </div>
      </div>
      {action && <div className="flex-shrink-0">{action}</div>}
    </div>
    <div className="p-6">{children}</div>
  </motion.div>
)
