import { useMemo, useState } from 'react'

type WebAskRequest = {
  question: string
  k?: number
  max_pages?: number
  max_discovery_results?: number
  timeout_s?: number
  target_corpus_words?: number
  max_corpus_words?: number
  max_words_per_page?: number
  min_words_per_page?: number
  allowed_domains?: string[]
  blocked_domains?: string[]
  prefer_page_types?: string[]
  target_language?: string
  translate_output?: boolean
  allow_only_original_content?: boolean
  return_mode?: 'corpus_only' | 'answer_only' | 'answer_and_corpus' | 'answer_with_citations'
  include_corpus?: boolean
  corpus_preview_chars?: number
  debug?: boolean
}

type WebCorpusResponse = {
  question: string
  target_language?: string | null
  allow_only_original_content: boolean
  stats?: any
  sources?: any[]
  corpus_text?: string
  corpus_preview?: string
  translated_preview?: string | null
}

type WebAskResponse = {
  question: string
  target_language?: string | null
  allow_only_original_content: boolean
  stats?: any
  answer?: string
  answer_original?: string | null
  error?: string
  sources?: any[]
  corpus_preview?: string
}

const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const LANGUAGE_OPTIONS: Array<{ label: string; value: string }> = [
  { label: 'Auto (detect from question / “in <lang>”)', value: '' },
  { label: 'English (en)', value: 'en' },
  { label: 'Hindi (hi)', value: 'hi' },
  { label: 'Spanish (es)', value: 'es' },
  { label: 'French (fr)', value: 'fr' },
  { label: 'German (de)', value: 'de' },
  { label: 'Tamil (ta)', value: 'ta' },
  { label: 'Marathi (mr)', value: 'mr' },
  { label: 'Bengali (bn)', value: 'bn' },
  { label: 'Gujarati (gu)', value: 'gu' },
  { label: 'Punjabi (pa)', value: 'pa' },
  { label: 'Urdu (ur)', value: 'ur' },
  { label: 'Japanese (ja)', value: 'ja' },
  { label: 'Korean (ko)', value: 'ko' },
  { label: 'Chinese (zh)', value: 'zh' },
]

const PAGE_TYPE_OPTIONS: Array<{ label: string; value: string }> = [
  { label: 'Official docs', value: 'official_docs' },
  { label: 'Research papers', value: 'paper' },
  { label: 'PDF papers', value: 'paper_pdf' },
  { label: 'Discussions', value: 'discussion' },
  { label: 'General web', value: 'web' },
]

function toList(value: string): string[] {
  return value
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

async function callApi<T>(path: string, body: any): Promise<T> {
  const res = await fetch(`${apiBase}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`)
  return data as T
}

async function callQuery<T>(body: any): Promise<T> {
  return callApi<T>('/query', body)
}

function GlassCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-white/10 bg-black/35 p-5 backdrop-blur">
      <h2 className="text-sm font-semibold uppercase tracking-wider text-white/70">{title}</h2>
      <div className="mt-3">{children}</div>
    </section>
  )
}

