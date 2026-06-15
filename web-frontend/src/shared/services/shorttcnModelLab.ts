import { apiFetch } from './http'

export type ShortTCNConfig = {
  strategy_id: string
  symbol: string
  timeframe: string
  primary_timeframe: string
  secondary_timeframe: string
  enable_1h_execution: boolean
  enable_1h_shadow: boolean
  input_length: number
  horizons: number[]
  atr_window: number
  take_profit_atr: number
  stop_loss_atr: number
  max_hold_bars: number
  purge_bars: number
  embargo_bars: number
  same_bar_tp_sl_policy: string
  research_only: boolean
  shadow_only: boolean
  production_enabled: boolean
  promote_allowed: boolean
  model_type: string
  is_deep_model: boolean
  data_policy: string
}

export type ShortTCNMetadata = {
  strategy_id: string
  model_type: string
  is_deep_model: boolean
  data_policy: string
  feature_schema_hash: string
  config_hash: string
  generated_at: string
  research_only: boolean
  shadow_only: boolean
  production_enabled: boolean
  promote_allowed: boolean
}

export type ShortTCNMetricView = {
  roi: number
  cagr: number
  maxdd: number
  mar: number
  sharpe: number
  sortino: number
  profit_factor: number
  win_rate: number
  average_trade_return: number
  average_holding_bars: number
  turnover: number
  fee_impact: number
  slippage_impact: number
  time_in_market: number
  average_position: number
  trades: number
}

export type ShortTCNScorePoint = {
  symbol: string
  timeframe: string
  bar_time: number
  asof_bar_time: number
  execution_bar_time: number
  execution_lag_bars: number
  model_type: string
  is_deep_model: boolean
  data_policy: string
  feature_schema_hash: string
  config_hash: string
  short_buy_score: number
  short_sell_score: number
  short_hold_score: number
  short_risk_score: number
  short_expected_edge: number
  short_target_position: number
  short_action: string
  model_confidence: number
}

export type ShortTCNReplayReport = {
  replay_summary: ShortTCNMetricView
  score_point_count: number
  execution_policy: string
  fallbacks?: string[]
}

export type ShortTCNBaselineReport = {
  runs: Record<string, ShortTCNMetricView>
}

export type ShortTCNControlsReport = {
  random_overlay?: { metrics: ShortTCNMetricView }
  shuffled_short_scores?: {
    seeds: number
    mean_roi: number
    median_roi: number
    p95_roi: number
    model_percentile: number
  }
  lagged_short_scores?: Record<string, { metrics: ShortTCNMetricView }>
  neutral_short_scores?: { metrics: ShortTCNMetricView }
}

export type ShortTCNCostStressReport = {
  verdict: string
  passed: boolean
  runs: Record<string, {
    metrics: ShortTCNMetricView
    cost_stress_passed: boolean
  }>
}

export type ShortTCNWFOFold = {
  fold_id: string
  timeframe: string
  train_start: number
  train_end: number
  train_effective_end_after_purge: number
  test_start: number
  test_end: number
  train_samples: number
  test_samples: number
  short_tcn_roi: number
  buy_hold_roi: number
  flat_roi: number
  best_simple_rule_roi: number
  roi_delta_vs_flat: number
  roi_delta_vs_buy_hold: number
  roi_delta_vs_best_simple_rule: number
  mar_delta: number
  maxdd_delta: number
  turnover: number
  beats_flat: boolean
  beats_buy_hold: boolean
  beats_simple_rules: boolean
  beats_random: boolean
  beats_shuffled: boolean
  beats_lagged: boolean
  beats_neutral: boolean
  cost_x2_passed: boolean
  cost_x3_passed: boolean
}

export type ShortTCNWFOReport = {
  folds: ShortTCNWFOFold[]
  positive_roi_delta_folds: number
  positive_mar_delta_folds: number
  folds_beating_controls: number
  folds_beating_simple_rules: number
  mean_roi_delta: number
  mean_mar_delta: number
  median_roi_delta: number
  worst_fold: string
  best_fold: string
  verdict: string
  no_lookahead_passed: boolean
  feature_audit_passed: boolean
}

