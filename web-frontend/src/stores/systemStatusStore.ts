import { create } from 'zustand'

export type SystemStatus = {
  app_role: 'saas' | 'lab' | 'dev'
  features: string[]
  api_connected: boolean
  api_configured: boolean
  engine_status: 'running' | 'paused' | 'halted'
}

type SystemStatusState = {
  status: SystemStatus | null
  setStatus: (status: SystemStatus) => void
}

export const useSystemStatusStore = create<SystemStatusState>((set) => ({
  status: null,
  setStatus: (status) => set({ status }),
}))
