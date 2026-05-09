import { z } from 'zod'
import { toast } from 'sonner'
import type { HypeChunkEntry } from '@/lib/hypeUpload'

type AnyObj = Record<string, any>

// Prefer explicit VITE_API_BASE; fallback heuristics:
// - dev: talk to backend on localhost:8000
// - file:// (opening dist/index.html directly): also talk to localhost:8000
// - otherwise: same-origin (''), expecting a reverse-proxy in front
const API_BASE: string = (() => {
  const envBase =
    (import.meta as any).env?.VITE_API_BASE_URL ??
    (import.meta as any).env?.VITE_API_BASE
  if (envBase) return String(envBase)

  const isDev = Boolean((import.meta as any).env?.DEV)
  if (isDev) return 'http://localhost:8000'

  try {
    const proto = window.location?.protocol
    const host = window.location?.hostname
    if (proto === 'file:') return 'http://localhost:8000'
    if (host === 'localhost' || host === '127.0.0.1') return 'http://localhost:8000'
  } catch {
    // ignore
  }

  return ''
})()

export const schemas = {
  config: z.object({
    app_name: z.string().optional(),
    llm_provider: z.string().optional(),
    target: z.string().optional(),
  }),
  status: z.object({
    ok: z.boolean().optional(),
    query_count: z.number().optional(),
    reliability_pass_rate: z.number().optional(),
    citation_pass_rate: z.number().optional(),
  }),
  askResp: z.object({
    answer: z.string().default(''),
    answer_original: z.string().nullable().optional(),
    reasoning_summary: z.string().nullable().optional(),
    citations_used: z.array(z.string()).optional(),
    citation_map: z.record(z.string(), z.any()).optional(),
    hype: z.record(z.string(), z.any()).optional(),
    trace: z.any().optional(),
    target_language: z.string().nullable().optional(),
    sources: z.array(z.any()).default([]),
    error: z.string().optional(),
    out_of_scope: z.boolean().optional(),
    doc_relevance_score: z.number().optional(),
    methodology: z.string().optional(),
    latency_ms: z.number().optional(),
    retrieval_latency_ms: z.number().optional(),
    overall_confidence: z.number().optional(),
    confidence_badge: z.string().optional(),
    faithfulness_score: z.number().optional(),
    usefulness_score: z.number().optional(),
    reliability_passed: z.boolean().optional(),
    citation_passed: z.boolean().optional(),
    drift_score: z.number().optional(),
    judge: z.any().optional(),
    grounding: z.any().optional(),
    citations: z.any().optional(),
  }),
  uploadResp: z.object({
    ok: z.boolean().optional().default(true),
    documents: z.number().optional(),
    chunks: z.number().optional(),
    index_name: z.string().optional(),
    generated_questions_by_chunk: z.array(z.any()).optional(),
    indexing_latency_ms: z.number().optional(),
  }),
  webCorpusResp: z.object({
    question: z.string().optional(),
    target_language: z.string().nullable().optional(),
    allow_only_original_content: z.boolean().optional(),
    stats: z.any().optional(),
    sources: z.array(z.any()).optional(),
    corpus_text: z.string().optional(),
    corpus_preview: z.string().optional(),
    translated_preview: z.string().nullable().optional(),
  }),
  webAskResp: z.object({
    question: z.string().optional(),
    target_language: z.string().nullable().optional(),
    allow_only_original_content: z.boolean().optional(),
    stats: z.any().optional(),
    probable_questions: z.array(z.string()).optional(),
    answer: z.string().default(''),
    answer_original: z.string().nullable().optional(),
    reasoning_summary: z.string().nullable().optional(),
    citations_used: z.array(z.string()).optional(),
    citation_map: z.record(z.string(), z.any()).optional(),
    hype: z.record(z.string(), z.any()).optional(),
    trace: z.any().optional(),
    sources: z.array(z.any()).optional(),
    corpus_preview: z.string().optional(),
    error: z.string().optional(),
    overall_confidence: z.number().optional(),
    confidence_badge: z.string().optional(),
    faithfulness_score: z.number().optional(),
    usefulness_score: z.number().optional(),
    reliability_passed: z.boolean().optional(),
    citation_passed: z.boolean().optional(),
    drift_score: z.number().optional(),
    judge: z.any().optional(),
    grounding: z.any().optional(),
    citations: z.any().optional(),
  }),
}

