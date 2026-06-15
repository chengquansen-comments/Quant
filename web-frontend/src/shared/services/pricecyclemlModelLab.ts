import { apiFetch } from './http'

export type PriceCycleMLScoreLayer = {
  buy_score: number
  sell_score: number
  trend_score: number
  drawdown_risk_score: number
  confidence: number
  available: boolean
}

export type PriceCycleMLModelMetadata = {
  model_type: string
  model_family: string
  is_deep_model: boolean
  training_objective: string
  data_policy: string
  feature_schema_hash: string
  config_hash: string
  generated_at: string
  version: string
}

export type PriceCycleMLAsOfInfo = {
  fold_id?: string
  asof_train_start_time_ms: number
  asof_train_end_time_ms: number
  asof_open_time_ms: number
  asof_close_time_ms: number
  feature_end_open_time_ms: number
  decision_for_open_time_ms: number
  execution_lag_bars: number
}

export type PriceCycleMLLatestScores = {
  strategy_id: string
  symbol: string
  interval: string
  model_metadata?: PriceCycleMLModelMetadata
  as_of?: PriceCycleMLAsOfInfo
  open_time_ms: number
  close: number
  tcn_scores: PriceCycleMLScoreLayer
  patchtst_scores: PriceCycleMLScoreLayer
  runtime_state_patch: Record<string, unknown>
}

export type PriceCycleMLModelSummary = {
  family: string
  feature_count: number
  train_rows: number
  validation_rows: number
  mean_validation_mae: number
  confidence: number
}

export type PriceCycleMLModelLabStatus = {
  available: boolean
  running: boolean
  strategy_id: string
  symbol: string
  interval: string
  output_dir: string
  kline_count: number
  dataset_rows: number
  created_at?: string
  train_start_ms?: number
  train_end_ms?: number
  artifacts: Record<string, string>
  models?: Record<string, PriceCycleMLModelSummary>
  latest_scores?: PriceCycleMLLatestScores
  replay_report?: PriceCycleMLReplayReport
  research_matrix?: PriceCycleMLResearchMatrixReport
}

export type PriceCycleMLReplayMetricView = {
  final_equity: number
  roi: number
  alpha_roi: number
  max_drawdown: number
  decision_count: number
  mar?: number
  sharpe?: number
  turnover?: number
  time_in_market?: number
  trades?: number
  avg_position?: number
  rebalance_count?: number
}

export type PriceCycleMLPositionDeltaPoint = {
  date: string
  rule_position: number
  model_position: number
  position_delta: number
  close: number
}

export type PriceCycleMLPnLDeltaPoint = {
  date: string
  rule_equity: number
  model_equity: number
  pnl_delta: number
  close: number
}

export type PriceCycleMLReplayAttribution = {
  rule_avg_position: number
  model_avg_position: number
  avg_position_delta: number
  max_position_delta: number
  days_model_increased_exposure: number
  days_model_reduced_exposure: number
  turnover_delta: number
  trades_delta: number
  time_in_market_delta: number
  pnl_delta_from_increased_exposure_days: number
  pnl_delta_from_reduced_exposure_days: number
  top_10_position_delta_dates?: PriceCycleMLPositionDeltaPoint[]
  top_10_pnl_delta_dates?: PriceCycleMLPnLDeltaPoint[]
}

export type PriceCycleMLNegativeControls = {
  rule_only: PriceCycleMLReplayMetricView
  model_replay: PriceCycleMLReplayMetricView
  shuffled_score_replay: PriceCycleMLReplayMetricView
  lagged_score_replay: PriceCycleMLReplayMetricView
  neutral_score_replay: PriceCycleMLReplayMetricView
  schedule_matched_shuffled_replay?: PriceCycleMLReplayMetricView
  schedule_matched_lagged_replay?: PriceCycleMLReplayMetricView
  schedule_matched_neutral_replay?: PriceCycleMLReplayMetricView
  schedule_match_method?: string
  seed: number
  lag_bars: number
  passed: boolean
}

