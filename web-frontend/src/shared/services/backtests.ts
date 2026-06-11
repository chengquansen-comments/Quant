import { apiFetch } from './http'

export type BacktestMetrics = {
  final_equity: number
  total_injected: number
  max_drawdown: number
  roi: number
  dca_baseline: DCABaseline
  alpha_roi: number
  drawdown_delta: number
  equity_curve: number[]
  decision_count: number
  monthly_returns: MonthlyReturn[]
  month_count: number
  monthly_target_roi: number
  monthly_target_hit_count: number
  monthly_target_hit_rate: number
  average_monthly_roi: number
  best_monthly_roi: number
  worst_monthly_roi: number
  losing_month_count: number
  max_consecutive_losing_months: number
}

export type MonthlyReturn = {
  month: string
  beginning_equity: number
  ending_equity: number
  cash_flow: number
  roi: number
  max_drawdown: number
  target_hit: boolean
}

export type DCABaseline = {
  final_equity: number
  total_injected: number
  max_drawdown: number
  roi: number
  equity_curve?: number[]
}

export type BacktestRun = {
  id: string
  status: string
  instance_id?: number
  strategy_id: string
  symbol: string
  created_at: string
  error?: string
  result?: BacktestMetrics
}

export function createBacktest(payload: {
  instance_id?: number
  strategy_id?: string
  symbol?: string
  use_champion?: boolean
  genome_id?: number
  param_pack?: unknown
}) {
  return apiFetch<BacktestRun>('/api/v1/backtests', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getBacktest(id: string) {
  return apiFetch<BacktestRun>(`/api/v1/backtests/${id}`)
}
