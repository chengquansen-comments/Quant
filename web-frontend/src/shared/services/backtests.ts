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
  equity_timestamps?: number[]
  btc_price_curve?: number[]
  total_budget_curve?: number[]
  btc_all_in_curve?: number[]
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
  rebalance_events?: RebalanceEvent[]
  capital_flows?: CapitalFlow[]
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

export type RebalanceEvent = {
  timestamp_ms: number
  price: number
  orders?: TradeIntent[]
  lot_transitions?: LotTransitionIntent[]
  portfolio_before: PortfolioSnapshot
  portfolio_after: PortfolioSnapshot
  diagnostics?: Record<string, unknown>
}

export type CapitalFlow = {
  timestamp_ms: number
  kind: 'initial' | 'monthly_inject' | string
  amount: number
  total_injected: number
  usdt_balance_after: number
}

export type TradeIntent = {
  engine: string
  action: 'BUY' | 'SELL' | string
  lot_type: string
  amount_usdt?: number
  qty_asset?: number
  reason?: string
}

export type LotTransitionIntent = {
  from_lot_type: string
  to_lot_type: string
  qty_btc: number
  reason?: string
}

export type PortfolioSnapshot = {
  usdt_balance: number
  dead_btc: number
  float_btc: number
  cold_sealed_btc: number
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

export type BacktestSpawnPoint = {
  policy: {
    initial_capital_usdt: number
    monthly_inject_usdt: number
    force_deploy_pct: number
    cold_sealed_btc: number
  }
  risk: {
    taker_fee_rate: number
    global_stop_drawdown: number
    min_order_usdt: number
  }
}

export type BacktestCapitalPolicy = {
  initial_capital_usdt?: number
  monthly_inject_usdt?: number
  cold_sealed_btc?: number
}

export function createBacktest(payload: {
  instance_id?: number
  strategy_id?: string
  symbol?: string
  months?: number
  from_ms?: number
  to_ms?: number
  use_champion?: boolean
  genome_id?: number
  param_pack?: unknown
  spawn_point?: BacktestSpawnPoint
  capital_policy?: BacktestCapitalPolicy
}) {
  return apiFetch<BacktestRun>('/api/v1/backtests', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getBacktest(id: string) {
  return apiFetch<BacktestRun>(`/api/v1/backtests/${id}`)
}