export type ShortTCNVerdict = {
  verdict: string
  production_enabled: boolean
  promote_allowed: boolean
  research_only: boolean
  shadow_only: boolean
  reason: string
  failed_gates?: string[]
  promotion_blockers: string[]
  no_lookahead_passed: boolean
  feature_audit_passed: boolean
  cost_stress_passed: boolean
}

export type ShortTCNArtifactManifest = {
  module: string
  symbol: string
  interval: string
  generated_at: string
  data_range: {
    start: string
    end: string
    start_ms: number
    end_ms: number
  }
  artifacts: Array<{
    name: string
    path: string
    sha256: string
  }>
  feature_schema_sha256: string
  config_snapshot_sha256: string
  model_snapshot_sha256: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  verdict: string
  promotion_blockers: string[]
}

export type ShortTCNIntervalMetrics = {
  replay_roi: number
  max_drawdown: number
  mar: number
  trades: number
  wfo_folds: number
  wfo_mean_roi_delta_vs_flat: number
  wfo_positive_roi_delta_folds: number
  buy_and_hold_roi: number
  best_simple_rule_roi: number
  random_roi: number
  shuffled_mean_roi: number
  cost_x2_roi: number
  cost_x3_roi: number
  verdict: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  promotion_blocker_count: number
  available: boolean
}

export type ShortTCNCompareReport = {
  module: string
  symbol: string
  intervals: string[]
  generated_at: string
  verdict: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  metrics: Record<string, ShortTCNIntervalMetrics>
  missing_artifacts?: string[]
  comparison_summary: {
    better_replay_mar: string
    better_cost_resilience: string
    better_wfo_stability: string
    recommended_research_focus: string
  }
  promotion_blockers: string[]
  artifact_manifests?: Record<string, ShortTCNArtifactManifest>
}

export type ShortTCNPeriodAttribution = {
  period: string
  start: string
  end: string
  roi: number
  max_drawdown: number
  trades: number
  avg_trade_roi: number
  win_rate: number
  cost_x2_roi: number
  cost_x3_roi: number
}

export type ShortTCNWFOFoldDetail = {
  fold_index: number
  fold_id: string
  train_start: string
  train_end: string
  test_start: string
  test_end: string
  train_rows: number
  test_rows: number
  roi: number
  roi_delta_vs_flat: number
  max_drawdown: number
  mar: number
  trades: number
  buy_and_hold_roi: number
  flat_roi: number
  random_control_roi: number
  cost_x2_roi: number
  cost_x3_roi: number
  positive_roi_delta: boolean
  blocker_tags?: string[]
}

export type ShortTCNScoreBucketDiagnostic = {
  bucket: string
  score_min: number
  score_max: number
  count: number
  mean_forward_return: number
  median_forward_return: number
  hit_rate: number
  avg_trade_roi: number
  trades: number
}

export type ShortTCNRegimeMetric = {
  regime: string
  rows: number
  trades: number
  roi: number
  max_drawdown: number
  mar: number
  avg_trade_roi: number
  win_rate: number
  wfo_roi_delta: number
  cost_x2_roi: number
  cost_x3_roi: number
}

export type ShortTCNFeatureDiagnostic = {
  feature_group: string
  replay_roi?: number
  max_drawdown?: number
  mar?: number
  trades?: number
  wfo_mean_roi_delta_vs_flat?: number
  positive_wfo_folds?: number
  delta_vs_full_model?: number
  permuted_replay_roi?: number
  permuted_wfo_mean_delta?: number
  degradation_vs_full_model?: number
  interpretation: string
}

export type ShortTCNThresholdGridPoint = {
  threshold: number
  min_trade_gap_bars: number
  cooldown_bars: number
  replay_roi: number
  max_drawdown: number
  mar: number
  trades: number
  avg_trade_roi: number
  cost_x2_roi: number
  cost_x3_roi: number
  wfo_mean_roi_delta_vs_flat: number
  positive_wfo_folds: number
}

