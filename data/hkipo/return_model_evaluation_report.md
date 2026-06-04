# HKIPO Return Model Evaluation

## Executive Summary

- mode: walk_forward
- sample_count: 167
- leakage_guard_pass: true
- return_production_activation_ready: false
- selected_production_model_kind: market_regime_alpha_production
- champion_param_activation_ready: false
- promotion_candidate: false
- promotion_reason: loss_ipo_avoidance_rate_below_current;market_bucket_challenger_not_better_than_baseline

## CodeGraph Impact Check

- production_entry: Step -> scoreCandidate -> expectedReturn
- return_callers: PredictReturnFromCandidateFeatures, scoreCandidateWithCashReserve, scoreCandidateAtApplicationAmount
- impact_scope: hkipo model scoring, ladder evaluation, optimizer ranking, API/frontend read returned fields
- untouched: Allocation Model, residual_surface_production, frontend, trading, optimizer main logic

## 当前涨幅预测入口

- return_prediction_entrypoint: Step -> scoreCandidate -> expectedReturn
- return_prediction_source: market_regime_alpha_production
- return_prediction_features: market_regime_prior_v2, recent_ipo_avg_return, recent_ipo_momentum, recent_ipo_break_rate, public_subscription_multiple, margin_subscription_multiple, offer_size_hkd, sponsor_history_alpha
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
| current_production_return_model | 0.5504 | 0.8037 | 0.6587 | 0.8016 | 0.2195 | 0.3529 | 0.2204 | 0.5571 | 0.2647 |
| heuristic_rule_baseline | 0.5039 | 0.8226 | 0.7904 | 0.7952 | 0.0000 | 0.0000 | 0.1457 | 0.5714 | 0.0000 |
| market_bucket_baseline | 0.4475 | 0.6757 | 0.7246 | 0.8129 | 0.2857 | 0.2941 | 0.3514 | 0.6000 | 0.2647 |
| market_regime_prior_v2 | 0.4473 | 0.6756 | 0.7246 | 0.8129 | 0.2857 | 0.2941 | 0.3514 | 0.6000 | 0.2647 |
| alpha_overlay_challenger | 0.4451 | 0.6713 | 0.7126 | 0.7972 | 0.2083 | 0.2353 | 0.3629 | 0.6000 | 0.1765 |
| batch_rank_challenger | 0.4473 | 0.6756 | 0.7246 | 0.8129 | 0.2857 | 0.2941 | 0.3571 | 0.6000 | 0.2647 |
| break_tail_guard_challenger | 0.4518 | 0.6796 | 0.7485 | 0.8273 | 0.3571 | 0.3529 | 0.3571 | 0.6000 | 0.3235 |
| market_regime_alpha_rank_tail_challenger | 0.4518 | 0.6796 | 0.7485 | 0.8273 | 0.3571 | 0.3529 | 0.3571 | 0.6000 | 0.3235 |
| return_residual_challenger | 0.4904 | 0.7996 | 0.7904 | 0.7952 | 0.0000 | 0.0000 | 0.1498 | 0.5571 | 0.0000 |
| market_bucket_challenger | 0.4502 | 0.7003 | 0.7784 | 0.8200 | 0.4118 | 0.2941 | 0.3180 | 0.6143 | 0.2059 |

## Alpha Search Summary

- alpha_search_summary: alpha_overlay_pass=false;batch_rank_pass=false;break_tail_pass=true;combo_pass=false
- alpha_overlay: fail:loss_avoidance_below_prior
- batch_rank: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct
- break_tail: pass:break_tail_guard_pass
- combo: fail:combo_net_profit_error_worse_than_prior

## Walk-forward Metrics

- walk-forward mode is the promotion source of truth; ordinary mode is diagnostic only.
- prior_top_k_ev_hit_rate: 0.6000
- combo_top_k_ev_hit_rate: 0.6000
- prior_ev_rank_correlation: 0.3514
- combo_ev_rank_correlation: 0.3571


## Market Bucket Challenger

- model: walk-forward-safe hierarchical market bucket center
- robust_center: median + trimmed mean blend by demand/market state
- challenger_vs_current_improvement_pct: 18.19%
- challenger_vs_baseline_improvement_pct: -0.61%
- challenger_active_count: 126
- challenger_fallback_count: 41
- challenger_fallback[heuristic_rule_baseline]: 41

## Market Regime Prior V2

- model: rolling quantile demand buckets + robust center + diagnostics fallback
- guard_pass_vs_market_bucket_baseline: true
- guard_reason: prior_v2_guard_pass top_k_delta=0.0000 ev_rank_delta=0.0000 loss_avoid_delta=0.0000
- active_count: 166
- fallback_count: 1
- prior_v2_fallback[heuristic_rule_baseline]: 1

