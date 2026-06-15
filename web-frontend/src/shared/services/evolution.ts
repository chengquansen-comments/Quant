import { ApiRequestError, apiFetch } from './http'

export type EvolutionTask = {
  id: number
  strategy_id: string
  status: string
  progress: number
  config?: EvolutionTaskConfig
  result_gene_id?: number | null
  created_at: string
  started_at?: string | null
  finished_at?: string | null
  error_message?: string
}

export type EvolutionDiagnostics = {
  total_duration_ms?: number
  generations_completed?: number
  population_size?: number
  evaluated_individuals?: number
  fitness_cache_hits?: number
  fitness_cache_misses?: number
  fitness_singleflight_waits?: number
  window_cache_hits?: number
  window_cache_misses?: number
  window_singleflight_waits?: number
  fatal_shortcut_count?: number
  per_window_evaluation_count?: Record<string, number>
  average_evaluation_ms?: number
  p95_evaluation_ms?: number
  duplicates_removed?: number
  screening_mode?: string
  full_review_count?: number
}

export type EvolutionTaskConfig = {
  strategy_id?: string
  pop_size?: number
  max_generations?: number
  optimization_mode?: 'quick' | 'full' | string
  screening_pop_size?: number
  screening_generations?: number
  screening_top_n?: number
  walk_forward_enabled?: boolean
  walk_forward_folds?: number
  walk_forward_train_days?: number
  walk_forward_forward_days?: number
  walk_forward_pop_size?: number
  walk_forward_generations?: number
  spawn_mode?: string
  diagnostics?: EvolutionDiagnostics
}

export type WindowScore = {
  window: string
  score: number
  roi: number
  max_dd: number
  alpha: number
  dca_roi?: number
  dca_max_dd?: number
  excess_drawdown?: number
  drawdown_penalty?: number
  log_alpha?: number
  absolute_drawdown_penalty?: number
  recent_loss_penalty?: number
  score_scale?: number
  scoring_profile?: string
  fatal?: boolean
}

export type OverfitValidationStage = {
  name: string
  status: string
  reason: string
}

export type WalkForwardFoldResult = {
  fold: number
  train_start_ms: number
  train_end_ms: number
  forward_start_ms: number
  forward_end_ms: number
  train_score: number
  forward_score: number
  generalization_gap: number
  forward_max_drawdown: number
  forward_windows?: WindowScore[]
  status: string
}

export type WalkForwardReport = {
  enabled: boolean
  status: string
  summary: string
  fold_count: number
  passed_fold_count: number
  forward_win_rate: number
  average_train_score: number
  average_forward_score: number
  average_generalization_gap: number
  worst_forward_score: number
  worst_forward_fold: number
  max_forward_drawdown: number
  failure_count: number
  selection_candidate_count?: number
  selected_candidate_rank?: number
  selected_base_score?: number
  selected_adjusted_score?: number
  folds: WalkForwardFoldResult[]
}

export type OverfitReport = {
  status: string
  can_promote: boolean
  manual_review_required: boolean
  auto_promote_level: string
  summary: string
  scoring_profile?: string
  window_count: number
  worst_window?: string
  worst_slice_score: number
  best_window?: string
  best_slice_score: number
  score_mean: number
  score_std_dev: number
  score_range: number
  negative_window_count: number
  fatal_window_count: number
  dca_underperform_window_count: number
  max_excess_drawdown: number
  average_excess_drawdown: number
  max_absolute_drawdown?: number
  recent_negative_window_count?: number
  walk_forward_report?: WalkForwardReport | null
  warnings?: string[]
  validation_stages: OverfitValidationStage[]
}

export type Genome = {
  id: number
  strategy_id: string
  role: string
  param_pack?: unknown
  score_total: number
  max_drawdown: number
  window_scores: WindowScore[]
  overfit_report?: OverfitReport | null
  created_at: string
  activated_at?: string | null
  promote_task_id?: number
}

export type EvolutionTasksResponse = {
  current_task: EvolutionTask | null
  challengers: Genome[]
}

function withStrategy(path: string, strategyID?: string) {
  const normalized = strategyID?.trim()
  if (!normalized) {
    return path
  }
  return `${path}?strategy_id=${encodeURIComponent(normalized)}`
}

export function getEvolutionTasks(strategyID?: string) {
  return apiFetch<EvolutionTasksResponse>(withStrategy('/api/v1/evolution/tasks', strategyID))
}

export function createEvolutionTask(payload: {
  strategy_id: string
  pop_size: number
  max_generations: number
  optimization_mode?: string
  screening_top_n?: number
  walk_forward_enabled?: boolean
  walk_forward_folds?: number
  walk_forward_train_days?: number
  walk_forward_forward_days?: number
  walk_forward_pop_size?: number
  walk_forward_generations?: number
  spawn_mode: string
}) {
  return apiFetch<EvolutionTask>('/api/v1/evolution/tasks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getGenomes(strategyID?: string) {
  return apiFetch<{ genomes: Genome[] }>(withStrategy('/api/v1/evolution/genomes', strategyID))
}

export async function getChampion(strategyID?: string) {
  try {
    return await apiFetch<(Genome & { param_pack?: unknown }) | null>(withStrategy('/api/v1/genome/champion', strategyID))
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 404) {
      return null
    }
    throw error
  }
}

export function promoteGenome(taskID: number) {
  return apiFetch<{ status: string }>(`/api/v1/evolution/tasks/${taskID}/promote`, {
    method: 'POST',
  })
}

export function stopEvolutionTask(taskID: number) {
  return apiFetch<{ status: string }>(`/api/v1/evolution/tasks/${taskID}/stop`, {
    method: 'POST',
  })
}
