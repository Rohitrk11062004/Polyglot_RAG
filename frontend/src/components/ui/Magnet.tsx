import { useRef } from 'react'
import { motion, useMotionValue, useSpring, useReducedMotion } from 'framer-motion'

export type MagnetProps = {
  children: React.ReactNode
  strength?: number
  className?: string
}

// Subtle cursor magnet effect (React-Bits style) for premium micro-interactions.
export default function Magnet({ children, strength = 10, className }: MagnetProps) {
  const ref = useRef<HTMLDivElement | null>(null)
  const reduce = useReducedMotion()

  const x = useMotionValue(0)
  const y = useMotionValue(0)
  const sx = useSpring(x, { stiffness: 260, damping: 18, mass: 0.2 })
  const sy = useSpring(y, { stiffness: 260, damping: 18, mass: 0.2 })

  function onMove(e: React.MouseEvent) {
    if (reduce) return
    const el = ref.current
    if (!el) return
    const r = el.getBoundingClientRect()
    const dx = e.clientX - (r.left + r.width / 2)
    const dy = e.clientY - (r.top + r.height / 2)
    x.set((dx / (r.width / 2)) * strength)
    y.set((dy / (r.height / 2)) * strength)
  }

  function onLeave() {
    x.set(0)
    y.set(0)
  }

  return (
    <motion.div
      ref={ref}
      onMouseMove={onMove}
      onMouseLeave={onLeave}
      style={reduce ? undefined : { x: sx, y: sy }}
      className={className}
    >
      {children}
    </motion.div>
  )
}