export type PriceCycleMLControlComparison = {
  roi_delta: number
  mar_delta: number
  max_dd_delta: number
  turnover_delta: number
  avg_position_delta: number
  verdict: string
}

export type PriceCycleMLNegativeControlDiagnosis = {
  status: string
  failed_controls?: string[]
  model_vs_shuffled: PriceCycleMLControlComparison
  model_vs_lagged: PriceCycleMLControlComparison
  model_vs_neutral: PriceCycleMLControlComparison
  model_vs_schedule_matched_shuffled?: PriceCycleMLControlComparison
  model_vs_schedule_matched_lagged?: PriceCycleMLControlComparison
  model_vs_schedule_matched_neutral?: PriceCycleMLControlComparison
  failure_reason?: string[]
}

export type PriceCycleMLExposureMatchedMetric = PriceCycleMLReplayMetricView & {
  match_method?: string
  exposure_match_error: number
  avg_position_error?: number
  time_in_market_error?: number
  turnover_error?: number
  rebalance_count_error?: number
  total_match_error?: number
  threshold_passed?: boolean
  match_failed_reason?: string
  control_excluded_from_strong_evidence?: boolean
}

export type PriceCycleMLExposureMatchedControls = {
  shuffled: PriceCycleMLExposureMatchedMetric
  lagged: PriceCycleMLExposureMatchedMetric
  neutral: PriceCycleMLExposureMatchedMetric
  match_method?: string
  passed: boolean
  weak_alpha: boolean
  stronger_evidence: boolean
  failure_reason?: string[]
}

export type PriceCycleMLMultiSeedMetricSummary = {
  p25: number
  median: number
  p75: number
  p90: number
}

export type PriceCycleMLMultiSeedShuffledRun = {
  seed: number
  roi: number
  mar: number
  max_drawdown: number
  turnover: number
  avg_position: number
  time_in_market: number
}

export type PriceCycleMLMultiSeedShuffledTest = {
  seed_count: number
  seed_start: number
  runs: PriceCycleMLMultiSeedShuffledRun[]
  roi: PriceCycleMLMultiSeedMetricSummary
  mar: PriceCycleMLMultiSeedMetricSummary
  max_drawdown: PriceCycleMLMultiSeedMetricSummary
  model_roi: number
  model_mar: number
  model_max_drawdown: number
  model_roi_percentile: number
  model_mar_percentile: number
  model_max_drawdown_percentile: number
  roi_p_value: number
  mar_p_value: number
  max_drawdown_p_value: number
  verdict: string
}

export type PriceCycleMLExposureMatchThresholdAudit = {
  config: {
    max_avg_position_error: number
    max_time_in_market_error: number
    max_turnover_error: number
    max_rebalance_count_error?: number
    max_total_match_error: number
  }
  shuffled: PriceCycleMLExposureMatchedMetric
  lagged: PriceCycleMLExposureMatchedMetric
  neutral: PriceCycleMLExposureMatchedMetric
  match_method?: string
  all_controls_threshold_passed: boolean
  failed_controls?: string[]
  verdict: string
}

export type PriceCycleMLWalkForwardFold = {
  fold_id: string
  mode: string
  train_start: string
  train_end: string
  test_start: string
  test_end: string
  train_samples: number
  test_samples: number
  rule_roi: number
  model_roi: number
  roi_delta: number
  rule_max_dd: number
  model_max_dd: number
  max_dd_delta: number
  rule_mar: number
  model_mar: number
  mar_delta: number
  turnover_delta: number
  model_beats_rule_roi: boolean
  model_beats_rule_mar: boolean
  model_not_worse_dd: boolean
}

export type PriceCycleMLWFOCandidateFold = {
  fold_id: string
  test_start: string
  test_end: string
  roi: number
  mar: number
  max_drawdown: number
  turnover: number
  avg_position: number
  time_in_market: number
  roi_delta: number
  mar_delta: number
  dd_delta: number
  turnover_delta: number
  beats_rule: boolean
  beats_all_controls: boolean
}

