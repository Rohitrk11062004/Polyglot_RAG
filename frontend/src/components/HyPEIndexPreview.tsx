import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card'
import type { HypeChunkEntry } from '@/lib/hypeUpload'

type Props = {
  entries: HypeChunkEntry[]
}

export default function HyPEIndexPreview({ entries }: Props) {
  if (!entries.length) return null

  return (
    <Card className="border-emerald-200/60 dark:border-emerald-500/20">
      <CardHeader>
        <CardTitle>HyPE index — chunks & hypothetical questions</CardTitle>
        <CardDescription>
          Per the HyPE paper: each chunk is indexed with multiple LLM-generated questions (offline). These are the same
          prompts embedded into the HyPE vector store for question–question retrieval.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="max-h-[min(70vh,520px)] space-y-4 overflow-y-auto pr-1">
          {entries.map((entry, idx) => (
            <div
              key={`${entry.chunk_id ?? entry.source ?? 'chunk'}-${idx}`}
              className="rounded-2xl border border-slate-200 bg-white/80 p-4 dark:border-white/10 dark:bg-black/25"
            >
              <div className="flex flex-wrap items-baseline gap-2 text-xs font-semibold text-slate-600 dark:text-white/70">
                <span>{entry.source || 'Unknown source'}</span>
                {entry.chunk_id != null && entry.chunk_id !== '' ? (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-white/10">
                    {String(entry.chunk_id)}
                  </span>
                ) : null}
              </div>
              <div className="mt-2">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">
                  Chunk text (preview)
                </div>
                <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800 dark:text-white/85">
                  {entry.chunk_preview?.trim() || '—'}
                </p>
              </div>
              <div className="mt-3">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500 dark:text-white/50">
                  Hypothetical prompts stored for this chunk
                </div>
                {entry.questions?.length ? (
                  <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm text-slate-700 dark:text-white/80">
                    {entry.questions.map((q, qIdx) => (
                      <li key={qIdx} className="pl-1">
                        {q}
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="mt-2 text-sm text-slate-500 dark:text-white/50">No questions generated for this chunk.</p>
                )}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
