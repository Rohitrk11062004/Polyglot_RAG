import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '@/lib/ui/cn'

export type AuroraBackgroundProps = {
  className?: string
}

// React-Bits-inspired aurora: subtle, volumetric gradients.
// Pure CSS + framer-motion (no WebGL), designed to sit behind content.
export default function AuroraBackground({ className }: AuroraBackgroundProps) {
  const reduce = useReducedMotion()

  return (
    <div
      className={cn(
        'absolute inset-0 -z-10 overflow-hidden pointer-events-none',
        className
      )}
      aria-hidden="true"
    >
      <motion.div
        className="absolute -inset-[35%] opacity-60 blur-3xl"
        style={{
          background:
            'radial-gradient(60% 50% at 30% 30%, rgba(16,185,129,0.35), transparent 60%),' +
            'radial-gradient(55% 45% at 70% 40%, rgba(59,130,246,0.28), transparent 60%),' +
            'radial-gradient(50% 45% at 55% 75%, rgba(168,85,247,0.22), transparent 60%)',
        }}
        animate={
          reduce
            ? undefined
            : {
                transform: [
                  'translate3d(-2%, -1%, 0) scale(1.02)',
                  'translate3d(2%, 1%, 0) scale(1.03)',
                  'translate3d(-1%, 2%, 0) scale(1.02)',
                  'translate3d(-2%, -1%, 0) scale(1.02)',
                ],
              }
        }
        transition={
          reduce
            ? undefined
            : {
                duration: 14,
                ease: 'easeInOut',
                repeat: Infinity,
              }
        }
      />

      {/* Soft vignette to keep foreground readable */}
      <div className="absolute inset-0 bg-gradient-to-b from-black/10 via-transparent to-black/25 dark:from-black/35 dark:to-black/55" />
    </div>
  )
}
