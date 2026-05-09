import { useTheme } from '@/lib/theme'
import { Layers, Moon, Sun } from 'lucide-react'

// Only two theme buttons now: Light & Dark
const items: Array<{ key: 'light'|'dark', label: string, icon: any }> = [
  { key: 'light', label: 'Light', icon: Sun },
  { key: 'dark', label: 'Dark', icon: Moon }
]

export default function ThemeSwitcher() {
  const { theme, setTheme, bg, setBg, isThemeForced } = useTheme()
  const showThemeToggle = bg === 'waves'

  const cycleBackground = () => {
    const order = ['terminal', 'waves', 'lines'] as const
    const currentIndex = order.indexOf(bg as any)
    const safeIndex = currentIndex === -1 ? 0 : currentIndex
    const next = order[(safeIndex + 1) % order.length]
    setBg(next)
  }

  return (
    <div className="flex items-center gap-2">
      <div className="flex items-center gap-1">
        {showThemeToggle
          ? items.map(({ key, icon: Icon }) => (
              <button
                key={key}
                onClick={() => setTheme(key)}
                title={key}
                aria-pressed={theme === key}
                className={`h-8 w-8 inline-flex items-center justify-center rounded-md border transition-colors ${
                  theme === key
                    ? 'border-slate-200 bg-slate-900 text-white dark:border-white/10 dark:bg-white dark:text-black'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-white/10 dark:bg-black/30 dark:text-white/80 dark:hover:bg-white/10'
                }`}
              >
                <Icon className="h-4 w-4" />
              </button>
            ))
          : null}

        <button
          type="button"
          onClick={cycleBackground}
          title={`Background: ${bg}`}
          className="h-8 w-8 inline-flex items-center justify-center rounded-md border border-slate-200 bg-white text-slate-700 transition-colors hover:bg-slate-50 dark:border-white/10 dark:bg-black/30 dark:text-white/80 dark:hover:bg-white/10"
        >
          <Layers className="h-4 w-4" />
        </button>
      </div>

      {showThemeToggle && isThemeForced ? (
        <div className="text-[10px] text-slate-500 dark:text-white/50">forced</div>
      ) : null}
    </div>
  )
}