export type PriceCycleMLWFOCandidate = {
  name: string
  mean_roi_delta: number
  median_roi_delta: number
  positive_roi_delta_folds: number
  positive_roi_delta_fold_ratio: number
  mean_mar_delta: number
  positive_mar_delta_folds: number
  positive_mar_delta_fold_ratio: number
  mean_dd_delta: number
  folds_with_worse_dd: number
  worst_fold_roi_delta: number
  worst_fold_dd_delta: number
  mean_turnover_delta: number
  folds_beating_rule: number
  folds_beating_all_controls: number
  verdict: string
  folds?: PriceCycleMLWFOCandidateFold[]
}

export type PriceCycleMLWFOLeaderboard = {
  source_of_truth: string
  single_replay_smoke_only: boolean
  selected_candidate: string
  control_schedule_match_method?: string
  candidates: PriceCycleMLWFOCandidate[]
  fold_count: number
  required_folds: number
  required_rule_beat_ratio: number
  required_controls_beat_ratio: number
  required_positive_mar_ratio: number
  max_allowed_dd_worsening_ratio: number
  max_allowed_turnover_delta: number
}

export type PriceCycleMLWFODecisionAttributionFold = {
  fold_id: string
  test_start: string
  test_end: string
  candidate_name: string
  avg_position_delta: number
  max_position_delta: number
  days_increased_exposure: number
  days_reduced_exposure: number
  missed_rally_days: number
  risk_trim_days: number
  turnover_events: number
  turnover_delta: number
  pnl_delta_from_increased_exposure_days: number
  pnl_delta_from_reduced_exposure_days: number
  roi_delta: number
  mar_delta: number
  dd_delta: number
  top_position_delta_dates?: PriceCycleMLPositionDeltaPoint[]
}

export type PriceCycleMLWFODecisionAttribution = {
  candidate_name: string
  folds: PriceCycleMLWFODecisionAttributionFold[]
  avg_position_delta: number
  max_position_delta: number
  days_increased_exposure: number
  days_reduced_exposure: number
  missed_rally_days: number
  risk_trim_days: number
  turnover_events: number
  turnover_delta: number
  pnl_delta_from_increased_exposure_days: number
  pnl_delta_from_reduced_exposure_days: number
  mean_roi_delta: number
  mean_mar_delta: number
  mean_dd_delta: number
  worst_fold?: string
  best_fold?: string
}

export type PriceCycleMLFoldFailureResult = {
  fold_id: string
  test_start: string
  test_end: string
  market_regime_hint: string
  regime_hint?: string
  trend_return?: number
  max_drawdown?: number
  realized_vol?: number
  rule_roi: number
  model_roi: number
  residual_roi?: number
  roi_delta: number
  rule_mar: number
  model_mar: number
  mar_delta: number
  rule_max_dd: number
  model_max_dd: number
  max_dd_delta: number
  shuffled_roi: number
  lagged_roi: number
  neutral_roi: number
  model_beats_rule: boolean
  model_beats_shuffled: boolean
  model_beats_lagged: boolean
  model_beats_neutral: boolean
  model_beats_all_controls: boolean
  model_reduces_dd: boolean
  model_improves_mar: boolean
  model_failure_reason?: string[]
  residual_failure_reason?: string[]
  failure_reason?: string[]
}

export type PriceCycleMLFoldFailureDiagnosis = {
  folds: PriceCycleMLFoldFailureResult[]
  folds_model_beats_rule: number
  folds_model_beats_all_controls: number
  folds_model_reduces_dd: number
  folds_model_improves_mar: number
  folds_residual_beats_rule?: number
  folds_residual_beats_all_controls?: number
  model_success_by_regime?: Record<string, number>
  residual_success_by_regime?: Record<string, number>
  worst_regime?: string
  best_regime?: string
  worst_failure_fold?: string
  best_success_fold?: string
}

