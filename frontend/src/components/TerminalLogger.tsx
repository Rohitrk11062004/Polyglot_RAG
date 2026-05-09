import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'

export type RetrievalMethodology = 'hype' | 'baseline' | 'hyde'

export type TerminalLoggerProps = {
  running: boolean
  searchLangs?: string[]
  outputLang?: string | null
  maxPages?: number
  action?: 'ask' | 'upload' | 'local_ask'
  /** Drives log lines and header; defaults to hype for backward compatibility. */
  methodology?: RetrievalMethodology
}

function TypingLine({ text, typingMs = 420 }: { text: string; typingMs?: number }) {
  const reduce = useReducedMotion()
  const [shown, setShown] = useState(reduce ? text : '')

  useEffect(() => {
    if (reduce) {
      setShown(text)
      return
    }
    setShown('')
    const raw = String(text || '')
    if (!raw) return

    const start = performance.now()
    let raf = 0
    const tick = () => {
      const t = performance.now() - start
      const p = Math.min(1, t / typingMs)
      const n = Math.max(0, Math.floor(raw.length * p))
      setShown(raw.slice(0, n))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [text, typingMs, reduce])

  return <span className="whitespace-pre-wrap">{shown}</span>
}

function uniq(xs: string[]): string[] {
  const out: string[] = []
  const seen = new Set<string>()
  for (const x of xs) {
    const s = String(x || '').trim().toLowerCase()
    if (!s) continue
    if (seen.has(s)) continue
    seen.add(s)
    out.push(s)
  }
  return out
}

type Step = { at: number; text: string }

function engineTitle(m: RetrievalMethodology): string {
  if (m === 'baseline') return 'Baseline Background Engine Running...'
  if (m === 'hyde') return 'HyDE Background Engine Running...'
  return 'HyPE Background Engine Running...'
}

function uploadSteps(pages: number, methodology: RetrievalMethodology): Step[] {
  if (methodology === 'hype') {
    return [
      { at: 0, text: `> [HyPE] Accepting ${pages} files for local ingestion...` },
      { at: 500, text: '> [HyPE] Parsing textual & visual data...' },
      { at: 1200, text: '> [HyPE] Constructing hypothetical questions for each chunk...' },
      { at: 2000, text: '> [HyPE] Computing deep synthetic embeddings...' },
      { at: 3500, text: '> [HyPE] Anchoring vector alignments to chunks...' },
      { at: 4500, text: '> [HyPE] Persisting index structures...' },
    ]
  }
  const tag = methodology === 'hyde' ? 'HyDE' : 'Baseline'
  return [
    { at: 0, text: `> [${tag}] Accepting ${pages} files for local ingestion...` },
    { at: 500, text: `> [${tag}] Parsing textual & visual data...` },
    { at: 1200, text: `> [${tag}] Chunking and embedding document text...` },
    { at: 2000, text: `> [${tag}] Updating dense + lexical indexes...` },
    { at: 3500, text: `> [${tag}] Anchoring vectors to chunk metadata...` },
    { at: 4500, text: `> [${tag}] Persisting index structures...` },
  ]
}

function localAskSteps(out: string, methodology: RetrievalMethodology): Step[] {
  if (methodology === 'baseline') {
    return [
      { at: 0, text: '> [Baseline] Extracting primary intent & parsing constraints...' },
      { at: 300, text: '> [Baseline] Embedding user query for hybrid retrieval...' },
      { at: 700, text: '> [Baseline] Searching dense + lexical indexes...' },
      { at: 1200, text: '> [Baseline] Mapping hits to chunk bodies...' },
      { at: 1800, text: `> [Baseline] Synthesizing answer (target: ${out})...` },
      { at: 2300, text: '> [Baseline] Validating citation integrity...' },
    ]
  }
  if (methodology === 'hyde') {
    return [
      { at: 0, text: '> [HyDE] Extracting primary intent & parsing constraints...' },
      { at: 300, text: '> [HyDE] Generating hypothetical answer passage (pre-retrieval)...' },
      { at: 900, text: '> [HyDE] Embedding passage & dense retrieval against chunk index...' },
      { at: 1400, text: '> [HyDE] Ranking matches & restoring chunk context...' },
      { at: 1900, text: `> [HyDE] Synthesizing final answer (target: ${out})...` },
      { at: 2400, text: '> [HyDE] Validating citation integrity...' },
    ]
  }
  return [
    { at: 0, text: '> [HyPE] Extracting primary intent & parsing constraints...' },
    { at: 300, text: '> [HyPE] Transforming user prompt into vector space...' },
    { at: 700, text: '> [HyPE] Executing vector search against pre-computed synthetic questions...' },
    { at: 1200, text: '> [HyPE] Mapping hit coordinates to origin context slices...' },
    { at: 1800, text: `> [HyPE] Restoring original chunk bodies & synthesizing (target: ${out})...` },
    { at: 2300, text: '> [HyPE] Validating citation integrity...' },
  ]
}

function webAskSteps(src: string, pages: number, out: string, methodology: RetrievalMethodology): Step[] {
  if (methodology === 'baseline') {
    return [
      { at: 0, text: '> [Baseline] Extracting primary intent & user constraints...' },
      { at: 300, text: `> [Baseline] Discovery / retrieval (${src})...` },
      { at: 900, text: `> [Baseline] Fetching & extracting up to ${pages} pages...` },
      { at: 1600, text: '> [Baseline] Chunking web corpus...' },
      { at: 2200, text: '> [Baseline] Hybrid ranking (dense + lexical)...' },
      { at: 2900, text: `> [Baseline] RAG synthesis: constraints + citations (target: ${out})...` },
    ]
  }
  if (methodology === 'hyde') {
    return [
      { at: 0, text: '> [HyDE] Extracting primary intent & user constraints...' },
      { at: 300, text: `> [HyDE] Generating hypothetical passage for retrieval (${src})...` },
      { at: 900, text: `> [HyDE] Sourcing & extracting content from ${pages} documents...` },
      { at: 1600, text: '> [HyDE] Chunking corpus & embedding...' },
      { at: 2200, text: '> [HyDE] Dense retrieval with passage embedding...' },
      { at: 2900, text: `> [HyDE] RAG synthesis: constraints + citations (target: ${out})...` },
    ]
  }
  return [
    { at: 0, text: '> [HyPE] Extracting primary intent & user constraints...' },
    { at: 300, text: `> [HyPE] Generating search space queries for (${src})...` },
    { at: 900, text: `> [HyPE] Sourcing & extracting content from ${pages} documents...` },
    { at: 1600, text: '> [HyPE] Semantically chunking corpus & mapping constraints...' },
    { at: 2200, text: '> [HyPE] Transient HyPE: hypothetical questions per web chunk...' },
    { at: 2900, text: '> [HyPE] Computing embeddings & hybrid vector indexing...' },
    { at: 3600, text: `> [HyPE] RAG synthesis: constraints + citations (target: ${out})...` },
  ]
}

export default function TerminalLogger({
  running,
  searchLangs,
  outputLang,
  maxPages,
  action = 'ask',
  methodology = 'hype',
}: TerminalLoggerProps) {
  const reduce = useReducedMotion()
  const [lines, setLines] = useState<string[]>([])

  const steps = useMemo(() => {
    const langs = uniq(searchLangs || [])
    const src = langs.length ? langs.join(', ') : 'auto'
    const out = outputLang ? String(outputLang) : 'auto'
    const pages = maxPages || 8

    if (action === 'upload') {
      return uploadSteps(pages, methodology)
    }

    if (action === 'local_ask') {
      return localAskSteps(out, methodology)
    }

    return webAskSteps(src, pages, out, methodology)
  }, [searchLangs, outputLang, maxPages, action, methodology])

  const title = useMemo(() => engineTitle(methodology), [methodology])

  useEffect(() => {
    if (!running) {
      setLines([])
      return
    }

    setLines([])
    const timers: number[] = []
    for (const s of steps) {
      const id = window.setTimeout(() => {
        setLines((cur) => (cur.includes(s.text) ? cur : [...cur, s.text]))
      }, s.at)
      timers.push(id)
    }

    return () => {
      for (const t of timers) window.clearTimeout(t)
    }
  }, [running, steps])

  if (!running) return null

  return (
    <div className="rounded-2xl border-2 border-emerald-500/30 bg-black/90 p-4 text-xs shadow-lg backdrop-blur-md font-mono relative overflow-hidden">
      <div className="absolute top-0 right-0 p-3 opacity-20 pointer-events-none">
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-emerald-400"><polyline points="4 17 10 11 4 5"></polyline><line x1="12" y1="19" x2="20" y2="19"></line></svg>
      </div>
      <div className="flex items-center gap-2 mb-3">
        <div className="w-2.5 h-2.5 rounded-full bg-rose-500"></div>
        <div className="w-2.5 h-2.5 rounded-full bg-amber-500"></div>
        <div className="w-2.5 h-2.5 rounded-full bg-emerald-500"></div>
        <span className="ml-2 font-semibold text-emerald-400 font-sans tracking-wide uppercase text-[10px]">{title}</span>
      </div>
      <div className="space-y-1.5 text-emerald-300">
        <AnimatePresence initial={false}>
          {lines.map((ln) => (
            <motion.div
              key={ln}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18, ease: 'easeOut' }}
            >
              {reduce ? ln : <TypingLine text={ln} />}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  )
}
