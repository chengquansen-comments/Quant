# HKIPO Return Model Evaluation

## Executive Summary

- mode: ordinary
- sample_count: 172
- leakage_guard_pass: false
- return_production_activation_ready: false
- selected_production_model_kind: market_regime_alpha_production
- champion_param_activation_ready: false
- promotion_candidate: false
- promotion_reason: leakage_guard_fail;loss_ipo_avoidance_rate_below_current

## CodeGraph Impact Check

- production_entry: Step -> scoreCandidate -> expectedReturn
- return_callers: PredictReturnFromCandidateFeatures, scoreCandidateWithCashReserve, scoreCandidateAtApplicationAmount
- impact_scope: hkipo model scoring, ladder evaluation, optimizer ranking, API/frontend read returned fields
- untouched: Allocation Model, residual_surface_production, frontend, trading, optimizer main logic

## 当前涨幅预测入口

- return_prediction_entrypoint: Step -> scoreCandidate -> expectedReturn
- return_prediction_source: market_regime_alpha_production
- return_prediction_features: market_regime_prior_v2, recent_ipo_avg_return, recent_ipo_momentum, recent_ipo_break_rate, public_subscription_multiple, margin_subscription_multiple, offer_size_hkd, sponsor_history_alpha, a_share_listed, h_a_premium_pct
- return_prediction_leakage_risk: live_features_only_market_regime_prior_v2_with_ridge_or_heuristic_fallback
- return_prediction_live_safe: true

## Market Bucket Walk-forward Safety

- market_bucket_features: recent_ipo_return_env, public_demand_bucket_rolling_quantile, margin_demand_bucket_rolling_quantile, offer_size_bucket, ipo_market_phase, allocation_mechanism, is_specialist_18c
- bucket_definition: recent_ipo_return_env=hot/neutral/cold based on recent_ipo_avg_return, recent_ipo_momentum, recent_ipo_break_rate
- bucket_definition: public_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback
- bucket_definition: margin_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback
- bucket_definition: offer_size_bucket=small(<500m)/medium(500m-5b)/large(>=5b HKD)
- bucket_definition: ipo_market_phase=hot/neutral/cold market state plus recent top-tail and break-rate context
- bucket_definition: allocation_mechanism=mechanism_a/mechanism_b/specialist_18c/unknown from pre-listing metadata only
- bucket_fallback_rule: exact_bucket
- bucket_fallback_rule: market_regime_demand_size
- bucket_fallback_rule: market_regime_demand
- bucket_fallback_rule: demand_only
- bucket_fallback_rule: global_historical_median
- bucket_fallback_rule: heuristic_rule_baseline
- leakage_guard: history-only bucket stats; stock_code excluded from training; same-batch features built at decision batch; walk-forward uses earlier listing_date batches only

## Baseline Comparison

| model | mae | rmse | direction | positive_precision | negative_precision | tail_loss_capture | ev_rank_corr | top_k_ev_hit_rate | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| current_production_return_model | 0.4916 | 0.7108 | 0.6919 | 0.8134 | 0.2632 | 0.2222 | 0.1556 | 0.5000 | 0.2857 |
| heuristic_rule_baseline | 0.4910 | 0.8061 | 0.7907 | 0.7988 | 0.3333 | 0.0000 | 0.1919 | 0.5135 | 0.0286 |
| market_bucket_baseline | 0.4286 | 0.6513 | 0.7151 | 0.8333 | 0.3250 | 0.3889 | 0.2324 | 0.6351 | 0.3714 |
| market_regime_prior_v2 | 0.4286 | 0.6513 | 0.7151 | 0.8333 | 0.3250 | 0.3889 | 0.2324 | 0.6351 | 0.3714 |
| alpha_overlay_challenger | 0.4256 | 0.6475 | 0.7093 | 0.8175 | 0.2857 | 0.2222 | 0.3595 | 0.5811 | 0.2857 |
| batch_rank_challenger | 0.4286 | 0.6513 | 0.7151 | 0.8333 | 0.3250 | 0.3889 | 0.2324 | 0.6351 | 0.3714 |
| break_tail_guard_challenger | 0.4368 | 0.6559 | 0.7151 | 0.8333 | 0.3250 | 0.3889 | 0.2189 | 0.6351 | 0.3714 |
| market_regime_alpha_rank_tail_challenger | 0.4286 | 0.6513 | 0.7151 | 0.8333 | 0.3250 | 0.3889 | 0.2324 | 0.6351 | 0.3714 |
| return_residual_challenger | 0.4617 | 0.7565 | 0.7965 | 0.8000 | 0.5000 | 0.0000 | 0.1934 | 0.5135 | 0.0286 |
| market_bucket_challenger | 0.4101 | 0.6379 | 0.7442 | 0.8000 | 0.2353 | 0.0000 | 0.2668 | 0.6351 | 0.1143 |

## Alpha Search Summary

- alpha_search_summary: alpha_overlay_pass=false;batch_rank_pass=false;break_tail_pass=false;combo_pass=false
- alpha_overlay: fail:leakage_guard_fail;top_k_below_prior;loss_avoidance_below_prior
- batch_rank: fail:leakage_guard_fail;same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct
- break_tail: fail:leakage_guard_fail;loss_avoidance_not_improved
- combo: fail:leakage_guard_fail;combo_no_core_business_metric_lift_vs_prior

## Walk-forward Metrics

