import { apiFetch } from './http'

export type HKIPOCandidateSnapshot = {
  stock_code: string
  name?: string
  name_zh?: string
  industry?: string
  stage?: string
  sponsors?: string
  offer_price_hkd: number
  board_lot_size: number
  days_locked?: number
  application_lot_tiers?: number[]
  application_lot_tiers_source?: string
  offer_size_hkd?: number
  market_cap_hkd?: number
  offer_to_market_cap_pct?: number
  public_offer_pct?: number
  cornerstone_pct?: number
  old_share_pct?: number
  a_share_listed?: boolean
  a_share_code?: string
  a_share_price_cny?: number
  h_a_premium_pct?: number
  price_to_sales?: number
  price_to_earnings?: number
  revenue_growth?: number
  gross_margin?: number
  net_margin?: number
  operating_cash_flow_margin?: number
  sponsor_score?: number
  underwriter_score?: number
  sponsor_history_avg_day1_return?: number
  sponsor_history_alpha?: number
  sponsor_history_win_rate?: number
  sponsor_history_break_rate?: number
  sponsor_history_sample_count?: number
  sponsor_history_decayed_count?: number
  sponsor_history_recent_count?: number
  sponsor_history_confidence?: number
  sponsor_syndicate_top_score?: number
  sponsor_syndicate_avg_score?: number
  sponsor_syndicate_count?: number
  hsi_20d_log_return?: number
  hstech_20d_log_return?: number
  sector_20d_log_return?: number
  market_volatility_21d?: number
  recent_ipo_avg_return?: number
  recent_ipo_win_rate?: number
  recent_ipo_break_rate?: number
  recent_ipo_momentum?: number
  recent_ipo_return_volatility?: number
  recent_ipo_count_30d?: number
  recent_public_demand_pool_hkd?: number
  margin_subscription_multiple?: number
  public_subscription_multiple?: number
  international_subscription_multiple?: number
  one_lot_success_rate?: number
  forecast_margin_subscription_multiple?: number
  forecast_public_subscription_multiple?: number
  forecast_international_subscription_multiple?: number
  forecast_one_lot_success_rate?: number
  grey_market_return?: number
  financing_apr?: number
  fee_pct?: number
  fx_cost_pct?: number
  allocation_mechanism?: string
  is_specialist_18c?: boolean
}

export type HKIPOEventPayload = {
  decision_ms: number
  listing_ms?: number
  data_as_of_ms?: number
  source?: string
  sponsors?: string
  candidate: HKIPOCandidateSnapshot
  actual_allocation_rate?: number
  actual_exit_return_pct?: number
  actual_week1_return_pct?: number
  actual_cost_pct?: number
}

export type HKIPOBacktestRequest = {
  starting_cash_hkd: number
  from_ms?: number
  to_ms?: number
  model_id?: string
  allocation_model_id?: string
  subscription_model_id?: string
  return_model_id?: string
  decision_model_id?: string
  financing_leverage?: number
  param_pack?: unknown
}

export type HKIPOModelConfig = {
  model_kind?: string
  application_policy?: string
  execution_mode?: string
  min_expected_net_pct: number
  max_loss_probability: number
  max_cash_pct_per_ipo: number
  max_application_hkd: number
  min_application_lots: number
  max_application_lots: number
  financing_leverage: number
  fixed_application_fee_hkd: number
  tail_risk_penalty: number
  liquidity_penalty_pct: number
  disable_ladder_evaluations?: boolean
  default_days_locked: number
  return_scale_pct: number
  return_intercept: number
  return_calibration_intercept?: number
  return_calibration_slope?: number
  return_residual_p05?: number
  return_residual_p50?: number
  return_residual_p95?: number
  subscription_model_version?: string
  subscription_target_kind?: string
  subscription_feature_names?: string[]
  subscription_coefficients?: number[]
  subscription_default_public_multiple?: number
  subscription_baseline_quantile?: number
  subscription_demand_target_scale_hkd?: number
  subscription_training_weighting?: string
  subscription_prediction_floor?: number
  subscription_prediction_ceiling?: number
  subscription_prediction_shrinkage?: number
  subscription_equilibrium_strength?: number
  subscription_equilibrium_min_damp?: number
  subscription_equilibrium_target_ev?: number
  allocation_model_version?: string
  allocation_production_model?: string
  allocation_primary_metric?: string
  demand_weight: number
  quality_weight: number
  market_weight: number
  valuation_weight: number
  loss_intercept: number
  loss_return_weight: number
  loss_break_rate_weight: number
  return_feature_names?: string[]
  return_coefficients?: number[]
  loss_feature_names?: string[]
  loss_coefficients?: number[]
}

