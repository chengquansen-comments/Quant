type Status = 'running' | 'stopped' | 'error' | 'halted' | 'paused' | 'succeeded' | 'failed' | 'pending'

const statusMap: Record<Status, { label: string; dot: string; text: string; border: string }> = {
  running: { label: '运行中', dot: 'bg-[var(--qs-positive)]', text: 'text-[var(--qs-positive)]', border: 'border-emerald-500/20' },
  stopped: { label: '已停止', dot: 'bg-slate-400', text: 'text-slate-300', border: 'border-slate-500/20' },
  paused: { label: '已暂停', dot: 'bg-[var(--qs-warn)]', text: 'text-amber-300', border: 'border-amber-500/20' },
  error: { label: '异常', dot: 'bg-[var(--qs-negative)]', text: 'text-rose-300', border: 'border-rose-500/20' },
  halted: { label: '已中断', dot: 'bg-[var(--qs-negative)]', text: 'text-rose-300', border: 'border-rose-500/20' },
  succeeded: { label: '已完成', dot: 'bg-[var(--qs-positive)]', text: 'text-[var(--qs-positive)]', border: 'border-emerald-500/20' },
  failed: { label: '失败', dot: 'bg-[var(--qs-negative)]', text: 'text-rose-300', border: 'border-rose-500/20' },
  pending: { label: '等待中', dot: 'bg-[var(--qs-warn)]', text: 'text-amber-300', border: 'border-amber-500/20' },
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = (status || '').toLowerCase() as Status
  const current = statusMap[normalized] ?? statusMap.paused

  return (
    <span className={`inline-flex items-center gap-2 rounded-full border bg-white/[0.025] px-3 py-1 text-xs font-medium ${current.border} ${current.text}`}>
      <span className={`h-2 w-2 rounded-full ${current.dot}`} />
      {current.label}
    </span>
  )
}
