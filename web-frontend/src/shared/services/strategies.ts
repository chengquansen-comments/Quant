import { apiFetch } from './http'
import type { Template } from './dashboard'

export function getStrategies() {
  return apiFetch<Template[]>('/api/v1/strategies')
}