export type HKIPOCalibrationReport = {
  model_kind?: string
  sample_count: number
  train_count: number
  test_count: number
  feature_count?: number
  train_rmse: number
  test_rmse: number
  raw_train_rmse?: number
  raw_test_rmse?: number
  train_direction_rate: number
  test_direction_rate: number
  break_auc: number
  break_brier: number
  baseline_rmse: number
  baseline_direction_rate: number
  return_calibration_intercept?: number
  return_calibration_slope?: number
  return_residual_p05?: number
  return_residual_p50?: number
  return_residual_p95?: number
  allocation_rmse?: number
  allocation_mae?: number
  allocation_clipped_mape_20?: number
  allocation_amount_weighted_abs_error?: number
  allocation_profit_exposure_error_hkd?: number
  allocation_worst_decile_error_hkd?: number
  allocation_baseline_rmse?: number
  allocation_vs_rule_improvement_pct?: number
  allocation_calibrated_count?: number
  allocation_rule_fallback_count?: number
  allocation_production_model?: string
  allocation_evaluated_rows?: number
  subscription_rmse?: number
  subscription_mae?: number
  subscription_mape?: number
  subscription_clipped_mape_20?: number
  subscription_log_mae?: number
  subscription_log_rmse?: number
  subscription_fold_mae?: number
  subscription_baseline_mae?: number
  subscription_baseline_mape?: number
  subscription_baseline_clipped_mape_20?: number
  subscription_baseline_log_mae?: number
  subscription_median_multiple?: number
  subscription_baseline_multiple?: number
  subscription_evaluated_rows?: number
  subscription_target_kind?: string
  subscription_baseline_quantile?: number
  subscription_demand_target_scale_hkd?: number
  subscription_training_weighting?: string
  subscription_recent_weight?: number
  subscription_recent_half_life_days?: number
  subscription_prediction_shrinkage?: number
  subscription_equilibrium_strength?: number
  subscription_equilibrium_min_damp?: number
  subscription_equilibrium_target_ev?: number
}

export type HKIPOCalibrationResponse = {
  model_id?: number
  model_role?: string
  champion_id?: number
  param_pack: {
    config: HKIPOModelConfig
  }
  report: HKIPOCalibrationReport
}

export type HKIPOModel = {
  id: string
  display_id?: string
  name: string
  model_type: HKIPOModelType
  role: string
  is_default: boolean
  is_champion: boolean
  is_legacy?: boolean
  created_at?: string
  activated_at?: string
  report?: HKIPOCalibrationReport
}

export type HKIPOModelType = 'allocation' | 'subscription' | 'return' | 'decision'

export type HKIPOModelBundle = {
  allocation_model_id: string
  subscription_model_id: string
  return_model_id: string
  decision_model_id: string
  allocation: HKIPOModel
  subscription: HKIPOModel
  return: HKIPOModel
  decision: HKIPOModel
  param_pack: {
    config: HKIPOModelConfig
  }
  components: HKIPOModel[]
}

export type HKIPOTradeOutcome = {
  decision_ms: number
  stock_code: string
  name?: string
  name_zh?: string
  action: string
  public_subscription_multiple?: number
  margin_subscription_multiple?: number
  international_subscription_multiple?: number
  application_lots?: number
  application_amount_hkd?: number
  cash_required_hkd?: number
  execution_mode?: string
  predicted_allocation_rate?: number
  predicted_allocated_hkd?: number
  predicted_day1_return_pct?: number
  allocated_hkd?: number
  realized_pnl_hkd: number
  actual_exit_return_pct?: number
  actual_allocation_rate?: number
  actual_allocation_source?: string
  settled?: boolean
  expected_net_hkd: number
  expected_net_pct: number
  cash_after_settlement_hkd: number
}

