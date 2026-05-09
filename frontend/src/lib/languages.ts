export type LanguageOption = { code: string; label: string }

// Keep this list small + practical for the Workbench UI.
export const LANGUAGE_OPTIONS: LanguageOption[] = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'Hindi' },
  { code: 'te', label: 'Telugu' },
  { code: 'es', label: 'Spanish' },
  { code: 'de', label: 'German' },
  { code: 'fr', label: 'French' },
  { code: 'ja', label: 'Japanese' },
  { code: 'ko', label: 'Korean' },
  { code: 'zh', label: 'Chinese' },
  { code: 'ar', label: 'Arabic' },
]

export function langLabel(code?: string | null): string {
  const c = String(code || '').trim().toLowerCase()
  const hit = LANGUAGE_OPTIONS.find((x) => x.code === c)
  return hit ? hit.label : c || 'auto'
}
