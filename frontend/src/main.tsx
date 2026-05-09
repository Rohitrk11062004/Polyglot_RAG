import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AnimatePresence } from 'framer-motion'
import App from './App.tsx'
import './index.css'
import { ThemeProvider } from '@/lib/theme'
import ThemedToaster from '@/components/ThemedToaster'

const qc = new QueryClient()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <AnimatePresence mode="wait">
        <ThemeProvider>
          <ThemedToaster />
          <App />
        </ThemeProvider>
      </AnimatePresence>
    </QueryClientProvider>
  </React.StrictMode>
)

