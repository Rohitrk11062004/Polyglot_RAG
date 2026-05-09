import { useTheme } from '@/lib/theme'
import ThemeSwitcher from '@/components/ThemeSwitcher'
import CardNav from '@/components/CardNav'
// Background now provided globally via Hyperspeed
import { StarButton } from '@/components/ui/StarButton'
import StockImage from '@/components/StockImage'
import { useNavigate } from 'react-router-dom'
import AuroraBackground from '@/components/ui/AuroraBackground'
import BlurInText from '@/components/ui/BlurInText'
import Magnet from '@/components/ui/Magnet'

export default function Landing() {
  const { theme } = useTheme()
  const navigate = useNavigate()

  const navTheme = theme

  return (
    <div id="home" className="relative min-h-screen overflow-hidden">
      {/* Premium aurora layer for the marketing page */}
      <AuroraBackground />

      {/* Global background is injected at App level (Hyperspeed) */}

      {/* Card nav */}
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

      {/* Theme switcher */}
      <div className="fixed top-4 right-4 z-40">
        <div className="rounded-lg border bg-white/80 backdrop-blur px-2 py-1 shadow-sm">
          <ThemeSwitcher />
        </div>
      </div>

      {/* Hero with punchline and CTAs */}
      <section className="relative min-h-screen flex items-center justify-center">
        <div className="text-center px-4">
          <BlurInText
            as="h1"
            text="Polyglot-HyPE: The Reliability Engine"
            className={`text-5xl md:text-7xl font-black tracking-tight drop-shadow-sm select-none ${theme === 'light' ? 'text-slate-900' : 'text-white'}`}
          />
          <p className={`mt-4 text-lg md:text-xl max-w-2xl mx-auto ${theme==='light' ? 'text-slate-600' : 'text-gray-300'}`}>
            Ask once; get grounded, concise answers.
          </p>
          <div className="mt-8 flex items-center justify-center gap-3">
            <Magnet>
              <StarButton ariaLabel="Try now" tone="accent" size="lg" onClick={() => navigate('/app')}>Try now</StarButton>
            </Magnet>
            <Magnet strength={8}>
              <StarButton ariaLabel="Learn more" tone="accent" size="lg" onClick={() => navigate('/docs')}>Learn more</StarButton>
            </Magnet>
          </div>
        </div>
      </section>

      {/* Content sections (image/text alternating) */}
      <section id="learn" className="container-narrow py-24 space-y-24">

        {/* 1. Upload-first RAG */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div>
            <StockImage
              src="https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?q=80&w=1200&auto=format&fit=crop"
              alt="Documents and files on a desk"
              className="w-full h-72"
              fallbackSrc="/images/docs-placeholder.svg"
            />
          </div>
          <div>
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Upload-first RAG</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              Upload PDFs, TXT, and CSV files and ask questions over your own corpus. Poly‑RAG builds a per‑user index
              so answers are grounded in your content and come back with citations.
            </p>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/80'}`}>
              You can replace or rebuild indexes as needed, tune retrieval size (Top‑K), and verify every answer by
              checking the source snippets.
            </p>
          </div>
        </div>

        {/* 2. Tunable retrieval */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div className="md:order-2">
            <StockImage
              src="https://images.unsplash.com/photo-1551288049-bebda4e38f71?q=80&w=1200&auto=format&fit=crop"
              alt="Analytics dashboard on a screen"
              className="w-full h-72"
            />
          </div>
          <div className="md:order-1">
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Tunable retrieval (Top‑K)</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              Poly‑RAG retrieves the most relevant chunks for your question (Top‑K). Increase Top‑K for broader coverage
              or decrease it for tighter, faster answers.
            </p>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/80'}`}>
              Under the hood, content is chunked, embedded, and indexed for fast similarity search. Optional diversity
              techniques (like MMR) help reduce repetition when your docs have overlapping sections.
            </p>
          </div>
        </div>

        {/* 3. Two workflows */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div>
            <StockImage
              src="https://images.unsplash.com/photo-1515879218367-8466d910aaa4?q=80&w=1200&auto=format&fit=crop"
              alt="Person coding on a laptop"
              className="w-full h-72"
            />
          </div>
          <div>
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Two workflows: Upload RAG + Web RAG</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              Use Upload RAG to chat with your private documents, or switch to Web RAG to build a temporary corpus from
              web pages and answer strictly from what was retrieved.
            </p>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/80'}`}>
              Both modes keep answers concise and grounded, and both expose Top‑K so you can balance speed vs coverage.
            </p>
          </div>
        </div>

        {/* 4. Citations & guardrails */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div className="md:order-2">
            <StockImage
              src="https://images.unsplash.com/photo-1454165804606-c3d57bc86b40?q=80&w=1200&auto=format&fit=crop"
              alt="Reviewing documents with notes"
              className="w-full h-72"
            />
          </div>
          <div className="md:order-1">
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Citations and “don’t guess” behavior</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              Poly‑RAG is built to answer from retrieved context, not vibes. You get source snippets so you can verify
              where each answer came from, and Web RAG can be configured to refuse answers when the corpus is empty.
            </p>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/80'}`}>
              This keeps the system useful for real reports, docs, and pages where correctness matters.
            </p>
          </div>
        </div>

        {/* 5. Web corpus builder */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div>
            <StockImage
              src="https://images.unsplash.com/photo-1526378722484-bd91ca387e72?q=80&w=1200&auto=format&fit=crop"
              alt="World map and network connections"
              className="w-full h-72"
            />
          </div>
          <div>
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Build a corpus from the web</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              For questions that need current or external context, Web RAG fetches pages, extracts readable text,
              chunks it, and answers from that temporary corpus.
            </p>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/80'}`}>
              You can also restrict results to original/primary sources when needed.
            </p>
          </div>
        </div>

        {/* 6. Language-aware answers */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div className="md:order-2">
            <StockImage
              src="https://images.unsplash.com/photo-1521737604893-d14cc237f11d?q=80&w=1200&auto=format&fit=crop"
              alt="People collaborating and communicating"
              className="w-full h-72"
            />
          </div>
          <div className="md:order-1">
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Answer in your language</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              If your question is asked in another language (or includes “in &lt;language&gt;”), Poly‑RAG responds in that
              language by default.
            </p>
          </div>
        </div>

        {/* 7. Privacy & persistence */}
        <div className="grid md:grid-cols-2 gap-8 items-center">
          <div>
            <StockImage
              src="https://images.unsplash.com/photo-1555949963-ff9fe0c870eb?q=80&w=1200&auto=format&fit=crop"
              alt="Secure server infrastructure"
              className="w-full h-72"
            />
          </div>
          <div>
            <h3 className={`text-2xl font-semibold ${theme==='light' ? 'text-slate-900' : ''}`}>Private by default, fast to reuse</h3>
            <p className={`mt-3 leading-7 ${theme==='light' ? 'text-slate-700' : 'text-white/90'}`}>
              Your uploaded files and indexes stay in your environment. Indexes can persist so you can reopen the app
              and keep asking without rebuilding from scratch.
            </p>
          </div>
        </div>
      </section>

      {/* Docs now lives as a separate page at /docs */}
    </div>
  )
}