export type HKIPOBacktestMetrics = {
  starting_cash_hkd: number
  final_cash_hkd: number
  net_profit_hkd: number
  roi: number
  annualized_return?: number
  annualized_return_pct?: number
  max_drawdown: number
  equity_curve: number[]
  decision_count: number
  subscribe_count: number
  settled_count?: number
  missing_actual_allocation_count?: number
  skip_count: number
  win_count: number
  loss_count: number
  day1_up_count?: number
  day1_down_count?: number
  day1_flat_count?: number
  day1_up_rate?: number
  average_day1_return_pct?: number
  total_application_hkd: number
  total_allocated_hkd: number
  total_cost_hkd: number
  trades: HKIPOTradeOutcome[]
  model?: HKIPOBacktestRun
  baseline?: HKIPOBacktestRun
  delta?: HKIPOBacktestDelta
}

export type HKIPOBacktestRun = {
  id: string
  display_id?: string
  name: string
  metrics: HKIPOBacktestMetrics
}

export type HKIPOBacktestDelta = {
  net_profit_hkd: number
  roi: number
  subscribe_count: number
  win_count: number
  loss_count: number
  day1_up_count?: number
  day1_up_rate?: number
  average_day1_return_pct?: number
  total_application_hkd?: number
  total_allocated_hkd?: number
  total_cost_hkd?: number
}

export type HKIPOPrediction = {
  decision_ms: number
  listing_ms?: number
  stock_code: string
  name?: string
  name_zh?: string
  industry?: string
  sponsors?: string
  offer_price_hkd: number
  board_lot_size: number
  days_locked?: number
  offer_size_hkd?: number
  market_cap_hkd?: number
  offer_to_market_cap_pct?: number
  public_offer_pct?: number
  cornerstone_pct?: number
  a_share_listed?: boolean
  a_share_code?: string
  a_share_price_cny?: number
  h_a_premium_pct?: number
  revenue_growth?: number
  gross_margin?: number
  net_margin?: number
  sponsor_score?: number
  underwriter_score?: number
  sponsor_history_avg_day1_return?: number
  sponsor_history_alpha?: number
  sponsor_history_win_rate?: number
  sponsor_history_break_rate?: number
  sponsor_history_sample_count?: number
  sponsor_history_decayed_count?: number
  sponsor_history_recent_count?: number
  sponsor_history_confidence?: number
  sponsor_syndicate_top_score?: number
  sponsor_syndicate_avg_score?: number
  sponsor_syndicate_count?: number
  margin_subscription_multiple?: number
  public_subscription_multiple?: number
  international_subscription_multiple?: number
  one_lot_success_rate?: number
  forecast_margin_subscription_multiple?: number
  forecast_public_subscription_multiple?: number
  forecast_international_subscription_multiple?: number
  forecast_one_lot_success_rate?: number
  model_public_subscription_multiple?: number
  manual_public_subscription_multiple?: number
  effective_public_subscription_multiple?: number
  public_subscription_multiple_source?: string
  recent_ipo_avg_return?: number
  recent_ipo_win_rate?: number
  recent_ipo_break_rate?: number
  recent_ipo_momentum?: number
  recent_ipo_return_volatility?: number
  recent_ipo_count_30d?: number
  recent_public_demand_pool_hkd?: number
  grey_market_return?: number
  financing_apr?: number
  fee_pct?: number
  application_amount_hkd?: number
  cash_required_hkd?: number
  execution_mode?: string
  application_lots?: number
  has_lot_tiers: boolean
  application_tier_count?: number
  application_lot_tiers?: number[]
  application_lot_tiers_source?: string
  allocation_rate: number
  expected_cash_roi: number
  expected_net_hkd: number
  expected_day1_return_pct: number
  return_ranking_return_pct?: number
  return_model_version?: string
  return_alpha_components?: string
  return_break_risk_score?: number
  return_tail_upside_score?: number
  return_ha_premium_cap?: number
  predicted_return_p05?: number
  predicted_return_p50?: number
  predicted_return_p95?: number
  expected_net_profit_p05?: number
  expected_net_profit_p50?: number
  expected_net_profit_p95?: number
  expected_week1_return_pct: number
  loss_probability: number
  score: number
  action: string
  actual_allocation_rate?: number
  actual_day1_return_pct?: number
  actual_week1_return_pct?: number
  actual_cost_pct?: number
}

