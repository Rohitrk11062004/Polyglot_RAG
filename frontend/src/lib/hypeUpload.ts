/** HyPE indexing preview: one row per chunk, matching backend `generated_questions_by_chunk`. */
export type HypeChunkEntry = {
  source?: string
  chunk_id?: string | null
  chunk_preview?: string
  questions?: string[]
}

export const HYPE_UPLOAD_PREVIEW_STORAGE_KEY = 'hype_last_upload_questions_by_chunk'
