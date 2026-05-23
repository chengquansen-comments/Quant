import { cn } from '../lib/cn'

export function Card({
  className,
  children,
}: {
  className?: string
  children: React.ReactNode
}) {
  return (
    <div
      className={cn(
        'rounded-3xl border border-white/[0.04] bg-slate-900/20 backdrop-blur-xl shadow-[0_20px_80px_rgba(2,6,23,0.35)]',
        className,
      )}
    >
      {children}
    </div>
  )
}
