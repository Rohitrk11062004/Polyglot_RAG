import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '@/lib/ui/cn'

export type BlurInTextProps = {
  text: string
  as?: keyof JSX.IntrinsicElements
  className?: string
  staggerMs?: number
}

export default function BlurInText({ text, as = 'h1', className, staggerMs = 40 }: BlurInTextProps) {
  const reduce = useReducedMotion()
  const Tag = as as any

  const words = String(text || '').split(/\s+/).filter(Boolean)

  if (reduce) {
    return <Tag className={className}>{text}</Tag>
  }

  return (
    <Tag className={cn('inline-flex flex-wrap justify-center', className)}>
      {words.map((w, i) => (
        <motion.span
          key={`${w}-${i}`}
          initial={{ opacity: 0, filter: 'blur(10px)', y: 10 }}
          animate={{ opacity: 1, filter: 'blur(0px)', y: 0 }}
          transition={{ duration: 0.55, ease: 'easeOut', delay: (i * staggerMs) / 1000 }}
          className="mr-[0.25em]"
        >
          {w}
        </motion.span>
      ))}
    </Tag>
  )
}
