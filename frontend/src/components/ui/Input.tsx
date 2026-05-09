import { forwardRef, InputHTMLAttributes } from 'react'
import { cn } from '@/lib/ui/cn'

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {}

export const Input = forwardRef<HTMLInputElement, InputProps>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      // Light
      'w-full h-11 px-3 rounded-xl border bg-white/90 text-slate-900 placeholder:text-slate-500 border-slate-200 shadow-sm',
      // Dark
      'dark:bg-black/25 dark:text-white dark:placeholder:text-white/50 dark:border-white/10 dark:shadow-none backdrop-blur',
      // Focus
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/30 dark:focus-visible:ring-emerald-400/25',
      'transition-colors',
      className,
    )}
    {...props}
  />
))
Input.displayName = 'Input'

