import { apiFetch } from './http'

export type BacktestMetrics = {
  final_equity: number
  total_injected: number
  max_drawdown: number
  roi: number
  equity_curve: number[]
  decision_count: number
}

export type BacktestRun = {
  id: string
  status: string
  created_at: string
  error?: string
  result?: BacktestMetrics
}

export function createBacktest(payload: {
  strategy_id?: string
  symbol?: string
  use_champion?: boolean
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