export type PriceCycleMLWalkForwardReplay = {
  mode: string
  folds: PriceCycleMLWalkForwardFold[]
  wfo_leaderboard?: PriceCycleMLWFOLeaderboard
  label_purge_audit?: PriceCycleMLLabelPurgeAudit
  fold_failure_diagnosis?: PriceCycleMLFoldFailureDiagnosis
  decision_attribution?: PriceCycleMLWFODecisionAttribution[]
  mean_roi_delta: number
  median_roi_delta: number
  positive_roi_delta_folds: number
  positive_roi_delta_fold_ratio: number
  mean_mar_delta: number
  positive_mar_delta_folds: number
  positive_mar_delta_fold_ratio: number
  mean_max_dd_delta: number
  folds_with_worse_dd: number
  worst_fold_roi_delta: number
  worst_fold_dd_delta: number
  aggregate_verdict: string
}

export type PriceCycleMLLabelPurgeFold = {
  fold_id: string
  max_label_horizon_days: number
  train_raw_start: string
  train_raw_end: string
  train_effective_start: string
  train_effective_end: string
  test_start: string
  test_end: string
  purged_train_tail_days: number
  train_samples_before_purge: number
  train_samples_after_purge: number
  label_purge_passed: boolean
}

export type PriceCycleMLLabelPurgeAudit = {
  passed: boolean
  max_label_horizon_days: number
  folds: PriceCycleMLLabelPurgeFold[]
  failed_folds?: string[]
}

export type PriceCycleMLModelWeightAblationRun = {
  name: string
  rule_weight: number
  tcn_weight: number
  patch_weight: number
  roi: number
  max_drawdown: number
  mar: number
  sharpe: number
  turnover: number
  time_in_market: number
  avg_position: number
  positive_roi_delta_folds: number
  positive_mar_delta_folds: number
  verdict: string
}

export type PriceCycleMLModelWeightAblation = {
  runs: PriceCycleMLModelWeightAblationRun[]
  best_by_mar: string
  best_by_drawdown: string
  best_stable_run: string
  verdict: string
}

export type PriceCycleMLConfidenceBin = {
  range: string
  bin_count?: number
  sample_count: number
  avg_confidence: number
  avg_calibrated_confidence?: number
  avg_position_delta: number
  realized_roi_delta: number
  realized_mar_delta: number
  win_rate_vs_rule: number
  avg_next_30d_return: number
  avg_next_90d_return: number
  avg_drawdown_next_90d: number
}

export type PriceCycleMLConfidenceBinAnalysis = {
  bins: PriceCycleMLConfidenceBin[]
  verdict: string
}

export type PriceCycleMLActionPolicyBinAttribution = {
  bin: string
  sample_count: number
  avg_edge: number
  avg_confidence: number
  avg_position_delta: number
  realized_roi_delta: number
  win_rate_vs_rule: number
  avg_next_90d_return: number
  avg_forward_dd_90d: number
}

export type PriceCycleMLActionPolicyWalkForward = {
  fold_count: number
  mean_roi_delta: number
  median_roi_delta: number
  positive_roi_delta_fold_ratio: number
  mean_mar_delta: number
  positive_mar_delta_fold_ratio: number
  mean_dd_delta: number
  worst_fold?: string
  worst_fold_roi_delta: number
  worst_fold_dd_delta: number
  folds_beating_rule: number
  folds_beating_all_controls: number
  folds_beating_all_controls_ratio: number
  verdict: string
  folds?: PriceCycleMLWFOCandidateFold[]
}

export type PriceCycleMLActionPolicyRun = {
  name: string
  description: string
  status: string
  replay: PriceCycleMLReplayMetricView
  roi_delta: number
  mar_delta: number
  max_dd_delta: number
  turnover_delta: number
  avg_position_delta: number
  negative_controls_passed: boolean
  controls_beaten: number
  controls_total: number
  active_sample_count: number
  active_coverage: number
  min_active_bin_samples: number
  smallest_active_bin_samples: number
  sample_gate_passed: boolean
  primary_failure?: string
  failure_reason?: string[]
  walk_forward?: PriceCycleMLActionPolicyWalkForward
  bin_attribution?: PriceCycleMLActionPolicyBinAttribution[]
}