export type ShortTCNDiagnosticsReport = {
  module: string
  symbol: string
  interval: string
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  verdict: string
  diagnostics_only: boolean
  diagnostics_version: number
  summary: {
    replay_roi: number
    max_drawdown: number
    mar: number
    trades: number
    wfo_folds: number
    wfo_mean_roi_delta_vs_flat: number
    wfo_positive_roi_delta_folds: number
    cost_x2_roi: number
    cost_x3_roi: number
  }
  time_attribution: {
    by_year: ShortTCNPeriodAttribution[]
    by_quarter: ShortTCNPeriodAttribution[]
    by_month: ShortTCNPeriodAttribution[]
    best_periods: ShortTCNPeriodAttribution[]
    worst_periods: ShortTCNPeriodAttribution[]
    drawdown_periods: ShortTCNPeriodAttribution[]
    pnl_concentration: {
      top_5_percent_periods_share: number
      top_10_percent_periods_share: number
      largest_win_share: number
      largest_loss_share: number
    }
  }
  wfo_diagnostics: {
    folds: ShortTCNWFOFoldDetail[]
    fold_stability: {
      positive_roi_delta_folds: number
      negative_roi_delta_folds: number
      mean_roi_delta: number
      median_roi_delta: number
      std_roi_delta: number
      worst_fold_roi_delta: number
      best_fold_roi_delta: number
    }
  }
  score_diagnostics: {
    score_buckets: ShortTCNScoreBucketDiagnostic[]
    calibration: {
      monotonicity_hint: string
      top_bucket_edge_vs_middle: number
      bottom_bucket_edge_vs_middle: number
      usable_signal_hint: string
    }
  }
  regime_diagnostics: {
    by_trend_regime: ShortTCNRegimeMetric[]
    by_volatility_regime: ShortTCNRegimeMetric[]
    by_market_drawdown_regime: ShortTCNRegimeMetric[]
  }
  feature_diagnostics: {
    diagnostics_mode: string
    leave_one_group_out: ShortTCNFeatureDiagnostic[]
    permutation_checks: ShortTCNFeatureDiagnostic[]
  }
  threshold_sensitivity: {
    note: string
    current_threshold: number
    grid: ShortTCNThresholdGridPoint[]
    selected_threshold_policy: string
  }
  cost_sensitivity: {
    multipliers: Array<{
      cost_multiplier: number
      roi: number
      max_drawdown: number
      mar: number
      trades: number
    }>
    breakeven_cost_multiplier_estimate: number
  }
  leakage_checks: {
    train_test_overlap_detected: boolean
    feature_future_shift_check: { status: string; reason?: string }
    label_shuffle_degradation: { status: string; reason?: string }
    random_control_degradation: { status: string; reason?: string }
    time_reverse_check: { status: string; reason?: string }
    embargo_gap_bars: number
    warnings?: string[]
    diagnostic_blockers?: string[]
  }
  diagnostic_blockers: string[]
}

export type ShortTCNDiagnosticsCompareReport = {
  module: string
  symbol: string
  intervals: string[]
  generated_at: string
  verdict: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  missing_artifacts?: string[]
  diagnostic_comparison: Record<string, string>
  research_conclusion: {
    primary_focus: string
    one_hour_role: string
    four_hour_role: string
    production_recommendation: string
  }
  promotion_blockers: string[]
}

export type ShortTCNFrozenBaseline = {
  config_sha256: string
  feature_schema_sha256: string
  model_snapshot_sha256: string
  frozen_policy: {
    no_parameter_selection: boolean
    no_auto_tuning: boolean
    no_config_writeback: boolean
    existing_config_only: boolean
  }
}

export type ShortTCNOOSHoldoutReport = {
  train_start: string
  train_end: string
  holdout_start: string
  holdout_end: string
  train_rows: number
  holdout_rows: number
  holdout_roi: number
  max_drawdown: number
  mar: number
  trades: number
  win_rate: number
  avg_trade_roi: number
  roi_delta_vs_flat: number
  roi_delta_vs_buy_and_hold: number
  cost_x2_roi: number
  cost_x3_roi: number
  random_control_roi: number
  shuffled_mean_roi: number
  neutral_control_roi: number
  holdout_pass_hint: string
  blockers?: string[]
}

