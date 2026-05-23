# HKIPO Return Model Evaluation

- mode: walk_forward
- sample_count: 144
- leakage_guard_pass: true
- promotion_candidate: false
- promotion_reason: direction_accuracy_below_current;top_k_ev_hit_rate_not_better_than_current;loss_ipo_avoidance_rate_worse_than_current

## 当前涨幅预测入口

- return_prediction_entrypoint: Step -> scoreCandidate -> expectedReturn
- return_prediction_source: ridge_v1_affine_calibrated
- return_prediction_features: intercept, public_subscription_log, recent_ipo_avg_return, recent_ipo_win_rate, recent_ipo_break_rate, recent_ipo_momentum, recent_ipo_return_volatility, recent_ipo_count_30d, sponsor_score, underwriter_score, market_cap_log, offer_to_market_cap, hsi_20d_log_return, hstech_20d_log_return, sector_20d_log_return, market_volatility_21d, days_locked, public_offer_pct, sponsor_history_avg_day1_return, sponsor_history_alpha, sponsor_history_win_rate, sponsor_history_break_rate, sponsor_history_sample_count, sponsor_history_decayed_count, sponsor_history_recent_count, sponsor_history_confidence, sponsor_syndicate_top_score, sponsor_syndicate_avg_score, sponsor_syndicate_count, demand_score, quality_score, market_score, valuation_score, public_subscription_log_sq, margin_subscription_log, hot_demand_x_recent_ipo_return, recent_ipo_risk_adjusted_return, same_batch_ipo_count, same_batch_total_offer_size_log, same_batch_offer_size_share, same_batch_public_subscription_rank_pct, same_batch_public_subscription_relative, same_batch_hot_ipo_count, same_batch_public_demand_log, same_batch_total_public_demand_log, estimated_final_public_offer_pct, estimated_final_public_offer_hkd_log, top_head_application_hkd_log, top_head_to_offer_size_pct, cornerstone_x_public_final_pct, old_share_x_public_final_pct
- return_prediction_leakage_risk: live_features_only_but_training_must_use_walk_forward_for_sponsor_and_batch_history
- return_prediction_live_safe: true

## Baseline Comparison

| model | mae | rmse | direction | positive_precision | negative_precision | tail_loss_capture | ev_rank_corr | top_k_ev_hit_rate | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| current_production_return_model | 0.5281 | 0.7454 | 0.7847 | 0.8106 | 0.5000 | 0.2667 | 0.0281 | 0.5161 | 0.1935 |
| simple_rule_baseline | 0.5146 | 0.8320 | 0.7778 | 0.7832 | 0.0000 | 0.0000 | 0.0355 | 0.4839 | 0.0000 |
| market_bucket_baseline | 0.4683 | 0.6883 | 0.7778 | 0.8462 | 0.4815 | 0.3333 | 0.3935 | 0.6452 | 0.4194 |
| return_residual_challenger | 0.5002 | 0.8104 | 0.7778 | 0.7832 | 0.0000 | 0.0000 | 0.0401 | 0.4677 | 0.0000 |

## Walk-Forward Metrics

- challenger_vs_current_improvement_pct: 5.28%
- challenger_vs_rule_improvement_pct: 2.79%
- challenger_direction_accuracy: 0.7778
- challenger_ev_rank_correlation: 0.0401
- challenger_top_k_ev_hit_rate: 0.4677
- challenger_loss_ipo_avoidance_rate: 0.0000

## EV Ranking Diagnostics

- current_ev_rank_correlation: 0.0281
- rule_ev_rank_correlation: 0.0355
- market_bucket_ev_rank_correlation: 0.3935
- challenger_ev_rank_correlation: 0.0401

## Return Residual Challenger

- model: rule baseline prior + weighted historical residual
- fallback: insufficient_neighbors => rule_baseline
- active_count: 123
- fallback_count: 21
- avg_neighbors: 81.22
- avg_shrink: 0.0761
