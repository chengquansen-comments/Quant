import { create } from 'zustand'
import type { AccountBalance } from '../shared/services/dashboard'

export type SystemStatus = {
  app_role: 'saas' | 'lab' | 'dev'
  features: string[]
  api_connected: boolean
  api_configured: boolean
  engine_status: 'running' | 'paused' | 'halted'
  account_balances: AccountBalance[]
  account_balance_count: number
  last_balance_synced_at_ms: number
}

type SystemStatusState = {
  status: SystemStatus | null
  setStatus: (status: SystemStatus) => void
}

export const useSystemStatusStore = create<SystemStatusState>((set) => ({
  status: null,
  setStatus: (status) => set({ status }),
}))