export type ShortTCNSplitValidationSummary = {
  split_name: string
  fold_count: number
  positive_folds: number
  negative_folds: number
  mean_roi_delta_vs_flat: number
  median_roi_delta_vs_flat: number
  std_roi_delta: number
  worst_fold_delta: number
  best_fold_delta: number
  mean_trades: number
  worst_fold_trades: number
  cost_x2_mean_roi: number
  cost_x3_mean_roi: number
  assessment: string
}

export type ShortTCNExecutionDelayPoint = {
  delay_bars: number
  replay_roi: number
  max_drawdown: number
  mar: number
  trades: number
  avg_trade_roi: number
  cost_x2_roi: number
  cost_x3_roi: number
  roi_delta_vs_delay0: number
  assessment: string
}

export type ShortTCNTemporalIntegrityReport = {
  status: string
  checked_items: Array<{ name: string; status: string; reason?: string }>
  failed_items?: Array<{ name: string; status: string; reason?: string }>
  unknown_items?: Array<{ name: string; status: string; reason?: string }>
  missing_timestamp_gaps_summary?: {
    expected_gap_ms: number
    large_gaps: number
    zero_gaps: number
  }
  warnings?: string[]
  blockers_to_add?: string[]
}

export type ShortTCNThresholdPerturbationPoint = {
  perturbation: number
  threshold: number
  replay_roi: number
  max_drawdown: number
  mar: number
  trades: number
  cost_x2_roi: number
  cost_x3_roi: number
  wfo_mean_delta: number
  assessment: string
}

export type ShortTCNJointStressPoint = {
  cost_multiplier: number
  slippage_multiplier: number
  execution_delay_bars: number
  roi: number
  max_drawdown: number
  mar: number
  trades: number
  assessment: string
}

export type ShortTCNRiskFilterAuditReport = {
  risk_filter_features: string[]
  missing_rate: number
  distribution?: {
    min: number
    p05: number
    p25: number
    median: number
    p75: number
    p95: number
    max: number
  }
  future_return_buckets?: Array<{
    bucket: string
    count: number
    value_min: number
    value_max: number
    mean_forward_return: number
    hit_rate: number
  }>
  trade_trigger_dependency?: {
    trades_when_filter_on: number
    trades_when_filter_off: number
    roi_when_filter_on: number
    roi_when_filter_off: number
  }
  baselines?: {
    risk_filter_only_roi: number
    no_risk_filter_roi: number
    shuffled_risk_filter_roi: number
  }
  assessment?: {
    dependency_level: string
    possible_rule_dominance: boolean
    possible_overfit: boolean
    notes?: string[]
  }
  status: string
  unknown_reason?: string
  blockers?: string[]
}

export type ShortTCNValidationReport = {
  module: string
  symbol: string
  interval: string
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  verdict: string
  frozen_baseline: ShortTCNFrozenBaseline
  oos_holdout: ShortTCNOOSHoldoutReport
  split_robustness: { splits: ShortTCNSplitValidationSummary[]; blockers?: string[] }
  execution_delay: { grid: ShortTCNExecutionDelayPoint[]; blockers?: string[] }
  temporal_integrity: ShortTCNTemporalIntegrityReport
  threshold_perturbation: {
    note: string
    current_threshold: number
    selected_threshold_policy: string
    grid: ShortTCNThresholdPerturbationPoint[]
    blockers?: string[]
  }
  joint_stress: {
    grid: ShortTCNJointStressPoint[]
    summary: {
      pass_count: number
      fail_count: number
      worst_case_roi: number
      worst_case_mar: number
      robust_region_count: number
      fragile_region_count: number
      breakeven_boundary_hint: string
    }
    blockers?: string[]
  }
  risk_filter_audit: ShortTCNRiskFilterAuditReport
  validation_blockers: string[]
}

export type ShortTCNValidationCompareReport = {
  module: string
  symbol: string
  intervals: string[]
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  verdict: string
  missing_artifacts?: string[]
  comparison: Record<string, string>
  research_conclusion: {
    primary_research_subject: string
    one_hour_role: string
    production_recommendation: string
    next_research_focus?: string[]
  }
  promotion_blockers: string[]
}

