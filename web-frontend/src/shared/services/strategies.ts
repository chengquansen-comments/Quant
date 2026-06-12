import { apiFetch } from './http'
import type { Template } from './dashboard'

export function getStrategies() {
  return apiFetch<Template[]>('/api/v1/strategies')
}

export function deleteStrategy(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/strategies/${id}`, { method: 'DELETE' })
}
