export function formatMoney(value: number) {
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value ?? 0)
}

export function formatAsset(value: number) {
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 6,
    maximumFractionDigits: 6,
  }).format(value ?? 0)
}

export function formatPercent(value: number, fractionDigits = 2) {
  return `${((value ?? 0) * 100).toFixed(fractionDigits)}%`
}

export function formatDateTime(value?: string | number | null) {
  if (!value) {
    return '—'
  }
  const date = typeof value === 'number' ? new Date(value) : new Date(value)
  return date.toLocaleString()
}

export function formatRelative(dateString?: string | null) {
  if (!dateString) {
    return '—'
  }
  const value = new Date(dateString).getTime()
  const diff = Date.now() - value
  const days = Math.floor(diff / (1000 * 60 * 60 * 24))
  if (days > 0) {
    return `${days}d ago`
  }
  const hours = Math.floor(diff / (1000 * 60 * 60))
  if (hours > 0) {
    return `${hours}h ago`
  }
  const minutes = Math.max(1, Math.floor(diff / (1000 * 60)))
  return `${minutes}m ago`
}