export type PriceCycleMLActionPolicyMatrix = {
  default_policy: string
  best_policy: string
  verdict: string
  runs: PriceCycleMLActionPolicyRun[]
  notes?: string[]
}

export type PriceCycleMLRuleAlphaDelta = {
  roi_delta: number
  mar_delta: number
  max_dd_delta: number
  turnover_delta: number
  avg_position_delta: number
  alpha_roi_delta: number
}

export type PriceCycleMLRuleAlphaFold = {
  fold_id: string
  test_start: string
  test_end: string
  baseline_roi: number
  candidate_roi: number
  roi_delta: number
  baseline_mar: number
  candidate_mar: number
  mar_delta: number
  baseline_max_dd: number
  candidate_max_dd: number
  max_dd_delta: number
  baseline_turnover: number
  candidate_turnover: number
  turnover_delta: number
  baseline_avg_position: number
  candidate_avg_position: number
  avg_position_delta: number
  beats_baseline: boolean
}

export type PriceCycleMLRuleAlphaWalkForward = {
  fold_count: number
  mean_roi_delta: number
  median_roi_delta: number
  positive_roi_delta_folds: number
  positive_roi_delta_fold_ratio: number
  mean_mar_delta: number
  positive_mar_delta_folds: number
  positive_mar_delta_fold_ratio: number
  mean_dd_delta: number
  worst_fold_roi_delta: number
  worst_fold_dd_delta: number
  folds_beating_baseline: number
  folds_beating_baseline_ratio: number
  max_allowed_dd_worsening_ratio: number
  required_positive_fold_ratio: number
  required_baseline_beat_ratio: number
  verdict: string
  folds?: PriceCycleMLRuleAlphaFold[]
}

export type PriceCycleMLRuleAlphaRun = {
  name: string
  strategy_id: string
  family: string
  status: string
  replay: PriceCycleMLReplayMetricView
  delta_vs_baseline: PriceCycleMLRuleAlphaDelta
  failure_reason?: string[]
  walk_forward?: PriceCycleMLRuleAlphaWalkForward
}

export type PriceCycleMLRuleAlphaMatrix = {
  baseline_strategy_id: string
  best_candidate: string
  verdict: string
  mode: string
  execution_mode: string
  data_policy: string
  no_lookahead_passed: boolean
  runs: PriceCycleMLRuleAlphaRun[]
  notes?: string[]
}

export type PriceCycleMLPromoteReview = {
  promote_status: string
  reason: string
  source_of_decision?: string
  single_replay_ignored_for_promote?: boolean
  selected_candidate?: string
  failed_gates?: string[]
  min_folds: number
  actual_folds: number
  positive_roi_delta_fold_ratio: number
  positive_mar_delta_fold_ratio: number
  worst_fold_roi_delta: number
  worst_fold_dd_delta: number
  mean_roi_delta: number
  mean_mar_delta: number
  mean_max_dd_delta: number
  turnover_delta: number
  negative_control_failure_reason?: string[]
  exposure_matched_controls_passed?: boolean
  label_purge_passed?: boolean
  best_weight_ablation_run?: string
  confidence_bin_verdict?: string
  multi_seed_shuffled_verdict?: string
  model_roi_percentile_vs_shuffled?: number
  model_mar_percentile_vs_shuffled?: number
  exposure_match_threshold_passed?: boolean
  folds_model_beats_all_controls?: number
  residual_override_verdict?: string
  calibrated_confidence_verdict?: string
  negative_control_passed: boolean
  no_lookahead_passed: boolean
  feature_audit_passed: boolean
  model_metadata: PriceCycleMLModelMetadata
}

export type PriceCycleMLResidualOverrideRun = {
  name: string
  surrogate_mode: string
  residual_clip_min: number
  residual_clip_max: number
  roi: number
  max_drawdown: number
  mar: number
  turnover: number
  avg_position: number
  replay_roi_delta: number
  replay_mar_delta: number
  walk_forward_mean_roi_delta: number
  walk_forward_mean_mar_delta: number
  folds_beating_controls: number
  promote_status: string
}

