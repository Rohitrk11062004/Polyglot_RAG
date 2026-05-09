import { useMemo, useState, ChangeEvent, DragEvent } from 'react'
import { motion } from 'framer-motion'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { cn } from '@/lib/ui/cn'
import TerminalLogger from '@/components/TerminalLogger'
import MetricLabel from '@/components/MetricLabel'
import type { HypeChunkEntry } from '@/lib/hypeUpload'

type UploadPanelProps = {
  onHyPEIndexed?: (entries: HypeChunkEntry[]) => void
  onHyPEPreviewCleared?: () => void
  onUploadSummary?: (summary: { files: number; chunks: number; generatedQuestions: number }) => void
  methodology?: 'hype' | 'baseline' | 'hyde'
  onMethodologyChange?: (value: 'hype' | 'baseline' | 'hyde') => void
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  let idx = 0
  let v = bytes
  while (v >= 1024 && idx < units.length - 1) {
    v /= 1024
    idx += 1
  }
  return `${v.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`
}

export default function UploadPanel({
  onHyPEIndexed,
  onHyPEPreviewCleared,
  onUploadSummary,
  methodology = 'hype',
  onMethodologyChange,
}: UploadPanelProps) {
  const [files, setFiles] = useState<File[]>([])
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [useWorker, setUseWorker] = useState(true)
  const [liveProcessedChunks, setLiveProcessedChunks] = useState(0)
  const [liveGeneratedQuestions, setLiveGeneratedQuestions] = useState(0)
  const [lastIndexMetrics, setLastIndexMetrics] = useState<{
    indexingLatencyMs: number | null
  } | null>(null)

  const totalSize = useMemo(() => files.reduce((a, f) => a + (f.size || 0), 0), [files])

  function addFiles(list: File[]) {
    const merged = [...files]
    const seen = new Set(merged.map((f) => `${f.name}:${f.size}:${f.lastModified}`))
    for (const f of list) {
      const key = `${f.name}:${f.size}:${f.lastModified}`
      if (!seen.has(key)) {
        merged.push(f)
        seen.add(key)
      }
    }
    setFiles(merged)
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    setDragOver(false)
    const list = Array.from(e.dataTransfer.files || [])
    if (list.length) addFiles(list)
  }

  function onDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    setDragOver(true)
  }

  function onDragLeave(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    setDragOver(false)
  }

  async function onBuild() {
    if (!files.length) {
      toast.error('Select one or more files')
      return
    }
    onHyPEIndexed?.([])
    onHyPEPreviewCleared?.()
    setBusy(true)
    setLiveProcessedChunks(0)
    setLiveGeneratedQuestions(0)
    setStatus('Uploading and building...')
    try {
      const res: any = useWorker
        ? await api.uploadViaWorker(
            files,
            methodology,
            (s) => setStatus(`Index worker status: ${s}...`),
            (rows) => {
              onHyPEIndexed?.(rows)
              setLiveProcessedChunks(rows.length)
              const qCount = rows.reduce((sum, row) => sum + (Array.isArray(row.questions) ? row.questions.length : 0), 0)
              setLiveGeneratedQuestions(qCount)
            }
          )
        : await api.upload(files, api.getUserId(), methodology)
      const indexingLatency = typeof res?.indexing_latency_ms === 'number' ? `${res.indexing_latency_ms} ms` : 'n/a'
      setStatus(`Built: ${res.documents} docs, ${res.chunks} chunks (index ${res.index_name})\nIndexing latency: ${indexingLatency}`)
      const rows: HypeChunkEntry[] = Array.isArray(res.generated_questions_by_chunk)
        ? res.generated_questions_by_chunk
        : []
      onHyPEIndexed?.(rows)
      const generatedQuestions = rows.reduce((sum, row) => sum + (Array.isArray(row.questions) ? row.questions.length : 0), 0)
      setLastIndexMetrics({
        indexingLatencyMs: typeof res?.indexing_latency_ms === 'number' ? res.indexing_latency_ms : null,
      })
      onUploadSummary?.({
        files: Number(res.documents || files.length),
        chunks: Number(res.chunks || 0),
        generatedQuestions,
      })
      toast.success('Index built', { description: `${res.documents} docs • ${res.chunks} chunks` })
    } catch (e: any) {
      const msg = e?.message || 'Upload/build failed'
      setStatus(`Error: ${msg}`)
      toast.error('Upload failed', { description: msg })
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
      <div
        className={cn(
          'rounded-3xl border p-4 md:p-5 transition-colors',
          'border-slate-200 bg-white/85',
          'dark:border-white/10 dark:bg-black/15 backdrop-blur',
          dragOver ? 'ring-2 ring-emerald-400/30 dark:ring-emerald-400/25' : 'ring-0',
        )}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
      >
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Drop files here</div>
            <div className="mt-1 text-xs text-slate-600 dark:text-white/70">
              Select one or more files. Text-extractable files are chunked and indexed (HyPE adds hypothetical questions only when that methodology is selected).
            </div>
          </div>
          <div className="flex gap-2">
            <label className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 dark:border-white/10 dark:bg-black/30 dark:text-white/80">
              <input type="checkbox" checked={useWorker} onChange={(e) => setUseWorker(e.target.checked)} />
              Worker mode
            </label>
            <select
              value={methodology}
              onChange={(e) => onMethodologyChange?.(e.target.value as 'hype' | 'baseline' | 'hyde')}
              className="rounded-2xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/25 dark:border-white/10 dark:bg-black/30 dark:text-white"
              title="Query methodology used in Ask panel"
            >
              <option value="hype">HyPE</option>
              <option value="baseline">Baseline</option>
              <option value="hyde">Naive HyDE</option>
            </select>
            <input
              id="file-input"
              type="file"
              multiple
              className="hidden"
              onChange={(e: ChangeEvent<HTMLInputElement>) => addFiles(Array.from(e.target.files || []))}
            />
            <Button variant="secondary" onClick={() => document.getElementById('file-input')?.click()}>
              {files.length ? 'Add more' : 'Choose files'}
            </Button>
            <Button
              onClick={onBuild}
              loading={busy}
              disabled={busy || files.length === 0}
              title={files.length === 0 ? 'Select files first' : ''}
            >
              Build Index
            </Button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <div className="text-xs text-slate-600 dark:text-white/70">
            {files.length} file{files.length === 1 ? '' : 's'} • {formatBytes(totalSize)}
          </div>
          {files.length > 0 && (
            <button
              type="button"
              className="text-xs underline text-slate-600 hover:text-slate-900 dark:text-white/60 dark:hover:text-white"
              onClick={() => setFiles([])}
              disabled={busy}
            >
              Clear
            </button>
          )}
        </div>

        {files.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {files.map((f) => {
              const key = `${f.name}:${f.size}:${f.lastModified}`
              return (
                <div
                  key={key}
                  className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/80"
                >
                  <span className="max-w-[220px] truncate" title={f.name}>
                    {f.name}
                  </span>
                  <span className="text-slate-400 dark:text-white/40">{formatBytes(f.size || 0)}</span>
                  <button
                    type="button"
                    className="text-slate-500 hover:text-slate-900 dark:text-white/50 dark:hover:text-white"
                    onClick={() => setFiles((cur) => cur.filter((x) => x !== f))}
                    disabled={busy}
                    aria-label={`Remove ${f.name}`}
                  >
                    ×
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <div className="mt-4">
        <TerminalLogger
          running={busy}
          searchLangs={['en']}
          outputLang={null}
          maxPages={files.length}
          action="upload"
          methodology={methodology}
        />
      </div>

      {busy && useWorker ? (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-3 text-sm text-emerald-900 dark:border-emerald-800/40 dark:bg-emerald-900/20 dark:text-emerald-100">
          Live progress: <span className="font-semibold">{liveProcessedChunks}</span> chunks processed,{' '}
          <span className="font-semibold">{liveGeneratedQuestions}</span> HyPE prompts generated.
        </div>
      ) : null}

      {status && (
        <div className="text-sm text-slate-700 dark:text-white/75 whitespace-pre-wrap">
          {status}
        </div>
      )}

      {lastIndexMetrics ? (
        <div className="rounded-2xl border border-slate-200 bg-white/70 p-3 text-sm text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/80">
          <div className="font-semibold text-slate-900 dark:text-white">Indexing Metrics</div>
          <div className="mt-2 space-y-1">
            <div><MetricLabel label="Indexing Latency" help="Total time taken for the indexing run from upload to final index update." />: <span className="font-semibold">{lastIndexMetrics.indexingLatencyMs ?? 'n/a'} ms</span></div>
          </div>
        </div>
      ) : null}
    </motion.section>
  )
}


