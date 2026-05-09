import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Mic, Square } from 'lucide-react'
import { toast } from 'sonner'
import {
  api,
  type WebAskRequest,
  type WebAskResponse,
  type WebCorpusResponse,
} from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Switch } from '@/components/ui/Switch'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card'
import { LANGUAGE_OPTIONS, langLabel } from '@/lib/languages'
import TerminalLogger from '@/components/TerminalLogger'
import AnswerWithCitations from '@/components/AnswerWithCitations'
import CitationSidePanel from '@/components/CitationSidePanel'
import HypeTraceFlow from '@/components/HypeTraceFlow'

type SpeechRecognitionCtor = new () => {
  continuous: boolean
  interimResults: boolean
  lang: string
  onresult: ((event: any) => void) | null
  onerror: ((event: any) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null
  const w = window as Window & { SpeechRecognition?: SpeechRecognitionCtor; webkitSpeechRecognition?: SpeechRecognitionCtor }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

// Retrieval params are auto-configured server-side.

export default function WebAskPanel() {
  const [tab, setTab] = useState<'ask' | 'corpus'>('ask')
  const [question, setQuestion] = useState('Explain RAG')
  const [searchLangs, setSearchLangs] = useState<string[]>(['en'])
  const [targetLang, setTargetLang] = useState<string>('en')
  const [sourceMode, setSourceMode] = useState<'web' | 'documents' | 'both'>('web')
  const [methodology, setMethodology] = useState<'hype' | 'baseline' | 'hyde'>('hype')
  const [llmProvider, setLlmProvider] = useState<'groq' | 'openrouter'>('groq')
  const [allowOnlyOriginal, setAllowOnlyOriginal] = useState(false)
  const [enforceFormat, setEnforceFormat] = useState(true)
  const [debug, setDebug] = useState(true)

  const [busy, setBusy] = useState(false)
  const [askResp, setAskResp] = useState<WebAskResponse | null>(null)
  const [corpusResp, setCorpusResp] = useState<WebCorpusResponse | null>(null)
  const [activeCite, setActiveCite] = useState<string | null>(null)
  const [listening, setListening] = useState(false)
  const [requestStartedAt, setRequestStartedAt] = useState<number | null>(null)
  const [elapsedSec, setElapsedSec] = useState(0)
  const requestAbortRef = useRef<AbortController | null>(null)
  const askMutation = useMutation({
    mutationFn: async (payload: WebAskRequest) => api.webAsk(payload),
  })

  const corpusMutation = useMutation({
    mutationFn: async (payload: WebAskRequest) => api.webCorpus(payload),
  })

  const recognitionRef = useRef<{ stop: () => void } | null>(null)

  useEffect(() => {
    if (!requestStartedAt) {
      setElapsedSec(0)
      return
    }
    const timer = window.setInterval(() => {
      setElapsedSec(Math.max(0, Math.floor((Date.now() - requestStartedAt) / 1000)))
    }, 250)
    return () => window.clearInterval(timer)
  }, [requestStartedAt])

  const request: WebAskRequest = useMemo(
    () => ({
      question,
      methodology,
      llm_provider: llmProvider,
      source_mode: sourceMode,
      // Server auto-tunes k/max_pages and other retrieval params from the prompt.
      allow_only_original_content: allowOnlyOriginal,
      search_languages: searchLangs,
      target_language: targetLang,
      auto_tune: true,
      enforce_format: enforceFormat,
      include_corpus: true,
      corpus_preview_chars: 3500,
      debug,
      return_mode: 'answer_with_citations',
    }),
    [question, methodology, llmProvider, sourceMode, allowOnlyOriginal, enforceFormat, debug, searchLangs, targetLang]
  )

  function toggleSearchLang(code: string) {
    setSearchLangs((cur) => {
      const set = new Set(cur)
      if (set.has(code)) set.delete(code)
      else set.add(code)
      const next = Array.from(set)
      return next.length ? next : ['en']
    })
  }

  async function runAsk() {
    if (!question.trim()) {
      toast.error('Enter a question')
      return
    }
    setBusy(true)
    setRequestStartedAt(Date.now())
    setAskResp(null)
    setActiveCite(null)
    requestAbortRef.current?.abort()
    const controller = new AbortController()
    requestAbortRef.current = controller
    try {
      if (sourceMode === 'web' || sourceMode === 'both') {
        let latest = ''
        await api.queryStream(
          { query: question, source_mode: sourceMode, methodology, target_lang: targetLang, llm_provider: llmProvider },
          (event) => {
            if (event.type === 'token') {
              latest = event.content || latest
              setAskResp((prev: any) => ({
                ...(prev || { question, target_language: targetLang, sources: [], trace: {} }),
                answer: latest,
              }))
            } else if (event.type === 'final') {
              const payload = (event as any).payload || {}
              setAskResp({
                question,
                target_language: targetLang,
                answer: payload.answer || latest,
                answer_original: null,
                sources: payload.sources || [],
                corpus_preview: payload.answer || latest,
                error: payload.no_info ? 'No reliable web sources found for this query.' : undefined,
                overall_confidence: payload.overall_confidence,
                confidence_badge: payload.confidence_badge,
                faithfulness_score: payload.faithfulness_score,
                usefulness_score: payload.usefulness_score,
                reliability_passed: payload.reliability_passed,
                citation_passed: payload.citation_passed,
                drift_score: payload.drift_score,
                judge: payload.judge || {},
                grounding: payload.grounding || {},
                citations: payload.citations || {},
                trace: {
                  ...(payload.stage_latencies_ms ? { stage_latencies_ms: payload.stage_latencies_ms } : {}),
                  methodology: payload.methodology || methodology,
                  latency_ms: payload.latency_ms ?? null,
                  retrieval_latency_ms: payload.retrieval_latency_ms ?? null,
                },
              } as WebAskResponse)
              if (payload.no_info) toast.warning('No usable web pages')
              else toast.success('Answer ready')
            } else if (event.type === 'error') {
              toast.error('Streaming failed', { description: (event as any).error || 'unknown error' })
            }
          },
          controller.signal
        )
      } else {
        const data = await askMutation.mutateAsync({ ...request, signal: controller.signal })
        setAskResp(data)
        if (data.error) toast.warning('No usable web pages', { description: data.error })
        else toast.success('Answer ready')
      }
    } catch (e: any) {
      if (e?.name === 'AbortError') return
      // api.ts already surfaces a clean toast; keep UI stable.
    } finally {
      setRequestStartedAt(null)
      if (requestAbortRef.current === controller) requestAbortRef.current = null
      setBusy(false)
    }
  }

  function toggleMic() {
    if (listening) {
      recognitionRef.current?.stop()
      return
    }
    const Recognition = getSpeechRecognitionCtor()
    if (!Recognition) {
      toast.error('Mic is not supported in this browser')
      return
    }
    const recognition = new Recognition()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = 'en-US'
    recognition.onresult = (event: any) => {
      let transcript = ''
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        transcript += event.results[i][0]?.transcript ?? ''
      }
      const clean = transcript.trim()
      if (clean) setQuestion(clean)
    }
    recognition.onerror = (event: any) => {
      toast.error(`Mic error: ${event?.error || 'unknown'}`)
      setListening(false)
      recognitionRef.current = null
    }
    recognition.onend = () => {
      setListening(false)
      recognitionRef.current = null
    }
    recognitionRef.current = recognition
    setListening(true)
    recognition.start()
  }

  async function runCorpus() {
    if (!question.trim()) {
      toast.error('Enter a question')
      return
    }
    setBusy(true)
    setRequestStartedAt(Date.now())
    setCorpusResp(null)
    requestAbortRef.current?.abort()
    const controller = new AbortController()
    requestAbortRef.current = controller
    try {
      const data = await corpusMutation.mutateAsync({ ...request, signal: controller.signal })
      setCorpusResp(data)
      toast.success('Corpus built')
    } catch (e: any) {
      if (e?.name === 'AbortError') return
      // api.ts already surfaces a clean toast.
    } finally {
      setRequestStartedAt(null)
      if (requestAbortRef.current === controller) requestAbortRef.current = null
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-900 dark:text-white">Web RAG</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-white/70">Ask → fetch web corpus → answer with citations</p>
        </div>
        <div className="inline-flex rounded-2xl border border-slate-200 bg-white/80 p-1 backdrop-blur dark:border-white/10 dark:bg-black/30">
          <button
            className={`px-3 py-2 text-sm rounded-xl ${tab === 'ask' ? 'bg-slate-900 text-white dark:bg-white dark:text-black' : 'text-slate-700 hover:bg-slate-100 dark:text-white/80 dark:hover:bg-white/10'}`}
            onClick={() => setTab('ask')}
            type="button"
          >
            Ask
          </button>
          <button
            className={`px-3 py-2 text-sm rounded-xl ${tab === 'corpus' ? 'bg-slate-900 text-white dark:bg-white dark:text-black' : 'text-slate-700 hover:bg-slate-100 dark:text-white/80 dark:hover:bg-white/10'}`}
            onClick={() => setTab('corpus')}
            type="button"
          >
            Corpus
          </button>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Question</CardTitle>
          <CardDescription>Explicit language controls drive cross-lingual Web RAG and citation-grounded answers.</CardDescription>
          <div className="pt-2">
            <Button type="button" variant="secondary" onClick={toggleMic} disabled={busy}>
              {listening ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            rows={5}
            className="w-full resize-y rounded-2xl border border-slate-200 bg-white p-3 text-slate-900 placeholder:text-slate-400 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white dark:placeholder:text-white/50"
            placeholder="Ask something…"
          />

          <div className="mt-4 rounded-2xl border border-slate-200 bg-white/70 p-4 dark:border-white/10 dark:bg-black/20 backdrop-blur">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Language control</div>
            <div className="mt-3 grid gap-4 md:grid-cols-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-white/70">Search the web in</label>
                <details className="mt-2 rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-white/10 dark:bg-black/30 dark:text-white">
                  <summary className="cursor-pointer select-none">
                    {searchLangs.length ? searchLangs.map((c) => langLabel(c)).join(', ') : 'Auto'}
                  </summary>
                  <div className="mt-3 grid grid-cols-2 gap-2">
                    {LANGUAGE_OPTIONS.map((opt) => {
                      const checked = searchLangs.includes(opt.code)
                      return (
                        <label key={opt.code} className="inline-flex items-center gap-2 text-xs text-slate-700 dark:text-white/80">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleSearchLang(opt.code)}
                          />
                          {opt.label} ({opt.code})
                        </label>
                      )
                    })}
                  </div>
                  <p className="mt-2 text-xs text-slate-500 dark:text-white/60">
                    The backend will spawn separate discovery queries per selected language.
                  </p>
                </details>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-white/70">Respond in</label>
                <select
                  value={targetLang}
                  onChange={(e) => setTargetLang(e.target.value)}
                  className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  {LANGUAGE_OPTIONS.map((opt) => (
                    <option key={opt.code} value={opt.code}>
                      {opt.label} ({opt.code})
                    </option>
                  ))}
                </select>
                <p className="mt-2 text-xs text-slate-500 dark:text-white/60">
                  Final answer will be localized to {langLabel(targetLang)}.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-white/70">Source mode</label>
                <select
                  value={sourceMode}
                  onChange={(e) => setSourceMode(e.target.value as 'web' | 'documents' | 'both')}
                  className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  <option value="web">Web</option>
                  <option value="documents">Documents</option>
                  <option value="both">Both</option>
                </select>
                <label className="mt-3 block text-xs font-semibold text-slate-600 dark:text-white/70">Methodology</label>
                <select
                  value={methodology}
                  onChange={(e) => setMethodology(e.target.value as 'hype' | 'baseline' | 'hyde')}
                  className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  <option value="hype">HyPE</option>
                  <option value="baseline">Baseline</option>
                  <option value="hyde">Naive HyDE</option>
                </select>
                <label className="mt-3 block text-xs font-semibold text-slate-600 dark:text-white/70">LLM provider</label>
                <select
                  value={llmProvider}
                  onChange={(e) => setLlmProvider(e.target.value as 'groq' | 'openrouter')}
                  className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  <option value="groq">Groq</option>
                  <option value="openrouter">OpenRouter</option>
                </select>
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-4 items-end">
            <Switch
              checked={allowOnlyOriginal}
              onChange={(e) => setAllowOnlyOriginal(e.target.checked)}
              label="Original-language sources only"
            />
          </div>

          <div className="mt-4">
            <TerminalLogger
              running={busy && tab === 'ask'}
              searchLangs={searchLangs}
              outputLang={targetLang}
              maxPages={8}
              methodology={methodology}
            />
          </div>
          {busy ? (
            <div className="mt-3 rounded-2xl border border-emerald-200 bg-emerald-50/80 p-3 dark:border-emerald-900/40 dark:bg-emerald-950/20">
              <div className="flex items-center justify-between text-xs text-emerald-800 dark:text-emerald-300">
                <span>Working on your request... process is active.</span>
                <span>{elapsedSec}s</span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-emerald-200/80 dark:bg-emerald-900/50">
                <div className="h-full w-1/3 animate-pulse rounded-full bg-emerald-500" />
              </div>
            </div>
          ) : null}

          <details className="mt-4 rounded-2xl border border-slate-200 bg-white/70 p-4 dark:border-white/10 dark:bg-black/20">
            <summary className="cursor-pointer text-sm text-slate-700 dark:text-white/80">Advanced</summary>
            <div className="mt-4 flex flex-wrap gap-4">
              <Switch checked={enforceFormat} onChange={(e) => setEnforceFormat(e.target.checked)} label="Enforce word/paragraph constraints" />
            </div>
            <p className="mt-3 text-xs text-slate-500 dark:text-white/60">
              Retrieval parameters (Top-k, pages, corpus budget) are auto-configured from your prompt.
            </p>
          </details>

          <div className="mt-4 flex flex-wrap gap-2 items-center">
            {tab === 'ask' ? (
              <Button onClick={runAsk} loading={busy} disabled={busy}>
                Ask
              </Button>
            ) : (
              <Button onClick={runCorpus} loading={busy} disabled={busy}>
                Build Corpus
              </Button>
            )}
            <Button
              variant="secondary"
              onClick={() => {
                setAskResp(null)
                setCorpusResp(null)
                toast.message('Cleared')
              }}
              disabled={busy}
            >
              Clear
            </Button>
            <label className="ml-4 inline-flex items-center gap-2 text-sm text-slate-700 dark:text-white/80 cursor-pointer font-medium">
              <input type="checkbox" checked={debug} onChange={(e) => setDebug(e.target.checked)} className="accent-emerald-500 w-4 h-4" />
              Show background workflow
            </label>
          </div>
        </CardContent>
      </Card>

      {askResp && (
        <Card>
          <CardHeader>
            <CardTitle>Runtime Metrics</CardTitle>
            <CardDescription>Latency and methodology details for this response.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-1 text-sm text-slate-700 dark:text-white/80">
              <div>Total Latency: <span className="font-semibold">{(askResp as any)?.trace?.latency_ms ?? 'n/a'} ms</span></div>
            </div>
          </CardContent>
        </Card>
      )}

      {tab === 'ask' && askResp && (
        <Card>
          <CardHeader>
            <CardTitle>Answer</CardTitle>
            <CardDescription>
              Target: {askResp.target_language || 'auto'} • Sources: {askResp.sources?.length ?? 0}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {askResp.error ? (
              <p className="mb-3 text-sm text-rose-600 dark:text-rose-300">{askResp.error}</p>
            ) : null}
            {(askResp.answer || '').trim() ? (
              <AnswerWithCitations
                answer={askResp.answer || ''}
                citationMap={(askResp as any).citation_map || null}
                onCitationClick={(key) => setActiveCite(key)}
              />
            ) : !askResp.error ? (
              <p className="text-sm text-slate-600 dark:text-white/70">Empty answer from server.</p>
            ) : null}

            {!!askResp.sources?.length && (
              <div className="mt-4">
                <div className="text-sm font-semibold text-slate-900 dark:text-white">Sources</div>
                <ul className="mt-2 list-disc pl-5 text-sm text-slate-700 dark:text-white/80 space-y-1">
                  {askResp.sources.map((s: any, i: number) => (
                    <li key={i} className="break-words">
                      {typeof s === 'string' ? s : s.url || s.title || JSON.stringify(s)}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {(() => {
              const tr = (askResp as any).trace
              if (!tr) return null
              // Ensure sub-questions are visible even if backend also provides them top-level.
              const merged: any = { ...tr }
              if (!Array.isArray(merged.probable_questions) && Array.isArray((askResp as any).probable_questions)) {
                merged.probable_questions = (askResp as any).probable_questions
              }
              return <HypeTraceFlow trace={merged} mode="web" />
            })()}
          </CardContent>
        </Card>
      )}

      <CitationSidePanel
        open={Boolean(activeCite)}
        citationKey={activeCite}
        entry={
          activeCite && (askResp as any)?.citation_map
            ? (askResp as any).citation_map?.[activeCite]
            : null
        }
        onClose={() => setActiveCite(null)}
      />

      {tab === 'corpus' && corpusResp && (
        <Card>
          <CardHeader>
            <CardTitle>Corpus preview</CardTitle>
            <CardDescription>
              Target: {corpusResp.target_language || 'auto'} • Sources: {corpusResp.sources?.length ?? 0}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <pre className="whitespace-pre-wrap text-xs text-slate-700 rounded-2xl border border-slate-200 bg-white/70 p-3 max-h-[420px] overflow-auto dark:text-white/80 dark:border-white/10 dark:bg-black/20">
              {corpusResp.corpus_preview || corpusResp.translated_preview || ''}
            </pre>
          </CardContent>
        </Card>
      )}
    </motion.div>
  )
}
