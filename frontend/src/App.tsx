import { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import FaultyTerminal from '@/components/FaultyTerminal'
import FloatingLines from '@/components/FloatingLines'
import Waves from '@/components/Waves'
import { useTheme } from '@/lib/theme'
import Landing from '@/pages/Landing'
import Workbench from '@/pages/Workbench'
import Docs from '@/pages/Docs'

function ScrollToHash() {
  const location = useLocation()

  useEffect(() => {
    if (!location.hash) return
    const id = location.hash
    let cancelled = false
    let tries = 0

    const tryScroll = () => {
      if (cancelled) return
      const el = document.querySelector(id)
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'start' })
        return
      }
      if (tries++ < 20) {
        // Retry for a few frames to allow the next route to mount.
        requestAnimationFrame(tryScroll)
      }
    }

    // Kick off after current tick.
    setTimeout(tryScroll, 0)

    return () => {
      cancelled = true
    }
  }, [location.pathname, location.hash])

  return null
}

export default function App() {
  const { bg, theme } = useTheme()
  const isLight = theme === 'light'

  return (
    <>
      {/* Background */}
      <div className="fixed inset-0 -z-10 pointer-events-none">
        {bg === 'terminal' ? (
          <FaultyTerminal
            className="faulty-terminal-bg"
            style={{ width: '100%', height: '100%' }}
            scale={1.5}
            gridMul={[2, 1]}
            digitSize={2}
            timeScale={0.3}
            scanlineIntensity={0.7}
            glitchAmount={1}
            flickerAmount={1}
            noiseAmp={1.0}
            chromaticAberration={0.0}
            dither={1}
            curvature={0.25}
            tint="#79BD64"
            mouseReact={true}
            mouseStrength={0.2}
            pageLoadAnimation={true}
            brightness={1}
          />
        ) : bg === 'waves' ? (
          <Waves
            className="h-full w-full"
            style={{ width: '100%', height: '100%' }}
            lineColor={isLight ? 'rgba(0, 0, 0, 0.28)' : 'rgba(255, 255, 255, 0.22)'}
            backgroundColor="transparent"
          />
        ) : bg === 'lines' ? (
          <FloatingLines
            linesGradient={['#87EC34', '#14DB8F', '#4767F5', '#9642E4']}
            topWavePosition={{ x: 0.0, y: 0.2, rotate: -0.4 }}
            middleWavePosition={{ x: 1.0, y: -0.2, rotate: 0.2 }}
            interactive={true}
            parallax={true}
            mixBlendMode={'screen'}
          />
        ) : null}
      </div>

      <BrowserRouter>
        <ScrollToHash />
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Workbench />} />
          <Route path="/docs" element={<Docs />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </>
  )
}
