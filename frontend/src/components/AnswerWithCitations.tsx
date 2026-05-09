import { useMemo } from 'react'
import { motion, useReducedMotion } from 'framer-motion'

export type CitationMap = Record<string, any>

export type AnswerWithCitationsProps = {
  answer: string
  citationMap?: CitationMap | null
  onCitationClick: (key: string) => void
}

const CITE_RE = /\[(C\d{1,3})\]/g

export default function AnswerWithCitations({ answer, citationMap, onCitationClick }: AnswerWithCitationsProps) {
  const reduce = useReducedMotion()

  const parts = useMemo(() => {
    const raw = String(answer || '')
    const out: Array<{ kind: 'text' | 'cite'; value: string }> = []

    let last = 0
    for (const m of raw.matchAll(CITE_RE)) {
      const idx = m.index ?? -1
      if (idx < 0) continue
      const key = m[1]
      if (idx > last) out.push({ kind: 'text', value: raw.slice(last, idx) })
      out.push({ kind: 'cite', value: key })
      last = idx + m[0].length
    }
    if (last < raw.length) out.push({ kind: 'text', value: raw.slice(last) })
    return out
  }, [answer])

  const isKnown = (key: string) => {
    if (!citationMap || typeof citationMap !== 'object') return true
    return Boolean((citationMap as any)[key])
  }

  return (
    <motion.p
      key={answer}
      initial={reduce ? undefined : { opacity: 0, y: 6 }}
      animate={reduce ? undefined : { opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: 'easeOut' }}
      className="whitespace-pre-wrap text-slate-800 dark:text-white/90"
    >
      {parts.map((p, i) => {
        if (p.kind === 'text') return <span key={i}>{p.value}</span>
        const disabled = !isKnown(p.value)
        return (
          <button
            key={i}
            type="button"
            disabled={disabled}
            onClick={() => onCitationClick(p.value)}
            className={`mx-0.5 inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold transition-colors ${
              disabled
                ? 'cursor-not-allowed border-slate-200 text-slate-400 dark:border-white/10 dark:text-white/30'
                : 'border-slate-200 bg-white/70 text-slate-700 hover:bg-white hover:ring-2 hover:ring-emerald-400/20 dark:border-white/10 dark:bg-black/20 dark:text-white/80 dark:hover:bg-white/10 dark:hover:ring-emerald-400/15'
            }`}
            aria-label={`Open citation ${p.value}`}
          >
            [{p.value}]
          </button>
        )
      })}
    </motion.p>
  )
}
