import { useMemo } from 'react'

type AnyObj = Record<string, any>

function isObj(v: any): v is AnyObj {
  return Boolean(v && typeof v === 'object' && !Array.isArray(v))
}

function asStr(v: any): string {
  if (v === null || v === undefined) return ''
  return String(v)
}

function stageTitle(stage: string): string {
  const s = (stage || '').toLowerCase()
  if (s === 'route') return 'Route'
  if (s === 'plan') return 'Plan'
  if (s === 'build_web_corpus') return 'Build Web Corpus'
  if (s === 'chunk') return 'Chunk'
  if (s === 'self_ask') return 'HyPE Sub-Questions'
  if (s === 'per_chunk_questions') return 'Per-Chunk Questions'
  if (s === 'retrieve') return 'Retrieve'
  if (s === 'restore_full_text') return 'Restore Full Chunk Text'
  if (s === 'llm_rerank') return 'LLM Rerank'
  if (s === 'select_top_chunks') return 'Select Top Chunks'
  if (s === 'synthesize') return 'Synthesize'
  if (s === 'load_index') return 'Load Index'
  return stage || 'Stage'
}

function shortUrl(u: any): string {
  const s = asStr(u)
  if (!s) return ''
  if (s.length <= 86) return s
  return s.slice(0, 66) + '…' + s.slice(-16)
}

function toLines(list: any): string[] {
  if (Array.isArray(list)) return list.map((x) => asStr(x)).filter(Boolean)
  return []
}

export type HypeTraceFlowProps = {
  trace: any
  mode?: 'web' | 'upload'
  title?: string
}

