# HKIPO Return Model Evaluation

## Executive Summary

- mode: walk_forward
- sample_count: 144
- leakage_guard_pass: true
- promotion_candidate: false
- promotion_reason: market_bucket_challenger_not_better_than_baseline

## CodeGraph Impact Check

- production_entry: Step -> scoreCandidate -> expectedReturn
- return_callers: PredictReturnFromCandidateFeatures, scoreCandidateWithCashReserve, scoreCandidateAtApplicationAmount
- impact_scope: hkipo model scoring, ladder evaluation, optimizer ranking, API/frontend read returned fields
- untouched: Allocation Model, residual_surface_production, frontend, trading, optimizer main logic

## 当前涨幅预测入口

- return_prediction_entrypoint: Step -> scoreCandidate -> expectedReturn
- return_prediction_source: ridge_v1_affine_calibrated
- return_prediction_features: intercept, public_subscription_log, recent_ipo_avg_return, recent_ipo_win_rate, recent_ipo_break_rate, recent_ipo_momentum, recent_ipo_return_volatility, recent_ipo_count_30d, sponsor_score, underwriter_score, market_cap_log, offer_to_market_cap, hsi_20d_log_return, hstech_20d_log_return, sector_20d_log_return, market_volatility_21d, days_locked, public_offer_pct, sponsor_history_avg_day1_return, sponsor_history_alpha, sponsor_history_win_rate, sponsor_history_break_rate, sponsor_history_sample_count, sponsor_history_decayed_count, sponsor_history_recent_count, sponsor_history_confidence, sponsor_syndicate_top_score, sponsor_syndicate_avg_score, sponsor_syndicate_count, demand_score, quality_score, market_score, valuation_score, public_subscription_log_sq, margin_subscription_log, hot_demand_x_recent_ipo_return, recent_ipo_risk_adjusted_return, same_batch_ipo_count, same_batch_total_offer_size_log, same_batch_offer_size_share, same_batch_public_subscription_rank_pct, same_batch_public_subscription_relative, same_batch_hot_ipo_count, same_batch_public_demand_log, same_batch_total_public_demand_log, estimated_final_public_offer_pct, estimated_final_public_offer_hkd_log, top_head_application_hkd_log, top_head_to_offer_size_pct, cornerstone_x_public_final_pct, old_share_x_public_final_pct
- return_prediction_leakage_risk: live_features_only_but_training_must_use_walk_forward_for_sponsor_and_batch_history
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
| current_production_return_model | 0.5281 | 0.7454 | 0.7847 | 0.8106 | 0.5000 | 0.2667 | 0.0281 | 0.5161 | 0.1935 |
| heuristic_rule_baseline | 0.5146 | 0.8320 | 0.7778 | 0.7832 | 0.0000 | 0.0000 | 0.0355 | 0.4839 | 0.0000 |
| market_bucket_baseline | 0.4683 | 0.6883 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| market_regime_prior_v2 | 0.4682 | 0.6883 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| alpha_overlay_challenger | 0.4675 | 0.6853 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| batch_rank_challenger | 0.4682 | 0.6883 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| break_tail_guard_challenger | 0.4817 | 0.6992 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| market_regime_alpha_rank_tail_challenger | 0.4675 | 0.6853 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| return_residual_challenger | 0.5002 | 0.8104 | 0.7778 | 0.7832 | 0.0000 | 0.0000 | 0.0401 | 0.4677 | 0.0000 |
| market_bucket_challenger | 0.4684 | 0.7171 | 0.7986 | 0.8281 | 0.5625 | 0.3333 | 0.2028 | 0.5484 | 0.2903 |

## Alpha Search Summary

- alpha_search_summary: alpha_overlay_pass=true;batch_rank_pass=false;break_tail_pass=false;combo_pass=false
- alpha_overlay: pass:alpha_overlay_guard_pass
- batch_rank: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct
- break_tail: fail:loss_avoidance_not_improved;mae_worse_than_prior_by_more_than_2pct
- combo: fail:combo_net_profit_error_worse_than_prior;combo_no_core_business_metric_lift_vs_prior

## Walk-forward Metrics

- walk-forward mode is the promotion source of truth; ordinary mode is diagnostic only.
- prior_top_k_ev_hit_rate: 0.6452
- combo_top_k_ev_hit_rate: 0.6452
- prior_ev_rank_correlation: 0.3935
- combo_ev_rank_correlation: 0.3935


## Market Bucket Challenger

