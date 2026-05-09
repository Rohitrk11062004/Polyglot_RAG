import { ButtonHTMLAttributes, forwardRef } from 'react'
import { cn } from '@/lib/ui/cn'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'
type Size = 'sm' | 'md' | 'lg'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
  loading?: boolean
}

const base =
  'inline-flex items-center justify-center rounded-xl font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-0 disabled:opacity-60 disabled:pointer-events-none shadow-sm'

const variants: Record<Variant, string> = {
  primary:
    'bg-slate-900 text-white hover:bg-slate-800 focus-visible:ring-slate-400 dark:bg-white dark:text-black dark:hover:bg-white/95 dark:focus-visible:ring-white/40',
  secondary:
    'border border-slate-200 bg-white/80 text-slate-900 hover:bg-white focus-visible:ring-slate-300 dark:border-white/10 dark:bg-black/25 dark:text-white/90 dark:hover:bg-black/35 backdrop-blur',
  ghost: 'bg-transparent text-slate-900 hover:bg-slate-100 dark:text-white/85 dark:hover:bg-white/10',
  danger: 'bg-rose-600 text-white hover:bg-rose-700',
}

const sizes: Record<Size, string> = {
  sm: 'h-9 px-3 text-sm',
  md: 'h-11 px-4 text-sm',
  lg: 'h-12 px-5 text-base',
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'primary', size = 'md', loading, children, ...props }, ref) => (
    <button ref={ref} className={cn(base, variants[variant], sizes[size], className)} {...props}>
      {loading ? '...' : children}
    </button>
  )
)
Button.displayName = 'Button'
