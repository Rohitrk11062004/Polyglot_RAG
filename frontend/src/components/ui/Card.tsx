import { HTMLAttributes } from 'react'
import { cn } from '@/lib/ui/cn'

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-3xl border backdrop-blur',
        'border-slate-200 bg-white/90 shadow-[0_10px_40px_rgba(0,0,0,0.10)]',
        'dark:border-white/10 dark:bg-black/20 dark:shadow-[0_18px_60px_rgba(0,0,0,0.35)]',
        className,
      )}
      {...props}
    />
  )
}

export function CardHeader({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('px-6 pt-6', className)} {...props} />
}

export function CardContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('px-6 pb-6', className)} {...props} />
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={cn('text-lg font-semibold text-slate-900 dark:text-white', className)} {...props} />
}

export function CardDescription({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn('mt-1 text-sm text-slate-600 dark:text-white/70', className)} {...props} />
}

