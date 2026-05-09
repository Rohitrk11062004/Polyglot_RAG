import { useMemo, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'

export type CitationEntry = {
  label?: string
  language?: string
  source?: string
  url?: string | null
  title?: string | null
  file?: string | null
  page?: number | null
  chunk_id?: number | null
  text?: string
}

export type CitationSidePanelProps = {
  open: boolean
  citationKey: string | null
  entry: CitationEntry | null
  onClose: () => void
}

export default function CitationSidePanel({ open, citationKey, entry, onClose }: CitationSidePanelProps) {
  const reduce = useReducedMotion()
  const [glow, setGlow] = useState({ x: 0.5, y: 0.35 })

  const sourceLine = useMemo(() => {
    const lang = entry?.language ? `Lang: ${entry.language}` : 'Lang: —'
    const src = entry?.source ? `Source: ${entry.source}` : 'Source: —'
    return `${lang} • ${src}`
  }, [entry?.language, entry?.source])

  const link = entry?.url || null
  const file = entry?.file || null

  const glowBg = `radial-gradient(260px circle at ${Math.round(glow.x * 100)}% ${Math.round(glow.y * 100)}%, rgba(16,185,129,0.18), transparent 55%)`

  return (
    <AnimatePresence>
      {open ? (
        <>
          <motion.div
            className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            onClick={onClose}
            aria-hidden={!open}
          />

          <motion.div
            className="fixed right-0 top-0 z-50 h-full w-full max-w-lg border-l border-slate-200 bg-white/90 p-5 shadow-xl dark:border-white/10 dark:bg-black/70 backdrop-blur"
            role="dialog"
            aria-modal="true"
            aria-label="Citation details"
            initial={{ x: '105%' }}
            animate={{ x: 0 }}
            exit={{ x: '105%' }}
            transition={reduce ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 38 }}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="text-sm font-semibold text-slate-900 dark:text-white">Citation {citationKey ? `[${citationKey}]` : ''}</div>
                <div className="mt-1 text-xs text-slate-600 dark:text-white/70">{sourceLine}</div>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50 dark:border-white/10 dark:bg-black/30 dark:text-white/80 dark:hover:bg-white/10"
              >
                Close
              </button>
            </div>

            {(entry?.title || link || file) && (
              <div className="mt-4 rounded-2xl border border-slate-200 bg-white/70 p-3 text-xs text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/75">
                {entry?.title ? <div className="font-semibold">{entry.title}</div> : null}
                {link ? (
                  <a className="mt-2 block break-words underline" href={link} target="_blank" rel="noreferrer">
                    {link}
                  </a>
                ) : null}
                {!link && file ? <div className="mt-2 break-words">{file}</div> : null}
                {typeof entry?.page === 'number' ? <div className="mt-1">Page: {entry?.page}</div> : null}
              </div>
            )}

            <div className="mt-4">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Original chunk</div>
              <div
                className="mt-2 rounded-2xl border border-slate-200 bg-white/70 p-[1px] dark:border-white/10 dark:bg-black/20"
                style={{ backgroundImage: glowBg }}
                onMouseMove={(e) => {
                  const r = (e.currentTarget as HTMLDivElement).getBoundingClientRect()
                  const x = (e.clientX - r.left) / Math.max(1, r.width)
                  const y = (e.clientY - r.top) / Math.max(1, r.height)
                  setGlow({ x: Math.min(1, Math.max(0, x)), y: Math.min(1, Math.max(0, y)) })
                }}
              >
                <pre className="max-h-[62vh] overflow-auto whitespace-pre-wrap rounded-2xl bg-white/80 p-3 text-xs text-slate-800 dark:bg-black/30 dark:text-white/80">
                  {entry?.text || ''}
                </pre>
              </div>
            </div>
          </motion.div>
        </>
      ) : null}
    </AnimatePresence>
  )
}