## Alpha Overlay Challenger

- model: market_regime_prior_v2 + clipped weighted peer alpha
- active_count: 146
- fallback_count: 21
- avg_peer_count: 92.73
- avg_shrink: 0.8454
- clip_count: 0
- guard: fail:loss_avoidance_below_prior

## Batch Rank Challenger

- model: same-batch EV rank adjustment only; return point forecast remains prior based
- active_count: 100
- fallback_count: 67
- pairwise_accuracy: 0.6250
- same_batch_best_pick_rate: 0.6000
- same_batch_loss_avoidance: 0.8571
- guard: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct

## Break / Tail Guard

- model: historical bucket break risk and top-tail adjustment, clipped to small return moves
- break_risk_active_count: 116
- fallback_count: 51
- break_risk_score_avg: 0.2261
- tail_upside_score_avg: 0.8730
- break_recall: 0.3235
- top_decile_capture: 0.0000
- guard: pass:break_tail_guard_pass

## Combined Challenger

- enabled_modules: market_regime_prior_v2, break_tail
- disabled_modules: alpha_overlay, batch_rank
- combo_promotion_candidate: false
- combo_promotion_reason: combo_net_profit_error_worse_than_prior
- recommended_next_action: block_return_production_change

## Selected Production Return Model

- selected_production_return_model: market_regime_prior_v2_production
- selected_production_model_kind: market_regime_alpha_production
- selected_production_rank_model: 
- selected_production_guard_model: break_tail_alpha
- selected_production_enabled_modules: market_regime_prior_v2_production, break_tail_alpha
- selected_production_disabled_modules: alpha_overlay, batch_rank
- return_production_activation_ready: false
- return_production_model_kind: market_regime_alpha_production
- return_production_activation_reason: production_guard_failed
- champion_param_model_kind: market_regime_alpha_production
- champion_param_activation_ready: false
- champion_param_version: HKIPO_RETURN_MODEL_20_DECISION_ALPHA
- champion_param_fallback_chain: market_regime_alpha_production -> market_regime_prior_v2 -> ridge_v1_affine_calibrated -> heuristic_rule_baseline
- champion_param_promotion_guard_pass: false
- champion_param_output_path: data/hkipo/return_model_champion_param_pack.json
- fallback_distribution[heuristic_rule_baseline]: 1
- production_guard_pass: false
- production_guard_reason: selected_loss_avoidance_not_better_than_current

## Production Guard

- production_guard_pass: false
- production_guard_reason: selected_loss_avoidance_not_better_than_current
- vs_current_top_k_delta: 0.0429
- vs_current_ev_rank_delta: 0.1310
- vs_current_loss_avoidance_delta: 0.0000
- vs_prior_top_k_delta: 0.0000
- vs_prior_ev_rank_delta: 0.0000
- vs_prior_loss_avoidance_delta: 0.0000

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.2204
- residual_ev_rank_correlation: 0.1498
- market_bucket_baseline_ev_rank_correlation: 0.3514
- market_regime_prior_v2_ev_rank_correlation: 0.3514
- market_bucket_challenger_ev_rank_correlation: 0.3180
- market_bucket_top_k_lift: 10.26%
- market_bucket_loss_avoidance_lift: -22.22%

## Segment Stability

- segment diagnostics are represented by bucket-level fallback and guard distributions in this v0.4 framework.
- no stock_code or IPO-name special cases are used.

## Promotion Decision

- market_bucket_promotion_candidate: false
- market_bucket_promotion_reason: loss_ipo_avoidance_rate_below_current;market_bucket_challenger_not_better_than_baseline
- combo_promotion_candidate: false
- combo_promotion_reason: combo_net_profit_error_worse_than_prior
- production_guard_pass: false
- production_guard_reason: selected_loss_avoidance_not_better_than_current

## Risks and Disabled Modules

- disabled_modules: alpha_overlay, batch_rank
- disabled modules remain available for diagnostics but are not counted in guarded combo metrics.
- top_bucket_samples:
  - hot:extreme:low:medium:unknown:unknown sample_count=32 median=0.9587 trimmed_mean=0.9014
  - hot:high:low:medium:unknown:unknown sample_count=23 median=0.8659 trimmed_mean=0.7518
  - hot:low:low:medium:unknown:unknown sample_count=23 median=-0.0431 trimmed_mean=-0.0499
  - hot:mid:low:large:unknown:unknown sample_count=17 median=0.1482 trimmed_mean=0.1996
  - hot:mid:low:medium:unknown:unknown sample_count=12 median=0.0032 trimmed_mean=0.0720