- walk-forward mode is the promotion source of truth; ordinary mode is diagnostic only.
- prior_top_k_ev_hit_rate: 0.6351
- combo_top_k_ev_hit_rate: 0.6351
- prior_ev_rank_correlation: 0.2324
- combo_ev_rank_correlation: 0.2324


## Market Bucket Challenger

- model: walk-forward-safe hierarchical market bucket center
- robust_center: median + trimmed mean blend by demand/market state
- challenger_vs_current_improvement_pct: 16.60%
- challenger_vs_baseline_improvement_pct: 4.33%
- challenger_active_count: 162
- challenger_fallback_count: 10
- challenger_fallback[heuristic_rule_baseline]: 10

## Market Regime Prior V2

- model: rolling quantile demand buckets + robust center + diagnostics fallback
- guard_pass_vs_market_bucket_baseline: false
- guard_reason: leakage_guard_fail
- active_count: 172
- fallback_count: 0

## Alpha Overlay Challenger

- model: market_regime_prior_v2 + clipped weighted peer alpha
- active_count: 172
- fallback_count: 0
- avg_peer_count: 169.64
- avg_shrink: 1.0000
- clip_count: 0
- guard: fail:leakage_guard_fail;top_k_below_prior;loss_avoidance_below_prior

## Batch Rank Challenger

- model: same-batch EV rank adjustment only; return point forecast remains prior based
- active_count: 104
- fallback_count: 68
- pairwise_accuracy: 0.6435
- same_batch_best_pick_rate: 0.6216
- same_batch_loss_avoidance: 0.8243
- guard: fail:leakage_guard_fail;same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct

## Break / Tail Guard

- model: historical bucket break risk and top-tail adjustment, clipped to small return moves
- break_risk_active_count: 165
- fallback_count: 7
- break_risk_score_avg: 0.2237
- tail_upside_score_avg: 0.8940
- break_recall: 0.3714
- top_decile_capture: 0.0000
- guard: fail:leakage_guard_fail;loss_avoidance_not_improved

## Combined Challenger

- enabled_modules: market_regime_prior_v2
- disabled_modules: alpha_overlay, batch_rank, break_tail
- combo_promotion_candidate: false
- combo_promotion_reason: leakage_guard_fail;combo_no_core_business_metric_lift_vs_prior
- recommended_next_action: block_return_production_change

## Selected Production Return Model

- selected_production_return_model: market_regime_prior_v2_production
- selected_production_model_kind: market_regime_alpha_production
- selected_production_rank_model: 
- selected_production_guard_model: 
- selected_production_enabled_modules: market_regime_prior_v2_production
- selected_production_disabled_modules: alpha_overlay, batch_rank, break_tail
- return_production_activation_ready: false
- return_production_model_kind: market_regime_alpha_production
- return_production_activation_reason: production_guard_failed
- champion_param_model_kind: market_regime_alpha_production
- champion_param_activation_ready: false
- champion_param_version: HKIPO_RETURN_MODEL_20_DECISION_ALPHA
- champion_param_fallback_chain: market_regime_alpha_production -> market_regime_prior_v2 -> ridge_v1_affine_calibrated -> heuristic_rule_baseline
- champion_param_promotion_guard_pass: false
- champion_param_output_path: data/hkipo/return_model_champion_param_pack.json
- production_guard_pass: false
- production_guard_reason: leakage_guard_fail

## Production Guard

- production_guard_pass: false
- production_guard_reason: leakage_guard_fail
- vs_current_top_k_delta: 0.1351
- vs_current_ev_rank_delta: 0.0768
- vs_current_loss_avoidance_delta: 0.0857
- vs_prior_top_k_delta: 0.0000
- vs_prior_ev_rank_delta: 0.0000
- vs_prior_loss_avoidance_delta: 0.0000

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.1556
- residual_ev_rank_correlation: 0.1934
- market_bucket_baseline_ev_rank_correlation: 0.2324
- market_regime_prior_v2_ev_rank_correlation: 0.2324
- market_bucket_challenger_ev_rank_correlation: 0.2668
- market_bucket_top_k_lift: 27.03%
- market_bucket_loss_avoidance_lift: -60.00%

## Segment Stability

- segment diagnostics are represented by bucket-level fallback and guard distributions in this v0.4 framework.
- no stock_code or IPO-name special cases are used.

## Promotion Decision

- market_bucket_promotion_candidate: false
- market_bucket_promotion_reason: leakage_guard_fail;loss_ipo_avoidance_rate_below_current
- combo_promotion_candidate: false
- combo_promotion_reason: leakage_guard_fail;combo_no_core_business_metric_lift_vs_prior
- production_guard_pass: false
- production_guard_reason: leakage_guard_fail

## Risks and Disabled Modules

- disabled_modules: alpha_overlay, batch_rank, break_tail
- disabled modules remain available for diagnostics but are not counted in guarded combo metrics.
- top_bucket_samples:
  - hot:extreme:low:medium:unknown:unknown sample_count=33 median=0.9173 trimmed_mean=0.8896
  - hot:high:low:medium:unknown:unknown sample_count=24 median=0.8543 trimmed_mean=0.7363
  - hot:low:low:medium:unknown:unknown sample_count=24 median=0.0000 trimmed_mean=-0.0449
  - hot:mid:low:large:unknown:unknown sample_count=17 median=0.1482 trimmed_mean=0.1996
  - hot:mid:low:medium:unknown:unknown sample_count=13 median=0.0007 trimmed_mean=0.0401
