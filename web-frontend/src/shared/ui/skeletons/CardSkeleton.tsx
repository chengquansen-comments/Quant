export function CardSkeleton({ className = 'h-40' }: { className?: string }) {
  return <div className={`animate-pulse rounded-3xl bg-slate-800/40 ${className}`} />
}
