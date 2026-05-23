import { apiFetch } from './http'

export type EvolutionTask = {
  id: number
  strategy_id: string
  status: string
  progress: number
  result_gene_id?: number | null
  created_at: string
  started_at?: string | null
  finished_at?: string | null
  error_message?: string
}

export type WindowScore = {
  window: string
  score: number
  roi: number
  max_dd: number
  alpha: number
}

export type Genome = {
  id: number
  strategy_id: string
  role: string
  score_total: number
  max_drawdown: number
  window_scores: WindowScore[]
  created_at: string
  activated_at?: string | null
  promote_task_id?: number
}

export function getEvolutionTasks() {
  return apiFetch<{ current_task: EvolutionTask | null; challengers: Genome[] }>('/api/v1/evolution/tasks')
}

export function createEvolutionTask(payload: {
  pop_size: number
  max_generations: number
  spawn_mode: string
}) {
  return apiFetch<EvolutionTask>('/api/v1/evolution/tasks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getGenomes() {
  return apiFetch<{ genomes: Genome[] }>('/api/v1/evolution/genomes')
}

export function getChampion() {
  return apiFetch<Genome & { param_pack?: unknown }>('/api/v1/genome/champion')
}

export function promoteGenome(taskID: number) {
  return apiFetch<{ status: string }>(`/api/v1/evolution/tasks/${taskID}/promote`, {
    method: 'POST',
  })
}
