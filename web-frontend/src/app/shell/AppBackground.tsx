export function AppBackground() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="absolute inset-0 bg-[#020617]" />
      <div className="noise-overlay absolute inset-0" />
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#2dd4bf]/35 to-transparent" />
      <div className="absolute left-64 top-0 h-64 w-64 rounded-full bg-[#2dd4bf]/[0.035] blur-3xl" />
    </div>
  )
}