export type ConfigResponse = z.infer<typeof schemas.config>
export type StatusResponse = z.infer<typeof schemas.status>
export type AskResponse = z.infer<typeof schemas.askResp>
export type AskRequestOptions = {
  target_language?: string | null
  translate_output?: boolean
  debug?: boolean
  methodology?: 'hype' | 'baseline' | 'hyde'
  llm_provider?: 'groq' | 'openrouter'
  signal?: AbortSignal
}
export type UploadResponse = z.infer<typeof schemas.uploadResp>

export type WebAskRequest = {
  question: string
  methodology?: 'hype' | 'baseline' | 'hyde'
  llm_provider?: 'groq' | 'openrouter'
  source_mode?: 'web' | 'documents' | 'both'
  k?: number
  max_pages?: number
  max_discovery_results?: number | null
  timeout_s?: number
  target_corpus_words?: number
  max_corpus_words?: number
  max_words_per_page?: number
  min_words_per_page?: number
  allowed_domains?: string[]
  blocked_domains?: string[]
  prefer_page_types?: string[]
  // Step-4: explicit source-scope languages for multi-lingual web discovery
  search_languages?: string[]
  target_language?: string | null
  translate_output?: boolean
  allow_only_original_content?: boolean
  auto_tune?: boolean
  enforce_format?: boolean
  return_mode?: string
  include_corpus?: boolean
  corpus_preview_chars?: number
  debug?: boolean
  signal?: AbortSignal
}

export type WebAskResponse = z.infer<typeof schemas.webAskResp>
export type WebCorpusResponse = z.infer<typeof schemas.webCorpusResp>
export type MetricsResponse = {
  query_count?: number
  latency_p50_ms?: number
  latency_p95_ms?: number
  reliability_pass_rate?: number
  citation_pass_rate?: number
  by_methodology?: Record<
    string,
    {
      query_count?: number
      latency_p50_ms?: number
      latency_p95_ms?: number
      reliability_pass_rate?: number
      citation_pass_rate?: number
      no_info_rate?: number
      query_failed_count?: number
    }
  >
}

export type EvalMetricsResponse = {
  summary?: {
    total_queries?: number
    avg_confidence?: number
    refusal_rate?: number
    avg_judge_score?: number
    avg_faithfulness?: number
    avg_usefulness?: number
    avg_grounding_score?: number
    languages?: Record<string, number>
    intents?: Record<string, number>
    judge_verdict_dist?: Record<string, number>
    avg_confidence_by_intent?: Record<string, number>
    failed_queries?: Array<{
      query: string
      confidence: number
      refused: boolean
      refusal_reason?: string
      judge_verdict?: string
    }>
  }
  records_count?: number
}

export type ChatMessage = {
  role: 'user' | 'assistant' | 'system'
  content: string
  created_at?: string
}

export type ConversationResponse = {
  conversation_id: string
  messages: ChatMessage[]
}

export type StreamEvent =
  | { type: 'token'; content: string }
  | { type: 'final'; payload: AnyObj }
  | { type: 'error'; error: string }

function getUserId(): string {
  try {
    const KEY = 'iomp_user_id'
    const existing = localStorage.getItem(KEY)
    if (existing) return existing

    const generated =
      typeof crypto !== 'undefined' && crypto.getRandomValues
        ? Array.from(crypto.getRandomValues(new Uint8Array(8)))
            .map((b) => b.toString(16).padStart(2, '0'))
            .join('')
        : String(Date.now())
    localStorage.setItem(KEY, generated)
    return generated
  } catch {
    return 'default'
  }
}

