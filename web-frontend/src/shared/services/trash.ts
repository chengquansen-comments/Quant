import { apiFetch } from './http'
import type { Instance, Template } from './dashboard'

export type TrashResponse = {
  instances: Instance[]
  templates: Template[]
}

export function getTrash() {
  return apiFetch<TrashResponse>('/api/v1/trash')
}

export function restoreInstance(id: number) {
  return apiFetch<Instance>(`/api/v1/trash/instances/${id}/restore`, { method: 'POST' })
}

export function purgeInstance(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/trash/instances/${id}`, { method: 'DELETE' })
}

export function restoreStrategy(id: number) {
  return apiFetch<Template>(`/api/v1/trash/strategies/${id}/restore`, { method: 'POST' })
}

export function purgeStrategy(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/trash/strategies/${id}`, { method: 'DELETE' })
}
