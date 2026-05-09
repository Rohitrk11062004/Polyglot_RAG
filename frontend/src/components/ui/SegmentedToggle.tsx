import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '@/lib/ui/cn'

export type SegmentedOption<T extends string> = {
  value: T
  label: string
}

export type SegmentedToggleProps<T extends string> = {
  value: T
  onChange: (v: T) => void
  options: Array<SegmentedOption<T>>
  className?: string
}

export default function SegmentedToggle<T extends string>({
  value,
  onChange,
  options,
  className,
}: SegmentedToggleProps<T>) {
  const reduce = useReducedMotion()

  const idx = Math.max(0, options.findIndex((o) => o.value === value))
  const w = 100 / Math.max(1, options.length)

  return (
    <div
      className={cn(
        'relative inline-flex items-center rounded-2xl border border-slate-200 bg-white/80 p-1 backdrop-blur',
        'dark:border-white/10 dark:bg-black/30',
        className
      )}
      role="tablist"
      aria-label="Mode"
    >
      {!reduce ? (
        <motion.div
          className="absolute top-1 bottom-1 rounded-xl bg-slate-900 dark:bg-white"
          style={{ width: `${w}%` }}
          animate={{ left: `${idx * w}%` }}
          transition={{ type: 'spring', stiffness: 450, damping: 32 }}
          aria-hidden="true"
        />
      ) : null}

      {options.map((opt) => {
        const active = opt.value === value
        return (
          <button
            key={opt.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(opt.value)}
            className={cn(
              'relative z-10 px-3 py-2 text-sm rounded-xl transition-colors',
              'min-w-[9.5rem] sm:min-w-[10.5rem]',
              active
                ? 'text-white dark:text-black'
                : 'text-slate-700 hover:bg-slate-100 dark:text-white/80 dark:hover:bg-white/10'
            )}
          >
            {opt.label}
          </button>
        )
      })}
    </div>
  )
}
