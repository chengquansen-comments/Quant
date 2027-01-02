import { basisRequest, type BasisRequest } from './positionBasis'

export type FundingPolicy = {
  selection: BasisRequest
  execution_mode: 'manual'
  risk_percent: string
  reserved: Record<string, string>
}
export type FundingView = {
  revision: number
  strategy: string
  registration: string
  day: string
  policy: FundingPolicy
  needs_switch: boolean
  previous_strategy?: string
  previous_capital?: string
  previous_day?: string
  carry_available: boolean
  last_paper?: Review
  orders_enabled: false
}
export type ReviewLine = {
  symbol: string
  account_held: string
  reserved: string
  weight: string
  pending: string
  target_usdt: string
  account_goal: string
  delta: string
  allowed: string
  remainder: string
  side: 'HOLD' | 'BUY' | 'SELL'
  reduce_only: boolean
  limit?: string
  notional?: string
  reason?: string
  book_ms?: number
}
export type Review = {
  policy: FundingPolicy
  revision: number
  strategy: string
  registration: string
  receipt: string
  day: string
  effective?: string
  as_of_ms: number
  actual_equity: string
  available_usdt: string
  capital_usdt: string
  target_gross_usdt: string
  gross_to_equity: string
  risk_max: number
  risk_before: number | null
  risk_after: number | null
  new_margin_usdt?: string
  portion_percent: string
  preview_id: string
  lines: ReviewLine[]
  warnings: string[]
  orders_enabled: false
}
export function normalizePolicy(input: FundingPolicy): FundingPolicy {
  const s = input.selection
  const selection =
    s.mode === 'unified'
      ? basisRequest('unified', '', '')
      : basisRequest('dated', s.start_date, s.initial_usdt)
  const reserved = Object.fromEntries(
    Object.entries(input.reserved)
      .filter(([, q]) => q.trim() && Number(q) !== 0)
      .sort(),
  )
  if (
    input.execution_mode !== 'manual' ||
    !Object.values(reserved).every((q) => /^-?(0|[1-9]\d*)(\.\d+)?$/.test(q)) ||
    !/^\d+(\.\d+)?$/.test(input.risk_percent) ||
    !(Number(input.risk_percent) > 0 && Number(input.risk_percent) <= 100)
  ) {
    throw new Error('请检查保留量和压力比例，当前仅支持人工模式')
  }
  return { selection, execution_mode: 'manual', reserved, risk_percent: input.risk_percent }
}
export function samePolicy(a: FundingPolicy, b: FundingPolicy) {
  return JSON.stringify(normalizePolicy(a)) === JSON.stringify(normalizePolicy(b))
}
export function checkReview(v: FundingView, p: FundingPolicy, portion: string, r: Review) {
  if (
    r.orders_enabled !== false ||
    !r.preview_id ||
    !r.receipt ||
    r.registration !== v.registration ||
    r.revision !== v.revision ||
    r.strategy !== v.strategy ||
    r.day !== v.day ||
    !samePolicy(p, r.policy) ||
    r.portion_percent !== portion
  ) {
    throw new Error('版本、日期或资金设置已变化，请刷新检阅')
  }
  return r
}