export default function TryNow() {
  const [tab, setTab] = useState<'ask' | 'corpus'>('ask')
  const [question, setQuestion] = useState('Explain RAG in Hindi')
  const [targetLanguage, setTargetLanguage] = useState('')
  const [allowOnlyOriginal, setAllowOnlyOriginal] = useState(false)
  const [translateOutput, setTranslateOutput] = useState(true)
  const [maxPages, setMaxPages] = useState(8)
  const [maxDiscovery, setMaxDiscovery] = useState(30)
  const [targetWords, setTargetWords] = useState(2000)
  const [maxWords, setMaxWords] = useState(3000)
  const [minWordsPerPage, setMinWordsPerPage] = useState(80)
  const [maxWordsPerPage, setMaxWordsPerPage] = useState(800)
  const [k, setK] = useState(5)
  const [allowedDomains, setAllowedDomains] = useState('')
  const [blockedDomains, setBlockedDomains] = useState('')
  const [preferTypes, setPreferTypes] = useState<string[]>(['official_docs', 'paper', 'discussion'])
  const [debug, setDebug] = useState(true)

  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [askResp, setAskResp] = useState<WebAskResponse | null>(null)
  const [corpusResp, setCorpusResp] = useState<WebCorpusResponse | null>(null)

  const request: WebAskRequest = useMemo(
    () => ({
      question,
      k,
      max_pages: maxPages,
      max_discovery_results: maxDiscovery,
      target_corpus_words: targetWords,
      max_corpus_words: maxWords,
      min_words_per_page: minWordsPerPage,
      max_words_per_page: maxWordsPerPage,
      allowed_domains: toList(allowedDomains),
      blocked_domains: toList(blockedDomains),
      prefer_page_types: preferTypes,
      target_language: targetLanguage.trim() ? targetLanguage.trim() : undefined,
      translate_output: translateOutput,
      allow_only_original_content: allowOnlyOriginal,
      include_corpus: true,
      corpus_preview_chars: 3500,
      debug,
      return_mode: 'answer_with_citations',
    }),
    [
      question,
      k,
      maxPages,
      maxDiscovery,
      targetWords,
      maxWords,
      minWordsPerPage,
      maxWordsPerPage,
      allowedDomains,
      blockedDomains,
      preferTypes,
      targetLanguage,
      translateOutput,
      allowOnlyOriginal,
      debug,
    ]
  )

  async function runAsk() {
    setBusy(true)
    setError(null)
    setAskResp(null)
    try {
      const data = await callQuery<any>({
        query: request.question,
        source_mode: 'web',
        methodology: 'hype',
        target_lang: request.target_language || 'en',
      })
      setAskResp({
        question: request.question,
        target_language: request.target_language || 'en',
        allow_only_original_content: Boolean(request.allow_only_original_content),
        answer: data?.answer ?? '',
        answer_original: null,
        error: data?.no_info ? 'No reliable web sources found for this query.' : undefined,
        sources: Array.isArray(data?.sources) ? data.sources : [],
        corpus_preview: data?.answer ?? '',
        stats: {
          no_info: data?.no_info,
          methodology: data?.methodology,
          latency_ms: data?.latency_ms,
          retrieval_latency_ms: data?.retrieval_latency_ms,
        },
      })
    } catch (e: any) {
      setError(e?.message || String(e))
    } finally {
      setBusy(false)
    }
  }

  async function runCorpus() {
    setBusy(true)
    setError(null)
    setCorpusResp(null)
    try {
      const data = await callQuery<any>({
        query: request.question,
        source_mode: 'web',
        methodology: 'hype',
        target_lang: request.target_language || 'en',
      })
      setCorpusResp({
        question: request.question,
        target_language: request.target_language || 'en',
        allow_only_original_content: Boolean(request.allow_only_original_content),
        sources: Array.isArray(data?.sources) ? data.sources : [],
        corpus_text: data?.answer ?? '',
        corpus_preview: data?.answer ?? '',
        translated_preview: null,
        stats: {
          no_info: data?.no_info,
          methodology: data?.methodology,
          latency_ms: data?.latency_ms,
          retrieval_latency_ms: data?.retrieval_latency_ms,
        },
      })
    } catch (e: any) {
      setError(e?.message || String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="relative z-10">
      <div className="mx-auto max-w-6xl px-6 pt-28 pb-16">
        <div className="flex flex-col gap-10">
          <div>
            <h1 className="text-3xl font-semibold text-white">Try Poly-RAG</h1>
            <p className="mt-2 text-white/70">Ask → fetch web corpus → answer with citations (optional translation)</p>
          </div>

          <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
            <div className="space-y-6">
              <GlassCard title="Question">
                <textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  rows={5}
                  className="w-full resize-y rounded-xl border border-white/10 bg-black/30 p-3 text-white outline-none focus:border-emerald-400/40"
                />

                <div className="mt-4 grid gap-3">
                  <div>
                    <label className="text-xs text-white/70">Target language</label>
                    <select
                      value={targetLanguage}
                      onChange={(e) => setTargetLanguage(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                    >
                      {LANGUAGE_OPTIONS.map((opt) => (
                        <option key={opt.value || '__auto__'} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs text-white/70">Top-k chunks</label>
                      <input
                        type="number"
                        value={k}
                        onChange={(e) => setK(Number(e.target.value))}
                        min={1}
                        max={20}
                        className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-white/70">Max pages</label>
                      <input
                        type="number"
                        value={maxPages}
                        onChange={(e) => setMaxPages(Number(e.target.value))}
                        min={1}
                        max={30}
                        className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                      />
                    </div>
                  </div>

                  <details className="rounded-xl border border-white/10 bg-black/20 p-3">
                    <summary className="cursor-pointer text-sm text-white/80">Advanced options</summary>

                    <div className="mt-3 grid gap-3">
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="text-xs text-white/70">Max discovery</label>
                          <input
                            type="number"
                            value={maxDiscovery}
                            onChange={(e) => setMaxDiscovery(Number(e.target.value))}
                            min={5}
                            max={60}
                            className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                          />
                        </div>
                        <div>
                          <label className="text-xs text-white/70">Target corpus words</label>
                          <input
                            type="number"
                            value={targetWords}
                            onChange={(e) => setTargetWords(Number(e.target.value))}
                            min={200}
                            className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                          />
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="text-xs text-white/70">Max corpus words</label>
                          <input
                            type="number"
                            value={maxWords}
                            onChange={(e) => setMaxWords(Number(e.target.value))}
                            min={200}
                            className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                          />
                        </div>
                        <div>
                          <label className="text-xs text-white/70">Min words/page</label>
                          <input
                            type="number"
                            value={minWordsPerPage}
                            onChange={(e) => setMinWordsPerPage(Number(e.target.value))}
                            min={0}
                            className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                          />
                        </div>
                      </div>

                      <div>
                        <label className="text-xs text-white/70">Max words/page</label>
                        <input
                          type="number"
                          value={maxWordsPerPage}
                          onChange={(e) => setMaxWordsPerPage(Number(e.target.value))}
                          min={50}
                          className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                        />
                      </div>

                      <div>
                        <label className="text-xs text-white/70">Preferred page types</label>
                        <select
                          multiple
                          value={preferTypes}
                          onChange={(e) => {
                            const selected = Array.from(e.target.selectedOptions).map((o) => o.value)
                            setPreferTypes(selected)
                          }}
                          size={PAGE_TYPE_OPTIONS.length}
                          className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white outline-none focus:border-emerald-400/40"
                        >
                          {PAGE_TYPE_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                        <div className="mt-1 text-xs text-white/50">Tip: hold Ctrl/⌘ to select multiple.</div>
                      </div>

                      <div>
                        <label className="text-xs text-white/70">Allowed domains (comma)</label>
                        <input
                          value={allowedDomains}
                          onChange={(e) => setAllowedDomains(e.target.value)}
                          placeholder="docs.python.org, arxiv.org"
                          className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white placeholder:text-white/40 outline-none focus:border-emerald-400/40"
                        />
                      </div>

                      <div>
                        <label className="text-xs text-white/70">Blocked domains (comma)</label>
                        <input
                          value={blockedDomains}
                          onChange={(e) => setBlockedDomains(e.target.value)}
                          placeholder="medium.com"
                          className="mt-1 w-full rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-white placeholder:text-white/40 outline-none focus:border-emerald-400/40"
                        />
                      </div>

                      <div className="mt-2 grid gap-2">
                        <label className="flex items-center gap-2 text-sm text-white/80">
                          <input type="checkbox" checked={translateOutput} onChange={(e) => setTranslateOutput(e.target.checked)} />
                          Translate output
                        </label>
                        <label className="flex items-center gap-2 text-sm text-white/80">
                          <input type="checkbox" checked={allowOnlyOriginal} onChange={(e) => setAllowOnlyOriginal(e.target.checked)} />
                          Allow only original-language pages
                        </label>
                        <label className="flex items-center gap-2 text-sm text-white/80">
                          <input type="checkbox" checked={debug} onChange={(e) => setDebug(e.target.checked)} />
                          Debug
                        </label>
                      </div>
                    </div>
                  </details>

                  <div className="mt-2 flex items-center gap-2">
                    <button
                      disabled={busy}
                      onClick={tab === 'ask' ? runAsk : runCorpus}
                      className="rounded-xl bg-emerald-400/20 px-4 py-2 text-sm font-semibold text-emerald-100 hover:bg-emerald-400/25 disabled:opacity-60"
                    >
                      {busy ? 'Running…' : tab === 'ask' ? 'Ask (web)' : 'Build corpus'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setTab(tab === 'ask' ? 'corpus' : 'ask')}
                      className="rounded-xl bg-white/10 px-4 py-2 text-sm font-semibold text-white/90 hover:bg-white/15"
                    >
                      {tab === 'ask' ? 'Switch to corpus' : 'Switch to ask'}
                    </button>
                  </div>

                  {error && <div className="mt-3 rounded-xl border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-100">{error}</div>}
                </div>
              </GlassCard>
            </div>

            <div className="space-y-6">
              <GlassCard title="Answer">
                {tab === 'ask' ? (
                  askResp?.error ? (
                    <div className="rounded-xl border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-100">{askResp.error}</div>
                  ) : (
                    <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-sm text-white/90">
                      {askResp?.answer || 'Run Ask to see output…'}
                    </pre>
                  )
                ) : (
                  <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-sm text-white/90">
                    {corpusResp?.corpus_text || 'Run Build corpus to see output…'}
                  </pre>
                )}

                {tab === 'ask' && askResp?.answer_original && (
                  <div className="mt-4">
                    <div className="text-xs font-semibold uppercase tracking-wider text-white/60">Original</div>
                    <pre className="mt-2 max-h-[240px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-sm text-white/90">
                      {askResp.answer_original}
                    </pre>
                  </div>
                )}
              </GlassCard>

              <div className="grid gap-6 md:grid-cols-2">
                <GlassCard title="Stats">
                  <pre className="max-h-[360px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-xs text-white/90">
                    {JSON.stringify((tab === 'ask' ? askResp?.stats : corpusResp?.stats) || {}, null, 2)}
                  </pre>
                </GlassCard>

                <GlassCard title="Sources">
                  <pre className="max-h-[360px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-xs text-white/90">
                    {JSON.stringify((tab === 'ask' ? askResp?.sources : corpusResp?.sources) || [], null, 2)}
                  </pre>
                </GlassCard>
              </div>

              {tab === 'ask' && askResp?.corpus_preview && (
                <GlassCard title="Corpus preview">
                  <pre className="max-h-[360px] overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-black/30 p-4 text-xs text-white/90">
                    {askResp.corpus_preview}
                  </pre>
                </GlassCard>
              )}
            </div>
          </div>

          <div className="text-center text-sm text-white/50">API: {apiBase}</div>
        </div>
      </div>
    </main>
  )
}