- model: walk-forward-safe hierarchical market bucket center
- robust_center: median + trimmed mean blend by demand/market state
- challenger_vs_current_improvement_pct: 11.30%
- challenger_vs_baseline_improvement_pct: -0.02%
- challenger_active_count: 108
- challenger_fallback_count: 36
- challenger_fallback[heuristic_rule_baseline]: 36

## Market Regime Prior V2

- model: rolling quantile demand buckets + robust center + diagnostics fallback
- guard_pass_vs_market_bucket_baseline: true
- guard_reason: prior_v2_guard_pass top_k_delta=0.0000 ev_rank_delta=0.0000 loss_avoid_delta=0.0000
- active_count: 143
- fallback_count: 1
- prior_v2_fallback[heuristic_rule_baseline]: 1

## Alpha Overlay Challenger

- model: market_regime_prior_v2 + clipped weighted peer alpha
- active_count: 123
- fallback_count: 21
- avg_peer_count: 81.22
- avg_shrink: 0.8169
- clip_count: 0
- guard: pass:alpha_overlay_guard_pass

## Batch Rank Challenger

- model: same-batch EV rank adjustment only; return point forecast remains prior based
- active_count: 90
- fallback_count: 54
- pairwise_accuracy: 0.6355
- same_batch_best_pick_rate: 0.6129
- same_batch_loss_avoidance: 0.8548
- guard: fail:same_batch_best_pick_not_better_than_prior;top_k_lift_below_5pct

## Break / Tail Guard

- model: historical bucket break risk and top-tail adjustment, clipped to small return moves
- break_risk_active_count: 99
- fallback_count: 45
- break_risk_score_avg: 0.2515
- tail_upside_score_avg: 0.8954
- break_recall: 0.4194
- top_decile_capture: 0.0667
- guard: fail:loss_avoidance_not_improved;mae_worse_than_prior_by_more_than_2pct

## Combined Challenger

- enabled_modules: market_regime_prior_v2, alpha_overlay
- disabled_modules: batch_rank, break_tail
- combo_promotion_candidate: false
- combo_promotion_reason: combo_net_profit_error_worse_than_prior;combo_no_core_business_metric_lift_vs_prior
- recommended_next_action: use_market_regime_prior_v2_production_and_continue_alpha_search

## Selected Production Return Model

- selected_production_return_model: market_regime_prior_v2_production
- selected_production_rank_model: 
- selected_production_guard_model: 
- selected_production_enabled_modules: market_regime_prior_v2_production
- selected_production_disabled_modules: alpha_overlay, batch_rank, break_tail
- production_guard_pass: true
- production_guard_reason: production_guard_pass

## Production Guard

- production_guard_pass: true
- production_guard_reason: production_guard_pass
- vs_current_top_k_delta: 0.1290
- vs_current_ev_rank_delta: 0.3654
- vs_current_loss_avoidance_delta: 0.2258
- vs_prior_top_k_delta: 0.0000
- vs_prior_ev_rank_delta: 0.0000
- vs_prior_loss_avoidance_delta: 0.0000

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.0281
- residual_ev_rank_correlation: 0.0401
- market_bucket_baseline_ev_rank_correlation: 0.3935
- market_regime_prior_v2_ev_rank_correlation: 0.3935
- market_bucket_challenger_ev_rank_correlation: 0.2028
- market_bucket_top_k_lift: 6.25%
- market_bucket_loss_avoidance_lift: 50.00%

## Segment Stability

- segment diagnostics are represented by bucket-level fallback and guard distributions in this v0.4 framework.
- no stock_code or IPO-name special cases are used.

## Promotion Decision

- market_bucket_promotion_candidate: false
- market_bucket_promotion_reason: market_bucket_challenger_not_better_than_baseline
- combo_promotion_candidate: false
- combo_promotion_reason: combo_net_profit_error_worse_than_prior;combo_no_core_business_metric_lift_vs_prior
- production_guard_pass: true
- production_guard_reason: production_guard_pass

## Risks and Disabled Modules

- disabled_modules: batch_rank, break_tail
- disabled modules remain available for diagnostics but are not counted in guarded combo metrics.
- top_bucket_samples:
  - hot:extreme:low:medium:unknown:unknown sample_count=25 median=1.0229 trimmed_mean=0.9300
  - hot:high:low:medium:unknown:unknown sample_count=22 median=0.8549 trimmed_mean=0.7455
  - hot:low:low:medium:unknown:unknown sample_count=15 median=-0.1369 trimmed_mean=-0.1444
  - hot:mid:low:large:unknown:unknown sample_count=15 median=0.1326 trimmed_mean=0.1983
  - hot:low:low:large:unknown:unknown sample_count=10 median=0.0000 trimmed_mean=0.0102
