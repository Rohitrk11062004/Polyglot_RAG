import { Toaster } from 'sonner'
import { useTheme } from '@/lib/theme'

export default function ThemedToaster() {
  const { theme } = useTheme()

  return (
    <Toaster
      position="top-right"
      richColors
      closeButton
      theme={theme}
      toastOptions={{
        classNames: {
          toast:
            'border border-slate-200 bg-white/85 text-slate-900 backdrop-blur shadow-sm ' +
            'dark:border-white/10 dark:bg-black/55 dark:text-white',
          title: 'text-sm font-semibold',
          description: 'text-xs text-slate-600 dark:text-white/70',
          actionButton:
            'bg-slate-900 text-white dark:bg-white dark:text-black',
          cancelButton:
            'bg-white text-slate-900 dark:bg-black/40 dark:text-white',
        },
      }}
    />
  )
}