export type HKIPOUnlistedSubscription = {
  id: number
  stock_code: string
  name?: string
  name_zh?: string
  industry?: string
  stage: string
  status: 'pending_listing' | 'listed' | 'resulted' | string
  decision_ms: number
  listing_ms?: number
  data_as_of_ms?: number
  source?: string
  sponsors?: string
  offer_price_hkd: number
  board_lot_size: number
  candidate: HKIPOCandidateSnapshot
  prediction: HKIPOPrediction
  model_bundle: HKIPOModelBundle
  predicted_action?: string
  predicted_application_hkd?: number
  predicted_application_lots?: number
  predicted_expected_net_hkd?: number
  predicted_day1_return_pct?: number
  predicted_score?: number
  model_public_subscription_multiple?: number
  manual_public_subscription_multiple?: number
  effective_public_subscription_multiple?: number
  public_subscription_multiple_source?: string
  actual_allocation_rate?: number
  actual_exit_return_pct?: number
  actual_week1_return_pct?: number
  actual_cost_pct?: number
  created_at: string
  updated_at: string
  first_predicted_at?: string
  last_predicted_at?: string
  listed_at?: string
  result_updated_at?: string
}

export type HKIPODatasetSummary = {
  count: number
  from_decision_ms?: number
  to_decision_ms?: number
  public_subscription_multiple_count: number
  one_lot_success_rate_count: number
  recent_ipo_feature_count: number
  recent_ipo_momentum_count: number
  recent_ipo_volatility_count: number
  recent_ipo_count_30d_count: number
  offer_to_market_cap_count: number
  day1_label_count: number
  week1_label_count: number
  average_day1_return_pct: number
  average_week1_return_pct: number
  day1_win_rate: number
  day1_break_rate: number
}

export type HKIPOLiveCandidate = {
  decision_ms: number
  listing_ms?: number
  stock_code: string
  name?: string
  name_zh?: string
  industry?: string
  sponsors?: string
  offer_price_hkd: number
  board_lot_size: number
  days_locked?: number
  offer_size_hkd?: number
  market_cap_hkd?: number
  offer_to_market_cap_pct?: number
  public_offer_pct?: number
  cornerstone_pct?: number
  a_share_listed?: boolean
  a_share_code?: string
  a_share_price_cny?: number
  h_a_premium_pct?: number
  revenue_growth?: number
  gross_margin?: number
  net_margin?: number
  sponsor_score?: number
  underwriter_score?: number
  sponsor_history_avg_day1_return?: number
  sponsor_history_alpha?: number
  sponsor_history_win_rate?: number
  sponsor_history_break_rate?: number
  sponsor_history_sample_count?: number
  sponsor_history_decayed_count?: number
  sponsor_history_recent_count?: number
  sponsor_history_confidence?: number
  sponsor_syndicate_top_score?: number
  sponsor_syndicate_avg_score?: number
  sponsor_syndicate_count?: number
  margin_subscription_multiple?: number
  public_subscription_multiple?: number
  international_subscription_multiple?: number
  one_lot_success_rate?: number
  forecast_margin_subscription_multiple?: number
  forecast_public_subscription_multiple?: number
  forecast_international_subscription_multiple?: number
  forecast_one_lot_success_rate?: number
  model_public_subscription_multiple?: number
  manual_public_subscription_multiple?: number
  effective_public_subscription_multiple?: number
  public_subscription_multiple_source?: string
  recent_ipo_avg_return?: number
  recent_ipo_win_rate?: number
  recent_ipo_break_rate?: number
  recent_ipo_momentum?: number
  recent_ipo_return_volatility?: number
  recent_ipo_count_30d?: number
  grey_market_return?: number
  financing_apr?: number
  fee_pct?: number
  application_tier_count: number
  application_lot_tiers?: number[]
  application_lot_tiers_source?: string
  same_batch_ipo_count?: number
  same_batch_total_offer_size_hkd?: number
  same_batch_offer_size_share?: number
  same_batch_public_subscription_rank_pct?: number
  same_batch_public_subscription_relative?: number
  same_batch_hot_ipo_count?: number
  same_batch_public_demand_hkd?: number
  same_batch_total_public_demand_hkd?: number
  initial_public_offer_hkd?: number
  estimated_final_public_offer_pct?: number
  estimated_final_public_offer_hkd?: number
  top_head_application_lots?: number
  top_head_application_amount_hkd?: number
  top_head_to_offer_size_pct?: number
  actual_allocation_rate?: number
  actual_day1_return_pct?: number
  actual_week1_return_pct?: number
  actual_cost_pct?: number
}