export default function HypeTraceFlow({ trace, mode, title }: HypeTraceFlowProps) {
  const t = trace

  const stages = useMemo(() => {
    if (!isObj(t)) return [] as AnyObj[]
    const st = t.stages
    if (Array.isArray(st)) return st.filter(isObj)
    return []
  }, [t])

  const probableQuestions = useMemo(() => {
    if (!isObj(t)) return [] as string[]
    return toLines(t.probable_questions)
  }, [t])

  const chunks = useMemo(() => {
    if (!isObj(t)) return [] as AnyObj[]
    // Web trace uses `chunks` (summary list); upload trace uses `top_chunks`
    const c = Array.isArray(t.chunks) ? t.chunks : Array.isArray(t.top_chunks) ? t.top_chunks : []
    return (c || []).filter(isObj)
  }, [t])

  const perChunkQuestions = useMemo(() => {
    if (!isObj(t)) return {} as Record<string, AnyObj>
    const pcq = t.per_chunk_questions
    if (!isObj(pcq)) return {}
    const out: Record<string, AnyObj> = {}
    for (const [k, v] of Object.entries(pcq)) {
      if (isObj(v)) out[k] = v
    }
    return out
  }, [t])

  if (!isObj(t)) return null

  const headerLine = (() => {
    const q = asStr(t.question)
    const k = t.k
    const idx = asStr(t.active_index || t.index_name)
    const parts: string[] = []
    if (idx) parts.push(`Index: ${idx}`)
    if (typeof k === 'number') parts.push(`k=${k}`)
    return {
      q,
      meta: parts.join(' • '),
    }
  })()

  return (
    <div className="mt-8 rounded-2xl border border-emerald-500/30 bg-emerald-50/50 p-5 dark:border-emerald-500/20 dark:bg-emerald-950/10 relative overflow-hidden shadow-sm">
      <div className="absolute top-0 right-0 p-4 opacity-10 pointer-events-none">
        <svg width="120" height="120" viewBox="0 0 24 24" fill="currentColor">
          <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
        </svg>
      </div>
      
      <div className="flex items-start justify-between gap-3 relative z-10">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-900/50 dark:text-emerald-400">
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
            </span>
            <h3 className="text-lg font-bold text-emerald-950 dark:text-emerald-400">{title || '⚡ Inside the HyPE Method: Process Trace'}</h3>
          </div>
          <div className="mt-2 text-sm text-slate-700 dark:text-white/80 max-w-2xl leading-relaxed">
            This trace exposes the actual background engine executing the Hypothetical Document Expansion (HyPE) methodology. Watch the engine chunk text, simulate synthetic queries, and execute parallel retrieval.
          </div>
          {headerLine.meta ? <div className="mt-2 text-xs font-mono text-emerald-600/80 dark:text-emerald-400/70 bg-emerald-100/50 dark:bg-emerald-900/30 inline-block px-2 py-1 rounded-md">{headerLine.meta}</div> : null}
        </div>
        <div className="text-xs font-semibold px-2 py-1 rounded bg-white dark:bg-black/40 text-slate-500 dark:text-white/60 shadow-sm border border-slate-200 dark:border-white/10 uppercase tracking-wider">{mode === 'web' ? 'Web RAG Task' : mode === 'upload' ? 'Local RAG Task' : 'Task'}</div>
      </div>

      {headerLine.q ? (
        <div className="mt-3 rounded-2xl border border-slate-200 bg-white/60 p-3 text-xs text-slate-800 dark:border-white/10 dark:bg-black/20 dark:text-white/80">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Prompt</div>
          <div className="mt-2 whitespace-pre-wrap">{headerLine.q}</div>
        </div>
      ) : null}

      {/* Stage timeline */}
      {!!stages.length && (
        <div className="mt-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Timeline</div>
          <div className="mt-3 space-y-3">
            {stages.map((s, i) => {
              const stName = asStr(s.stage)
              const title = stageTitle(stName)
              const detailLines: string[] = []

              if (stName === 'retrieve' && isObj(s)) {
                if (s.mode) detailLines.push(`Mode: ${asStr(s.mode)}`)
                if (typeof s.returned === 'number') detailLines.push(`Returned: ${s.returned}`)
                if (typeof s.requested_k === 'number') detailLines.push(`Requested k: ${s.requested_k}`)
                if (typeof s.low_memory === 'boolean') detailLines.push(`Low-memory: ${s.low_memory ? 'on' : 'off'}`)
              }

              if (stName === 'build_web_corpus' && isObj(s.stats)) {
                const stats = s.stats
                if (typeof stats.candidates_found === 'number') detailLines.push(`Candidates: ${stats.candidates_found}`)
                if (typeof stats.kept_pages === 'number') detailLines.push(`Kept pages: ${stats.kept_pages}`)
                if (typeof stats.corpus_words === 'number') detailLines.push(`Corpus words: ${stats.corpus_words}`)
                if (typeof stats.elapsed_ms === 'number') detailLines.push(`Elapsed: ${stats.elapsed_ms} ms`)
                if (stats.discovery_error) detailLines.push(`Discovery error: ${asStr(stats.discovery_error)}`)
              }

              if (stName === 'self_ask') {
                if (typeof s.count === 'number') detailLines.push(`Generated: ${s.count}`)
              }

              if (stName === 'per_chunk_questions') {
                if (typeof s.chunks === 'number') detailLines.push(`Chunks: ${s.chunks}`)
                if (typeof s.each === 'number') detailLines.push(`Questions/chunk: ${s.each}`)
              }

              if (stName === 'synthesize') {
                if (s.mode) detailLines.push(`Mode: ${asStr(s.mode)}`)
                if (typeof s.citations === 'number') detailLines.push(`Citations: ${s.citations}`)
                if (typeof s.sources === 'number') detailLines.push(`Sources: ${s.sources}`)
              }

              if (stName === 'llm_rerank') {
                if (typeof s.enabled === 'boolean') detailLines.push(`Enabled: ${s.enabled ? 'yes' : 'no'}`)
                if (typeof s.input === 'number') detailLines.push(`Input chunks: ${s.input}`)
              }

              return (
                <div key={i} className="relative rounded-2xl border border-emerald-500/20 bg-emerald-50/50 p-4 dark:border-emerald-500/10 dark:bg-emerald-950/20 shadow-sm transition-all hover:shadow-md">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="text-sm font-bold text-emerald-900 dark:text-emerald-100 flex items-center gap-2">
                        <span className="bg-emerald-200 dark:bg-emerald-800 text-emerald-800 dark:text-emerald-200 px-1.5 py-0.5 rounded text-[10px] uppercase font-bold tracking-wider">Step {i + 1}</span> {title}
                      </div>
                      {stName ? <div className="mt-1 font-mono text-[11px] text-emerald-600/70 dark:text-emerald-400/50">{stName}</div> : null}
                    </div>
                  </div>

                  {!!detailLines.length && (
                    <ul className="mt-3 list-disc pl-5 text-sm text-slate-700 dark:text-white/80 space-y-1 bg-white/50 dark:bg-black/20 p-3 rounded-xl border border-emerald-100 dark:border-emerald-900/30">
                      {detailLines.map((ln, j) => (
                        <li key={j} className="break-words font-medium">{ln}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* HyPE sub-questions (global) */}
      {(probableQuestions.length > 0 || (isObj(t) && Array.isArray(t.probable_questions))) && (
        <div className="mt-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">HyPE Sub-Questions</div>
          {probableQuestions.length ? (
            <ol className="mt-2 list-decimal pl-5 text-sm text-slate-800 dark:text-white/85 space-y-1">
              {probableQuestions.map((q, i) => (
                <li key={i} className="break-words">{q}</li>
              ))}
            </ol>
          ) : (
            <div className="mt-2 text-xs text-slate-500 dark:text-white/60">No sub-questions were generated for this run.</div>
          )}
        </div>
      )}

      {/* Per-chunk cards */}
      {!!chunks.length && (
        <div className="mt-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Chunks (detailed)</div>
          <div className="mt-3 space-y-3">
            {chunks.map((ch, i) => {
              const cid = ch.chunk_id
              const key = cid !== null && cid !== undefined ? String(cid) : `idx_${i}`
              const pcq = perChunkQuestions[key] || null
              const pcqList = pcq && Array.isArray(pcq.questions) ? pcq.questions.map((x: any) => asStr(x)).filter(Boolean) : []

              const metaBits: string[] = []
              if (ch.language) metaBits.push(`Lang: ${asStr(ch.language)}`)
              if (ch.source) metaBits.push(`Source: ${asStr(ch.source)}`)
              if (typeof ch.page === 'number') metaBits.push(`Page: ${ch.page}`)
              if (typeof ch.text_len === 'number') metaBits.push(`Chars: ${ch.text_len}`)

              const link = ch.url || null
              const title = ch.title || null
              const file = ch.source_file || null

              return (
                <div key={key} className="rounded-2xl border border-slate-200 bg-white/60 p-3 dark:border-white/10 dark:bg-black/20">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="text-sm font-semibold text-slate-900 dark:text-white">Chunk {cid !== undefined && cid !== null ? `#${cid}` : `#${i + 1}`}</div>
                      <div className="mt-1 text-xs text-slate-600 dark:text-white/70">Rank: {i + 1}{metaBits.length ? ` • ${metaBits.join(' • ')}` : ''}</div>
                    </div>
                  </div>

                  {(title || link || file) && (
                    <div className="mt-2 rounded-2xl border border-slate-200 bg-white/60 p-3 text-xs text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/75">
                      {title ? <div className="font-semibold">{asStr(title)}</div> : null}
                      {link ? (
                        <a className="mt-2 block break-words underline" href={asStr(link)} target="_blank" rel="noreferrer">
                          {shortUrl(link)}
                        </a>
                      ) : null}
                      {!link && file ? <div className="mt-2 break-words">{asStr(file)}</div> : null}
                    </div>
                  )}

                  {ch.preview ? (
                    <div className="mt-2">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Chunk preview</div>
                      <div className="mt-2 rounded-xl border border-slate-200 bg-white/60 p-3 text-xs text-slate-800 dark:border-white/10 dark:bg-black/20 dark:text-white/80 whitespace-pre-wrap">
                        {asStr(ch.preview)}
                      </div>
                    </div>
                  ) : null}

                  {t.hype_matches && t.hype_matches[i] ? (
                     <div className="mt-3">
                       <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-600 dark:text-emerald-400">HyPE Match (Triggered Retrieval)</div>
                       <div className="mt-2 rounded-xl border border-emerald-500/30 bg-emerald-50/50 p-3 text-sm text-emerald-900 dark:bg-emerald-900/20 dark:text-emerald-100 whitespace-pre-wrap font-medium">
                         <span className="opacity-70 mr-2">Q:</span>
                         {asStr(t.hype_matches[i].question)}
                         {typeof t.hype_matches[i].score === 'number' ? <span className="ml-2 mt-1 block text-[10px] opacity-70 font-mono">Score: {t.hype_matches[i].score.toFixed(3)}</span> : null}
                       </div>
                     </div>
                  ) : pcqList.length ? (
                    <div className="mt-3">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Generated questions for this chunk</div>
                      <ol className="mt-2 list-decimal pl-5 text-sm text-slate-800 dark:text-white/85 space-y-1">
                        {pcqList.map((qq: string, j: number) => (
                          <li key={j} className="break-words">{qq}</li>
                        ))}
                      </ol>
                    </div>
                  ) : (
                    <div className="mt-3">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Generated questions for this chunk</div>
                      <div className="mt-2 text-xs text-slate-500 dark:text-white/60">
                        {mode === 'upload' ? 'HyPE questions were pre-computed during indexing.' : 'Not generated for this chunk (enable debug in Web RAG).'}
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
