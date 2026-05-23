# HKIPO Return Model Evaluation

- mode: walk_forward
- sample_count: 144
- leakage_guard_pass: true
- promotion_candidate: false
- promotion_reason: market_bucket_challenger_not_better_than_baseline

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
| return_residual_challenger | 0.5002 | 0.8104 | 0.7778 | 0.7832 | 0.0000 | 0.0000 | 0.0401 | 0.4677 | 0.0000 |
| market_bucket_challenger | 0.4684 | 0.7171 | 0.7986 | 0.8281 | 0.5625 | 0.3333 | 0.2028 | 0.5484 | 0.2903 |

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

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.0281
- residual_ev_rank_correlation: 0.0401
- market_bucket_baseline_ev_rank_correlation: 0.3935
- market_regime_prior_v2_ev_rank_correlation: 0.3935
- market_bucket_challenger_ev_rank_correlation: 0.2028
- market_bucket_top_k_lift: 6.25%
- market_bucket_loss_avoidance_lift: 50.00%

## Promotion Decision

- market_bucket_promotion_candidate: false
- market_bucket_promotion_reason: market_bucket_challenger_not_better_than_baseline
- top_bucket_samples:
  - hot:extreme:low:medium:unknown:unknown sample_count=25 median=1.0229 trimmed_mean=0.9300
  - hot:high:low:medium:unknown:unknown sample_count=22 median=0.8549 trimmed_mean=0.7455
  - hot:low:low:medium:unknown:unknown sample_count=15 median=-0.1369 trimmed_mean=-0.1444
  - hot:mid:low:large:unknown:unknown sample_count=15 median=0.1326 trimmed_mean=0.1983
  - hot:low:low:large:unknown:unknown sample_count=10 median=0.0000 trimmed_mean=0.0102