async function reqJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init)
  const data = (await res.json().catch(() => ({}))) as AnyObj
  if (!res.ok) {
    const msg = (data?.detail || data?.error || `HTTP ${res.status}`) as string
    // Centralized, user-friendly error surfacing.
    // Callers may still catch and do local UI state updates.
    try {
      toast.error('Request failed', { description: msg })
    } catch {
      // ignore
    }
    const err = new Error(msg) as any
    err.status = res.status
    err.path = path
    throw err
  }
  return data as T
}

export const api = {
  getUserId,

  async health(): Promise<any> {
    return reqJson('/health')
  },

  async config(): Promise<ConfigResponse> {
    const conf = await reqJson<any>('/config')
    return schemas.config.parse({
      app_name: 'HyPE',
      llm_provider: null,
      target: conf?.active_index_name ?? 'unknown',
    })
  },

  async status(): Promise<StatusResponse> {
    const data = await reqJson<any>('/status')
    return schemas.status.parse({
      ok: Boolean(data?.ok),
      query_count: data?.query_count ?? 0,
      reliability_pass_rate: data?.reliability_pass_rate ?? 0,
      citation_pass_rate: data?.citation_pass_rate ?? 0,
    })
  },

  async metrics(): Promise<MetricsResponse> {
    return reqJson<MetricsResponse>('/metrics')
  },

  async metricsEval(): Promise<EvalMetricsResponse> {
    return reqJson<EvalMetricsResponse>('/metrics/eval')
  },

  async upload(
    files: File[],
    userId = getUserId(),
    methodology: 'hype' | 'baseline' | 'hyde' = 'hype'
  ): Promise<UploadResponse> {
    const form = new FormData()
    files.forEach((f) => form.append('files', f, f.name))
    form.append('user_id', userId)
    form.append('methodology', methodology)
    const data = await reqJson<any>('/upload', {
      method: 'POST',
      body: form,
    })
    return schemas.uploadResp.parse({
      ok: Boolean(data?.ok ?? true),
      documents: data?.documents ?? 0,
      chunks: data?.chunks ?? data?.indexed_chunks ?? 0,
      index_name: data?.index_name ?? `user-${userId}`,
      generated_questions_by_chunk: data?.generated_questions_by_chunk ?? [],
      indexing_latency_ms: typeof data?.indexing_latency_ms === 'number' ? data.indexing_latency_ms : undefined,
    })
  },

  async uploadViaWorker(
    files: File[],
    methodology: 'hype' | 'baseline' | 'hyde' = 'hype',
    onProgress?: (status: string) => void,
    onHyPEPreviewUpdate?: (entries: HypeChunkEntry[]) => void
  ): Promise<UploadResponse> {
    const encoded = await Promise.all(
      files.map(
        (f) =>
          new Promise<any>((resolve, reject) => {
            const reader = new FileReader()
            reader.onload = () => {
              const data = String(reader.result || '')
              const b64 = data.includes(',') ? data.split(',')[1] : data
              resolve({ filename: f.name, content_base64: b64, content_type: f.type || 'application/octet-stream' })
            }
            reader.onerror = () => reject(new Error(`Failed to read ${f.name}`))
            reader.readAsDataURL(f)
          })
      )
    )
    const submit = await reqJson<any>('/workers/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ files: encoded, methodology }),
    })
    const jobId = String(submit?.job_id || '')
    if (!jobId) throw new Error('Worker submit failed: missing job id')
    let lastPreviewCount = 0
    for (let i = 0; i < 600; i += 1) {
      const status = await reqJson<any>(`/workers/index/${jobId}`)
      const s = String(status?.status || '')
      onProgress?.(s)
      const previewRows = Array.isArray(status?.result?.generated_questions_by_chunk)
        ? (status.result.generated_questions_by_chunk as HypeChunkEntry[])
        : []
      if (previewRows.length !== lastPreviewCount) {
        lastPreviewCount = previewRows.length
        onHyPEPreviewUpdate?.(previewRows)
      }
      if (s === 'completed') {
        const result = status?.result || {}
        return schemas.uploadResp.parse({
          ok: true,
          documents: result.documents ?? 0,
          chunks: result.chunks ?? 0,
          index_name: 'worker_index',
          generated_questions_by_chunk: previewRows,
          indexing_latency_ms:
            typeof result.indexing_latency_ms === 'number' ? result.indexing_latency_ms : undefined,
        })
      }
      if (s === 'failed') {
        throw new Error(status?.error || 'Worker indexing failed')
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    throw new Error('Worker indexing timed out')
  },

  async ask(question: string, k = 5, userId = getUserId(), opts?: AskRequestOptions): Promise<AskResponse> {
    const askData = await reqJson<any>('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: opts?.signal,
      body: JSON.stringify({
        question,
        k,
        conversation_id: userId,
        user_id: userId,
        target_language: opts?.target_language || 'en',
        methodology: opts?.methodology || 'hype',
        llm_provider: opts?.llm_provider,
      }),
    })

    return schemas.askResp.parse({
      answer: askData?.answer ?? '',
      answer_original: askData?.answer_original ?? null,
      target_language: askData?.target_language ?? opts?.target_language ?? 'en',
      sources: askData?.sources ?? [],
      citation_map: askData?.citation_map ?? {},
      citations_used: askData?.citations_used ?? [],
      hype: askData?.hype ?? {},
      trace: {
        ...(askData?.trace ?? {}),
        methodology: askData?.methodology ?? askData?.trace?.methodology ?? opts?.methodology ?? 'hype',
        latency_ms:
          (typeof askData?.latency_ms === 'number' ? askData?.latency_ms : askData?.trace?.latency_ms) ?? null,
        retrieval_latency_ms:
          (typeof askData?.retrieval_latency_ms === 'number'
            ? askData?.retrieval_latency_ms
            : askData?.trace?.retrieval_latency_ms) ?? null,
        stage_latencies_ms: askData?.trace?.stage_latencies_ms ?? askData?.stage_latencies_ms ?? {},
      },
      error: askData?.error,
      out_of_scope: Boolean(askData?.out_of_scope),
      doc_relevance_score: typeof askData?.doc_relevance_score === 'number' ? askData.doc_relevance_score : undefined,
      methodology: askData?.methodology ?? askData?.trace?.methodology ?? opts?.methodology ?? 'hype',
      latency_ms:
        (typeof askData?.latency_ms === 'number' ? askData?.latency_ms : askData?.trace?.latency_ms) ?? undefined,
      retrieval_latency_ms:
        (typeof askData?.retrieval_latency_ms === 'number'
          ? askData?.retrieval_latency_ms
          : askData?.trace?.retrieval_latency_ms) ?? undefined,
      overall_confidence: typeof askData?.overall_confidence === 'number' ? askData.overall_confidence : undefined,
      confidence_badge: askData?.confidence_badge,
      faithfulness_score: typeof askData?.faithfulness_score === 'number' ? askData.faithfulness_score : undefined,
      usefulness_score: typeof askData?.usefulness_score === 'number' ? askData.usefulness_score : undefined,
      reliability_passed: typeof askData?.reliability_passed === 'boolean' ? askData.reliability_passed : undefined,
      citation_passed: typeof askData?.citation_passed === 'boolean' ? askData.citation_passed : undefined,
      drift_score: typeof askData?.drift_score === 'number' ? askData.drift_score : undefined,
      judge: askData?.judge,
      grounding: askData?.grounding,
      citations: askData?.citations,
    })
  },

  async reset(): Promise<{ ok: boolean; message?: string }> {
    return reqJson('/reset', { method: 'POST' })
  },

  async getConversation(conversationId: string): Promise<ConversationResponse> {
    return reqJson<ConversationResponse>(`/chat/conversations/${encodeURIComponent(conversationId)}`)
  },

  async clearConversation(conversationId: string): Promise<{ ok: boolean }> {
    return reqJson<{ ok: boolean }>(`/chat/conversations/${encodeURIComponent(conversationId)}`, {
      method: 'DELETE',
    })
  },

  async webCorpus(req: WebAskRequest): Promise<WebCorpusResponse> {
    const data = await reqJson<any>('/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: req.signal,
      body: JSON.stringify({
        query: req.question,
        source_mode: req.source_mode || 'web',
        methodology: req.methodology || 'hype',
        target_lang: req.target_language || 'en',
        llm_provider: req.llm_provider,
      }),
    })
    const parsed = schemas.webCorpusResp.safeParse({
      question: req.question,
      target_language: req.target_language || 'en',
      allow_only_original_content: Boolean(req.allow_only_original_content),
      corpus_text: data?.answer ?? '',
      corpus_preview: data?.answer ?? '',
      sources: Array.isArray(data?.sources) ? data.sources : [],
    })
    if (!parsed.success) {
      toast.error('Web corpus parse error', { description: parsed.error.message })
      throw parsed.error
    }
    return parsed.data
  },

  async webAsk(req: WebAskRequest): Promise<WebAskResponse> {
    const data = await reqJson<any>('/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: req.signal,
      body: JSON.stringify({
        query: req.question,
        source_mode: req.source_mode || 'web',
        methodology: req.methodology || 'hype',
        target_lang: req.target_language || 'en',
        llm_provider: req.llm_provider,
      }),
    })
    const parsed = schemas.webAskResp.safeParse({
      question: req.question,
      target_language: req.target_language || 'en',
      allow_only_original_content: Boolean(req.allow_only_original_content),
      answer: data?.answer ?? '',
      answer_original: null,
      sources: Array.isArray(data?.sources) ? data.sources : [],
      corpus_preview: data?.answer ?? '',
      error: data?.no_info ? 'No reliable web sources found for this query.' : undefined,
      overall_confidence: typeof data?.overall_confidence === 'number' ? data.overall_confidence : undefined,
      confidence_badge: data?.confidence_badge,
      faithfulness_score: typeof data?.faithfulness_score === 'number' ? data.faithfulness_score : undefined,
      usefulness_score: typeof data?.usefulness_score === 'number' ? data.usefulness_score : undefined,
      reliability_passed: typeof data?.reliability_passed === 'boolean' ? data.reliability_passed : undefined,
      citation_passed: typeof data?.citation_passed === 'boolean' ? data.citation_passed : undefined,
      drift_score: typeof data?.drift_score === 'number' ? data.drift_score : undefined,
      judge: data?.judge,
      grounding: data?.grounding,
      citations: data?.citations,
      trace: {
        ...(data?.trace || {}),
        methodology: data?.methodology || req.methodology || 'hype',
        latency_ms: data?.latency_ms ?? null,
        retrieval_latency_ms: data?.retrieval_latency_ms ?? null,
        stage_latencies_ms: data?.stage_latencies_ms ?? {},
      },
    })
    if (!parsed.success) {
      toast.error('Web response parse error', { description: parsed.error.message })
      throw parsed.error
    }
    return parsed.data
  },

  async queryStream(
    req: {
      query: string
      source_mode: 'web' | 'documents' | 'both'
      methodology: 'hype' | 'baseline' | 'hyde'
      target_lang?: string
      llm_provider?: 'groq' | 'openrouter'
    },
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal
  ): Promise<void> {
    const res = await fetch(`${API_BASE}/query/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
      signal,
    })
    if (!res.ok || !res.body) {
      throw new Error(`Stream failed: HTTP ${res.status}`)
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''
      for (const part of parts) {
        const line = part.trim()
        if (!line.startsWith('data:')) continue
        const payload = line.slice(5).trim()
        if (!payload) continue
        try {
          onEvent(JSON.parse(payload))
        } catch {
          // ignore malformed chunks
        }
      }
    }
  },
}
