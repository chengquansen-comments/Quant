import { apiFetch } from './http'
import type { SystemStatus } from '../../stores/systemStatusStore'

export function getSystemStatus() {
  return apiFetch<SystemStatus>('/api/v1/system/status')
}

export function getAgentStatus() {
  return apiFetch<{ connected: boolean }>('/api/v1/agents/status')
}