export type ShortTCNMultiSymbolValidationReport = {
  requested_symbols: string[]
  available_symbols: string[]
  missing_symbols: string[]
  interval: string
  status: string
  per_symbol_metrics: Array<{
    symbol: string
    rows: number
    replay_roi: number
    max_drawdown: number
    mar: number
    trades: number
    wfo_mean_delta: number
    cost_x2_roi: number
    cost_x3_roi: number
    score_monotonicity: string
    verdict: string
  }>
  aggregate: {
    positive_symbols: number
    negative_symbols: number
    mean_roi: number
    median_roi: number
    worst_symbol: string
    best_symbol: string
    cross_symbol_stability_hint: string
  }
  blockers: string[]
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  verdict: string
}

export type ShortTCNDecompositionScenario = {
  name: string
  description: string
  metrics: ShortTCNMetricView
  cost_x2_roi: number
  cost_x3_roi: number
  comparable: boolean
  warnings?: string[]
}

export type ShortTCNAlphaDecompositionReport = {
  module: string
  symbol: string
  interval: string
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  decomposition_only: boolean
  verdict: string
  decomposition_version: number
  note: string
  baseline_semantics_audit: {
    status: string
    checked_items: string[]
    failed_items?: string[]
    unknown_items?: string[]
    reason?: string
  }
  full_current: ShortTCNDecompositionScenario
  risk_filter_only_comparable: ShortTCNDecompositionScenario
  score_only_no_risk_filter: ShortTCNDecompositionScenario
  random_score: ShortTCNDecompositionScenario
  shuffled_score: ShortTCNDecompositionScenario
  conditional_score_calibration: {
    risk_filter_sample: string
    status: string
    top_bucket_edge_vs_middle: number
    bottom_bucket_edge_vs_middle: number
    usable_signal_hint: string
    bucket_count: number
    sample_count: number
    reason?: string
  }
  full_minus_risk_filter_only_roi: number
  full_minus_random_score_roi: number
  full_minus_shuffled_score_roi: number
  score_incremental_lift_roi: number
  score_specificity: string
  independent_shorttcn_alpha: string
  risk_filter_dominance: string
  decomposition_blockers: string[]
  promotion_blockers: string[]
}

export type ShortTCNResearchGoNoGoReport = {
  module: string
  symbol: string
  interval: string
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  decomposition_only: boolean
  go_no_go_only: boolean
  verdict: string
  research_recommendation: string
  independent_shorttcn_alpha: string
  risk_filter_dominance: string
  score_marginal_edge: string
  score_specificity: string
  oos_status: string
  baseline_semantics_status: string
  decision_inputs: {
    full_current_roi: number
    risk_filter_only_roi: number
    score_only_roi: number
    random_score_roi: number
    shuffled_score_roi: number
    full_minus_risk_filter_only_roi: number
    full_minus_random_score_roi: number
    score_incremental_lift_roi: number
    conditional_score_edge: string
    oos_holdout_roi: number
    risk_filter_dependency_level: string
  }
  go_conditions: Array<{
    condition: string
    status: string
    reason: string
  }>
  no_go_reasons: string[]
  recommended_next_action: string[]
  promotion_blockers: string[]
}

export type ShortTCNResearchGoNoGoCompareReport = {
  module: string
  symbol: string
  intervals: string[]
  generated_at: string
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  diagnostics_only: boolean
  validation_only: boolean
  decomposition_only: boolean
  go_no_go_only: boolean
  verdict: string
  missing_artifacts?: string[]
  interval_recommendations: Record<string, string>
  overall_research_recommendation: string
  decision_summary: {
    one_hour_role: string
    four_hour_role: string
    independent_shorttcn_alpha: string
    risk_filter_dominance: string
    production_recommendation: string
  }
  stop_or_continue_reason: string[]
  promotion_blockers: string[]
}

