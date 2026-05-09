import { Link, useLocation } from 'react-router-dom'

function scrollToHash(hash: string) {
  const el = document.querySelector(hash)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

export default function Navbar() {
  const location = useLocation()

  return (
    <header className="fixed left-0 right-0 top-0 z-20">
      <div className="mx-auto max-w-6xl px-6">
        <div className="mt-5 flex items-center justify-between rounded-2xl border border-white/10 bg-black/35 px-5 py-3 backdrop-blur">
          <Link to="/" className="text-white/90">
            <span className="text-lg font-extrabold tracking-wide">Poly-RAG</span>
          </Link>

          <nav className="flex items-center gap-2 text-sm">
            <button
              type="button"
              className="rounded-xl px-3 py-2 text-white/80 hover:bg-white/10 hover:text-white"
              onClick={() => {
                if (location.pathname !== '/') {
                  window.location.href = '/#home'
                  return
                }
                scrollToHash('#home')
              }}
            >
              Home
            </button>
          </nav>
        </div>
      </div>
    </header>
  )
}