export type HKIPOLivePlanSummary = {
  subscribe_count: number
  skip_count: number
  total_application_hkd: number
  total_cash_required_hkd: number
  expected_net_hkd: number
  expected_cash_roi: number
  average_day1_return_pct: number
  average_loss_probability: number
}

export type HKIPOLivePlanLeg = {
  stock_code: string
  name?: string
  name_zh?: string
  action: string
  reason?: string
  execution_mode?: string
  application_amount_hkd?: number
  cash_required_hkd?: number
  application_lots?: number
  expected_allocation_hkd?: number
  expected_allocated_lots?: number
  expected_gross_hkd?: number
  financing_cost_hkd?: number
  allocation_cost_hkd?: number
  fixed_fee_hkd?: number
  tail_risk_cost_hkd?: number
  allocation_rate: number
  one_lot_success_rate?: number
  guaranteed_one_lot_lots?: number
  guaranteed_one_lot_amount_hkd?: number
  guaranteed_one_lot_source?: string
  guaranteed_one_lot_reason?: string
  lots_to_guaranteed_one_lot?: number
  a_tail_b_head_signal?: string
  a_tail_b_head_probability?: number
  a_tail_b_head_predicted_lots_ratio?: number
  a_tail_b_head_decision_min_probability?: number
  a_tail_b_head_decision_max_probability?: number
  a_tail_b_head_decision_lots_ratio_gate?: number
  a_tail_b_head_reason?: string
  week1_continuation_signal?: string
  week1_continuation_probability?: number
  week1_continuation_delta_pct?: number
  week1_continuation_return_pct?: number
  week1_continuation_confidence?: string
  week1_continuation_model_version?: string
  week1_continuation_reason?: string
  base_allocation_rate?: number
  one_lot_anchored_rate?: number
  final_allocation_rate?: number
  allocation_source?: string
  allocation_confidence?: string
  allocation_reason?: string
  calibrated_allocation_rate?: number
  calibration_bucket?: string
  calibration_sample_count?: number
  calibration_shrinkage_weight?: number
  empirical_allocation_rate?: number
  rule_allocation_rate?: number
  expected_day1_return_pct: number
  expected_week1_return_pct?: number
  return_ranking_return_pct?: number
  return_model_version?: string
  return_alpha_components?: string
  return_break_risk_score?: number
  return_tail_upside_score?: number
  return_ha_premium_cap?: number
  predicted_return_p05?: number
  predicted_return_p50?: number
  predicted_return_p95?: number
  loss_probability: number
  expected_net_hkd: number
  expected_net_profit_p05?: number
  expected_net_profit_p50?: number
  expected_net_profit_p95?: number
  expected_cash_roi: number
  score: number
  ladder_evaluations?: HKIPOLiveLadderEvaluation[]
}

