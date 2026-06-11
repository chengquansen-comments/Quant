# HKIPO Return Model Evaluation

## Executive Summary

- mode: walk_forward
- sample_count: 163
- leakage_guard_pass: true
- return_production_activation_ready: false
- selected_production_model_kind: market_regime_alpha_production
- champion_param_activation_ready: false
- promotion_candidate: false
- promotion_reason: loss_ipo_avoidance_rate_below_current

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
| current_production_return_model | 0.5946 | 0.8406 | 0.6994 | 0.8390 | 0.3333 | 0.4118 | 0.1673 | 0.5857 | 0.4412 |
| heuristic_rule_baseline | 0.5183 | 0.8338 | 0.7853 | 0.7901 | 0.0000 | 0.0000 | 0.1600 | 0.5429 | 0.0000 |
| market_bucket_baseline | 0.4619 | 0.6865 | 0.7362 | 0.8116 | 0.3200 | 0.2353 | 0.2886 | 0.6000 | 0.2353 |
| market_regime_prior_v2 | 0.4619 | 0.6865 | 0.7362 | 0.8116 | 0.3200 | 0.2353 | 0.2886 | 0.6000 | 0.2353 |
| alpha_overlay_challenger | 0.4597 | 0.6817 | 0.7301 | 0.7972 | 0.2500 | 0.1765 | 0.2886 | 0.6000 | 0.1471 |
| batch_rank_challenger | 0.4619 | 0.6865 | 0.7362 | 0.8116 | 0.3200 | 0.2353 | 0.2886 | 0.6000 | 0.2353 |
| break_tail_guard_challenger | 0.4721 | 0.6947 | 0.7423 | 0.8129 | 0.3333 | 0.2353 | 0.2829 | 0.6000 | 0.2353 |
| market_regime_alpha_rank_tail_challenger | 0.4619 | 0.6865 | 0.7362 | 0.8116 | 0.3200 | 0.2353 | 0.2886 | 0.6000 | 0.2353 |
| return_residual_challenger | 0.5026 | 0.8104 | 0.7853 | 0.7901 | 0.0000 | 0.0000 | 0.1641 | 0.5286 | 0.0000 |
| market_bucket_challenger | 0.4580 | 0.7087 | 0.7975 | 0.8243 | 0.5333 | 0.2353 | 0.2604 | 0.5857 | 0.2353 |

## Alpha Search Summary

- alpha_search_summary: alpha_overlay_pass=false;batch_rank_pass=false;break_tail_pass=false;combo_pass=false
- alpha_overlay: fail:loss_avoidance_below_prior
- batch_rank: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct
- break_tail: fail:loss_avoidance_not_improved;mae_worse_than_prior_by_more_than_2pct
- combo: fail:combo_top_k_lift_vs_current_below_5pct;combo_no_core_business_metric_lift_vs_prior

## Walk-forward Metrics

- walk-forward mode is the promotion source of truth; ordinary mode is diagnostic only.
- prior_top_k_ev_hit_rate: 0.6000
- combo_top_k_ev_hit_rate: 0.6000
- prior_ev_rank_correlation: 0.2886
- combo_ev_rank_correlation: 0.2886


## Market Bucket Challenger

- model: walk-forward-safe hierarchical market bucket center
- robust_center: median + trimmed mean blend by demand/market state
- challenger_vs_current_improvement_pct: 22.98%
- challenger_vs_baseline_improvement_pct: 0.86%
- challenger_active_count: 124
- challenger_fallback_count: 39
- challenger_fallback[heuristic_rule_baseline]: 39

## Market Regime Prior V2

- model: rolling quantile demand buckets + robust center + diagnostics fallback
- guard_pass_vs_market_bucket_baseline: true
- guard_reason: prior_v2_guard_pass top_k_delta=0.0000 ev_rank_delta=0.0000 loss_avoid_delta=0.0000
- active_count: 162
- fallback_count: 1
- prior_v2_fallback[heuristic_rule_baseline]: 1

