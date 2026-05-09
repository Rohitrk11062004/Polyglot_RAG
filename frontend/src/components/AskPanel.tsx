import { useEffect, useRef, useState, ChangeEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { toast } from 'sonner'
import { Mic, Square } from 'lucide-react'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card'
import { LANGUAGE_OPTIONS, langLabel } from '@/lib/languages'
import AnswerWithCitations from '@/components/AnswerWithCitations'
import CitationSidePanel from '@/components/CitationSidePanel'
import HypeTraceFlow from '@/components/HypeTraceFlow'
import TerminalLogger from '@/components/TerminalLogger'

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

function TopKInfo() {
  return (
    <span className="group relative inline-flex">
      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full border border-slate-200 bg-white text-xs text-slate-600 dark:border-white/15 dark:bg-black/20 dark:text-white/70">
        i
      </span>
      <span className="pointer-events-none absolute right-0 top-6 z-50 hidden w-56 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 shadow-lg group-hover:block dark:border-white/10 dark:bg-black/80 dark:text-white/80 backdrop-blur">
        Top K is how many chunks are retrieved from your index and passed as context. Higher K may help recall but can add noise.
      </span>
    </span>
  )
}

type AskPanelProps = {
  methodology?: 'hype' | 'baseline' | 'hyde'
}

export default function AskPanel({ methodology: methodologyProp = 'hype' }: AskPanelProps) {
  const conversationId = api.getUserId()
  const [q, setQ] = useState('')
  const [k, setK] = useState(5)
  const [status, setStatus] = useState('')
  const [answer, setAnswer] = useState('')
  const [answerOriginal, setAnswerOriginal] = useState('')
  const [sources, setSources] = useState<any[]>([])
  const [targetLang, setTargetLang] = useState<string>('en')
  const [llmProvider, setLlmProvider] = useState<'groq' | 'openrouter'>('groq')
  const [debug, setDebug] = useState<boolean>(true)
  const [citationMap, setCitationMap] = useState<Record<string, any> | null>(null)
  const [trace, setTrace] = useState<any>(null)
  const [activeCite, setActiveCite] = useState<string | null>(null)
  const [chatHistory, setChatHistory] = useState<Array<{ role: 'user' | 'assistant' | 'system'; content: string; created_at?: string }>>([])
  const [listening, setListening] = useState(false)
  const [requestStartedAt, setRequestStartedAt] = useState<number | null>(null)
  const [elapsedSec, setElapsedSec] = useState(0)
  const askAbortRef = useRef<AbortController | null>(null)
  const recognitionRef = useRef<{
    stop: () => void
  } | null>(null)

  useEffect(() => {
    let disposed = false
    ;(async () => {
      try {
        const convo = await api.getConversation(conversationId)
        if (!disposed) setChatHistory(Array.isArray(convo.messages) ? convo.messages : [])
      } catch {
        if (!disposed) setChatHistory([])
      }
    })()
    return () => {
      disposed = true
    }
  }, [conversationId])

  const askMutation = useMutation({
    mutationFn: async (signal: AbortSignal) =>
      api.ask(q, k, conversationId, {
        target_language: targetLang,
        debug,
        methodology: methodologyProp,
        llm_provider: llmProvider,
        signal,
      }),
  })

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

  async function onAsk() {
    if (!q.trim()) {
      toast.error('Ask a question')
      return
    }
    setStatus('Thinking...')
    setRequestStartedAt(Date.now())
    setAnswer('')
    setAnswerOriginal('')
    setSources([])
    setCitationMap(null)
    setTrace(null)
    setActiveCite(null)
    askAbortRef.current?.abort()
    const controller = new AbortController()
    askAbortRef.current = controller
    try {
      const res: any = await askMutation.mutateAsync(controller.signal)
      const err = (res as any)?.error as string | undefined
      if (err) {
        setAnswer('')
        setAnswerOriginal('')
        setSources([])
        setTrace(null)
        setStatus(`Ask error: ${err}`)
        return
      }
      setChatHistory((prev) => [
        ...prev,
        { role: 'user', content: q.trim() },
        { role: 'assistant', content: res.answer || '' },
      ])
      setAnswer(res.answer || '')
      setAnswerOriginal((res as any).answer_original || '')
      setSources(res.sources || [])
      setCitationMap((res as any).citation_map || null)
      setTrace((res as any).trace || null)
      setStatus('')
      if (res.out_of_scope) {
        toast.warning('Question looks unrelated to uploaded files', {
          description: `Doc term overlap ${((res.doc_relevance_score ?? 0) * 100).toFixed(0)}% (below threshold).`,
        })
      } else {
        toast.success('Answer ready')
      }
    } catch (e: any) {
      if (e?.name === 'AbortError') return
      const msg = e?.message || 'Ask failed'
      setStatus(`Ask error: ${msg}`)
    } finally {
      setRequestStartedAt(null)
      if (askAbortRef.current === controller) askAbortRef.current = null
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
      if (clean) setQ(clean)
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

  const busy = status === 'Thinking...'

  async function onClearChat() {
    try {
      await api.clearConversation(conversationId)
      setChatHistory([])
      setAnswer('')
      setAnswerOriginal('')
      setSources([])
      setCitationMap(null)
      setTrace(null)
      setActiveCite(null)
      toast.success('Chat history cleared')
    } catch (e: any) {
      toast.error('Failed to clear chat', { description: e?.message || 'Unknown error' })
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Ask</CardTitle>
          <CardDescription>Ask questions against the index you built from uploads.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-6 md:items-end">
            <div className="md:col-span-5">
              <label className="block text-xs font-semibold text-slate-600 dark:text-white/70 mb-2">Question</label>
              <div className="flex gap-2">
                <Input
                  value={q}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setQ(e.target.value)}
                  placeholder="What do you want to know?"
                />
                <Button type="button" variant="secondary" onClick={toggleMic} disabled={busy}>
                  {listening ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                </Button>
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-white/70 mb-2 inline-flex items-center gap-2">
                Top K <TopKInfo />
              </label>
              <Input
                type="number"
                min={1}
                max={20}
                value={k}
                onChange={(e: ChangeEvent<HTMLInputElement>) => setK(parseInt(e.target.value) || 5)}
              />
            </div>
          </div>

          <div className="mt-4 rounded-2xl border border-slate-200 bg-white/70 p-4 dark:border-white/10 dark:bg-black/20 backdrop-blur">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Language control</div>
            <div className="mt-3 grid gap-3 md:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-white/70 mb-2">Respond in</label>
                <select
                  value={targetLang}
                  onChange={(e) => setTargetLang(e.target.value)}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  {LANGUAGE_OPTIONS.map((opt) => (
                    <option key={opt.code} value={opt.code}>
                      {opt.label} ({opt.code})
                    </option>
                  ))}
                </select>
                <p className="mt-2 text-xs text-slate-500 dark:text-white/60">
                  Output will be forced to {langLabel(targetLang)}.
                </p>
              </div>
              <div className="text-xs text-slate-500 dark:text-white/60">
                <label className="block text-xs font-semibold text-slate-600 dark:text-white/70 mb-2">LLM provider</label>
                <select
                  value={llmProvider}
                  onChange={(e) => setLlmProvider(e.target.value as 'groq' | 'openrouter')}
                  className="mb-3 w-full rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
                >
                  <option value="groq">Groq</option>
                  <option value="openrouter">OpenRouter</option>
                </select>
                Methodology is selected in the Upload box and reused here for retrieval. Baseline uses extractive answers
                by default (no RAG LLM); set BASELINE_USE_LLM_FOR_ANSWER=true in the backend .env to synthesize with the
                LLM while keeping baseline retrieval.
                Citations are interactive. Click any [C#] tag to inspect chunk details.
              </div>
            </div>
          </div>

          <div className="mt-4 flex gap-2 items-center">
            <Button onClick={onAsk}>Ask</Button>
            <Button
              variant="secondary"
              onClick={() => {
                setQ('')
                setAnswer('')
                setSources([])
                setStatus('')
              }}
            >
              Clear
            </Button>
            <Button variant="secondary" onClick={onClearChat}>
              Clear Chat
            </Button>
            <label className="ml-4 inline-flex items-center gap-2 text-sm text-slate-700 dark:text-white/80 cursor-pointer font-medium">
              <input type="checkbox" checked={debug} onChange={(e) => setDebug(e.target.checked)} className="accent-emerald-500 w-4 h-4" />
              Show background workflow
            </label>
          </div>

          <div className="mt-4">
            <TerminalLogger
              running={busy && debug}
              outputLang={targetLang}
              maxPages={1}
              action="local_ask"
              methodology={methodologyProp}
            />
          </div>
          {busy ? (
            <div className="mt-3 rounded-2xl border border-emerald-200 bg-emerald-50/80 p-3 dark:border-emerald-900/40 dark:bg-emerald-950/20">
              <div className="flex items-center justify-between text-xs text-emerald-800 dark:text-emerald-300">
                <span>Processing your query... backend is still running.</span>
                <span>{elapsedSec}s</span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-emerald-200/80 dark:bg-emerald-900/50">
                <div className="h-full w-1/3 animate-pulse rounded-full bg-emerald-500" />
              </div>
            </div>
          ) : null}

          {!busy && status && <p className="mt-3 text-sm text-rose-600 dark:text-rose-400">{status}</p>}
        </CardContent>
      </Card>

      {answer && (
        <Card>
          <CardHeader>
            <CardTitle>Answer</CardTitle>
            <CardDescription>Generated from your uploaded corpus.</CardDescription>
          </CardHeader>
          <CardContent>
            <AnswerWithCitations
              answer={answer}
              citationMap={citationMap}
              onCitationClick={(key) => setActiveCite(key)}
            />

            {answerOriginal ? (
              <div className="mt-4 rounded-2xl border border-slate-200 bg-white/70 p-3 text-sm text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/70">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">Original answer</div>
                <p className="mt-2 whitespace-pre-wrap">{answerOriginal}</p>
              </div>
            ) : null}

            {trace ? <HypeTraceFlow trace={trace} mode="upload" /> : null}

            {!!sources.length && (
              <div className="mt-5">
                <div className="text-sm font-semibold text-slate-900 dark:text-white">Sources</div>
                <ul className="mt-2 list-disc pl-5 text-sm text-slate-700 dark:text-white/80 space-y-1">
                  {sources.map((s, i) => (
                    <li key={i} className="break-words">
                      {typeof s === 'string' ? s : s.url || s.title || JSON.stringify(s)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Chat History</CardTitle>
          <CardDescription>Previous turns in this Upload+Ask session (persists until cleared).</CardDescription>
        </CardHeader>
        <CardContent>
          {!chatHistory.length ? (
            <p className="text-sm text-slate-600 dark:text-white/70">No previous messages yet.</p>
          ) : (
            <div className="space-y-2 max-h-[360px] overflow-auto pr-1">
              {chatHistory.map((m, idx) => (
                <div
                  key={`${idx}-${m.created_at || ''}`}
                  className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm whitespace-pre-wrap ${
                      m.role === 'user'
                        ? 'bg-emerald-600 text-white'
                        : 'border border-slate-200 bg-white/80 text-slate-800 dark:border-white/10 dark:bg-black/30 dark:text-white/90'
                    }`}
                  >
                    {m.content}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <CitationSidePanel
        open={Boolean(activeCite)}
        citationKey={activeCite}
        entry={activeCite && citationMap ? (citationMap as any)[activeCite] : null}
        onClose={() => setActiveCite(null)}
      />
    </motion.div>
  )
}




