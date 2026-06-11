import { apiFetch } from './http'

export type Template = {
  id: number
  strategy_id: string
  name: string
  version: string
  is_spot: boolean
  manifest?: StrategyManifest
}

export type StrategyManifest = {
  strategy_id?: string
  name?: string
  version?: string
  is_spot?: boolean
  description?: string
}

export type Instance = {
  id: number
  template_id: number
  active_gene_id?: number | null
  name: string
  symbol: string
  status: string
  capital_quota_usdt: number
  monthly_inject_usdt: number
  cold_sealed_btc: number
  created_at: string
  updated_at: string
  started_at?: string | null
  stopped_at?: string | null
  template?: Template
}

export type Portfolio = {
  instance_id: number
  usdt_balance: number
  dead_btc: number
  float_btc: number
  cold_sealed_btc: number
  total_equity: number
  last_processed_bar_time: number
  last_balance_synced_time: number
}

export type TradeRecord = {
  id: number
  client_order_id: string
  action: string
  engine: string
  symbol: string
  filled_qty: number
  filled_price: number
  fee: number
  fee_asset: string
  executed_at_ms: number
}

export type AccountBalance = {
  asset: string
  available: number
  frozen: number
  total: number
  last_synced_at_ms: number
}

export type DashboardResponse = {
  total_equity: number
  instances: Instance[]
  portfolios: Portfolio[]
  account_balances: AccountBalance[]
  recent_trades: TradeRecord[]
  agent_connected: boolean
}

export type EquitySnapshot = {
  timestamp_ms: number
  total_equity: number
}

export type EquitySnapshotsResponse = {
  instance_id: number
  range_days: number
  snapshots: EquitySnapshot[]
}

export function getDashboard() {
  return apiFetch<DashboardResponse>('/api/v1/dashboard')
}

export function getEquitySnapshots(instanceID: number, range: '7d' | '30d' | '90d') {
  return apiFetch<EquitySnapshotsResponse>(`/api/v1/dashboard/equity-snapshots?instance_id=${instanceID}&range=${range}`)
}