export type HKIPOLiveLadderEvaluation = {
  lots: number
  application_amount_hkd: number
  cash_required_hkd: number
  expected_allocation_rate: number
  expected_allocated_amount_hkd: number
  expected_allocated_lots: number
  one_lot_success_rate?: number
  guaranteed_one_lot_lots?: number
  guaranteed_one_lot_amount_hkd?: number
  guaranteed_one_lot_source?: string
  guaranteed_one_lot_reason?: string
  lots_to_guaranteed_one_lot?: number
  predicted_first_day_return: number
  predicted_return_p05?: number
  predicted_return_p50?: number
  predicted_return_p95?: number
  loss_probability: number
  gross_profit_hkd: number
  fixed_fee_hkd: number
  trading_fee_hkd: number
  tail_risk_cost_hkd: number
  financing_cost_hkd: number
  expected_net_profit_hkd: number
  expected_net_profit_p05?: number
  expected_net_profit_p50?: number
  expected_net_profit_p95?: number
  marginal_net_profit_hkd: number
  selected_by_optimizer: boolean
  skip_reason?: string
  allocation_source?: string
  allocation_reason?: string
  allocation_confidence?: string
  calibrated_allocation_rate?: number
  calibration_bucket?: string
  calibration_sample_count?: number
  calibration_shrinkage_weight?: number
  empirical_allocation_rate?: number
  rule_allocation_rate?: number
}

export type HKIPOLiveComparisonPlan = {
  id: string
  name: string
  kind: string
  model_id?: string
  allocation_model_id?: string
  subscription_model_id?: string
  return_model_id?: string
  decision_model_id?: string
  model_bundle?: HKIPOModelBundle
  role?: string
  is_champion?: boolean
  summary: HKIPOLivePlanSummary
  legs: HKIPOLivePlanLeg[]
}

export type HKIPOLiveComparisonBatch = {
  id: string
  decision_ms: number
  listing_from_ms?: number
  listing_to_ms?: number
  candidates: HKIPOLiveCandidate[]
  plans: HKIPOLiveComparisonPlan[]
}

export type HKIPOLiveComparisonResponse = {
  as_of_ms: number
  starting_cash_hkd: number
  calibration_coverage_summary?: {
    total_ladder_rows: number
    usable_ladder_samples: number
    one_lot_anchor_samples: number
    skipped_rows: number
    bucket_counts?: Record<string, number>
    demand_bucket_counts?: Record<string, number>
    application_bucket_counts?: Record<string, number>
    latest_sample_listing_date?: string
    source_counts?: Record<string, number>
  }
  batches: HKIPOLiveComparisonBatch[]
  candidates: HKIPOLiveCandidate[]
  plans: HKIPOLiveComparisonPlan[]
}

export function upsertHKIPOEvents(events: HKIPOEventPayload[]) {
  return apiFetch<{ upserted: number }>('/api/v1/research/hkipo/events', {
    method: 'POST',
    body: JSON.stringify({ events }),
  })
}

export function getHKIPOEvents(params: { from_ms?: number; to_ms?: number; stock_code?: string; limit?: number } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<{ events: HKIPOEventPayload[] }>(`/api/v1/research/hkipo/events${suffix}`)
}

export function getHKIPOModels() {
  return apiFetch<{ models: HKIPOModel[] }>('/api/v1/research/hkipo/models')
}

export function getHKIPOModelComponents() {
  return apiFetch<{ components: HKIPOModel[]; bundle: HKIPOModelBundle }>('/api/v1/research/hkipo/model-components')
}

export function promoteHKIPOModelComponent(id: string) {
  return apiFetch<{ component: HKIPOModel; bundle: HKIPOModelBundle }>(`/api/v1/research/hkipo/model-components/${encodeURIComponent(stripGenePrefix(id))}/promote`, {
    method: 'POST',
  })
}

export function getHKIPOModelBundle(params: { allocation_model_id?: string; subscription_model_id?: string; return_model_id?: string; decision_model_id?: string; model_id?: string } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<HKIPOModelBundle>(`/api/v1/research/hkipo/model-bundle${suffix}`)
}

