import { useEffect, useLayoutEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { useLocation } from 'react-router-dom'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { toast } from 'sonner'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card'
import CardNav from '@/components/CardNav'
import ThemeSwitcher from '@/components/ThemeSwitcher'
import { useTheme } from '@/lib/theme'
import UploadPanel from '@/components/UploadPanel'
import AskPanel from '@/components/AskPanel'
import HyPEIndexPreview from '@/components/HyPEIndexPreview'
import type { HypeChunkEntry } from '@/lib/hypeUpload'
import WebAskPanel from '@/components/WebAskPanel'
import DotsBackground from '@/components/ui/DotsBackground'
import SegmentedToggle from '@/components/ui/SegmentedToggle'

export default function Workbench() {
  const [mode, setMode] = useState<'none' | 'web' | 'upload'>('none')
  const [hypeIndexPreview, setHypeIndexPreview] = useState<HypeChunkEntry[]>([])
  const [uploadSummary, setUploadSummary] = useState<{ files: number; chunks: number; generatedQuestions: number } | null>(null)
  const [uploadAskMethodology, setUploadAskMethodology] = useState<'hype' | 'baseline' | 'hyde'>('hype')
  const { theme } = useTheme()
  const navTheme = theme
  const location = useLocation()

  function scrollToId(id: string) {
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  useEffect(() => {
    const params = new URLSearchParams(location.search)
    const next = params.get('mode')
    if (next === 'web') {
      setMode('web')
      setTimeout(() => scrollToId('work-section'), 0)
    } else if (next === 'upload') {
      setMode('upload')
      setTimeout(() => scrollToId('work-section'), 0)
    }
  }, [location.search])

  useLayoutEffect(() => {
    gsap.registerPlugin(ScrollTrigger)
    const els = gsap.utils.toArray<HTMLElement>('[data-workbench-fade]')
    if (!els.length) return

    const ctx = gsap.context(() => {
      els.forEach((el) => {
        gsap.fromTo(
          el,
          { opacity: 0, y: 10 },
          {
            opacity: 1,
            y: 0,
            duration: 0.5,
            ease: 'power2.out',
            scrollTrigger: {
              trigger: el,
              start: 'top 85%',
              toggleActions: 'play none none reverse',
            },
          }
        )
      })
    })

    return () => ctx.revert()
  }, [mode])

  return (
    <div className="relative min-h-screen overflow-hidden">
      <DotsBackground />

      <CardNav
        baseColor={navTheme === 'light' ? 'rgba(255,255,255,0.92)' : 'rgba(0,0,0,0.35)'}
        menuColor={navTheme === 'light' ? '#0b1220' : '#ffffff'}
        items={[
          {
            label: 'Home',
            bgColor: navTheme === 'light' ? '#f8fafc' : '#0b1220',
            textColor: navTheme === 'light' ? '#0b1220' : '#ffffff',
            links: [
              { label: 'Go to Home', href: '/#home', ariaLabel: 'Go to Home' },
              { label: 'Features', href: '/#learn', ariaLabel: 'Jump to Features' },
            ],
          },
          {
            label: 'How It Works',
            bgColor: navTheme === 'light' ? '#eef2ff' : '#111827',
            textColor: navTheme === 'light' ? '#0b1220' : '#ffffff',
            links: [
              { label: 'Architecture', href: '/docs#architecture', ariaLabel: 'Docs: Architecture' },
              { label: 'Roadmap', href: '/docs#roadmap', ariaLabel: 'Docs: Roadmap' },
              { label: 'System Components', href: '/docs#system-components', ariaLabel: 'Docs: System Components' },
              { label: 'Resources', href: '/docs#resources', ariaLabel: 'Docs: Resources' },
            ],
          },
          {
            label: 'Workbench',
            bgColor: navTheme === 'light' ? '#dcfce7' : '#052e1a',
            textColor: navTheme === 'light' ? '#052e1a' : '#bbf7d0',
            links: [
              { label: 'Try Now', href: '/app', ariaLabel: 'Open Workbench' },
              { label: 'Web query', href: '/app?mode=web', ariaLabel: 'Open Web query mode' },
              { label: 'Upload and ask', href: '/app?mode=upload', ariaLabel: 'Open Upload + Ask mode' },
            ],
          },
        ]}
      />

      <div className="fixed top-4 right-4 z-40">
        <div className="rounded-lg border bg-white/80 backdrop-blur px-2 py-1 shadow-sm">
          <ThemeSwitcher />
        </div>
      </div>

      <main className="relative">
        <section className="min-h-screen flex items-center justify-center px-6 pt-28 pb-16">
          <div className="mx-auto w-full max-w-6xl">
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-center spotlight-mask py-16"
              style={{ ['--mx' as any]: '50%', ['--my' as any]: '35%' }}
            >
              <h1 className="text-4xl sm:text-5xl font-black tracking-tight text-slate-900 dark:text-white">Let’s get you started</h1>
              <p className="mt-5 text-slate-600 dark:text-white/75">Choose a flow. Everything stays in one beautiful workbench.</p>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
                <SegmentedToggle
                  value={mode === 'none' ? 'web' : mode}
                  onChange={(v) => {
                    setMode(v)
                    setTimeout(() => scrollToId('work-section'), 0)
                  }}
                  options={[
                    { value: 'web', label: 'Web RAG' },
                    { value: 'upload', label: 'Upload + Ask' },
                  ]}
                />
              </div>
            </motion.div>
          </div>
        </section>

        <section id="work-section" className="mx-auto max-w-6xl px-6 pb-24 space-y-24">
          {mode === 'none' ? (
            <Card className="mx-auto max-w-3xl">
              <CardHeader>
                <CardTitle>Workbench</CardTitle>
                <CardDescription>Select a mode above to begin.</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-slate-700 dark:text-white/70">
                  You can switch between Web RAG and Upload + Ask at any time.
                </p>
              </CardContent>
            </Card>
          ) : null}

          {mode === 'web' && (
            <div
              className="mx-auto max-w-4xl rounded-3xl border border-slate-200 bg-white/80 p-4 backdrop-blur dark:border-white/10 dark:bg-black/25"
              data-workbench-fade
            >
              <WebAskPanel />
            </div>
          )}

          {mode === 'upload' && (
            <div
              className="mx-auto max-w-4xl space-y-8 rounded-3xl border border-slate-200 bg-white/80 p-4 backdrop-blur dark:border-white/10 dark:bg-black/25"
              data-workbench-fade
            >
              <Card>
                <CardHeader>
                  <CardTitle>Upload documents</CardTitle>
                  <CardDescription>Build an index from PDFs and text files.</CardDescription>
                </CardHeader>
                <CardContent>
                  <UploadPanel
                    methodology={uploadAskMethodology}
                    onMethodologyChange={setUploadAskMethodology}
                    onHyPEPreviewCleared={() => {
                      if (hypeIndexPreview.length > 0) {
                        toast.message('HyPE preview cleared for a new indexing run.')
                      }
                      setUploadSummary(null)
                    }}
                    onUploadSummary={(summary) => {
                      setUploadSummary(summary)
                    }}
                    onHyPEIndexed={(rows) => {
                      setHypeIndexPreview(rows)
                    }}
                  />
                </CardContent>
              </Card>

              {uploadSummary ? (
                <div className="rounded-2xl border border-slate-200 bg-white/70 p-3 text-sm text-slate-700 dark:border-white/10 dark:bg-black/20 dark:text-white/80">
                  Upload summary: <span className="font-semibold">{uploadSummary.files}</span> files,{' '}
                  <span className="font-semibold">{uploadSummary.chunks}</span> chunks,{' '}
                  <span className="font-semibold">{uploadSummary.generatedQuestions}</span> generated questions.
                </div>
              ) : null}

              {hypeIndexPreview.length > 0 ? <HyPEIndexPreview entries={hypeIndexPreview} /> : null}

              <AskPanel methodology={uploadAskMethodology} />
            </div>
          )}
        </section>
      </main>
    </div>
  )
}