export type ShortTCNModelLabStatus = {
  available: boolean
  running: boolean
  strategy_id: string
  symbol: string
  interval: string
  output_dir: string
  available_intervals: string[]
  artifact_directories: Record<string, string>
  diagnostics_available_intervals: string[]
  diagnostics_report_paths: Record<string, string>
  diagnostics_manifest_hashes: Record<string, string>
  latest_diagnostics_generated_at?: string
  leakage_warning_count: number
  validation_available_intervals: string[]
  validation_report_paths: Record<string, string>
  validation_manifest_hashes: Record<string, string>
  latest_validation_generated_at?: string
  temporal_integrity_warning_count: number
  validation_only: boolean
  frozen_baseline_hashes: Record<string, string>
  optional_multisymbol_status?: string
  kline_count: number
  dataset_rows: number
  config?: ShortTCNConfig
  metadata?: ShortTCNMetadata
  latest_score?: ShortTCNScorePoint
  replay_report?: ShortTCNReplayReport
  baselines?: ShortTCNBaselineReport
  controls?: ShortTCNControlsReport
  cost_stress?: ShortTCNCostStressReport
  wfo_report?: ShortTCNWFOReport
  verdict?: ShortTCNVerdict
  artifact_manifest?: ShortTCNArtifactManifest
  latest_manifest_summary?: ShortTCNArtifactManifest
  compare_report?: ShortTCNCompareReport
  diagnostics?: ShortTCNDiagnosticsReport
  diagnostics_compare?: ShortTCNDiagnosticsCompareReport
  validation?: ShortTCNValidationReport
  validation_compare?: ShortTCNValidationCompareReport
  alpha_decomposition?: ShortTCNAlphaDecompositionReport
  go_no_go?: ShortTCNResearchGoNoGoReport
  go_no_go_compare?: ShortTCNResearchGoNoGoCompareReport
  multisymbol_validation?: ShortTCNMultiSymbolValidationReport
  artifact_paths: Record<string, string>
  research_only: boolean
  production_enabled: boolean
  promote_allowed: boolean
  shadow_only: boolean
  is_deep_model: boolean
  promotion_blockers: string[]
}

export type ShortTCNModelLabRequest = {
  symbol: string
  interval: string
  min_rows?: number
}

export function getShortTCNModelLabStatus() {
  return apiFetch<ShortTCNModelLabStatus>('/api/v1/shorttcn/model-lab/status')
}

export function getShortTCNModelLabReport(interval: string, symbol = 'BTCUSDT') {
  return apiFetch<ShortTCNModelLabStatus>(`/api/v1/shorttcn/model-lab/report?interval=${encodeURIComponent(interval)}&symbol=${encodeURIComponent(symbol)}`)
}

export function getShortTCNModelLabDiagnostics(interval: string, symbol = 'BTCUSDT') {
  return apiFetch<ShortTCNModelLabStatus>(`/api/v1/shorttcn/model-lab/report?interval=${encodeURIComponent(interval)}&view=diagnostics&symbol=${encodeURIComponent(symbol)}`)
}

export function getShortTCNModelLabValidation(interval: string, symbol = 'BTCUSDT') {
  return apiFetch<ShortTCNModelLabStatus>(`/api/v1/shorttcn/model-lab/report?interval=${encodeURIComponent(interval)}&view=validation&symbol=${encodeURIComponent(symbol)}`)
}

export function getShortTCNModelLabDecomposition(interval: string, symbol = 'BTCUSDT') {
  return apiFetch<ShortTCNModelLabStatus>(`/api/v1/shorttcn/model-lab/report?interval=${encodeURIComponent(interval)}&view=decomposition&symbol=${encodeURIComponent(symbol)}`)
}

export function getShortTCNModelLabGoNoGo(interval: string, symbol = 'BTCUSDT') {
  return apiFetch<ShortTCNModelLabStatus>(`/api/v1/shorttcn/model-lab/report?interval=${encodeURIComponent(interval)}&view=go-no-go&symbol=${encodeURIComponent(symbol)}`)
}

export function trainShortTCNModel(payload: ShortTCNModelLabRequest) {
  return apiFetch<ShortTCNModelLabStatus>('/api/v1/shorttcn/model-lab/train', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function replayShortTCNModel(payload: ShortTCNModelLabRequest) {
  return apiFetch<ShortTCNModelLabStatus>('/api/v1/shorttcn/model-lab/replay', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function runShortTCNWFO(payload: ShortTCNModelLabRequest) {
  return apiFetch<ShortTCNModelLabStatus>('/api/v1/shorttcn/model-lab/wfo', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