export function runHKIPOBacktest(request: HKIPOBacktestRequest) {
  return apiFetch<HKIPOBacktestMetrics>('/api/v1/research/hkipo/backtests', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export function calibrateHKIPOModel(request: { from_ms?: number; to_ms?: number; ridge_lambda?: number; test_ratio?: number; model_type?: HKIPOModelType; subscription_target_kind?: string; subscription_recent_weight?: number; subscription_recent_half_life_days?: number; subscription_prediction_shrinkage?: number; subscription_baseline_quantile?: number; subscription_demand_target_scale_hkd?: number; subscription_training_weighting?: string; subscription_equilibrium_strength?: number; subscription_equilibrium_min_damp?: number; subscription_equilibrium_target_ev?: number } = {}) {
  return apiFetch<HKIPOCalibrationResponse>('/api/v1/research/hkipo/calibrate', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export function getHKIPOCalibration() {
  return apiFetch<HKIPOCalibrationResponse>('/api/v1/research/hkipo/calibration')
}

export function getHKIPODatasetSummary(params: { from_ms?: number; to_ms?: number; stock_code?: string; limit?: number } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<HKIPODatasetSummary>(`/api/v1/research/hkipo/summary${suffix}`)
}

export function getHKIPOLiveComparison(params: { starting_cash_hkd?: number; financing_leverage?: number; limit?: number; plan_scope?: string; public_subscription_multiples?: Record<string, number>; allocation_model_id?: string; subscription_model_id?: string; return_model_id?: string; decision_model_id?: string } = {}) {
  const query = new URLSearchParams()
  const { public_subscription_multiples, ...scalarParams } = params
  Object.entries(scalarParams).forEach(([key, value]) => {
    if (value !== undefined) {
      query.set(key, String(value))
    }
  })
  const multipleOverrides = serializeStockFloatOverrides(public_subscription_multiples)
  if (multipleOverrides) {
    query.set('public_subscription_multiples', multipleOverrides)
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<HKIPOLiveComparisonResponse>(`/api/v1/research/hkipo/live-comparison${suffix}`)
}

function serializeStockFloatOverrides(overrides?: Record<string, number>) {
  if (!overrides) {
    return ''
  }
  return Object.entries(overrides)
    .filter(([code, value]) => code.trim() !== '' && Number.isFinite(value) && value > 0)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([code, value]) => `${code.trim()}:${value}`)
    .join(',')
}

export function getHKIPOPredictions(params: { from_ms?: number; to_ms?: number; stock_code?: string; limit?: number; model_id?: string; allocation_model_id?: string; subscription_model_id?: string; return_model_id?: string; decision_model_id?: string; financing_leverage?: number } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<{ predictions: HKIPOPrediction[]; note: string }>(`/api/v1/research/hkipo/predictions${suffix}`)
}

export function getHKIPOUnlistedSubscriptions(params: { status?: string; stock_code?: string; limit?: number } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  })
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<{ records: HKIPOUnlistedSubscription[] }>(`/api/v1/research/hkipo/unlisted-subscriptions${suffix}`)
}

export function updateHKIPOUnlistedPublicSubscriptionMultiples(updates: Array<{ stock_code: string; decision_ms: number; manual_public_subscription_multiple: number }>) {
  return apiFetch<{ records: HKIPOUnlistedSubscription[] }>('/api/v1/research/hkipo/unlisted-subscriptions/public-subscription-multiples', {
    method: 'PATCH',
    body: JSON.stringify({ updates }),
  })
}

export function formatHKIPOModelDisplayID(modelType: HKIPOModelType | undefined, id: string | undefined, displayID?: string) {
  if (displayID) {
    return displayID
  }
  if (!id || id === 'baseline') {
    return 'baseline'
  }
  const normalized = stripGenePrefix(id)
  if (/^[ASRD]\d+$/i.test(normalized)) {
    return normalized.toUpperCase()
  }
  if (!/^\d+$/.test(normalized)) {
    return id
  }
  const prefix = modelTypeToDisplayPrefix(modelType)
  return prefix ? `${prefix}${normalized}` : normalized
}

function stripGenePrefix(id: string) {
  return id.startsWith('gene:') ? id.slice(5) : id
}

function modelTypeToDisplayPrefix(modelType: HKIPOModelType | undefined) {
  switch (modelType) {
  case 'allocation':
    return 'A'
  case 'subscription':
    return 'S'
  case 'return':
    return 'R'
  case 'decision':
    return 'D'
  default:
    return ''
  }
}

