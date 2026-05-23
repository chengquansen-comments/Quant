import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'

export function AppBackground() {
  const reducedMotion = useReducedMotionPreference()

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="absolute inset-0 bg-[#020617]" />
      <BackdropOrb className="left-[-10%] top-[-6%] h-72 w-72 bg-[#ff8c6b] blur-[120px]" reducedMotion={reducedMotion} x={18} y={12} />
      <BackdropOrb className="bottom-[-10%] right-[-6%] h-80 w-80 bg-[#0ea5e9] blur-[140px]" reducedMotion={reducedMotion} x={-20} y={-16} />
      <BackdropOrb className="left-[35%] top-[24%] h-72 w-72 bg-[#2dd4bf] blur-[100px]" reducedMotion={reducedMotion} x={12} y={-12} />
      <div className="noise-overlay absolute inset-0" />
      <FloatingShape reducedMotion={reducedMotion} className="left-[7%] top-[22%] h-44 w-44 border-[#2dd4bf]/35 bg-gradient-to-br from-[#2dd4bf]/10 to-transparent clip-pentagon" />
      <FloatingShape reducedMotion={reducedMotion} className="right-[10%] top-[16%] h-28 w-52 border-[#ff8c6b]/30 bg-gradient-to-r from-[#ff8c6b]/12 to-transparent skew-x-[-18deg]" />
      <AnimatePresence>
        {!reducedMotion &&
          Array.from({ length: 20 }).map((_, index) => (
            <motion.span
              key={index}
              animate={{ y: ['100%', '-120%'], opacity: [0, 0.7, 0] }}
              className="absolute bottom-[-10%] h-1.5 w-1.5 rounded-full bg-white/70"
              initial={{ y: '100%', opacity: 0 }}
              style={{
                left: `${(index * 13) % 100}%`,
              }}
              transition={{
                duration: 10 + (index % 7),
                repeat: Infinity,
                ease: 'linear',
                delay: index * 0.35,
              }}
            />
          ))}
      </AnimatePresence>
      <style>{`.clip-pentagon{clip-path:polygon(50% 0%,100% 38%,82% 100%,18% 100%,0% 38%);}`}</style>
    </div>
  )
}

function BackdropOrb({
  className,
  reducedMotion,
  x,
  y,
}: {
  className: string
  reducedMotion: boolean
  x: number
  y: number
}) {
  if (reducedMotion) {
    return <div className={`absolute rounded-full mix-blend-screen opacity-70 ${className}`} />
  }

  return (
    <motion.div
      animate={{ x: [0, x, 0], y: [0, y, 0] }}
      className={`absolute rounded-full mix-blend-screen opacity-70 ${className}`}
      transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut' }}
    />
  )
}

function FloatingShape({
  className,
  reducedMotion,
}: {
  className: string
  reducedMotion: boolean
}) {
  if (reducedMotion) {
    return <div className={`absolute rounded-[1.75rem] border ${className}`} />
  }
  return (
    <motion.div
      animate={{ y: [0, 10, 0], rotate: [0, 2, 0] }}
      className={`absolute rounded-[1.75rem] border ${className}`}
      transition={{ duration: 14, repeat: Infinity, ease: 'easeInOut' }}
    />
  )
}

function useReducedMotionPreference() {
  const [reducedMotion, setReducedMotion] = useState(false)

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)')
    setReducedMotion(media.matches)
    const onChange = (event: MediaQueryListEvent) => setReducedMotion(event.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  return reducedMotion
}
