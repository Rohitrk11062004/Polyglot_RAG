import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '@/lib/ui/cn'

export type DotsBackgroundProps = {
  className?: string
}

export default function DotsBackground({ className }: DotsBackgroundProps) {
  const reduce = useReducedMotion()

  return (
    <div className={cn('absolute inset-0 -z-10 pointer-events-none', className)} aria-hidden="true">
      <motion.div
        className="absolute inset-0 opacity-60"
        style={{
          backgroundImage:
            'radial-gradient(circle at 1px 1px, rgba(255,255,255,0.08) 1px, transparent 0)',
          backgroundSize: '18px 18px',
        }}
        animate={
          reduce
            ? undefined
            : {
                backgroundPosition: ['0px 0px', '18px 18px'],
              }
        }
        transition={
          reduce
            ? undefined
            : {
                duration: 18,
                ease: 'linear',
                repeat: Infinity,
              }
        }
      />
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-black/10 dark:to-black/30" />
    </div>
  )
}