export type PriceCycleMLResidualOverrideExperiment = {
  default_run: string
  runs: PriceCycleMLResidualOverrideRun[]
  residual_override_mean_roi_delta?: number
  residual_override_mean_mar_delta?: number
  residual_override_folds_beating_rule?: number
  residual_override_folds_beating_controls?: number
  residual_override_worst_fold?: string
  residual_override_verdict?: string
  verdict: string
  notes?: string[]
}

export type PriceCycleMLReplayReport = {
  schema_version: number
  strategy_id: string
  symbol: string
  interval: string
  created_at: string
  generated_at?: string
  replay_mode?: string
  model_metadata?: PriceCycleMLModelMetadata
  execution_mode?: string
  data_policy?: string
  normalization_policy?: string
  eval_start_ms: number
  score_point_count: number
  rule_only: PriceCycleMLReplayMetricView
  model_replay: PriceCycleMLReplayMetricView
  roi_delta: number
  alpha_roi_delta: number
  drawdown_delta: number
  decision_delta: number
  attribution?: PriceCycleMLReplayAttribution
  negative_controls?: PriceCycleMLNegativeControls
  negative_control_diagnosis?: PriceCycleMLNegativeControlDiagnosis
  multi_seed_shuffled_test?: PriceCycleMLMultiSeedShuffledTest
  exposure_matched_controls?: PriceCycleMLExposureMatchedControls
  exposure_match_threshold_audit?: PriceCycleMLExposureMatchThresholdAudit
  walk_forward?: PriceCycleMLWalkForwardReplay
  label_purge_audit?: PriceCycleMLLabelPurgeAudit
  model_weight_ablation?: PriceCycleMLModelWeightAblation
  residual_override_experiment?: PriceCycleMLResidualOverrideExperiment
  confidence_bin_analysis?: PriceCycleMLConfidenceBinAnalysis
  rule_alpha_matrix?: PriceCycleMLRuleAlphaMatrix
  action_policy_matrix?: PriceCycleMLActionPolicyMatrix
  promote_review?: PriceCycleMLPromoteReview
  no_lookahead_passed?: boolean
  feature_audit_passed?: boolean
}

export type PriceCycleMLResearchRegimeBreakdown = {
  year: number
  regime_hint: string
  start: string
  end: string
  sample_days: number
  rule_roi: number
  model_roi: number
  roi_delta: number
  avg_position_delta: number
  turnover_delta: number
}

export type PriceCycleMLResearchWalkForwardSummary = {
  fold_count: number
  mean_roi_delta: number
  median_roi_delta: number
  positive_roi_delta_fold_ratio: number
  mean_mar_delta: number
  positive_mar_delta_fold_ratio: number
  mean_max_dd_delta: number
  worst_fold?: string
  worst_fold_roi_delta: number
  aggregate_verdict: string
  folds?: PriceCycleMLWalkForwardFold[]
}

export type PriceCycleMLResearchControlAttribution = {
  status: string
  primary_failure?: string
  failure_reason?: string[]
  failed_controls?: string[]
  controls_beaten: number
  controls_total: number
  raw_controls_beaten: number
  raw_controls_total: number
  schedule_controls_beaten: number
  schedule_controls_total: number
  model_vs_shuffled: PriceCycleMLControlComparison
  model_vs_lagged: PriceCycleMLControlComparison
  model_vs_neutral: PriceCycleMLControlComparison
  model_vs_schedule_matched_shuffled?: PriceCycleMLControlComparison
  model_vs_schedule_matched_lagged?: PriceCycleMLControlComparison
  model_vs_schedule_matched_neutral?: PriceCycleMLControlComparison
  model_avg_position_delta_vs_rule: number
  model_time_in_market_delta_vs_rule: number
  model_turnover_delta_vs_rule: number
  exposure_explains_replay: boolean
  schedule_explains_replay: boolean
  temporal_order_required: boolean
}

