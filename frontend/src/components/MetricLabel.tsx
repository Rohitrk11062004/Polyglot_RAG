import { Info } from 'lucide-react'
import { cn } from '@/lib/ui/cn'

type MetricLabelProps = {
  label: string
  help: string
  className?: string
}

export default function MetricLabel({ label, help, className }: MetricLabelProps) {
  return (
    <span className={cn('inline-flex items-center gap-1', className)}>
      <span>{label}</span>
      <span title={help} aria-label={help} className="inline-flex cursor-help text-slate-500 dark:text-white/60">
        <Info className="h-3.5 w-3.5" />
      </span>
    </span>
  )
}