## Alpha Overlay Challenger

- model: market_regime_prior_v2 + clipped weighted peer alpha
- active_count: 142
- fallback_count: 21
- avg_peer_count: 90.73
- avg_shrink: 0.8412
- clip_count: 0
- guard: fail:loss_avoidance_below_prior

## Batch Rank Challenger

- model: same-batch EV rank adjustment only; return point forecast remains prior based
- active_count: 100
- fallback_count: 63
- pairwise_accuracy: 0.5913
- same_batch_best_pick_rate: 0.6000
- same_batch_loss_avoidance: 0.8286
- guard: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct

## Break / Tail Guard

- model: historical bucket break risk and top-tail adjustment, clipped to small return moves
- break_risk_active_count: 115
- fallback_count: 48
- break_risk_score_avg: 0.2310
- tail_upside_score_avg: 0.9030
- break_recall: 0.2353
- top_decile_capture: 0.0588
- guard: fail:loss_avoidance_not_improved;mae_worse_than_prior_by_more_than_2pct

## Combined Challenger

- enabled_modules: market_regime_prior_v2
- disabled_modules: alpha_overlay, batch_rank, break_tail
- combo_promotion_candidate: false
- combo_promotion_reason: combo_top_k_lift_vs_current_below_5pct;combo_no_core_business_metric_lift_vs_prior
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
- fallback_distribution[heuristic_rule_baseline]: 1
- production_guard_pass: false
- production_guard_reason: selected_top_k_lift_vs_current_below_5pct;selected_loss_avoidance_not_better_than_current

## Production Guard

- production_guard_pass: false
- production_guard_reason: selected_top_k_lift_vs_current_below_5pct;selected_loss_avoidance_not_better_than_current
- vs_current_top_k_delta: 0.0143
- vs_current_ev_rank_delta: 0.1212
- vs_current_loss_avoidance_delta: -0.2059
- vs_prior_top_k_delta: 0.0000
- vs_prior_ev_rank_delta: 0.0000
- vs_prior_loss_avoidance_delta: 0.0000

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.1673
- residual_ev_rank_correlation: 0.1641
- market_bucket_baseline_ev_rank_correlation: 0.2886
- market_regime_prior_v2_ev_rank_correlation: 0.2886
- market_bucket_challenger_ev_rank_correlation: 0.2604
- market_bucket_top_k_lift: 0.00%
- market_bucket_loss_avoidance_lift: -46.67%

## Segment Stability

- segment diagnostics are represented by bucket-level fallback and guard distributions in this v0.4 framework.
- no stock_code or IPO-name special cases are used.

## Promotion Decision

- market_bucket_promotion_candidate: false
- market_bucket_promotion_reason: loss_ipo_avoidance_rate_below_current
- combo_promotion_candidate: false
- combo_promotion_reason: combo_top_k_lift_vs_current_below_5pct;combo_no_core_business_metric_lift_vs_prior
- production_guard_pass: false
- production_guard_reason: selected_top_k_lift_vs_current_below_5pct;selected_loss_avoidance_not_better_than_current

## Risks and Disabled Modules

- disabled_modules: alpha_overlay, batch_rank, break_tail
- disabled modules remain available for diagnostics but are not counted in guarded combo metrics.
- top_bucket_samples:
  - hot:extreme:low:medium:unknown:unknown sample_count=32 median=0.9587 trimmed_mean=0.9095
  - hot:high:low:medium:unknown:unknown sample_count=24 median=0.8543 trimmed_mean=0.7363
  - hot:low:low:medium:unknown:unknown sample_count=19 median=-0.0500 trimmed_mean=-0.0368
  - hot:mid:low:large:unknown:unknown sample_count=17 median=0.1482 trimmed_mean=0.1996
  - hot:mid:low:medium:unknown:unknown sample_count=13 median=0.0007 trimmed_mean=0.0401
