import { apiFetch } from './http'
import type { Instance, TradeRecord } from './dashboard'

export type SpotLot = {
  id: number
  lot_type: string
  amount: number
  cost_price: number
  is_cold_sealed: boolean
  created_at: string
}

export function getInstances() {
  return apiFetch<Instance[]>('/api/v1/instances')
}

export function createInstance(payload: {
  template_id: number
  active_gene_id?: number
  name: string
  symbol: string
  capital_quota_usdt: number
  monthly_inject_usdt: number
  cold_sealed_btc: number
}) {
  return apiFetch<Instance>('/api/v1/instances', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function startInstance(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/instances/${id}/start`, { method: 'POST' })
}

export function stopInstance(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/instances/${id}/stop`, { method: 'POST' })
}

export function deleteInstance(id: number) {
  return apiFetch<{ status: string }>(`/api/v1/instances/${id}`, { method: 'DELETE' })
}

export function bindInstanceActiveGene(id: number, geneID?: number) {
  return apiFetch<Instance>(`/api/v1/instances/${id}/active-gene`, {
    method: 'POST',
    body: JSON.stringify(geneID ? { gene_id: geneID } : {}),
  })
}

export function getLots(id: number) {
  return apiFetch<SpotLot[]>(`/api/v1/instances/${id}/lots`)
}

export function getTrades(id: number) {
  return apiFetch<TradeRecord[]>(`/api/v1/instances/${id}/trades`)
}
