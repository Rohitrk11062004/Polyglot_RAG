import { PropsWithChildren } from 'react'
import { cn } from '@/lib/ui/cn'

type Props = PropsWithChildren<{
  as?: 'button' | 'a'
  href?: string
  onClick?: () => void
  className?: string
  tone?: 'accent' | 'neutral'
  size?: 'sm' | 'md' | 'lg'
  ariaLabel?: string
}>

export function StarButton({
  as = 'button',
  href,
  onClick,
  className,
  tone = 'accent',
  size = 'md',
  ariaLabel,
  children,
}: Props) {
  const Comp: any = as
  const padding = size === 'sm' ? 'px-3 py-2 text-sm' : size === 'lg' ? 'px-6 py-3 text-base' : 'px-5 py-2.5'
  const style = {
    backgroundImage:
      tone === 'accent'
        ? 'linear-gradient(to right, rgba(16,185,129,0.95), rgba(59,130,246,0.95))'
        : 'linear-gradient(to right, rgba(255,255,255,0.12), rgba(255,255,255,0.06))',
  } as React.CSSProperties

  return (
    <Comp
      href={href}
      onClick={onClick}
      aria-label={ariaLabel}
      className={cn(
        'relative inline-flex items-center justify-center rounded-2xl font-semibold text-white shadow-[0_18px_60px_rgba(16,185,129,0.15)]',
        'focus:outline-none focus:ring-2 focus:ring-emerald-400/40',
        padding,
        className
      )}
      style={style}
    >
      <span className="relative z-10">{children}</span>
      <span className="absolute inset-0 rounded-2xl p-[1px]">
        <span className="absolute inset-0 rounded-2xl bg-[radial-gradient(circle_at_10%_10%,rgba(255,255,255,0.35),transparent_35%),radial-gradient(circle_at_90%_90%,rgba(255,255,255,0.25),transparent_40%)]" />
      </span>
      <span
        className="pointer-events-none absolute -inset-[2px] rounded-[18px]"
        style={{
          background:
            'conic-gradient(from 180deg at 50% 50%, rgba(16,185,129,0.25), transparent, rgba(59,130,246,0.25))',
          opacity: 0.65,
          filter: 'blur(8px)',
        }}
      />
    </Comp>
  )
}
