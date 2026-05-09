import { createContext, useContext, useEffect, useMemo, useState } from 'react'

type Theme = 'light' | 'dark'
type Background = 'none' | 'waves' | 'lines' | 'terminal'

type ThemeCtx = {
  theme: Theme
  setTheme: (t: Theme) => void
  bg: Background
  setBg: (b: Background) => void
  isThemeForced: boolean
}

const Ctx = createContext<ThemeCtx | null>(null)

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // User preference (persisted). Actual applied theme may be forced by background.
  const [userTheme, setUserTheme] = useState<Theme>('dark')
  const [bg, setBgState] = useState<Background>('terminal')

  useEffect(() => {
    const saved = localStorage.getItem('theme') as Theme | null
    if (saved === 'light' || saved === 'dark') setUserTheme(saved)
  }, [])

  const { theme, isThemeForced } = useMemo(() => {
    // Keep theme readable by background:
    // - Waves can use light/dark.
    // - Terminal/Lines should stay dark for contrast.
    if (bg === 'waves') return { theme: userTheme, isThemeForced: false }
    return { theme: 'dark' as Theme, isThemeForced: true }
  }, [bg, userTheme])

  useEffect(() => {
    const root = document.documentElement
    root.setAttribute('data-theme', theme)
    if (theme === 'dark') root.classList.add('dark')
    else root.classList.remove('dark')
    // Persist user preference only; forced theme is derived.
    localStorage.setItem('theme', userTheme)
  }, [theme, userTheme])

  useEffect(() => {
    const savedBg = localStorage.getItem('bg') as string | null
    // Migrate old keys to 'terminal'
    const migrated = (savedBg === 'dotgrid' || savedBg === 'white') ? 'terminal' : savedBg
    if (migrated && (['none', 'waves', 'lines', 'terminal'] as const).includes(migrated as any)) {
      setBgState(migrated as Background)
    }
  }, [])

  useEffect(() => {
    localStorage.setItem('bg', bg)
  }, [bg])

  const setTheme = (t: Theme) => setUserTheme(t)
  const setBg = (b: Background) => setBgState(b)
  const newValue = useMemo(() => ({ theme, setTheme, bg, setBg, isThemeForced }), [theme, bg, isThemeForced])
  return <Ctx.Provider value={newValue}>{children}</Ctx.Provider>
}

export function useTheme() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}
