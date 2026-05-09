import { forwardRef } from 'react'
import { cn } from '@/lib/ui/cn'

interface SwitchProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label?: string
}

export const Switch = forwardRef<HTMLInputElement, SwitchProps>(({ className, label, ...props }, ref) => (
  <label className={cn('inline-flex items-center gap-2 cursor-pointer select-none', className)}>
    <input ref={ref} type="checkbox" className="peer sr-only" {...props} />
    <span className="w-10 h-6 rounded-full bg-slate-300 peer-checked:bg-emerald-500 transition-colors relative border border-slate-200 dark:bg-white/15 dark:border-white/10">
      <span className="absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow transition-all peer-checked:translate-x-4" />
    </span>
    {label && <span className="text-sm text-slate-700 dark:text-white/80">{label}</span>}
  </label>
))
Switch.displayName = 'Switch'