export type PriceCycleMLResearchScoreUtilityBin = {
  name: string
  samples: number
  avg_edge: number
  avg_risk_score: number
  avg_confidence: number
  avg_pred_residual: number
  avg_next_30d_return: number
  avg_next_90d_return: number
  avg_forward_dd_90d: number
}

export type PriceCycleMLResearchScoreUtility = {
  status: string
  validation_mode: string
  primary_signal?: string
  sample_count: number
  edge_return_30_rank_corr: number
  edge_return_90_rank_corr: number
  risk_drawdown_90_rank_corr: number
  top_vs_bottom_90_return_spread: number
  top_vs_bottom_dd90_spread: number
  monotonic_edge_bins: boolean
  monotonic_risk_bins: boolean
  gate_recommendation: string
  failure_reason?: string[]
  bins?: PriceCycleMLResearchScoreUtilityBin[]
}

export type PriceCycleMLResearchMatrixRun = {
  name: string
  label_mode: string
  feature_set: string
  model_type: string
  model_family: string
  is_deep_model: boolean
  included_tcn_features: number
  included_patch_features: number
  total_tcn_features: number
  total_patch_features: number
  train_rows: number
  validation_rows: number
  tcn_validation_mae: number
  patchtst_validation_mae: number
  eval_start_ms: number
  rule_only: PriceCycleMLReplayMetricView
  model_replay: PriceCycleMLReplayMetricView
  roi_delta: number
  mar_delta: number
  max_dd_delta: number
  turnover_delta: number
  negative_controls_passed: boolean
  negative_control_failed?: string[]
  control_attribution?: PriceCycleMLResearchControlAttribution
  score_utility: PriceCycleMLResearchScoreUtility
  walk_forward: PriceCycleMLResearchWalkForwardSummary
  regime_breakdowns?: PriceCycleMLResearchRegimeBreakdown[]
  is_candidate?: boolean
  no_lookahead_passed: boolean
  feature_audit_passed: boolean
  verdict: string
}

export type PriceCycleMLResearchCandidateReview = {
  candidate_run: string
  candidate_status: string
  label_mode: string
  feature_set: string
  wfo_mean_roi_delta: number
  wfo_mean_mar_delta: number
  negative_controls_passed: boolean
  no_lookahead_passed: boolean
  feature_audit_passed: boolean
  score_utility_status?: string
  score_utility_primary_signal?: string
  score_utility_gate_recommendation?: string
  primary_failure?: string
  next_action: string
  reason?: string[]
}

export type PriceCycleMLResearchMatrixSummary = {
  best_run: string
  worst_run: string
  best_feature_set: string
  verdict: string
  candidate_review?: PriceCycleMLResearchCandidateReview
  notes?: string[]
}

export type PriceCycleMLResearchMatrixReport = {
  schema_version: number
  strategy_id: string
  symbol: string
  interval: string
  created_at: string
  generated_at?: string
  model_metadata?: PriceCycleMLModelMetadata
  data_policy: string
  execution_mode: string
  normalization_policy: string
  replay_mode: string
  baseline_run: string
  summary: PriceCycleMLResearchMatrixSummary
  runs: PriceCycleMLResearchMatrixRun[]
  notes?: string[]
}

export type PriceCycleMLTrainRequest = {
  symbol: string
  interval: string
  min_rows: number
  epochs: number
  warmup_bars?: number
  short_bars?: number
  medium_bars?: number
  long_bars?: number
  label_mode?: string
  train_ratio?: number
  learning_rate?: number
  l2?: number
}

export function getPriceCycleMLModelLabStatus() {
  return apiFetch<PriceCycleMLModelLabStatus>('/api/v1/pricecycleml/model-lab')
}

export function trainPriceCycleMLModel(payload: PriceCycleMLTrainRequest) {
  return apiFetch<PriceCycleMLModelLabStatus>('/api/v1/pricecycleml/model-lab/train', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
