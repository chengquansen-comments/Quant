# HKIPO Allocation Calibration Evaluation

## Overview

- mode: walk_forward
- total_rows: 5810
- evaluated_rows: 5810
- skipped_rows: 0
- walk_forward_enabled: true
- leakage_guard_enabled: true
- grouped_by_stock_code: true
- train_stock_count: 150
- test_stock_count: 150
- walk_forward_start_date: 2025-04-14
- walk_forward_end_date: 2026-05-29
- production_model: allocation_high_capital_structural_router_v14
- external_model_name: weighted_ladder_history
- actual_production_model: allocation_high_capital_structural_router_v14
- selector_enabled: true
- selector_policy_version: HKIPO_ALLOCATION_SELECTOR_V0_3
- production_guard_fail_fast_enabled: false
- recommended_ci_command: go run ./tools/hkipo/evaluate_allocation_calibration --mode walk_forward --fail-on-guard
- production_guard_pass: true
- production_guard_reason: production_better_than_selector_rule_and_old_weighted
- best_model: allocation_high_capital_structural_router_v14
- best_model_by_profit_error: allocation_high_capital_structural_router_v14
- best_model_by_clipped_mape_20: residual_surface_challenger
- production_model_still_best: true
- selector_vs_rule_improvement_pct: 0.00%
- selector_selected_rule_only_count: 5810
- selector_selected_history_count: 0
- selector_selected_empirical_count: 0
- selector_selected_v2_count: 0
- selector_selected_v3_count: 0
- selector_rule_only_pct: 100.00%
- selector_history_like_pct: 0.00%
- selector_total_rows: 5810
- selector_policy_note: selector 大量选择 rule_only 是保守生产策略结果，不代表 selector 未生效。
- residual_vs_rule_improvement_pct: 5.12%
- residual_vs_selector_improvement_pct: 5.12%
- residual_surface_active_count: 5724
- residual_surface_fallback_count: 86
- residual_surface_active_pct: 98.52%
- residual_surface_avg_neighbors: 1782.44
- residual_surface_avg_effective_neighbors: 116.04
- residual_surface_avg_shrink: 0.7444
- residual_surface_avg_residual: 3.320225
- residual_surface_clipped_count: 4224
- residual_surface_fallback_reason: residual_surface_insufficient_neighbors
- residual_surface_promotion_candidate: true
- residual_surface_promotion_reason: meets_walk_forward_promotion_thresholds
- residual_surface_promotion_guard_pass: true
- residual_surface_promotion_guard_reason: residual_surface_stable_across_segments_and_clip_diagnostics
- residual_surface_segment_win_rate_vs_selector: 94.44%
- residual_surface_segment_win_rate_vs_rule: 94.44%
- residual_surface_bad_segment_count: 0
- residual_surface_high_clip_segment_count: 7
- residual_surface_production_active_count: 4067
- residual_surface_production_fallback_selector_count: 1743
- residual_surface_production_fallback_rule_count: 0
- residual_surface_production_active_pct: 70.00%
- residual_surface_production_vs_selector_improvement_pct: 5.01%
- residual_surface_production_vs_rule_improvement_pct: 5.01%
- primary_metric: amount_weighted_abs_error
- secondary_metric: profit_error_hkd
- primary_metric_definition: sum(abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd) / sum(application_amount_hkd)
- profit_error_definition: abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd * abs(actual_day1_return_pct)
- profit_error_hkd_alias: allocation_profit_exposure_error_hkd when day1 return is unavailable
- profit_error_day1_return_rows: 5810
- profit_error_fallback_rows: 0
- clipped_mape_denominator_floor: 0.00000100
- clipped_mape_row_cap: 20.00
- best_clipped_mape: 0.809888
- best_amount_weighted_abs_error: 0.01455749
- best_profit_error_hkd: 23933.57
- best_vs_rule_improvement_pct: 12.96%
- best_vs_prod_improvement_pct: 0.00%

## Model Metrics

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 5810 | 0.930434 | 0.930434 | 0.930434 | 0.930434 | 31797.29 | 223449.38 | 0.01897056 | 0.02970123 | 2174849.43 | 5810 | 0 | 0.02884340 | 0.09043327 | -0.02884118 | 0.03116032 | 0.00231915 | 0 | 5810 |
| bucket_empirical | 5810 | 3.114951 | 2.069933 | 2.673751 | 3.409709 | 75179.50 | 394422.64 | 0.03348596 | 0.03308599 | 3814233.04 | 5810 | 0 | 0.03252624 | 0.08963616 | 0.00381173 | 0.03116032 | 0.03497206 | 5655 | 155 |
| weighted_ladder_history | 5810 | 2.160467 | 1.566576 | 1.906563 | 2.355631 | 46362.33 | 286937.65 | 0.02436063 | 0.02514988 | 2793359.74 | 5810 | 0 | 0.02453446 | 0.08377315 | -0.00800445 | 0.03116032 | 0.02315587 | 5655 | 155 |
| selector_managed_production | 5810 | 0.930434 | 0.930434 | 0.930434 | 0.930434 | 31797.29 | 223449.38 | 0.01897056 | 0.02970123 | 2174849.43 | 5810 | 0 | 0.02884340 | 0.09043327 | -0.02884118 | 0.03116032 | 0.00231915 | 0 | 5810 |
| residual_surface_production | 5810 | 0.832859 | 0.830792 | 0.832057 | 0.832859 | 30205.26 | 213860.83 | 0.01815650 | 0.02417077 | 2092035.83 | 5810 | 0 | 0.02365099 | 0.07508391 | -0.02330473 | 0.03116032 | 0.00785560 | 5810 | 0 |
| allocation_high_capital_structural_router_v14 | 5810 | 0.809888 | 0.801687 | 0.806180 | 0.810343 | 23933.57 | 171469.02 | 0.01455749 | 0.02261998 | 1677431.69 | 5810 | 0 | 0.02222079 | 0.07171609 | -0.02134692 | 0.03116032 | 0.00981340 | 5810 | 0 |
| residual_surface_challenger | 5810 | 0.797848 | 0.795782 | 0.797047 | 0.797848 | 30170.04 | 213826.29 | 0.01815357 | 0.02415130 | 2092035.83 | 5810 | 0 | 0.02363120 | 0.07508285 | -0.02328473 | 0.03116032 | 0.00787559 | 5724 | 86 |
| allocation_exposure_router | 5810 | 0.826176 | 0.813601 | 0.825175 | 0.826176 | 25048.96 | 193363.77 | 0.01641633 | 0.02134864 | 1893006.03 | 5810 | 0 | 0.02111983 | 0.07143322 | -0.01684725 | 0.03116032 | 0.01431308 | 5810 | 0 |
| weighted_ladder_history_v2 | 5810 | 2.497145 | 1.760722 | 2.176052 | 2.749136 | 53331.06 | 313812.65 | 0.02664228 | 0.02660591 | 3051540.89 | 5810 | 0 | 0.02602985 | 0.08440833 | -0.00477519 | 0.03116032 | 0.02638513 | 5655 | 155 |
| weighted_ladder_history_v3 | 5810 | 1.745991 | 1.314707 | 1.566053 | 1.872208 | 38679.68 | 255707.94 | 0.02170927 | 0.02373302 | 2497624.24 | 5810 | 0 | 0.02306823 | 0.08362254 | -0.01199113 | 0.03116032 | 0.01916920 | 5655 | 155 |
| allocation_b_curve_expert | 5810 | 0.845693 | 0.818565 | 0.837813 | 0.845693 | 24545.21 | 185148.01 | 0.01571882 | 0.02057564 | 1812210.79 | 5810 | 0 | 0.02030115 | 0.06861907 | -0.01489073 | 0.03116032 | 0.01626959 | 5810 | 0 |

## Residual Surface Challenger

- model: rule-prior local weighted residual surface
- rule_prior: rule_only allocation rate
- residual_target: log(actual_allocation_rate / rule_only_allocation_rate)
- fallback: rule_only when effective neighbors are below 30
- active_count: 5724
- fallback_count: 86
- active_pct: 98.52%
- avg_neighbors: 1782.44
- avg_effective_neighbors: 116.04
- avg_shrink: 0.7444
- avg_residual: 3.320225
- clipped_count: 4224
- fallback_reason: residual_surface_insufficient_neighbors
- residual_vs_rule_improvement_pct: 5.12%
- residual_vs_selector_improvement_pct: 5.12%
- promotion_candidate: true
- promotion_reason: meets_walk_forward_promotion_thresholds
- production_active_count: 4067
- production_fallback_selector_count: 1743
- production_fallback_rule_count: 0
- production_active_pct: 70.00%
- production_vs_selector_improvement_pct: 5.01%
- production_vs_rule_improvement_pct: 5.01%


## Residual Surface Promotion Guard

- pass: true
- reason: residual_surface_stable_across_segments_and_clip_diagnostics
- segment_win_rate_vs_selector: 94.44%
- segment_win_rate_vs_rule: 94.44%
- bad_segment_count: 0
- high_clip_segment_count: 7


## Residual Surface Segment Diagnostics

| group_key | rows | residual_profit_error_hkd | selector_profit_error_hkd | rule_only_profit_error_hkd | residual_regret_hkd | vs_selector | vs_rule | clipped_pct | fallback_pct | avg_neighbors | avg_shrink |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual_selected_model=rule_only | 5810 | 30170.04 | 31797.29 | 31797.29 | -1627.25 | 5.12% | 5.12% | 72.70% | 1.48% | 1756.23 | 0.7444 |
| allocation_group=A | 4342 | 1614.62 | 2303.02 | 2303.02 | -688.40 | 29.89% | 29.89% | 87.91% | 1.29% | 2100.06 | 0.8536 |
| allocation_group=B | 1468 | 114630.28 | 119034.43 | 119034.43 | -4404.15 | 3.70% | 3.70% | 27.72% | 2.04% | 739.28 | 0.4187 |
| amount_bucket=large_application | 2019 | 85344.16 | 89285.49 | 89285.49 | -3941.32 | 4.41% | 4.41% | 41.65% | 1.78% | 1103.34 | 0.5249 |
| amount_bucket=medium_application | 837 | 1983.27 | 3120.90 | 3120.90 | -1137.63 | 36.45% | 36.45% | 85.42% | 1.31% | 2028.58 | 0.8475 |
| amount_bucket=small_application | 2954 | 446.19 | 630.56 | 630.56 | -184.36 | 29.24% | 29.24% | 90.32% | 1.32% | 2125.31 | 0.8645 |
| demand_bucket=extreme_demand | 1685 | 985.39 | 1116.07 | 1116.07 | -130.68 | 11.71% | 11.71% | 78.64% | 0.36% | 2011.72 | 0.7981 |
| demand_bucket=high_demand | 1348 | 1580.40 | 2014.77 | 2014.77 | -434.36 | 21.56% | 21.56% | 82.79% | 0.00% | 2088.66 | 0.8286 |
| demand_bucket=low_demand | 1392 | 64465.66 | 69660.90 | 69660.90 | -5195.25 | 7.46% | 7.46% | 63.43% | 5.75% | 1497.05 | 0.6925 |
| demand_bucket=mid_demand | 1385 | 59033.18 | 60056.17 | 60056.17 | -1022.99 | 1.70% | 1.70% | 64.98% | 0.00% | 1382.36 | 0.6464 |
| pool=A | 4342 | 1614.62 | 2303.02 | 2303.02 | -688.40 | 29.89% | 29.89% | 87.91% | 1.29% | 2100.06 | 0.8536 |
| pool=B | 1468 | 114630.28 | 119034.43 | 119034.43 | -4404.15 | 3.70% | 3.70% | 27.72% | 2.04% | 739.28 | 0.4187 |
| regime=mechanism_a | 4648 | 12029.99 | 13962.12 | 13962.12 | -1932.13 | 13.84% | 13.84% | 80.55% | 0.00% | 2108.69 | 0.8161 |
| regime=old_pn18 | 1162 | 102730.21 | 103137.97 | 103137.97 | -407.76 | 0.40% | 0.40% | 41.31% | 7.40% | 346.40 | 0.4344 |
| residual_active=active | 5724 | 26018.99 | 27670.69 | 27670.69 | -1651.70 | 5.97% | 5.97% | 73.79% | 0.00% | 1782.44 | 0.7444 |
| residual_active=fallback | 86 | 306455.88 | 306455.88 | 306455.88 | 0.00 | 0.00% | 0.00% | 0.00% | 100.00% | 12.19 | 0.0000 |
| residual_clipped=clipped | 4224 | 1552.25 | 2291.92 | 2291.92 | -739.66 | 32.27% | 32.27% | 100.00% | 0.00% | 2226.19 | 0.9174 |
| residual_clipped=not_clipped | 1586 | 106387.89 | 110379.06 | 110379.06 | -3991.17 | 3.62% | 3.62% | 0.00% | 5.42% | 504.60 | 0.2572 |


## Residual Surface Clip Diagnostics

- residual_clip_count: 4224
- residual_clip_pct: 72.70%
- clipped_rows_profit_error_hkd: 1552.25
- unclipped_rows_profit_error_hkd: 106387.89
- clipped_rows_vs_selector_improvement_pct: 32.27%
- unclipped_rows_vs_selector_improvement_pct: 3.62%
- clip_driven_gain_risk: false
- conclusion: both_clipped_and_unclipped_rows_improve


## Residual Surface Bad Segments

- none


## Bucket Tuning Recommendations

| bucket | count | production_model | production_clipped_mape | best_model | best_clipped_mape | best_profit_error_hkd | improvement | promote | recommendation |
|---|---:|---|---:|---|---:|---:|---:|---|---|
| mid_demand:large_application:B:b_head | 34 | allocation_high_capital_structural_router_v14 | 0.756542 | allocation_b_curve_expert | 0.450595 | 5822.75 | 40.44% | true | evaluate_bucket_override |
| extreme_demand:medium_application:A | 249 | allocation_high_capital_structural_router_v14 | 0.942893 | allocation_b_curve_expert | 0.656380 | 382.64 | 30.39% | true | evaluate_bucket_override |
| extreme_demand:large_application:B:b_head | 43 | allocation_high_capital_structural_router_v14 | 0.937003 | allocation_b_curve_expert | 0.830433 | 1240.87 | 11.37% | true | evaluate_bucket_override |
| extreme_demand:large_application:B:b_top | 42 | allocation_high_capital_structural_router_v14 | 0.894107 | allocation_b_curve_expert | 0.818163 | 4115.59 | 8.49% | true | evaluate_bucket_override |
| extreme_demand:small_application:A | 901 | allocation_high_capital_structural_router_v14 | 0.980641 | residual_surface_challenger | 0.914240 | 176.62 | 6.77% | true | evaluate_bucket_override |
| high_demand:small_application:A | 683 | allocation_high_capital_structural_router_v14 | 0.901494 | allocation_b_curve_expert | 0.870248 | 194.34 | 3.47% | true | evaluate_bucket_override |
| high_demand:large_application:B:b_head | 35 | allocation_high_capital_structural_router_v14 | 0.822847 | weighted_ladder_history_v3 | 0.816480 | 2403.71 | 0.77% | false | keep_production_model |
| high_demand:large_application:B:b_mid | 274 | allocation_high_capital_structural_router_v14 | 0.701955 | allocation_b_curve_expert | 0.699674 | 4562.24 | 0.32% | false | keep_production_model |
| low_demand:large_application:B:b_top | 36 | allocation_high_capital_structural_router_v14 | 0.965978 | allocation_high_capital_structural_router_v14 | 0.965978 | 368000.44 | 0.00% | false | keep_production_model |
| mid_demand:large_application:B:b_mid | 323 | allocation_high_capital_structural_router_v14 | 0.608891 | allocation_high_capital_structural_router_v14 | 0.608891 | 220548.85 | 0.00% | false | keep_production_model |
| low_demand:large_application:B:b_mid | 307 | allocation_high_capital_structural_router_v14 | 0.566934 | allocation_high_capital_structural_router_v14 | 0.566934 | 127760.61 | 0.00% | false | keep_production_model |
| mid_demand:large_application:B:b_top | 33 | allocation_high_capital_structural_router_v14 | 0.706303 | allocation_high_capital_structural_router_v14 | 0.706303 | 70767.08 | 0.00% | false | keep_production_model |
| low_demand:large_application:B:b_head | 36 | allocation_high_capital_structural_router_v14 | 0.512668 | allocation_high_capital_structural_router_v14 | 0.512668 | 71940.65 | 0.00% | false | keep_production_model |
| extreme_demand:large_application:B:b_mid | 271 | allocation_high_capital_structural_router_v14 | 0.902963 | allocation_b_curve_expert | 0.936610 | 3092.51 | -3.73% | false | keep_production_model |
| low_demand:small_application:A | 694 | allocation_high_capital_structural_router_v14 | 0.750488 | allocation_b_curve_expert | 0.800425 | 1677.91 | -6.65% | false | keep_production_model |
| extreme_demand:large_application:A | 179 | allocation_high_capital_structural_router_v14 | 0.900626 | weighted_ladder_history_v3 | 0.961699 | 883.62 | -6.78% | false | keep_production_model |
| mid_demand:medium_application:A | 206 | allocation_high_capital_structural_router_v14 | 0.692886 | allocation_b_curve_expert | 0.746887 | 827.83 | -7.79% | false | keep_production_model |
| mid_demand:small_application:A | 676 | allocation_high_capital_structural_router_v14 | 0.852130 | allocation_exposure_router | 0.919809 | 361.38 | -7.94% | false | keep_production_model |
| low_demand:large_application:A | 126 | allocation_high_capital_structural_router_v14 | 0.817282 | allocation_exposure_router | 0.983991 | 23014.81 | -20.40% | false | keep_production_model |
| high_demand:medium_application:A | 189 | allocation_high_capital_structural_router_v14 | 0.703193 | weighted_ladder_history_v3 | 0.908828 | 658.95 | -29.24% | false | keep_production_model |
| low_demand:medium_application:A | 193 | allocation_high_capital_structural_router_v14 | 0.646158 | allocation_exposure_router | 0.854565 | 5394.82 | -32.25% | false | keep_production_model |
| mid_demand:large_application:A | 113 | allocation_high_capital_structural_router_v14 | 0.686007 | weighted_ladder_history_v3 | 0.926832 | 3285.53 | -35.11% | false | keep_production_model |
| high_demand:large_application:A | 133 | allocation_high_capital_structural_router_v14 | 0.683933 | weighted_ladder_history_v3 | 0.953017 | 1010.29 | -39.34% | false | keep_production_model |
| high_demand:large_application:B:b_top | 34 | allocation_high_capital_structural_router_v14 | 0.730381 | weighted_ladder_history_v3 | 1.375570 | 9458.41 | -88.34% | false | keep_production_model |

## Walk-forward Metrics By Month

### 2025-04

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 76 | 0.915624 | 0.915624 | 0.915624 | 0.915624 | 261383.38 | 505924.23 | 0.06384135 | 0.19828266 | 3423370.13 | 76 | 0 | 0.18366875 | 0.27955499 | -0.18366875 | 0.20126579 | 0.01759704 | 0 | 76 |
| bucket_empirical | 76 | 3.021092 | 2.504448 | 3.021092 | 3.021092 | 1773434.88 | 1801577.05 | 0.22733665 | 0.27059417 | 12016579.21 | 76 | 0 | 0.26549493 | 0.31639519 | -0.01230072 | 0.20126579 | 0.18896507 | 43 | 33 |
| weighted_ladder_history | 76 | 1.265010 | 1.224917 | 1.265010 | 1.265010 | 267702.05 | 511338.59 | 0.06452458 | 0.20617853 | 3641082.06 | 76 | 0 | 0.19260355 | 0.27536467 | -0.08849599 | 0.20126579 | 0.11276980 | 43 | 33 |
| selector_managed_production | 76 | 0.915624 | 0.915624 | 0.915624 | 0.915624 | 261383.38 | 505924.23 | 0.06384135 | 0.19828266 | 3423370.13 | 76 | 0 | 0.18366875 | 0.27955499 | -0.18366875 | 0.20126579 | 0.01759704 | 0 | 76 |
| residual_surface_production | 76 | 0.915624 | 0.915624 | 0.915624 | 0.915624 | 261383.38 | 505924.23 | 0.06384135 | 0.19828266 | 3423370.13 | 76 | 0 | 0.18366875 | 0.27955499 | -0.18366875 | 0.20126579 | 0.01759704 | 76 | 0 |
| allocation_high_capital_structural_router_v14 | 76 | 0.853891 | 0.853891 | 0.853891 | 0.853891 | 225213.46 | 247197.78 | 0.03119329 | 0.18606280 | 1360815.73 | 76 | 0 | 0.17284259 | 0.27447046 | -0.17245659 | 0.20126579 | 0.02880920 | 76 | 0 |
| residual_surface_challenger | 76 | 0.915624 | 0.915624 | 0.915624 | 0.915624 | 261383.38 | 505924.23 | 0.06384135 | 0.19828266 | 3423370.13 | 76 | 0 | 0.18366875 | 0.27955499 | -0.18366875 | 0.20126579 | 0.01759704 | 0 | 76 |
| allocation_exposure_router | 76 | 0.898886 | 0.898140 | 0.898886 | 0.898886 | 66341.59 | 338796.02 | 0.04275185 | 0.19057986 | 2828807.03 | 76 | 0 | 0.17495242 | 0.26900051 | -0.11025922 | 0.20126579 | 0.09100657 | 76 | 0 |
| weighted_ladder_history_v2 | 76 | 1.612607 | 1.519678 | 1.612607 | 1.612607 | 471648.66 | 686097.19 | 0.08657694 | 0.22064395 | 4654088.43 | 76 | 0 | 0.20897232 | 0.28324985 | -0.06953752 | 0.20126579 | 0.13172827 | 43 | 33 |
| weighted_ladder_history_v3 | 76 | 0.898886 | 0.898140 | 0.898886 | 0.898886 | 66341.59 | 338796.02 | 0.04275185 | 0.19057986 | 2828807.03 | 76 | 0 | 0.17495242 | 0.26900051 | -0.11025922 | 0.20126579 | 0.09100657 | 43 | 33 |
| allocation_b_curve_expert | 76 | 0.898886 | 0.898140 | 0.898886 | 0.898886 | 66341.59 | 338796.02 | 0.04275185 | 0.19057986 | 2828807.03 | 76 | 0 | 0.17495242 | 0.26900051 | -0.11025922 | 0.20126579 | 0.09100657 | 76 | 0 |
### 2025-05

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 272 | 0.948966 | 0.948966 | 0.948966 | 0.948966 | 292225.94 | 1727614.22 | 0.06729872 | 0.05086506 | 16561338.49 | 272 | 0 | 0.04898777 | 0.10725062 | -0.04898777 | 0.05472562 | 0.00573785 | 0 | 272 |
| bucket_empirical | 272 | 1.288258 | 1.177354 | 1.279880 | 1.288258 | 297586.48 | 1740088.43 | 0.06778465 | 0.04295894 | 16577315.86 | 272 | 0 | 0.03676132 | 0.08702445 | -0.01073629 | 0.05472562 | 0.04398933 | 150 | 122 |
| weighted_ladder_history | 272 | 0.896169 | 0.892406 | 0.896169 | 0.896169 | 274695.62 | 1634036.08 | 0.06365341 | 0.03270342 | 15683331.98 | 272 | 0 | 0.03150816 | 0.08490250 | -0.02062511 | 0.05472562 | 0.03410051 | 150 | 122 |
| selector_managed_production | 272 | 0.948966 | 0.948966 | 0.948966 | 0.948966 | 292225.94 | 1727614.22 | 0.06729872 | 0.05086506 | 16561338.49 | 272 | 0 | 0.04898777 | 0.10725062 | -0.04898777 | 0.05472562 | 0.00573785 | 0 | 272 |
| residual_surface_production | 272 | 0.929106 | 0.929106 | 0.929106 | 0.929106 | 291945.11 | 1726283.46 | 0.06724688 | 0.04904047 | 16554057.71 | 272 | 0 | 0.04715038 | 0.10425739 | -0.04715038 | 0.05472562 | 0.00757524 | 272 | 0 |
| allocation_high_capital_structural_router_v14 | 272 | 0.858210 | 0.858210 | 0.858210 | 0.858210 | 259199.92 | 1553485.03 | 0.06051556 | 0.04431755 | 14931411.18 | 272 | 0 | 0.04336778 | 0.09676797 | -0.04336778 | 0.05472562 | 0.01135784 | 272 | 0 |
| residual_surface_challenger | 272 | 0.928759 | 0.928759 | 0.928759 | 0.928759 | 291944.97 | 1726283.10 | 0.06724686 | 0.04903989 | 16554057.71 | 272 | 0 | 0.04714966 | 0.10425732 | -0.04714966 | 0.05472562 | 0.00757596 | 262 | 10 |
| allocation_exposure_router | 272 | 0.800028 | 0.800028 | 0.800028 | 0.800028 | 268898.51 | 1606435.05 | 0.06257822 | 0.03101253 | 15496052.78 | 272 | 0 | 0.03076111 | 0.08600780 | -0.02614487 | 0.05472562 | 0.02858075 | 272 | 0 |
| weighted_ladder_history_v2 | 272 | 0.984622 | 0.977127 | 0.984622 | 0.984622 | 280346.59 | 1661217.29 | 0.06471224 | 0.03493958 | 15914191.73 | 272 | 0 | 0.03289789 | 0.08529175 | -0.01604413 | 0.05472562 | 0.03868149 | 150 | 122 |
| weighted_ladder_history_v3 | 272 | 0.805195 | 0.805195 | 0.805195 | 0.805195 | 268905.41 | 1606468.58 | 0.06257952 | 0.03105316 | 15496169.45 | 272 | 0 | 0.03080319 | 0.08601352 | -0.02618695 | 0.05472562 | 0.02853867 | 150 | 122 |
| allocation_b_curve_expert | 272 | 0.835039 | 0.835039 | 0.835039 | 0.835039 | 283829.56 | 1688326.87 | 0.06576829 | 0.03302623 | 16216948.90 | 272 | 0 | 0.03120805 | 0.08530241 | -0.02745771 | 0.05472562 | 0.02726791 | 272 | 0 |
### 2025-06

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 542 | 0.938966 | 0.938966 | 0.938966 | 0.938966 | 26601.83 | 148014.00 | 0.02646451 | 0.03974083 | 1325933.03 | 542 | 0 | 0.03987030 | 0.07454113 | -0.03987030 | 0.04104886 | 0.00117855 | 0 | 542 |
| bucket_empirical | 542 | 2.158248 | 1.782846 | 2.064197 | 2.158248 | 21135.06 | 156255.36 | 0.02793805 | 0.04264237 | 1395903.01 | 542 | 0 | 0.04258670 | 0.07292604 | 0.02205185 | 0.04104886 | 0.06310071 | 542 | 0 |
| weighted_ladder_history | 542 | 1.297028 | 1.178323 | 1.283508 | 1.297028 | 15415.62 | 145449.43 | 0.02600598 | 0.02851752 | 1342770.52 | 542 | 0 | 0.02865790 | 0.05550978 | -0.00198969 | 0.04104886 | 0.03905917 | 542 | 0 |
| selector_managed_production | 542 | 0.938966 | 0.938966 | 0.938966 | 0.938966 | 26601.83 | 148014.00 | 0.02646451 | 0.03974083 | 1325933.03 | 542 | 0 | 0.03987030 | 0.07454113 | -0.03987030 | 0.04104886 | 0.00117855 | 0 | 542 |
| residual_surface_production | 542 | 0.841960 | 0.841960 | 0.841960 | 0.841960 | 26144.28 | 145908.91 | 0.02608813 | 0.03714275 | 1315250.57 | 542 | 0 | 0.03726773 | 0.07157863 | -0.03712164 | 0.04104886 | 0.00392721 | 542 | 0 |
| allocation_high_capital_structural_router_v14 | 542 | 0.826771 | 0.826771 | 0.826771 | 0.826771 | 21984.29 | 126624.80 | 0.02264018 | 0.03615828 | 1128639.40 | 542 | 0 | 0.03628941 | 0.06968539 | -0.03614332 | 0.04104886 | 0.00490554 | 542 | 0 |
| residual_surface_challenger | 542 | 0.835826 | 0.835826 | 0.835826 | 0.835826 | 26141.88 | 145905.85 | 0.02608758 | 0.03713766 | 1315250.57 | 542 | 0 | 0.03726261 | 0.07157851 | -0.03711652 | 0.04104886 | 0.00393234 | 542 | 0 |
| allocation_exposure_router | 542 | 1.038337 | 0.977033 | 1.037044 | 1.038337 | 15823.73 | 139301.76 | 0.02490679 | 0.02639842 | 1288885.17 | 542 | 0 | 0.02657537 | 0.05536085 | -0.00923167 | 0.04104886 | 0.03181719 | 542 | 0 |
| weighted_ladder_history_v2 | 542 | 1.523161 | 1.349724 | 1.488749 | 1.523161 | 15711.69 | 151443.34 | 0.02707767 | 0.03065170 | 1402020.86 | 542 | 0 | 0.03075216 | 0.05710167 | 0.00390363 | 0.04104886 | 0.04495248 | 542 | 0 |
| weighted_ladder_history_v3 | 542 | 1.038337 | 0.977033 | 1.037044 | 1.038337 | 15823.73 | 139301.76 | 0.02490679 | 0.02639842 | 1288885.17 | 542 | 0 | 0.02657537 | 0.05536085 | -0.00923167 | 0.04104886 | 0.03181719 | 542 | 0 |
| allocation_b_curve_expert | 542 | 0.933150 | 0.906447 | 0.933150 | 0.933150 | 20136.95 | 108565.53 | 0.01941123 | 0.02678731 | 988101.31 | 542 | 0 | 0.02690692 | 0.05541807 | -0.01016685 | 0.04104886 | 0.03088201 | 542 | 0 |
### 2025-07

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 272 | 0.956757 | 0.956757 | 0.956757 | 0.956757 | 22343.89 | 483343.36 | 0.03698553 | 0.04950011 | 4066629.43 | 272 | 0 | 0.04500317 | 0.07717107 | -0.04500317 | 0.04602433 | 0.00102116 | 0 | 272 |
| bucket_empirical | 272 | 2.663928 | 1.892973 | 2.304155 | 2.686689 | 36307.31 | 445451.18 | 0.03408601 | 0.05677672 | 3353217.09 | 272 | 0 | 0.05864621 | 0.08129261 | 0.04253310 | 0.04602433 | 0.08855743 | 272 | 0 |
| weighted_ladder_history | 272 | 1.331708 | 1.144671 | 1.311888 | 1.331708 | 16926.42 | 271575.97 | 0.02078105 | 0.03418656 | 2210804.77 | 272 | 0 | 0.03344036 | 0.05829636 | 0.00541282 | 0.04602433 | 0.05143715 | 272 | 0 |
| selector_managed_production | 272 | 0.956757 | 0.956757 | 0.956757 | 0.956757 | 22343.89 | 483343.36 | 0.03698553 | 0.04950011 | 4066629.43 | 272 | 0 | 0.04500317 | 0.07717107 | -0.04500317 | 0.04602433 | 0.00102116 | 0 | 272 |
| residual_surface_production | 272 | 0.876173 | 0.876173 | 0.876173 | 0.876173 | 21873.42 | 476330.16 | 0.03644888 | 0.04647404 | 4024298.16 | 272 | 0 | 0.04226804 | 0.07452166 | -0.04220237 | 0.04602433 | 0.00382196 | 272 | 0 |
| allocation_high_capital_structural_router_v14 | 272 | 0.844942 | 0.844942 | 0.844942 | 0.844942 | 18188.56 | 394899.93 | 0.03021782 | 0.04445481 | 3292754.42 | 272 | 0 | 0.04052697 | 0.07307036 | -0.04046130 | 0.04602433 | 0.00556303 | 272 | 0 |
| residual_surface_challenger | 272 | 0.855237 | 0.855237 | 0.855237 | 0.855237 | 21799.40 | 476249.45 | 0.03644270 | 0.04642613 | 4024298.16 | 272 | 0 | 0.04221502 | 0.07452002 | -0.04214935 | 0.04602433 | 0.00387498 | 272 | 0 |
| allocation_exposure_router | 272 | 1.043532 | 0.943534 | 1.041844 | 1.043532 | 11062.94 | 219878.96 | 0.01682518 | 0.03140765 | 1930898.60 | 272 | 0 | 0.02950514 | 0.05772374 | -0.00411676 | 0.04602433 | 0.04190757 | 272 | 0 |
| weighted_ladder_history_v2 | 272 | 1.571657 | 1.303179 | 1.514692 | 1.571657 | 22004.28 | 315127.44 | 0.02411361 | 0.03690144 | 2505591.91 | 272 | 0 | 0.03707311 | 0.06033485 | 0.01311799 | 0.04602433 | 0.05914231 | 272 | 0 |
| weighted_ladder_history_v3 | 272 | 1.043532 | 0.943534 | 1.041844 | 1.043532 | 11062.94 | 219878.96 | 0.01682518 | 0.03140765 | 1930898.60 | 272 | 0 | 0.02950514 | 0.05772374 | -0.00411676 | 0.04602433 | 0.04190757 | 272 | 0 |
| allocation_b_curve_expert | 272 | 1.067489 | 0.967491 | 1.065801 | 1.067489 | 12309.43 | 291553.59 | 0.02230974 | 0.03278088 | 2476716.92 | 272 | 0 | 0.03084277 | 0.05826495 | -0.01037605 | 0.04602433 | 0.03564828 | 272 | 0 |
### 2025-08

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 191 | 0.961309 | 0.961309 | 0.961309 | 0.961309 | 1087.44 | 2864.95 | 0.00063338 | 0.00624691 | 20903.16 | 191 | 0 | 0.00644270 | 0.02722501 | -0.00644270 | 0.00647073 | 0.00002803 | 0 | 191 |
| bucket_empirical | 191 | 4.385659 | 2.610077 | 3.623216 | 4.395615 | 9206.52 | 6978.37 | 0.00154278 | 0.00843769 | 49911.87 | 191 | 0 | 0.00859264 | 0.02703587 | -0.00084306 | 0.00647073 | 0.00562767 | 191 | 0 |
| weighted_ladder_history | 191 | 3.293372 | 2.219015 | 2.870956 | 3.314558 | 4845.69 | 4661.70 | 0.00103061 | 0.00764872 | 32868.31 | 191 | 0 | 0.00781364 | 0.02653106 | -0.00166521 | 0.00647073 | 0.00480552 | 191 | 0 |
| selector_managed_production | 191 | 0.961309 | 0.961309 | 0.961309 | 0.961309 | 1087.44 | 2864.95 | 0.00063338 | 0.00624691 | 20903.16 | 191 | 0 | 0.00644270 | 0.02722501 | -0.00644270 | 0.00647073 | 0.00002803 | 0 | 191 |
| residual_surface_production | 191 | 0.946974 | 0.946974 | 0.946974 | 0.946974 | 1050.83 | 2844.36 | 0.00062883 | 0.00622037 | 20868.53 | 191 | 0 | 0.00641699 | 0.02722217 | -0.00641699 | 0.00647073 | 0.00005374 | 191 | 0 |
| allocation_high_capital_structural_router_v14 | 191 | 0.946974 | 0.946974 | 0.946974 | 0.946974 | 1050.83 | 2844.36 | 0.00062883 | 0.00622037 | 20868.53 | 191 | 0 | 0.00641699 | 0.02722217 | -0.00641699 | 0.00647073 | 0.00005374 | 191 | 0 |
| residual_surface_challenger | 191 | 0.900280 | 0.900280 | 0.900280 | 0.900280 | 1031.03 | 2808.05 | 0.00062080 | 0.00617463 | 20720.68 | 191 | 0 | 0.00637040 | 0.02720104 | -0.00637040 | 0.00647073 | 0.00010033 | 191 | 0 |
| allocation_exposure_router | 191 | 1.016249 | 1.013244 | 1.016249 | 1.016249 | 1576.18 | 2878.99 | 0.00063649 | 0.00614690 | 19888.08 | 191 | 0 | 0.00634225 | 0.02719988 | -0.00623118 | 0.00647073 | 0.00023955 | 191 | 0 |
| weighted_ladder_history_v2 | 191 | 3.867347 | 2.466832 | 3.231227 | 3.942377 | 6113.86 | 5367.58 | 0.00118667 | 0.00821869 | 37470.54 | 191 | 0 | 0.00836792 | 0.02657960 | -0.00093439 | 0.00647073 | 0.00553633 | 191 | 0 |
| weighted_ladder_history_v3 | 191 | 2.565795 | 1.864970 | 2.370381 | 2.565795 | 3502.92 | 3920.67 | 0.00086678 | 0.00695738 | 28267.46 | 191 | 0 | 0.00714204 | 0.02652759 | -0.00257005 | 0.00647073 | 0.00390067 | 191 | 0 |
| allocation_b_curve_expert | 191 | 1.016249 | 1.013244 | 1.016249 | 1.016249 | 1576.18 | 2878.99 | 0.00063649 | 0.00614690 | 19888.08 | 191 | 0 | 0.00634225 | 0.02719988 | -0.00623118 | 0.00647073 | 0.00023955 | 191 | 0 |
### 2025-09

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 403 | 0.931895 | 0.931895 | 0.931895 | 0.931895 | 14006.12 | 39420.84 | 0.00166589 | 0.01242976 | 353665.34 | 403 | 0 | 0.01210707 | 0.03946342 | -0.01210707 | 0.01228864 | 0.00018157 | 0 | 403 |
| bucket_empirical | 403 | 5.682822 | 3.139080 | 4.600442 | 6.649278 | 143487.97 | 273998.26 | 0.01157895 | 0.01442663 | 2586758.34 | 403 | 0 | 0.01473564 | 0.03433826 | 0.00341831 | 0.01228864 | 0.01570695 | 403 | 0 |
| weighted_ladder_history | 403 | 4.355979 | 2.697988 | 3.609162 | 5.264885 | 148266.34 | 265188.32 | 0.01120665 | 0.01270724 | 2548045.44 | 403 | 0 | 0.01283853 | 0.03390532 | 0.00010330 | 0.01228864 | 0.01239194 | 403 | 0 |
| selector_managed_production | 403 | 0.931895 | 0.931895 | 0.931895 | 0.931895 | 14006.12 | 39420.84 | 0.00166589 | 0.01242976 | 353665.34 | 403 | 0 | 0.01210707 | 0.03946342 | -0.01210707 | 0.01228864 | 0.00018157 | 0 | 403 |
| residual_surface_production | 403 | 0.820362 | 0.820362 | 0.820362 | 0.820362 | 13428.31 | 38140.97 | 0.00161181 | 0.01196218 | 344618.62 | 403 | 0 | 0.01162992 | 0.03909541 | -0.01161897 | 0.01228864 | 0.00066967 | 403 | 0 |
| allocation_high_capital_structural_router_v14 | 403 | 0.777425 | 0.777425 | 0.777425 | 0.777425 | 7064.20 | 23071.62 | 0.00097499 | 0.01181626 | 202186.43 | 403 | 0 | 0.01147220 | 0.03908539 | -0.01142246 | 0.01228864 | 0.00086618 | 403 | 0 |
| residual_surface_challenger | 403 | 0.792040 | 0.792040 | 0.792040 | 0.792040 | 13421.64 | 38123.33 | 0.00161106 | 0.01195081 | 344618.62 | 403 | 0 | 0.01161855 | 0.03909508 | -0.01160759 | 0.01228864 | 0.00068104 | 403 | 0 |
| allocation_exposure_router | 403 | 0.833550 | 0.833550 | 0.833550 | 0.833550 | 13418.46 | 38012.48 | 0.00160638 | 0.01177341 | 344618.62 | 403 | 0 | 0.01146134 | 0.03904874 | -0.01125928 | 0.01228864 | 0.00102936 | 403 | 0 |
| weighted_ladder_history_v2 | 403 | 4.963358 | 2.932614 | 4.012288 | 6.020674 | 172603.09 | 309858.99 | 0.01309440 | 0.01339759 | 2975488.40 | 403 | 0 | 0.01362022 | 0.03368363 | 0.00193818 | 0.01228864 | 0.01422682 | 403 | 0 |
| weighted_ladder_history_v3 | 403 | 3.612555 | 2.332030 | 3.059875 | 4.225741 | 117922.56 | 209829.40 | 0.00886723 | 0.01195719 | 2014960.23 | 403 | 0 | 0.01197792 | 0.03442741 | -0.00218862 | 0.01228864 | 0.01010001 | 403 | 0 |
| allocation_b_curve_expert | 403 | 0.871657 | 0.871657 | 0.871657 | 0.871657 | 38251.05 | 69798.85 | 0.00294964 | 0.01177808 | 658561.20 | 403 | 0 | 0.01147662 | 0.03904684 | -0.01055068 | 0.01228864 | 0.00173795 | 403 | 0 |
### 2025-10

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 366 | 0.946055 | 0.946055 | 0.946055 | 0.946055 | 2550.03 | 69988.82 | 0.00721458 | 0.00864574 | 683484.67 | 366 | 0 | 0.00967023 | 0.03985724 | -0.00967023 | 0.00992544 | 0.00025520 | 0 | 366 |
| bucket_empirical | 366 | 3.993399 | 2.546289 | 3.400000 | 4.009528 | 16084.04 | 516658.30 | 0.05325812 | 0.01018765 | 5096288.24 | 366 | 0 | 0.01125890 | 0.03061350 | 0.00627088 | 0.00992544 | 0.01619632 | 366 | 0 |
| weighted_ladder_history | 366 | 3.127921 | 2.080630 | 2.626931 | 3.234319 | 10394.97 | 337240.99 | 0.03476345 | 0.00807073 | 3327284.04 | 366 | 0 | 0.00891459 | 0.03003906 | 0.00128190 | 0.00992544 | 0.01120734 | 366 | 0 |
| selector_managed_production | 366 | 0.946055 | 0.946055 | 0.946055 | 0.946055 | 2550.03 | 69988.82 | 0.00721458 | 0.00864574 | 683484.67 | 366 | 0 | 0.00967023 | 0.03985724 | -0.00967023 | 0.00992544 | 0.00025520 | 0 | 366 |
| residual_surface_production | 366 | 0.898647 | 0.898647 | 0.898647 | 0.898647 | 2460.57 | 67641.03 | 0.00697257 | 0.00814000 | 660741.75 | 366 | 0 | 0.00909145 | 0.03859738 | -0.00909145 | 0.00992544 | 0.00083399 | 366 | 0 |
| allocation_high_capital_structural_router_v14 | 366 | 0.865910 | 0.865910 | 0.865910 | 0.865910 | 1169.05 | 21792.32 | 0.00224639 | 0.00778777 | 207944.32 | 366 | 0 | 0.00868436 | 0.03853382 | -0.00846290 | 0.00992544 | 0.00146254 | 366 | 0 |
| residual_surface_challenger | 366 | 0.814238 | 0.814238 | 0.814238 | 0.814238 | 2411.19 | 67577.26 | 0.00696599 | 0.00808607 | 660741.75 | 366 | 0 | 0.00903784 | 0.03859341 | -0.00903657 | 0.00992544 | 0.00088887 | 366 | 0 |
| allocation_exposure_router | 366 | 0.803939 | 0.803939 | 0.803939 | 0.803939 | 2399.11 | 67520.29 | 0.00696012 | 0.00806464 | 660741.75 | 366 | 0 | 0.00901710 | 0.03859320 | -0.00897023 | 0.00992544 | 0.00095521 | 366 | 0 |
| weighted_ladder_history_v2 | 366 | 3.598838 | 2.327753 | 2.972215 | 3.814280 | 12308.04 | 398235.52 | 0.04105088 | 0.00873862 | 3928891.44 | 366 | 0 | 0.00962790 | 0.02979640 | 0.00292582 | 0.00992544 | 0.01285125 | 366 | 0 |
| weighted_ladder_history_v3 | 366 | 2.509978 | 1.754213 | 2.196104 | 2.527136 | 8023.45 | 261068.73 | 0.02691146 | 0.00743787 | 2575493.29 | 366 | 0 | 0.00825038 | 0.03086959 | -0.00077221 | 0.00992544 | 0.00915322 | 366 | 0 |
| allocation_b_curve_expert | 366 | 0.839585 | 0.839585 | 0.839585 | 0.839585 | 3399.43 | 103031.72 | 0.01062071 | 0.00844825 | 1012017.01 | 366 | 0 | 0.00946044 | 0.03876207 | -0.00752216 | 0.00992544 | 0.00240328 | 366 | 0 |
### 2025-11

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 430 | 0.908352 | 0.908352 | 0.908352 | 0.908352 | 5107.23 | 114901.48 | 0.00764895 | 0.01974664 | 1047863.58 | 430 | 0 | 0.01989033 | 0.04453293 | -0.01986082 | 0.02092668 | 0.00106587 | 0 | 430 |
| bucket_empirical | 430 | 3.501981 | 2.293695 | 2.981753 | 3.771536 | 26726.46 | 729347.46 | 0.04855241 | 0.02304316 | 7067194.16 | 430 | 0 | 0.02387831 | 0.04214939 | 0.01792119 | 0.02092668 | 0.03884787 | 430 | 0 |
| weighted_ladder_history | 430 | 2.315377 | 1.719971 | 2.104529 | 2.401234 | 18584.57 | 432274.65 | 0.02877637 | 0.01286814 | 4195466.28 | 430 | 0 | 0.01322404 | 0.03155576 | 0.00482358 | 0.02092668 | 0.02575026 | 430 | 0 |
| selector_managed_production | 430 | 0.908352 | 0.908352 | 0.908352 | 0.908352 | 5107.23 | 114901.48 | 0.00764895 | 0.01974664 | 1047863.58 | 430 | 0 | 0.01989033 | 0.04453293 | -0.01986082 | 0.02092668 | 0.00106587 | 0 | 430 |
| residual_surface_production | 430 | 0.890858 | 0.885395 | 0.890858 | 0.890858 | 4869.33 | 108972.64 | 0.00725427 | 0.01787840 | 1002931.87 | 430 | 0 | 0.01800980 | 0.04145336 | -0.01714422 | 0.02092668 | 0.00378246 | 430 | 0 |
| allocation_high_capital_structural_router_v14 | 430 | 0.994638 | 0.906277 | 0.955359 | 1.000774 | 16745.20 | 192594.38 | 0.01282094 | 0.01750389 | 1879493.15 | 430 | 0 | 0.01763777 | 0.04118436 | -0.01431700 | 0.02092668 | 0.00660969 | 430 | 0 |
| residual_surface_challenger | 430 | 0.832442 | 0.826979 | 0.832442 | 0.832442 | 4838.75 | 108940.74 | 0.00725215 | 0.01786109 | 1002931.87 | 430 | 0 | 0.01799178 | 0.04145262 | -0.01712580 | 0.02092668 | 0.00380088 | 430 | 0 |
| allocation_exposure_router | 430 | 0.941212 | 0.935749 | 0.941212 | 0.941212 | 4904.30 | 109010.38 | 0.00725678 | 0.01787712 | 1002931.87 | 430 | 0 | 0.01799127 | 0.04145242 | -0.01697491 | 0.02092668 | 0.00395177 | 430 | 0 |
| weighted_ladder_history_v2 | 430 | 2.734401 | 1.951842 | 2.453285 | 2.861613 | 21599.46 | 508732.35 | 0.03386614 | 0.01535425 | 4930061.25 | 430 | 0 | 0.01579587 | 0.03277356 | 0.00852653 | 0.02092668 | 0.02945321 | 430 | 0 |
| weighted_ladder_history_v3 | 430 | 1.819722 | 1.434128 | 1.689750 | 1.855647 | 15310.40 | 341799.62 | 0.02275348 | 0.01095933 | 3310578.93 | 430 | 0 | 0.01122470 | 0.03131955 | 0.00019510 | 0.02092668 | 0.02112178 | 430 | 0 |
| allocation_b_curve_expert | 430 | 1.143021 | 1.064167 | 1.118248 | 1.143021 | 17391.28 | 201764.49 | 0.01343139 | 0.01787950 | 1905299.06 | 430 | 0 | 0.01801875 | 0.04144766 | -0.01230671 | 0.02092668 | 0.00861997 | 430 | 0 |
### 2025-12

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 987 | 0.911238 | 0.911238 | 0.911238 | 0.911238 | 28789.88 | 273361.23 | 0.04742800 | 0.04944512 | 2662509.00 | 987 | 0 | 0.04645727 | 0.13808137 | -0.04645727 | 0.05348444 | 0.00702717 | 0 | 987 |
| bucket_empirical | 987 | 2.398376 | 1.834089 | 2.171708 | 2.423921 | 31906.74 | 301663.65 | 0.05233845 | 0.04683373 | 2939586.52 | 987 | 0 | 0.04367169 | 0.14306035 | -0.02232960 | 0.05348444 | 0.03115483 | 987 | 0 |
| weighted_ladder_history | 987 | 1.716839 | 1.353646 | 1.534070 | 1.722601 | 27319.90 | 267296.00 | 0.04637569 | 0.04380278 | 2612863.76 | 987 | 0 | 0.04042026 | 0.14060442 | -0.02945437 | 0.05348444 | 0.02403007 | 987 | 0 |
| selector_managed_production | 987 | 0.911238 | 0.911238 | 0.911238 | 0.911238 | 28789.88 | 273361.23 | 0.04742800 | 0.04944512 | 2662509.00 | 987 | 0 | 0.04645727 | 0.13808137 | -0.04645727 | 0.05348444 | 0.00702717 | 0 | 987 |
| residual_surface_production | 987 | 0.760146 | 0.760146 | 0.760146 | 0.760146 | 24787.07 | 254345.61 | 0.04412880 | 0.02608429 | 2499605.74 | 987 | 0 | 0.02579805 | 0.08692788 | -0.02455187 | 0.05348444 | 0.02893257 | 987 | 0 |
| allocation_high_capital_structural_router_v14 | 987 | 0.715391 | 0.715391 | 0.715391 | 0.715391 | 12449.15 | 186466.11 | 0.03235175 | 0.02245051 | 1828827.03 | 987 | 0 | 0.02241591 | 0.07483534 | -0.02113920 | 0.05348444 | 0.03234524 | 987 | 0 |
| residual_surface_challenger | 987 | 0.714523 | 0.714523 | 0.714523 | 0.714523 | 24764.28 | 254315.58 | 0.04412359 | 0.02606593 | 2499605.74 | 987 | 0 | 0.02577956 | 0.08692734 | -0.02453285 | 0.05348444 | 0.02895158 | 987 | 0 |
| allocation_exposure_router | 987 | 0.718664 | 0.718664 | 0.718664 | 0.718664 | 24767.49 | 254287.44 | 0.04411871 | 0.02602723 | 2499605.74 | 987 | 0 | 0.02574300 | 0.08692522 | -0.02443299 | 0.05348444 | 0.02905144 | 987 | 0 |
| weighted_ladder_history_v2 | 987 | 2.005542 | 1.560249 | 1.780707 | 2.041532 | 28372.47 | 275679.18 | 0.04783016 | 0.04449507 | 2693042.85 | 987 | 0 | 0.04111432 | 0.14160313 | -0.02690376 | 0.05348444 | 0.02658068 | 987 | 0 |
| weighted_ladder_history_v3 | 987 | 1.340289 | 1.095638 | 1.238857 | 1.340289 | 26094.95 | 258253.09 | 0.04480675 | 0.04316680 | 2534687.55 | 987 | 0 | 0.03978555 | 0.13957794 | -0.03264251 | 0.05348444 | 0.02084193 | 987 | 0 |
| allocation_b_curve_expert | 987 | 0.675170 | 0.675170 | 0.675170 | 0.675170 | 7954.30 | 176795.01 | 0.03067382 | 0.02110669 | 1733564.24 | 987 | 0 | 0.02116961 | 0.07284255 | -0.01838710 | 0.05348444 | 0.03509733 | 987 | 0 |
### 2026-01

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 457 | 0.907604 | 0.907604 | 0.907604 | 0.907604 | 28784.26 | 154999.81 | 0.00928629 | 0.01720555 | 1461184.76 | 457 | 0 | 0.01838452 | 0.07047636 | -0.01838417 | 0.01961450 | 0.00123032 | 0 | 457 |
| bucket_empirical | 457 | 3.429362 | 2.028943 | 2.752339 | 4.481203 | 68879.94 | 253056.97 | 0.01516106 | 0.01997282 | 2235477.73 | 457 | 0 | 0.02128898 | 0.06023178 | 0.00570388 | 0.01961450 | 0.02531838 | 457 | 0 |
| weighted_ladder_history | 457 | 2.539496 | 1.666315 | 2.089821 | 3.375388 | 47222.08 | 190917.58 | 0.01143818 | 0.01553063 | 1708962.12 | 457 | 0 | 0.01659359 | 0.05939453 | -0.00263093 | 0.01961450 | 0.01698356 | 457 | 0 |
| selector_managed_production | 457 | 0.907604 | 0.907604 | 0.907604 | 0.907604 | 28784.26 | 154999.81 | 0.00928629 | 0.01720555 | 1461184.76 | 457 | 0 | 0.01838452 | 0.07047636 | -0.01838417 | 0.01961450 | 0.00123032 | 0 | 457 |
| residual_surface_production | 457 | 0.767336 | 0.767336 | 0.767336 | 0.767336 | 25053.51 | 136385.84 | 0.00817110 | 0.01446792 | 1291171.70 | 457 | 0 | 0.01545138 | 0.06403079 | -0.01499081 | 0.01961450 | 0.00462368 | 457 | 0 |
| allocation_high_capital_structural_router_v14 | 457 | 0.720964 | 0.720964 | 0.720964 | 0.720964 | 8412.15 | 39531.24 | 0.00236838 | 0.01290634 | 341214.52 | 457 | 0 | 0.01377476 | 0.06312614 | -0.01232188 | 0.01961450 | 0.00729261 | 457 | 0 |
| residual_surface_challenger | 457 | 0.767336 | 0.767336 | 0.767336 | 0.767336 | 25053.51 | 136385.84 | 0.00817110 | 0.01446792 | 1291171.70 | 457 | 0 | 0.01545138 | 0.06403079 | -0.01499081 | 0.01961450 | 0.00462368 | 457 | 0 |
| allocation_exposure_router | 457 | 0.805599 | 0.805599 | 0.805599 | 0.805599 | 25044.34 | 136406.78 | 0.00817235 | 0.01447609 | 1291171.70 | 457 | 0 | 0.01546324 | 0.06403126 | -0.01481108 | 0.01961450 | 0.00480342 | 457 | 0 |
| weighted_ladder_history_v2 | 457 | 2.834037 | 1.841028 | 2.342847 | 3.774600 | 52077.65 | 204082.98 | 0.01222694 | 0.01627529 | 1822169.11 | 457 | 0 | 0.01738337 | 0.05852593 | -0.00026795 | 0.01961450 | 0.01934655 | 457 | 0 |
| weighted_ladder_history_v3 | 457 | 2.183214 | 1.425723 | 1.760651 | 2.874696 | 41980.87 | 178990.85 | 0.01072363 | 0.01480699 | 1611493.89 | 457 | 0 | 0.01582662 | 0.06080595 | -0.00558467 | 0.01961450 | 0.01402983 | 457 | 0 |
| allocation_b_curve_expert | 457 | 1.037795 | 0.880793 | 0.972117 | 1.037795 | 14089.25 | 76177.47 | 0.00456392 | 0.01390297 | 687775.52 | 457 | 0 | 0.01485156 | 0.06361812 | -0.01066107 | 0.01961450 | 0.00895343 | 457 | 0 |
### 2026-02

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 437 | 0.925558 | 0.925558 | 0.925558 | 0.925558 | 10125.23 | 260967.88 | 0.01355886 | 0.04565736 | 2447533.11 | 437 | 0 | 0.04864557 | 0.14980778 | -0.04864557 | 0.05094422 | 0.00229864 | 0 | 437 |
| bucket_empirical | 437 | 4.755576 | 2.757127 | 3.825746 | 5.647242 | 57632.79 | 761599.82 | 0.03956972 | 0.05337684 | 6416401.32 | 437 | 0 | 0.05401872 | 0.12775203 | -0.01100820 | 0.05094422 | 0.03993601 | 437 | 0 |
| weighted_ladder_history | 437 | 3.287448 | 2.150800 | 2.754882 | 3.799138 | 41573.71 | 435799.78 | 0.02264243 | 0.04361953 | 3538975.88 | 437 | 0 | 0.04551440 | 0.13091460 | -0.02571895 | 0.05094422 | 0.02522527 | 437 | 0 |
| selector_managed_production | 437 | 0.925558 | 0.925558 | 0.925558 | 0.925558 | 10125.23 | 260967.88 | 0.01355886 | 0.04565736 | 2447533.11 | 437 | 0 | 0.04864557 | 0.14980778 | -0.04864557 | 0.05094422 | 0.00229864 | 0 | 437 |
| residual_surface_production | 437 | 0.747403 | 0.747403 | 0.747403 | 0.747403 | 8796.18 | 229302.39 | 0.01191365 | 0.03924373 | 2176735.32 | 437 | 0 | 0.04187854 | 0.13169108 | -0.04187679 | 0.05094422 | 0.00906743 | 437 | 0 |
| allocation_high_capital_structural_router_v14 | 437 | 0.704386 | 0.704386 | 0.704386 | 0.704386 | 6277.56 | 144279.65 | 0.00749620 | 0.03811963 | 1372895.86 | 437 | 0 | 0.04074047 | 0.13140508 | -0.03757914 | 0.05094422 | 0.01336508 | 437 | 0 |
| residual_surface_challenger | 437 | 0.718492 | 0.718492 | 0.718492 | 0.718492 | 8724.53 | 229264.36 | 0.01191167 | 0.03923062 | 2176735.32 | 437 | 0 | 0.04186553 | 0.13169095 | -0.04186378 | 0.05094422 | 0.00908044 | 437 | 0 |
| allocation_exposure_router | 437 | 0.682721 | 0.682721 | 0.682721 | 0.682721 | 8669.18 | 229192.48 | 0.01190794 | 0.03917012 | 2176735.32 | 437 | 0 | 0.04179967 | 0.13169005 | -0.04167549 | 0.05094422 | 0.00926873 | 437 | 0 |
| weighted_ladder_history_v2 | 437 | 3.723561 | 2.364166 | 3.112058 | 4.435377 | 46953.99 | 479817.25 | 0.02492941 | 0.04489098 | 3878461.54 | 437 | 0 | 0.04657019 | 0.12859002 | -0.02227996 | 0.05094422 | 0.02866426 | 437 | 0 |
| weighted_ladder_history_v3 | 437 | 2.743255 | 1.836758 | 2.277652 | 2.996890 | 34850.51 | 380798.00 | 0.01978476 | 0.04232725 | 3123282.60 | 437 | 0 | 0.04450084 | 0.13402699 | -0.03001769 | 0.05094422 | 0.02092652 | 437 | 0 |
| allocation_b_curve_expert | 437 | 0.699625 | 0.699625 | 0.699625 | 0.699625 | 7442.62 | 182442.61 | 0.00947900 | 0.03871603 | 1721886.32 | 437 | 0 | 0.04136163 | 0.13154762 | -0.03635691 | 0.05094422 | 0.01458730 | 437 | 0 |
### 2026-03

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 615 | 0.925153 | 0.925153 | 0.925153 | 0.925153 | 11191.58 | 43817.84 | 0.00657929 | 0.01553849 | 401539.29 | 615 | 0 | 0.01559310 | 0.03190683 | -0.01559295 | 0.01637914 | 0.00078619 | 0 | 615 |
| bucket_empirical | 615 | 2.819218 | 1.820016 | 2.373653 | 3.202942 | 28135.80 | 107765.12 | 0.01618102 | 0.02882014 | 984778.67 | 615 | 0 | 0.02886684 | 0.05005414 | 0.02340204 | 0.01637914 | 0.03978118 | 615 | 0 |
| weighted_ladder_history | 615 | 1.746332 | 1.263987 | 1.586334 | 1.844815 | 13789.54 | 56725.52 | 0.00851738 | 0.01434911 | 528561.03 | 615 | 0 | 0.01437403 | 0.02610240 | 0.00704567 | 0.01637914 | 0.02342481 | 615 | 0 |
| selector_managed_production | 615 | 0.925153 | 0.925153 | 0.925153 | 0.925153 | 11191.58 | 43817.84 | 0.00657929 | 0.01553849 | 401539.29 | 615 | 0 | 0.01559310 | 0.03190683 | -0.01559295 | 0.01637914 | 0.00078619 | 0 | 615 |
| residual_surface_production | 615 | 0.843673 | 0.827970 | 0.836100 | 0.843673 | 8617.81 | 33995.17 | 0.00510440 | 0.01311930 | 312446.04 | 615 | 0 | 0.01318307 | 0.02935644 | -0.01302548 | 0.01637914 | 0.00335366 | 615 | 0 |
| allocation_high_capital_structural_router_v14 | 615 | 0.804757 | 0.789054 | 0.797184 | 0.804757 | 4208.36 | 14937.86 | 0.00224293 | 0.01233396 | 127811.25 | 615 | 0 | 0.01240296 | 0.02885926 | -0.01221407 | 0.01637914 | 0.00416507 | 615 | 0 |
| residual_surface_challenger | 615 | 0.817238 | 0.801535 | 0.809665 | 0.817238 | 8589.47 | 33964.34 | 0.00509977 | 0.01309718 | 312446.04 | 615 | 0 | 0.01316125 | 0.02935068 | -0.01300365 | 0.01637914 | 0.00337549 | 615 | 0 |
| allocation_exposure_router | 615 | 0.793116 | 0.777414 | 0.785544 | 0.793116 | 8561.25 | 33893.57 | 0.00508915 | 0.01307466 | 312446.04 | 615 | 0 | 0.01313864 | 0.02934975 | -0.01297011 | 0.01637914 | 0.00340903 | 615 | 0 |
| weighted_ladder_history_v2 | 615 | 2.036169 | 1.411979 | 1.803705 | 2.158980 | 16938.29 | 68525.51 | 0.01028916 | 0.01659881 | 636763.19 | 615 | 0 | 0.01662011 | 0.02936308 | 0.01044146 | 0.01637914 | 0.02682060 | 615 | 0 |
| weighted_ladder_history_v3 | 615 | 1.403093 | 1.087072 | 1.308861 | 1.463021 | 10155.63 | 43683.67 | 0.00655914 | 0.01190351 | 405697.25 | 615 | 0 | 0.01193358 | 0.02324092 | 0.00280093 | 0.01637914 | 0.01918007 | 615 | 0 |
| allocation_b_curve_expert | 615 | 0.751773 | 0.736071 | 0.744201 | 0.751773 | 4551.53 | 13436.07 | 0.00201744 | 0.01208496 | 114972.43 | 615 | 0 | 0.01215869 | 0.02876609 | -0.01155241 | 0.01637914 | 0.00482673 | 615 | 0 |
### 2026-04

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 315 | 0.942123 | 0.942123 | 0.942123 | 0.942123 | 8210.94 | 14507.91 | 0.00078491 | 0.00555270 | 109746.96 | 315 | 0 | 0.00566237 | 0.01243478 | -0.00566237 | 0.00576982 | 0.00010745 | 0 | 315 |
| bucket_empirical | 315 | 2.805830 | 1.721000 | 2.357599 | 3.001406 | 52839.64 | 152060.92 | 0.00822683 | 0.00723284 | 1418148.82 | 315 | 0 | 0.00734219 | 0.01226478 | 0.00349263 | 0.00576982 | 0.00926245 | 315 | 0 |
| weighted_ladder_history | 315 | 2.113646 | 1.391820 | 1.832352 | 2.163952 | 42015.45 | 117973.51 | 0.00638263 | 0.00569109 | 1112999.58 | 315 | 0 | 0.00576653 | 0.01048641 | 0.00164898 | 0.00576982 | 0.00741880 | 315 | 0 |
| selector_managed_production | 315 | 0.942123 | 0.942123 | 0.942123 | 0.942123 | 8210.94 | 14507.91 | 0.00078491 | 0.00555270 | 109746.96 | 315 | 0 | 0.00566237 | 0.01243478 | -0.00566237 | 0.00576982 | 0.00010745 | 0 | 315 |
| residual_surface_production | 315 | 0.767993 | 0.767993 | 0.767993 | 0.767993 | 6430.76 | 10794.17 | 0.00058399 | 0.00520555 | 84076.80 | 315 | 0 | 0.00530858 | 0.01224450 | -0.00530855 | 0.00576982 | 0.00046126 | 315 | 0 |
| allocation_high_capital_structural_router_v14 | 315 | 0.767993 | 0.767993 | 0.767993 | 0.767993 | 6430.76 | 10794.17 | 0.00058399 | 0.00520555 | 84076.80 | 315 | 0 | 0.00530858 | 0.01224450 | -0.00530855 | 0.00576982 | 0.00046126 | 315 | 0 |
| residual_surface_challenger | 315 | 0.765722 | 0.765722 | 0.765722 | 0.765722 | 6384.18 | 10782.03 | 0.00058333 | 0.00520229 | 84076.80 | 315 | 0 | 0.00530535 | 0.01224191 | -0.00530533 | 0.00576982 | 0.00046449 | 315 | 0 |
| allocation_exposure_router | 315 | 0.714185 | 0.714185 | 0.714185 | 0.714185 | 5740.79 | 10463.05 | 0.00056607 | 0.00502223 | 84076.80 | 315 | 0 | 0.00511904 | 0.01219202 | -0.00505246 | 0.00576982 | 0.00071736 | 315 | 0 |
| weighted_ladder_history_v2 | 315 | 2.418411 | 1.541305 | 2.056001 | 2.539477 | 49084.74 | 137544.82 | 0.00744148 | 0.00628497 | 1296250.00 | 315 | 0 | 0.00636421 | 0.01100477 | 0.00274568 | 0.00576982 | 0.00851550 | 315 | 0 |
| weighted_ladder_history_v3 | 315 | 1.717396 | 1.213636 | 1.530683 | 1.719863 | 33332.02 | 93633.64 | 0.00506579 | 0.00502634 | 883936.56 | 315 | 0 | 0.00509725 | 0.01012836 | 0.00027810 | 0.00576982 | 0.00604792 | 315 | 0 |
| allocation_b_curve_expert | 315 | 0.697176 | 0.697176 | 0.697176 | 0.697176 | 3186.20 | 5698.17 | 0.00030828 | 0.00498380 | 39724.27 | 315 | 0 | 0.00507939 | 0.01218985 | -0.00489628 | 0.00576982 | 0.00087354 | 315 | 0 |
### 2026-05

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 447 | 0.958780 | 0.958780 | 0.958780 | 0.958780 | 1007.45 | 1176.47 | 0.00023821 | 0.00584189 | 7246.73 | 447 | 0 | 0.00303736 | 0.00964633 | -0.00303736 | 0.00305851 | 0.00002115 | 0 | 447 |
| bucket_empirical | 447 | 2.008865 | 1.675557 | 1.930846 | 2.008865 | 1500.42 | 1487.89 | 0.00030126 | 0.00493561 | 8366.53 | 447 | 0 | 0.00289446 | 0.00861054 | 0.00002945 | 0.00305851 | 0.00308796 | 447 | 0 |
| weighted_ladder_history | 447 | 1.321690 | 1.231611 | 1.319109 | 1.321690 | 989.15 | 1014.60 | 0.00020543 | 0.00449443 | 5761.92 | 447 | 0 | 0.00239158 | 0.00848189 | -0.00038129 | 0.00305851 | 0.00267722 | 447 | 0 |
| selector_managed_production | 447 | 0.958780 | 0.958780 | 0.958780 | 0.958780 | 1007.45 | 1176.47 | 0.00023821 | 0.00584189 | 7246.73 | 447 | 0 | 0.00303736 | 0.00964633 | -0.00303736 | 0.00305851 | 0.00002115 | 0 | 447 |
| residual_surface_production | 447 | 0.917596 | 0.917596 | 0.917596 | 0.917596 | 912.75 | 1071.43 | 0.00021694 | 0.00576356 | 6555.34 | 447 | 0 | 0.00300596 | 0.00962902 | -0.00300596 | 0.00305851 | 0.00005255 | 447 | 0 |
| allocation_high_capital_structural_router_v14 | 447 | 0.917596 | 0.917596 | 0.917596 | 0.917596 | 912.75 | 1071.43 | 0.00021694 | 0.00576356 | 6555.34 | 447 | 0 | 0.00300596 | 0.00962902 | -0.00300596 | 0.00305851 | 0.00005255 | 447 | 0 |
| residual_surface_challenger | 447 | 0.820689 | 0.820689 | 0.820689 | 0.820689 | 779.52 | 944.33 | 0.00019121 | 0.00572281 | 6114.42 | 447 | 0 | 0.00296481 | 0.00961311 | -0.00296481 | 0.00305851 | 0.00009370 | 447 | 0 |
| allocation_exposure_router | 447 | 0.782974 | 0.782974 | 0.782974 | 0.782974 | 711.86 | 812.41 | 0.00016449 | 0.00571863 | 5190.39 | 447 | 0 | 0.00293625 | 0.00961222 | -0.00289432 | 0.00305851 | 0.00016419 | 447 | 0 |
| weighted_ladder_history_v2 | 447 | 1.604623 | 1.453952 | 1.591956 | 1.604623 | 1192.23 | 1211.02 | 0.00024520 | 0.00456088 | 6713.84 | 447 | 0 | 0.00256636 | 0.00843139 | 0.00001712 | 0.00305851 | 0.00307563 | 447 | 0 |
| weighted_ladder_history_v3 | 447 | 0.984172 | 0.948082 | 0.984172 | 0.984172 | 741.17 | 778.61 | 0.00015765 | 0.00445140 | 4745.88 | 447 | 0 | 0.00221932 | 0.00859408 | -0.00087930 | 0.00305851 | 0.00217921 | 447 | 0 |
| allocation_b_curve_expert | 447 | 0.781627 | 0.781627 | 0.781627 | 0.781627 | 711.51 | 780.62 | 0.00015806 | 0.00567231 | 4874.61 | 447 | 0 | 0.00293220 | 0.00961159 | -0.00289027 | 0.00305851 | 0.00016824 | 447 | 0 |

## By regime

### mechanism_a

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 4648 | 0.927057 | 0.927057 | 0.927057 | 0.927057 | 13962.12 | 124394.71 | 0.01065511 | 0.02309938 | 1205957.22 | 4648 | 0 | 0.02290149 | 0.08529535 | -0.02289870 | 0.02497694 | 0.00207824 | 0 | 4648 |
| bucket_empirical | 4648 | 3.361337 | 2.158894 | 2.842349 | 3.728453 | 42972.79 | 317452.35 | 0.02719159 | 0.02591268 | 3085337.34 | 4648 | 0 | 0.02576743 | 0.08340500 | 0.00053360 | 0.02497694 | 0.02551054 | 4648 | 0 |
| weighted_ladder_history | 4648 | 2.398278 | 1.681579 | 2.083635 | 2.642234 | 34712.42 | 221834.33 | 0.01900136 | 0.02067182 | 2166052.55 | 4648 | 0 | 0.02037625 | 0.08094792 | -0.00743632 | 0.02497694 | 0.01754062 | 4648 | 0 |
| selector_managed_production | 4648 | 0.927057 | 0.927057 | 0.927057 | 0.927057 | 13962.12 | 124394.71 | 0.01065511 | 0.02309938 | 1205957.22 | 4648 | 0 | 0.02290149 | 0.08529535 | -0.02289870 | 0.02497694 | 0.00207824 | 0 | 4648 |
| residual_surface_production | 4648 | 0.822277 | 0.819694 | 0.821275 | 0.822277 | 12069.40 | 113142.78 | 0.00969132 | 0.01673453 | 1104064.34 | 4648 | 0 | 0.01698204 | 0.06488923 | -0.01657009 | 0.02497694 | 0.00840685 | 4648 | 0 |
| allocation_high_capital_structural_router_v14 | 4648 | 0.802321 | 0.792069 | 0.797685 | 0.802889 | 7438.18 | 81509.60 | 0.00698176 | 0.01553724 | 791497.56 | 4648 | 0 | 0.01580863 | 0.06140444 | -0.01474348 | 0.02497694 | 0.01023346 | 4648 | 0 |
| residual_surface_challenger | 4648 | 0.780475 | 0.777892 | 0.779473 | 0.780475 | 12029.99 | 113104.71 | 0.00968806 | 0.01671345 | 1104062.26 | 4648 | 0 | 0.01696104 | 0.06488784 | -0.01654883 | 0.02497694 | 0.00842811 | 4648 | 0 |
| allocation_exposure_router | 4648 | 0.789058 | 0.786351 | 0.788056 | 0.789058 | 11997.97 | 113045.63 | 0.00968300 | 0.01666894 | 1103983.75 | 4648 | 0 | 0.01691341 | 0.06488394 | -0.01640879 | 0.02497694 | 0.00856814 | 4648 | 0 |
| weighted_ladder_history_v2 | 4648 | 2.767856 | 1.885221 | 2.373836 | 3.082845 | 39426.20 | 247732.37 | 0.02121968 | 0.02170292 | 2416688.09 | 4648 | 0 | 0.02143970 | 0.08108724 | -0.00511594 | 0.02497694 | 0.01986100 | 4648 | 0 |
| weighted_ladder_history_v3 | 4648 | 1.938524 | 1.412432 | 1.713851 | 2.096296 | 29035.96 | 190973.86 | 0.01635799 | 0.01967174 | 1866979.80 | 4648 | 0 | 0.01934645 | 0.08107033 | -0.01033618 | 0.02497694 | 0.01464075 | 4648 | 0 |
| allocation_b_curve_expert | 4648 | 0.822269 | 0.797337 | 0.812518 | 0.822269 | 9918.60 | 97373.37 | 0.00834058 | 0.01543267 | 949465.28 | 4648 | 0 | 0.01574697 | 0.06099119 | -0.01341098 | 0.02497694 | 0.01156596 | 4648 | 0 |
### old_pn18

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1162 | 0.943945 | 0.943945 | 0.943945 | 0.943945 | 103137.97 | 619668.07 | 0.05081280 | 0.05504381 | 5883858.64 | 1162 | 0 | 0.05261107 | 0.10858037 | -0.05261107 | 0.05589386 | 0.00328279 | 0 | 1162 |
| bucket_empirical | 1162 | 2.129404 | 1.714087 | 1.999359 | 2.134732 | 204006.33 | 702303.82 | 0.05758893 | 0.06062226 | 6600374.76 | 1162 | 0 | 0.05956149 | 0.11111991 | 0.01692425 | 0.05589386 | 0.07281811 | 1007 | 155 |
| weighted_ladder_history | 1162 | 1.209219 | 1.106566 | 1.198273 | 1.209219 | 92961.98 | 547350.95 | 0.04488279 | 0.04233986 | 5240807.08 | 1162 | 0 | 0.04116734 | 0.09423080 | -0.01027698 | 0.05589386 | 0.04561688 | 1007 | 155 |
| selector_managed_production | 1162 | 0.943945 | 0.943945 | 0.943945 | 0.943945 | 103137.97 | 619668.07 | 0.05081280 | 0.05504381 | 5883858.64 | 1162 | 0 | 0.05261107 | 0.10858037 | -0.05261107 | 0.05589386 | 0.00328279 | 0 | 1162 |
| residual_surface_production | 1162 | 0.875185 | 0.875185 | 0.875185 | 0.875185 | 102748.69 | 616733.02 | 0.05057213 | 0.05271632 | 5867113.17 | 1162 | 0 | 0.05032680 | 0.10651534 | -0.05024329 | 0.05589386 | 0.00565057 | 1162 | 0 |
| allocation_high_capital_structural_router_v14 | 1162 | 0.840158 | 0.840158 | 0.840158 | 0.840158 | 89915.13 | 531306.70 | 0.04356717 | 0.04980857 | 5047229.56 | 1162 | 0 | 0.04786943 | 0.10312113 | -0.04776067 | 0.05589386 | 0.00813320 | 1162 | 0 |
| residual_surface_challenger | 1162 | 0.867343 | 0.867343 | 0.867343 | 0.867343 | 102730.21 | 616712.62 | 0.05057045 | 0.05270305 | 5867113.17 | 1162 | 0 | 0.05031184 | 0.10651501 | -0.05022832 | 0.05589386 | 0.00566554 | 1076 | 86 |
| allocation_exposure_router | 1162 | 0.974649 | 0.922599 | 0.973651 | 0.974649 | 77252.96 | 514636.37 | 0.04220020 | 0.03931263 | 4980901.06 | 1162 | 0 | 0.03794548 | 0.09313335 | -0.01860105 | 0.05589386 | 0.03729281 | 1162 | 0 |
| weighted_ladder_history_v2 | 1162 | 1.414302 | 1.262727 | 1.384917 | 1.414302 | 108950.49 | 578133.77 | 0.04740699 | 0.04542704 | 5513144.29 | 1162 | 0 | 0.04439043 | 0.09655706 | -0.00341222 | 0.05589386 | 0.05248164 | 1007 | 155 |
| weighted_ladder_history_v3 | 1162 | 0.975858 | 0.923808 | 0.974860 | 0.975858 | 77254.57 | 514644.22 | 0.04220084 | 0.03932311 | 4980928.98 | 1162 | 0 | 0.03795533 | 0.09313459 | -0.01861090 | 0.05589386 | 0.03728296 | 1007 | 155 |
| allocation_b_curve_expert | 1162 | 0.939389 | 0.903478 | 0.938994 | 0.939389 | 83051.63 | 536246.56 | 0.04397223 | 0.04031800 | 5162397.40 | 1162 | 0 | 0.03851786 | 0.09307624 | -0.02080974 | 0.05589386 | 0.03508412 | 1162 | 0 |

## By demand

### extreme_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1685 | 0.954257 | 0.954257 | 0.954257 | 0.954257 | 1116.07 | 1306.14 | 0.00032360 | 0.00380470 | 8690.33 | 1685 | 0 | 0.00328734 | 0.01228557 | -0.00328734 | 0.00330990 | 0.00002256 | 0 | 1685 |
| bucket_empirical | 1685 | 3.094836 | 2.006252 | 2.598615 | 3.384807 | 1420.40 | 1518.63 | 0.00037624 | 0.00409154 | 8414.56 | 1685 | 0 | 0.00364382 | 0.01178384 | -0.00029321 | 0.00330990 | 0.00301669 | 1643 | 42 |
| weighted_ladder_history | 1685 | 2.467838 | 1.652062 | 2.064753 | 2.729907 | 1076.07 | 1237.68 | 0.00030664 | 0.00377766 | 7588.81 | 1685 | 0 | 0.00332160 | 0.01160597 | -0.00051596 | 0.00330990 | 0.00279393 | 1643 | 42 |
| selector_managed_production | 1685 | 0.954257 | 0.954257 | 0.954257 | 0.954257 | 1116.07 | 1306.14 | 0.00032360 | 0.00380470 | 8690.33 | 1685 | 0 | 0.00328734 | 0.01228557 | -0.00328734 | 0.00330990 | 0.00002256 | 0 | 1685 |
| residual_surface_production | 1685 | 0.950799 | 0.950799 | 0.950799 | 0.950799 | 1106.83 | 1298.08 | 0.00032160 | 0.00380422 | 8659.43 | 1685 | 0 | 0.00328683 | 0.01228556 | -0.00328683 | 0.00330990 | 0.00002307 | 1685 | 0 |
| allocation_high_capital_structural_router_v14 | 1685 | 0.950799 | 0.950799 | 0.950799 | 0.950799 | 1106.83 | 1298.08 | 0.00032160 | 0.00380422 | 8659.43 | 1685 | 0 | 0.00328683 | 0.01228556 | -0.00328683 | 0.00330990 | 0.00002307 | 1685 | 0 |
| residual_surface_challenger | 1685 | 0.830080 | 0.830080 | 0.830080 | 0.830080 | 985.39 | 1178.99 | 0.00029209 | 0.00373631 | 8183.31 | 1685 | 0 | 0.00321858 | 0.01226335 | -0.00321789 | 0.00330990 | 0.00009201 | 1679 | 6 |
| allocation_exposure_router | 1685 | 0.870432 | 0.867711 | 0.870432 | 0.870432 | 887.27 | 1061.70 | 0.00026304 | 0.00373869 | 7279.62 | 1685 | 0 | 0.00322355 | 0.01227305 | -0.00297892 | 0.00330990 | 0.00033097 | 1685 | 0 |
| weighted_ladder_history_v2 | 1685 | 2.825985 | 1.850798 | 2.336351 | 3.176904 | 1213.45 | 1362.33 | 0.00033752 | 0.00400110 | 8012.67 | 1685 | 0 | 0.00355720 | 0.01161382 | -0.00009892 | 0.00330990 | 0.00321098 | 1643 | 42 |
| weighted_ladder_history_v3 | 1685 | 2.002972 | 1.391813 | 1.722166 | 2.161541 | 921.97 | 1094.70 | 0.00027121 | 0.00352719 | 7208.58 | 1685 | 0 | 0.00305623 | 0.01163751 | -0.00103648 | 0.00330990 | 0.00227341 | 1643 | 42 |
| allocation_b_curve_expert | 1685 | 0.870432 | 0.867711 | 0.870432 | 0.870432 | 887.27 | 1061.70 | 0.00026304 | 0.00373869 | 7279.62 | 1685 | 0 | 0.00322355 | 0.01227305 | -0.00297892 | 0.00330990 | 0.00033097 | 1685 | 0 |
### high_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1348 | 0.936107 | 0.936107 | 0.936107 | 0.936107 | 2014.77 | 3950.59 | 0.00047044 | 0.00452031 | 26075.74 | 1348 | 0 | 0.00444684 | 0.01017896 | -0.00444679 | 0.00450750 | 0.00006070 | 0 | 1348 |
| bucket_empirical | 1348 | 2.546578 | 1.845232 | 2.316683 | 2.571312 | 4771.37 | 6385.05 | 0.00076034 | 0.00452751 | 45524.07 | 1348 | 0 | 0.00451904 | 0.00862295 | 0.00098422 | 0.00450750 | 0.00549171 | 1311 | 37 |
| weighted_ladder_history | 1348 | 1.730644 | 1.456473 | 1.665730 | 1.752899 | 2711.64 | 3988.82 | 0.00047499 | 0.00372702 | 27893.25 | 1348 | 0 | 0.00371093 | 0.00804425 | -0.00005232 | 0.00450750 | 0.00445518 | 1311 | 37 |
| selector_managed_production | 1348 | 0.936107 | 0.936107 | 0.936107 | 0.936107 | 2014.77 | 3950.59 | 0.00047044 | 0.00452031 | 26075.74 | 1348 | 0 | 0.00444684 | 0.01017896 | -0.00444679 | 0.00450750 | 0.00006070 | 0 | 1348 |
| residual_surface_production | 1348 | 0.805308 | 0.798144 | 0.801853 | 0.805308 | 1580.40 | 3238.84 | 0.00038568 | 0.00433347 | 22087.18 | 1348 | 0 | 0.00425717 | 0.01007316 | -0.00425044 | 0.00450750 | 0.00025705 | 1348 | 0 |
| allocation_high_capital_structural_router_v14 | 1348 | 0.805308 | 0.798144 | 0.801853 | 0.805308 | 1580.40 | 3238.84 | 0.00038568 | 0.00433347 | 22087.18 | 1348 | 0 | 0.00425717 | 0.01007316 | -0.00425044 | 0.00450750 | 0.00025705 | 1348 | 0 |
| residual_surface_challenger | 1348 | 0.805308 | 0.798144 | 0.801853 | 0.805308 | 1580.40 | 3238.84 | 0.00038568 | 0.00433347 | 22087.18 | 1348 | 0 | 0.00425717 | 0.01007316 | -0.00425044 | 0.00450750 | 0.00025705 | 1348 | 0 |
| allocation_exposure_router | 1348 | 0.782187 | 0.775023 | 0.778732 | 0.782187 | 1559.65 | 3157.41 | 0.00037599 | 0.00394454 | 21707.59 | 1348 | 0 | 0.00393194 | 0.00922200 | -0.00390460 | 0.00450750 | 0.00060290 | 1348 | 0 |
| weighted_ladder_history_v2 | 1348 | 2.063952 | 1.661663 | 1.949618 | 2.086495 | 3305.57 | 4686.97 | 0.00055813 | 0.00403286 | 32030.02 | 1348 | 0 | 0.00402585 | 0.00807191 | 0.00061439 | 0.00450750 | 0.00512189 | 1311 | 37 |
| weighted_ladder_history_v3 | 1348 | 1.342811 | 1.192611 | 1.315282 | 1.358781 | 2103.61 | 3280.75 | 0.00039067 | 0.00343115 | 23755.69 | 1348 | 0 | 0.00340246 | 0.00815291 | -0.00088157 | 0.00450750 | 0.00362593 | 1311 | 37 |
| allocation_b_curve_expert | 1348 | 0.782187 | 0.775023 | 0.778732 | 0.782187 | 1559.65 | 3157.41 | 0.00037599 | 0.00394454 | 21707.59 | 1348 | 0 | 0.00393194 | 0.00922200 | -0.00390460 | 0.00450750 | 0.00060290 | 1348 | 0 |
### low_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1392 | 0.902788 | 0.902788 | 0.902788 | 0.902788 | 69660.90 | 489367.73 | 0.03558503 | 0.09523259 | 3952034.93 | 1392 | 0 | 0.09263883 | 0.17153249 | -0.09262999 | 0.10188723 | 0.00925724 | 0 | 1392 |
| bucket_empirical | 1392 | 3.097179 | 2.164300 | 2.749201 | 3.272516 | 173304.77 | 978342.02 | 0.07114145 | 0.10729210 | 8098910.93 | 1392 | 0 | 0.10540043 | 0.17108951 | 0.01315164 | 0.10188723 | 0.11503886 | 1359 | 33 |
| weighted_ladder_history | 1392 | 1.611006 | 1.349830 | 1.539659 | 1.637609 | 67359.71 | 592716.48 | 0.04310017 | 0.07888384 | 4900546.77 | 1392 | 0 | 0.07688040 | 0.15854862 | -0.02969242 | 0.10188723 | 0.07219480 | 1359 | 33 |
| selector_managed_production | 1392 | 0.902788 | 0.902788 | 0.902788 | 0.902788 | 69660.90 | 489367.73 | 0.03558503 | 0.09523259 | 3952034.93 | 1392 | 0 | 0.09263883 | 0.17153249 | -0.09262999 | 0.10188723 | 0.00925724 | 0 | 1392 |
| residual_surface_production | 1392 | 0.757065 | 0.755668 | 0.757065 | 0.757065 | 64465.66 | 452957.53 | 0.03293741 | 0.07323859 | 3759564.57 | 1392 | 0 | 0.07200642 | 0.13735256 | -0.07065668 | 0.10188723 | 0.03123054 | 1392 | 0 |
| allocation_high_capital_structural_router_v14 | 1392 | 0.701009 | 0.674004 | 0.688875 | 0.702904 | 43326.85 | 298335.37 | 0.02169385 | 0.06698802 | 2564855.49 | 1392 | 0 | 0.06624660 | 0.12967212 | -0.06270598 | 0.10188723 | 0.03918125 | 1392 | 0 |
| residual_surface_challenger | 1392 | 0.757065 | 0.755668 | 0.757065 | 0.757065 | 64465.66 | 452957.53 | 0.03293741 | 0.07323859 | 3759564.57 | 1392 | 0 | 0.07200642 | 0.13735256 | -0.07065668 | 0.10188723 | 0.03123054 | 1312 | 80 |
| allocation_exposure_router | 1392 | 0.784252 | 0.763275 | 0.783922 | 0.784252 | 46474.17 | 372304.49 | 0.02707262 | 0.06371527 | 3160432.41 | 1392 | 0 | 0.06367644 | 0.12994111 | -0.04898069 | 0.10188723 | 0.05290654 | 1392 | 0 |
| weighted_ladder_history_v2 | 1392 | 1.894975 | 1.529932 | 1.791250 | 1.935091 | 83029.38 | 665265.26 | 0.04837565 | 0.08336476 | 5440957.64 | 1392 | 0 | 0.08145405 | 0.15997531 | -0.01984795 | 0.10188723 | 0.08203928 | 1359 | 33 |
| weighted_ladder_history_v3 | 1392 | 1.274435 | 1.121141 | 1.233373 | 1.286634 | 51691.61 | 510163.29 | 0.03709720 | 0.07462332 | 4332763.55 | 1392 | 0 | 0.07250326 | 0.15809632 | -0.04180758 | 0.10188723 | 0.06007965 | 1359 | 33 |
| allocation_b_curve_expert | 1392 | 0.795705 | 0.753142 | 0.787723 | 0.795705 | 35043.41 | 330451.05 | 0.02402919 | 0.06066124 | 2810156.78 | 1392 | 0 | 0.06043213 | 0.12348439 | -0.04092119 | 0.10188723 | 0.06096603 | 1392 | 0 |
### mid_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1385 | 0.923717 | 0.923717 | 0.923717 | 0.923717 | 60056.17 | 440082.88 | 0.01955427 | 0.01958326 | 4286767.65 | 1385 | 0 | 0.01956204 | 0.06671154 | -0.01956163 | 0.01989977 | 0.00033814 | 0 | 1385 |
| bucket_empirical | 1385 | 3.710472 | 2.271262 | 3.036860 | 4.393888 | 134821.29 | 663232.87 | 0.02946953 | 0.02127732 | 6186708.84 | 1385 | 0 | 0.02168127 | 0.06359260 | 0.00217070 | 0.01989977 | 0.02207047 | 1342 | 43 |
| weighted_ladder_history | 1385 | 2.757094 | 1.787577 | 2.317265 | 3.208567 | 122838.95 | 602587.71 | 0.02677488 | 0.01777164 | 5755064.54 | 1385 | 0 | 0.01799890 | 0.06283558 | -0.00305710 | 0.01989977 | 0.01684267 | 1342 | 43 |
| selector_managed_production | 1385 | 0.923717 | 0.923717 | 0.923717 | 0.923717 | 60056.17 | 440082.88 | 0.01955427 | 0.01958326 | 4286767.65 | 1385 | 0 | 0.01956204 | 0.06671154 | -0.01956163 | 0.01989977 | 0.00033814 | 0 | 1385 |
| residual_surface_production | 1385 | 0.792364 | 0.792072 | 0.792364 | 0.792364 | 59033.18 | 437156.19 | 0.01942423 | 0.01871593 | 4275961.36 | 1385 | 0 | 0.01870206 | 0.06637721 | -0.01861260 | 0.01989977 | 0.00128717 | 1385 | 0 |
| allocation_high_capital_structural_router_v14 | 1385 | 0.752343 | 0.752051 | 0.752343 | 0.752343 | 53969.45 | 414728.48 | 0.01842770 | 0.01850488 | 4068185.06 | 1385 | 0 | 0.01849135 | 0.06628125 | -0.01839060 | 0.01989977 | 0.00150917 | 1385 | 0 |
| residual_surface_challenger | 1385 | 0.792364 | 0.792072 | 0.792364 | 0.792364 | 59033.18 | 437156.19 | 0.01942423 | 0.01871593 | 4275961.36 | 1385 | 0 | 0.01870206 | 0.06637721 | -0.01861260 | 0.01989977 | 0.00128717 | 1385 | 0 |
| allocation_exposure_router | 1385 | 0.857284 | 0.835898 | 0.856778 | 0.857284 | 55772.54 | 432599.65 | 0.01922177 | 0.01693675 | 4241816.40 | 1385 | 0 | 0.01684957 | 0.06457177 | -0.01402057 | 0.01989977 | 0.00587920 | 1385 | 0 |
| weighted_ladder_history_v2 | 1385 | 3.123910 | 1.979505 | 2.588164 | 3.691811 | 135578.33 | 641580.28 | 0.02850744 | 0.01879327 | 6102502.42 | 1385 | 0 | 0.01908205 | 0.06276186 | -0.00056106 | 0.01989977 | 0.01933871 | 1342 | 43 |
| weighted_ladder_history_v3 | 1385 | 2.299695 | 1.534280 | 1.954559 | 2.608448 | 107137.21 | 555414.28 | 0.02467881 | 0.01671541 | 5339415.48 | 1385 | 0 | 0.01687046 | 0.06311805 | -0.00616425 | 0.01989977 | 0.01373552 | 1342 | 43 |
| allocation_b_curve_expert | 1385 | 0.927647 | 0.866905 | 0.905976 | 0.927647 | 65147.85 | 440199.92 | 0.01955947 | 0.01676998 | 4313161.69 | 1385 | 0 | 0.01667597 | 0.06450378 | -0.01391334 | 0.01989977 | 0.00598643 | 1385 | 0 |

## By application_amount

### large_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 2019 | 0.889981 | 0.889981 | 0.889981 | 0.889981 | 89285.49 | 631964.41 | 0.01898736 | 0.02167428 | 5685863.65 | 2019 | 0 | 0.01737110 | 0.07278357 | -0.01736469 | 0.01894896 | 0.00158427 | 0 | 2019 |
| bucket_empirical | 2019 | 3.641084 | 2.239831 | 3.032944 | 4.220441 | 212091.50 | 1119841.25 | 0.03364561 | 0.02571202 | 9406437.91 | 2019 | 0 | 0.02342131 | 0.07701344 | 0.00536621 | 0.01894896 | 0.02431517 | 1977 | 42 |
| weighted_ladder_history | 2019 | 2.460663 | 1.679483 | 2.121933 | 2.803566 | 130770.26 | 815453.63 | 0.02450029 | 0.02007790 | 7036108.26 | 2019 | 0 | 0.01674620 | 0.07098849 | -0.00344821 | 0.01894896 | 0.01550076 | 1977 | 42 |
| selector_managed_production | 2019 | 0.889981 | 0.889981 | 0.889981 | 0.889981 | 89285.49 | 631964.41 | 0.01898736 | 0.02167428 | 5685863.65 | 2019 | 0 | 0.01737110 | 0.07278357 | -0.01736469 | 0.01894896 | 0.00158427 | 0 | 2019 |
| residual_surface_production | 2019 | 0.796249 | 0.790302 | 0.793942 | 0.796249 | 85432.79 | 608080.20 | 0.01826976 | 0.01898208 | 5533375.38 | 2019 | 0 | 0.01544326 | 0.06672793 | -0.01515180 | 0.01894896 | 0.00379717 | 2019 | 0 |
| allocation_high_capital_structural_router_v14 | 2019 | 0.730148 | 0.706546 | 0.719475 | 0.731455 | 67385.00 | 486090.89 | 0.01460459 | 0.01305970 | 4549050.91 | 2019 | 0 | 0.01132761 | 0.05504464 | -0.00951789 | 0.01894896 | 0.00943107 | 2019 | 0 |
| residual_surface_challenger | 2019 | 0.747927 | 0.741980 | 0.745620 | 0.747927 | 85344.16 | 607994.86 | 0.01826720 | 0.01897075 | 5533375.38 | 2019 | 0 | 0.01543261 | 0.06672784 | -0.01514058 | 0.01894896 | 0.00380838 | 1983 | 36 |
| allocation_exposure_router | 2019 | 0.768699 | 0.747252 | 0.765818 | 0.768699 | 70533.37 | 549575.93 | 0.01651200 | 0.01665264 | 5091215.45 | 2019 | 0 | 0.01333498 | 0.06460804 | -0.01160591 | 0.01894896 | 0.00734305 | 2019 | 0 |
| weighted_ladder_history_v2 | 2019 | 2.830052 | 1.879320 | 2.416872 | 3.262139 | 150466.55 | 892091.42 | 0.02680287 | 0.02112929 | 7590375.23 | 2019 | 0 | 0.01809214 | 0.07153755 | -0.00109495 | 0.01894896 | 0.01785402 | 1977 | 42 |
| weighted_ladder_history_v3 | 2019 | 2.013150 | 1.419722 | 1.745625 | 2.244022 | 109067.49 | 726290.95 | 0.02182140 | 0.01902221 | 6437389.44 | 2019 | 0 | 0.01532979 | 0.07069747 | -0.00626156 | 0.01894896 | 0.01268741 | 1977 | 42 |
| allocation_b_curve_expert | 2019 | 0.824864 | 0.761537 | 0.802187 | 0.824864 | 69083.73 | 525933.72 | 0.01580167 | 0.01287171 | 4871682.86 | 2019 | 0 | 0.01097910 | 0.05513649 | -0.00597572 | 0.01894896 | 0.01297324 | 2019 | 0 |
### medium_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 837 | 0.904956 | 0.904956 | 0.904956 | 0.904956 | 3120.90 | 16049.90 | 0.01505794 | 0.01560579 | 125081.23 | 837 | 0 | 0.01545703 | 0.06089606 | -0.01545703 | 0.01818599 | 0.00272895 | 0 | 837 |
| bucket_empirical | 837 | 1.828623 | 1.480307 | 1.655924 | 1.874109 | 4576.62 | 20172.29 | 0.01892555 | 0.01899502 | 149019.61 | 837 | 0 | 0.01946683 | 0.06984581 | 0.00050489 | 0.01818599 | 0.01869088 | 813 | 24 |
| weighted_ladder_history | 837 | 1.129905 | 1.036989 | 1.116344 | 1.129905 | 2926.06 | 14269.61 | 0.01338767 | 0.01342396 | 114850.32 | 837 | 0 | 0.01386150 | 0.06500118 | -0.00667307 | 0.01818599 | 0.01151292 | 813 | 24 |
| selector_managed_production | 837 | 0.904956 | 0.904956 | 0.904956 | 0.904956 | 3120.90 | 16049.90 | 0.01505794 | 0.01560579 | 125081.23 | 837 | 0 | 0.01545703 | 0.06089606 | -0.01545703 | 0.01818599 | 0.00272895 | 0 | 837 |
| residual_surface_production | 837 | 0.758813 | 0.758813 | 0.758813 | 0.758813 | 2004.91 | 10218.84 | 0.00958727 | 0.00979243 | 74786.69 | 837 | 0 | 0.00919437 | 0.02782262 | -0.00806393 | 0.01818599 | 0.01012206 | 837 | 0 |
| allocation_high_capital_structural_router_v14 | 837 | 0.758813 | 0.758813 | 0.758813 | 0.758813 | 2004.91 | 10218.84 | 0.00958727 | 0.00979243 | 74786.69 | 837 | 0 | 0.00919437 | 0.02782262 | -0.00806393 | 0.01818599 | 0.01012206 | 837 | 0 |
| residual_surface_challenger | 837 | 0.703828 | 0.703828 | 0.703828 | 0.703828 | 1983.27 | 10195.43 | 0.00956530 | 0.00976930 | 74786.69 | 837 | 0 | 0.00917250 | 0.02782210 | -0.00804202 | 0.01818599 | 0.01014397 | 826 | 11 |
| allocation_exposure_router | 837 | 0.728676 | 0.713463 | 0.728676 | 0.728676 | 1698.86 | 9186.39 | 0.00861862 | 0.00855729 | 68211.51 | 837 | 0 | 0.00819083 | 0.02621769 | -0.00492306 | 0.01818599 | 0.01326293 | 837 | 0 |
| weighted_ladder_history_v2 | 837 | 1.344425 | 1.206225 | 1.312585 | 1.344425 | 3272.42 | 14993.72 | 0.01406703 | 0.01410165 | 119143.72 | 837 | 0 | 0.01458968 | 0.06609828 | -0.00527644 | 0.01818599 | 0.01290954 | 813 | 24 |
| weighted_ladder_history_v3 | 837 | 0.887017 | 0.836599 | 0.885264 | 0.887017 | 2563.40 | 13587.62 | 0.01274784 | 0.01286032 | 111191.22 | 837 | 0 | 0.01316980 | 0.06382321 | -0.00838182 | 0.01818599 | 0.00980416 | 813 | 24 |
| allocation_b_curve_expert | 837 | 0.728676 | 0.713463 | 0.728676 | 0.728676 | 1698.86 | 9186.39 | 0.00861862 | 0.00855729 | 68211.51 | 837 | 0 | 0.00819083 | 0.02621769 | -0.00492306 | 0.01818599 | 0.01326293 | 837 | 0 |
### small_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 2954 | 0.965303 | 0.965303 | 0.965303 | 0.965303 | 630.56 | 3003.04 | 0.02585268 | 0.04112211 | 22179.82 | 2954 | 0 | 0.04047745 | 0.10683447 | -0.04047745 | 0.04318275 | 0.00270530 | 0 | 2954 |
| bucket_empirical | 2954 | 3.119823 | 2.120878 | 2.716646 | 3.290693 | 1607.84 | 4655.33 | 0.04007701 | 0.04324577 | 33932.86 | 2954 | 0 | 0.04244959 | 0.10181692 | 0.00368625 | 0.04318275 | 0.04686900 | 2865 | 89 |
| weighted_ladder_history | 2954 | 2.247292 | 1.639463 | 1.983266 | 2.396780 | 978.63 | 2966.56 | 0.02553861 | 0.03312915 | 22028.45 | 2954 | 0 | 0.03288171 | 0.09571614 | -0.01149579 | 0.04318275 | 0.03168696 | 2865 | 89 |
| selector_managed_production | 2954 | 0.965303 | 0.965303 | 0.965303 | 0.965303 | 630.56 | 3003.04 | 0.02585268 | 0.04112211 | 22179.82 | 2954 | 0 | 0.04047745 | 0.10683447 | -0.04047745 | 0.04318275 | 0.00270530 | 0 | 2954 |
| residual_surface_production | 2954 | 0.878861 | 0.878861 | 0.878861 | 0.878861 | 448.75 | 2120.62 | 0.01825611 | 0.03432293 | 14585.80 | 2954 | 0 | 0.03335702 | 0.08846212 | -0.03319549 | 0.04318275 | 0.00998727 | 2954 | 0 |
| allocation_high_capital_structural_router_v14 | 2954 | 0.878861 | 0.878861 | 0.878861 | 0.878861 | 448.75 | 2120.62 | 0.01825611 | 0.03432293 | 14585.80 | 2954 | 0 | 0.03335702 | 0.08846212 | -0.03319549 | 0.04318275 | 0.00998727 | 2954 | 0 |
| residual_surface_challenger | 2954 | 0.858609 | 0.858609 | 0.858609 | 0.858609 | 446.19 | 2117.66 | 0.01823059 | 0.03429925 | 14585.74 | 2954 | 0 | 0.03333157 | 0.08846045 | -0.03317003 | 0.04318275 | 0.01001272 | 2915 | 39 |
| allocation_exposure_router | 2954 | 0.893086 | 0.887322 | 0.893086 | 0.893086 | 577.41 | 2085.55 | 0.01795420 | 0.03083817 | 14657.96 | 2954 | 0 | 0.03010398 | 0.08359654 | -0.02380825 | 0.04318275 | 0.01937450 | 2954 | 0 |
| weighted_ladder_history_v2 | 2954 | 2.596227 | 1.836777 | 2.256116 | 2.796527 | 1124.74 | 3239.40 | 0.02788745 | 0.03484999 | 23797.72 | 2954 | 0 | 0.03469662 | 0.09631950 | -0.00714854 | 0.04318275 | 0.03603421 | 2865 | 89 |
| weighted_ladder_history_v3 | 2954 | 1.806779 | 1.378402 | 1.636217 | 1.897229 | 804.37 | 2677.33 | 0.02304871 | 0.03150459 | 20313.35 | 2954 | 0 | 0.03116195 | 0.09582887 | -0.01692985 | 0.04318275 | 0.02625290 | 2865 | 89 |
| allocation_b_curve_expert | 2954 | 0.893086 | 0.887322 | 0.893086 | 0.893086 | 577.41 | 2085.55 | 0.01795420 | 0.03083817 | 14657.96 | 2954 | 0 | 0.03010398 | 0.08359654 | -0.02380825 | 0.04318275 | 0.01937450 | 2954 | 0 |

## By allocation_pool

### A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| bucket_empirical | 4342 | 2.756223 | 1.937772 | 2.417882 | 2.917476 | 3637.74 | 14072.01 | 0.02024391 | 0.03477876 | 119760.09 | 4342 | 0 | 0.03466130 | 0.09254779 | 0.00228000 | 0.03495139 | 0.03723138 | 4213 | 129 |
| weighted_ladder_history | 4342 | 1.934424 | 1.465243 | 1.736248 | 2.043165 | 2384.53 | 10511.96 | 0.01512245 | 0.02662258 | 91897.81 | 4342 | 0 | 0.02669071 | 0.08704020 | -0.01005928 | 0.03495139 | 0.02489210 | 4213 | 129 |
| selector_managed_production | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| residual_surface_production | 4342 | 0.843932 | 0.843391 | 0.843932 | 0.843932 | 1629.33 | 7813.63 | 0.01124065 | 0.02616952 | 66209.80 | 4342 | 0 | 0.02572312 | 0.07523241 | -0.02526452 | 0.03495139 | 0.00968687 | 4342 | 0 |
| allocation_high_capital_structural_router_v14 | 4342 | 0.843840 | 0.843299 | 0.843840 | 0.843840 | 1628.44 | 7808.23 | 0.01123288 | 0.02616860 | 66155.88 | 4342 | 0 | 0.02572204 | 0.07523209 | -0.02526344 | 0.03495139 | 0.00968795 | 4342 | 0 |
| residual_surface_challenger | 4342 | 0.808678 | 0.808137 | 0.808678 | 0.808678 | 1614.62 | 7797.82 | 0.01121790 | 0.02614657 | 66209.76 | 4342 | 0 | 0.02569864 | 0.07523101 | -0.02523976 | 0.03495139 | 0.00971162 | 4286 | 56 |
| allocation_exposure_router | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |
| weighted_ladder_history_v2 | 4342 | 2.243435 | 1.652632 | 1.985342 | 2.390191 | 2647.69 | 11000.59 | 0.01582539 | 0.02798358 | 95394.19 | 4342 | 0 | 0.02811519 | 0.08771993 | -0.00669105 | 0.03495139 | 0.02826033 | 4213 | 129 |
| weighted_ladder_history_v3 | 4342 | 1.552282 | 1.224342 | 1.425717 | 1.617348 | 2125.64 | 10028.16 | 0.01442645 | 0.02534774 | 88994.99 | 4342 | 0 | 0.02533727 | 0.08688015 | -0.01425332 | 0.03495139 | 0.02069807 | 4213 | 129 |
| allocation_b_curve_expert | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |
### B

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1468 | 0.902205 | 0.902205 | 0.902205 | 0.902205 | 119034.43 | 850864.41 | 0.01909416 | 0.02561520 | 7448120.66 | 1468 | 0 | 0.01859169 | 0.07663745 | -0.01858664 | 0.01994725 | 0.00136061 | 0 | 1468 |
| bucket_empirical | 1468 | 4.175982 | 2.460833 | 3.430553 | 4.865617 | 286783.27 | 1519410.69 | 0.03409693 | 0.02930196 | 12028060.34 | 1468 | 0 | 0.02621124 | 0.08040953 | 0.00834224 | 0.01994725 | 0.02828949 | 1442 | 26 |
| weighted_ladder_history | 1468 | 2.829048 | 1.866297 | 2.410314 | 3.279834 | 176438.36 | 1104540.06 | 0.02478687 | 0.02291577 | 9058485.00 | 1468 | 0 | 0.01815678 | 0.07326215 | -0.00192675 | 0.01994725 | 0.01802051 | 1442 | 26 |
| selector_managed_production | 1468 | 0.902205 | 0.902205 | 0.902205 | 0.902205 | 119034.43 | 850864.41 | 0.01909416 | 0.02561520 | 7448120.66 | 1468 | 0 | 0.01859169 | 0.07663745 | -0.01858664 | 0.01994725 | 0.00136061 | 0 | 1468 |
| residual_surface_production | 1468 | 0.800107 | 0.793528 | 0.796934 | 0.800107 | 114726.15 | 823300.16 | 0.01847559 | 0.02435186 | 7285949.71 | 1468 | 0 | 0.01752211 | 0.07464293 | -0.01750813 | 0.01994725 | 0.00243913 | 1468 | 0 |
| allocation_high_capital_structural_router_v14 | 1468 | 0.709467 | 0.678606 | 0.694788 | 0.711264 | 89906.91 | 655539.28 | 0.01471089 | 0.01451254 | 6046978.18 | 1468 | 0 | 0.01186489 | 0.06012494 | -0.00976278 | 0.01994725 | 0.01018447 | 1468 | 0 |
| residual_surface_challenger | 1468 | 0.765815 | 0.759236 | 0.762642 | 0.765815 | 114630.28 | 823210.24 | 0.01847357 | 0.02434477 | 7285949.71 | 1468 | 0 | 0.01751620 | 0.07464291 | -0.01750221 | 0.01994725 | 0.00244504 | 1438 | 30 |
| allocation_exposure_router | 1468 | 0.776018 | 0.756274 | 0.772369 | 0.776018 | 94537.41 | 743728.26 | 0.01668993 | 0.02100827 | 6750404.50 | 1468 | 0 | 0.01488337 | 0.07217735 | -0.01327185 | 0.01994725 | 0.00667540 | 1468 | 0 |
| weighted_ladder_history_v2 | 1468 | 3.247559 | 2.080427 | 2.740129 | 3.810812 | 203240.58 | 1209459.75 | 0.02714136 | 0.02410736 | 9735771.64 | 1468 | 0 | 0.01986187 | 0.07374810 | 0.00089147 | 0.01994725 | 0.02083872 | 1442 | 26 |
| weighted_ladder_history_v3 | 1468 | 2.318938 | 1.581987 | 1.981135 | 2.626024 | 146797.98 | 982371.15 | 0.02204529 | 0.02179142 | 8353966.80 | 1468 | 0 | 0.01635693 | 0.07314298 | -0.00530010 | 0.01994725 | 0.01464716 | 1442 | 26 |
| allocation_b_curve_expert | 1468 | 0.853263 | 0.775921 | 0.822389 | 0.853263 | 92543.66 | 711212.17 | 0.01596024 | 0.01440857 | 6472861.99 | 1468 | 0 | 0.01164324 | 0.06041279 | -0.00552843 | 0.01994725 | 0.01441883 | 1468 | 0 |

## By b_position

### b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 148 | 0.941276 | 0.941276 | 0.941276 | 0.941276 | 33050.27 | 162787.58 | 0.02589115 | 0.02530482 | 1274115.85 | 148 | 0 | 0.02530482 | 0.08889478 | -0.02530482 | 0.02758070 | 0.00227588 | 0 | 148 |
| bucket_empirical | 148 | 2.397822 | 1.958841 | 2.243303 | 2.397822 | 48848.22 | 194482.56 | 0.03093220 | 0.03078589 | 1283285.99 | 148 | 0 | 0.03078589 | 0.09242732 | 0.00732845 | 0.02758070 | 0.03490914 | 144 | 4 |
| weighted_ladder_history | 148 | 1.349365 | 1.271401 | 1.349365 | 1.349365 | 27079.86 | 138791.32 | 0.02207458 | 0.02182111 | 1013871.97 | 148 | 0 | 0.02182111 | 0.08459278 | -0.00731440 | 0.02758070 | 0.02026630 | 144 | 4 |
| selector_managed_production | 148 | 0.941276 | 0.941276 | 0.941276 | 0.941276 | 33050.27 | 162787.58 | 0.02589115 | 0.02530482 | 1274115.85 | 148 | 0 | 0.02530482 | 0.08889478 | -0.02530482 | 0.02758070 | 0.00227588 | 0 | 148 |
| residual_surface_production | 148 | 0.888867 | 0.888867 | 0.888867 | 0.888867 | 32052.12 | 157918.62 | 0.02511675 | 0.02454595 | 1241094.35 | 148 | 0 | 0.02454595 | 0.08611874 | -0.02454595 | 0.02758070 | 0.00303475 | 148 | 0 |
| allocation_high_capital_structural_router_v14 | 148 | 0.765332 | 0.765332 | 0.765332 | 0.765332 | 20804.59 | 95944.22 | 0.01525980 | 0.01470966 | 740226.88 | 148 | 0 | 0.01470966 | 0.04709917 | -0.01470966 | 0.02758070 | 0.01287104 | 148 | 0 |
| residual_surface_challenger | 148 | 0.866522 | 0.866522 | 0.866522 | 0.866522 | 32022.59 | 157887.99 | 0.02511188 | 0.02454067 | 1241094.35 | 148 | 0 | 0.02454067 | 0.08611872 | -0.02454067 | 0.02758070 | 0.00304003 | 144 | 4 |
| allocation_exposure_router | 148 | 0.780614 | 0.780614 | 0.780614 | 0.780614 | 25227.71 | 134722.06 | 0.02142737 | 0.02114622 | 1109302.53 | 148 | 0 | 0.02114622 | 0.08302688 | -0.01985369 | 0.02758070 | 0.00772701 | 148 | 0 |
| weighted_ladder_history_v2 | 148 | 1.660493 | 1.533798 | 1.657144 | 1.660493 | 30791.39 | 148051.85 | 0.02354745 | 0.02333266 | 1036616.83 | 148 | 0 | 0.02333266 | 0.08493510 | -0.00389282 | 0.02758070 | 0.02368788 | 144 | 4 |
| weighted_ladder_history_v3 | 148 | 1.008916 | 0.970809 | 1.008916 | 1.008916 | 24040.03 | 130307.10 | 0.02072518 | 0.02038366 | 1031549.34 | 148 | 0 | 0.02038366 | 0.08471829 | -0.01120940 | 0.02758070 | 0.01637130 | 144 | 4 |
| allocation_b_curve_expert | 148 | 0.652904 | 0.652904 | 0.652904 | 0.652904 | 16252.14 | 94225.68 | 0.01498647 | 0.01426026 | 768646.13 | 148 | 0 | 0.01426026 | 0.04652114 | -0.00952691 | 0.02758070 | 0.01805379 | 148 | 0 |
### b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1175 | 0.900022 | 0.900022 | 0.900022 | 0.900022 | 117991.00 | 841130.27 | 0.02015352 | 0.02666144 | 7342577.07 | 1175 | 0 | 0.01715233 | 0.07333337 | -0.01715008 | 0.01827683 | 0.00112675 | 0 | 1175 |
| bucket_empirical | 1175 | 4.407921 | 2.534276 | 3.609200 | 5.210899 | 289859.68 | 1438270.32 | 0.03446102 | 0.03008140 | 10975739.28 | 1175 | 0 | 0.02499349 | 0.07687600 | 0.00857358 | 0.01827683 | 0.02685041 | 1157 | 18 |
| weighted_ladder_history | 1175 | 3.085529 | 1.972012 | 2.590428 | 3.631181 | 186451.49 | 1106092.34 | 0.02650202 | 0.02396568 | 8902896.61 | 1175 | 0 | 0.01722711 | 0.07015907 | -0.00075927 | 0.01827683 | 0.01751756 | 1157 | 18 |
| selector_managed_production | 1175 | 0.900022 | 0.900022 | 0.900022 | 0.900022 | 117991.00 | 841130.27 | 0.02015352 | 0.02666144 | 7342577.07 | 1175 | 0 | 0.01715233 | 0.07333337 | -0.01715008 | 0.01827683 | 0.00112675 | 0 | 1175 |
| residual_surface_production | 1175 | 0.783612 | 0.775393 | 0.779648 | 0.783612 | 113276.26 | 810406.04 | 0.01941736 | 0.02495526 | 7167020.60 | 1175 | 0 | 0.01596546 | 0.07150085 | -0.01595321 | 0.01827683 | 0.00232362 | 1175 | 0 |
| allocation_high_capital_structural_router_v14 | 1175 | 0.687455 | 0.661664 | 0.677627 | 0.687455 | 95947.94 | 699062.90 | 0.01674958 | 0.01598302 | 6487783.98 | 1175 | 0 | 0.01167157 | 0.06423809 | -0.00923084 | 0.01827683 | 0.00904600 | 1175 | 0 |
| residual_surface_challenger | 1175 | 0.746074 | 0.737855 | 0.742111 | 0.746074 | 113169.88 | 810307.60 | 0.01941501 | 0.02494703 | 7167020.60 | 1175 | 0 | 0.01595909 | 0.07150082 | -0.01594684 | 0.01827683 | 0.00233000 | 1153 | 22 |
| allocation_exposure_router | 1175 | 0.776877 | 0.752210 | 0.772317 | 0.776877 | 93218.63 | 739885.49 | 0.01772769 | 0.02140431 | 6718938.53 | 1175 | 0 | 0.01347609 | 0.06923359 | -0.01185775 | 0.01827683 | 0.00641909 | 1175 | 0 |
| weighted_ladder_history_v2 | 1175 | 3.520130 | 2.178656 | 2.926504 | 4.198699 | 214674.96 | 1210264.30 | 0.02899799 | 0.02512942 | 9515717.30 | 1175 | 0 | 0.01898901 | 0.07067440 | 0.00191233 | 0.01827683 | 0.02018917 | 1157 | 18 |
| weighted_ladder_history_v3 | 1175 | 2.547241 | 1.688999 | 2.142402 | 2.922851 | 154709.92 | 984179.44 | 0.02358098 | 0.02285767 | 8242305.55 | 1175 | 0 | 0.01533941 | 0.06997657 | -0.00400999 | 0.01827683 | 0.01426684 | 1157 | 18 |
| allocation_b_curve_expert | 1175 | 0.869391 | 0.786470 | 0.838279 | 0.869391 | 98422.42 | 747941.11 | 0.01792070 | 0.01335339 | 6818265.29 | 1175 | 0 | 0.01101875 | 0.06295447 | -0.00426370 | 0.01827683 | 0.01401313 | 1175 | 0 |
### b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 145 | 0.880015 | 0.880015 | 0.880015 | 0.880015 | 215252.92 | 1632057.48 | 0.01532123 | 0.02340349 | 12686106.52 | 145 | 0 | 0.02340349 | 0.08841790 | -0.02337052 | 0.02569202 | 0.00232150 | 0 | 145 |
| bucket_empirical | 145 | 4.111425 | 2.378077 | 3.194709 | 4.586497 | 504711.56 | 3529267.94 | 0.03313163 | 0.03140993 | 25440637.05 | 145 | 0 | 0.03140993 | 0.09407058 | 0.00750237 | 0.02569202 | 0.03319440 | 141 | 4 |
| weighted_ladder_history | 145 | 2.260960 | 1.616844 | 2.033669 | 2.403120 | 247746.11 | 2077690.96 | 0.01950469 | 0.02195019 | 15444921.05 | 145 | 0 | 0.02195019 | 0.08454680 | -0.00588818 | 0.02569202 | 0.01980385 | 141 | 4 |
| selector_managed_production | 145 | 0.880015 | 0.880015 | 0.880015 | 0.880015 | 215252.92 | 1632057.48 | 0.01532123 | 0.02340349 | 12686106.52 | 145 | 0 | 0.02340349 | 0.08841790 | -0.02337052 | 0.02569202 | 0.00232150 | 0 | 145 |
| residual_surface_production | 145 | 0.843175 | 0.843175 | 0.843175 | 0.843175 | 210859.78 | 1606935.03 | 0.01508539 | 0.02296720 | 12504439.34 | 145 | 0 | 0.02296720 | 0.08607904 | -0.02292486 | 0.02569202 | 0.00276717 | 145 | 0 |
| allocation_high_capital_structural_router_v14 | 145 | 0.830818 | 0.727370 | 0.761853 | 0.849013 | 111485.84 | 874020.78 | 0.00820502 | 0.01052777 | 6756086.29 | 145 | 0 | 0.01052777 | 0.02992440 | -0.00902417 | 0.02569202 | 0.01666785 | 145 | 0 |
| residual_surface_challenger | 145 | 0.822993 | 0.822993 | 0.822993 | 0.822993 | 210781.42 | 1606853.67 | 0.01508462 | 0.02296433 | 12504439.34 | 145 | 0 | 0.02296433 | 0.08607903 | -0.02292199 | 0.02569202 | 0.00277004 | 141 | 4 |
| allocation_exposure_router | 145 | 0.764366 | 0.764366 | 0.764366 | 0.764366 | 175967.82 | 1396474.30 | 0.01310965 | 0.01989481 | 11178686.07 | 145 | 0 | 0.01989481 | 0.08285010 | -0.01801298 | 0.02569202 | 0.00767904 | 145 | 0 |
| weighted_ladder_history_v2 | 145 | 2.658703 | 1.842376 | 2.335243 | 2.862396 | 286599.76 | 2286308.19 | 0.02146312 | 0.02339246 | 16800606.25 | 145 | 0 | 0.02339246 | 0.08499456 | -0.00249778 | 0.02569202 | 0.02319425 | 141 | 4 |
| weighted_ladder_history_v3 | 145 | 1.806024 | 1.338641 | 1.666656 | 1.871269 | 207981.70 | 1837410.79 | 0.01724902 | 0.02049236 | 13951499.37 | 145 | 0 | 0.02049236 | 0.08459948 | -0.00972284 | 0.02569202 | 0.01596919 | 141 | 4 |
| allocation_b_curve_expert | 145 | 0.927077 | 0.816000 | 0.866613 | 0.927077 | 122775.39 | 1043332.88 | 0.00979447 | 0.01403253 | 8521607.45 | 145 | 0 | 0.01403253 | 0.05123487 | -0.01169583 | 0.02569202 | 0.01399619 | 145 | 0 |
### none

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| bucket_empirical | 4342 | 2.756223 | 1.937772 | 2.417882 | 2.917476 | 3637.74 | 14072.01 | 0.02024391 | 0.03477876 | 119760.09 | 4342 | 0 | 0.03466130 | 0.09254779 | 0.00228000 | 0.03495139 | 0.03723138 | 4213 | 129 |
| weighted_ladder_history | 4342 | 1.934424 | 1.465243 | 1.736248 | 2.043165 | 2384.53 | 10511.96 | 0.01512245 | 0.02662258 | 91897.81 | 4342 | 0 | 0.02669071 | 0.08704020 | -0.01005928 | 0.03495139 | 0.02489210 | 4213 | 129 |
| selector_managed_production | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| residual_surface_production | 4342 | 0.843932 | 0.843391 | 0.843932 | 0.843932 | 1629.33 | 7813.63 | 0.01124065 | 0.02616952 | 66209.80 | 4342 | 0 | 0.02572312 | 0.07523241 | -0.02526452 | 0.03495139 | 0.00968687 | 4342 | 0 |
| allocation_high_capital_structural_router_v14 | 4342 | 0.843840 | 0.843299 | 0.843840 | 0.843840 | 1628.44 | 7808.23 | 0.01123288 | 0.02616860 | 66155.88 | 4342 | 0 | 0.02572204 | 0.07523209 | -0.02526344 | 0.03495139 | 0.00968795 | 4342 | 0 |
| residual_surface_challenger | 4342 | 0.808678 | 0.808137 | 0.808678 | 0.808678 | 1614.62 | 7797.82 | 0.01121790 | 0.02614657 | 66209.76 | 4342 | 0 | 0.02569864 | 0.07523101 | -0.02523976 | 0.03495139 | 0.00971162 | 4286 | 56 |
| allocation_exposure_router | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |
| weighted_ladder_history_v2 | 4342 | 2.243435 | 1.652632 | 1.985342 | 2.390191 | 2647.69 | 11000.59 | 0.01582539 | 0.02798358 | 95394.19 | 4342 | 0 | 0.02811519 | 0.08771993 | -0.00669105 | 0.03495139 | 0.02826033 | 4213 | 129 |
| weighted_ladder_history_v3 | 4342 | 1.552282 | 1.224342 | 1.425717 | 1.617348 | 2125.64 | 10028.16 | 0.01442645 | 0.02534774 | 88994.99 | 4342 | 0 | 0.02533727 | 0.08688015 | -0.01425332 | 0.03495139 | 0.02069807 | 4213 | 129 |
| allocation_b_curve_expert | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |

## By b_rank_pct

### b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 148 | 0.941276 | 0.941276 | 0.941276 | 0.941276 | 33050.27 | 162787.58 | 0.02589115 | 0.02530482 | 1274115.85 | 148 | 0 | 0.02530482 | 0.08889478 | -0.02530482 | 0.02758070 | 0.00227588 | 0 | 148 |
| bucket_empirical | 148 | 2.397822 | 1.958841 | 2.243303 | 2.397822 | 48848.22 | 194482.56 | 0.03093220 | 0.03078589 | 1283285.99 | 148 | 0 | 0.03078589 | 0.09242732 | 0.00732845 | 0.02758070 | 0.03490914 | 144 | 4 |
| weighted_ladder_history | 148 | 1.349365 | 1.271401 | 1.349365 | 1.349365 | 27079.86 | 138791.32 | 0.02207458 | 0.02182111 | 1013871.97 | 148 | 0 | 0.02182111 | 0.08459278 | -0.00731440 | 0.02758070 | 0.02026630 | 144 | 4 |
| selector_managed_production | 148 | 0.941276 | 0.941276 | 0.941276 | 0.941276 | 33050.27 | 162787.58 | 0.02589115 | 0.02530482 | 1274115.85 | 148 | 0 | 0.02530482 | 0.08889478 | -0.02530482 | 0.02758070 | 0.00227588 | 0 | 148 |
| residual_surface_production | 148 | 0.888867 | 0.888867 | 0.888867 | 0.888867 | 32052.12 | 157918.62 | 0.02511675 | 0.02454595 | 1241094.35 | 148 | 0 | 0.02454595 | 0.08611874 | -0.02454595 | 0.02758070 | 0.00303475 | 148 | 0 |
| allocation_high_capital_structural_router_v14 | 148 | 0.765332 | 0.765332 | 0.765332 | 0.765332 | 20804.59 | 95944.22 | 0.01525980 | 0.01470966 | 740226.88 | 148 | 0 | 0.01470966 | 0.04709917 | -0.01470966 | 0.02758070 | 0.01287104 | 148 | 0 |
| residual_surface_challenger | 148 | 0.866522 | 0.866522 | 0.866522 | 0.866522 | 32022.59 | 157887.99 | 0.02511188 | 0.02454067 | 1241094.35 | 148 | 0 | 0.02454067 | 0.08611872 | -0.02454067 | 0.02758070 | 0.00304003 | 144 | 4 |
| allocation_exposure_router | 148 | 0.780614 | 0.780614 | 0.780614 | 0.780614 | 25227.71 | 134722.06 | 0.02142737 | 0.02114622 | 1109302.53 | 148 | 0 | 0.02114622 | 0.08302688 | -0.01985369 | 0.02758070 | 0.00772701 | 148 | 0 |
| weighted_ladder_history_v2 | 148 | 1.660493 | 1.533798 | 1.657144 | 1.660493 | 30791.39 | 148051.85 | 0.02354745 | 0.02333266 | 1036616.83 | 148 | 0 | 0.02333266 | 0.08493510 | -0.00389282 | 0.02758070 | 0.02368788 | 144 | 4 |
| weighted_ladder_history_v3 | 148 | 1.008916 | 0.970809 | 1.008916 | 1.008916 | 24040.03 | 130307.10 | 0.02072518 | 0.02038366 | 1031549.34 | 148 | 0 | 0.02038366 | 0.08471829 | -0.01120940 | 0.02758070 | 0.01637130 | 144 | 4 |
| allocation_b_curve_expert | 148 | 0.652904 | 0.652904 | 0.652904 | 0.652904 | 16252.14 | 94225.68 | 0.01498647 | 0.01426026 | 768646.13 | 148 | 0 | 0.01426026 | 0.04652114 | -0.00952691 | 0.02758070 | 0.01805379 | 148 | 0 |
### b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 782 | 0.915593 | 0.915593 | 0.915593 | 0.915593 | 42555.80 | 266381.95 | 0.01288990 | 0.02575445 | 1956831.54 | 782 | 0 | 0.01563552 | 0.05964913 | -0.01563544 | 0.01679448 | 0.00115904 | 0 | 782 |
| bucket_empirical | 782 | 4.000337 | 2.404925 | 3.356781 | 4.447812 | 121596.91 | 486152.15 | 0.02352432 | 0.02875534 | 2892478.50 | 782 | 0 | 0.02280727 | 0.06420895 | 0.00988228 | 0.01679448 | 0.02667676 | 770 | 12 |
| weighted_ladder_history | 782 | 2.650708 | 1.831978 | 2.319060 | 2.978617 | 58531.96 | 324228.78 | 0.01568904 | 0.02260540 | 2074179.42 | 782 | 0 | 0.01507821 | 0.05605582 | 0.00079478 | 0.01679448 | 0.01758926 | 770 | 12 |
| selector_managed_production | 782 | 0.915593 | 0.915593 | 0.915593 | 0.915593 | 42555.80 | 266381.95 | 0.01288990 | 0.02575445 | 1956831.54 | 782 | 0 | 0.01563552 | 0.05964913 | -0.01563544 | 0.01679448 | 0.00115904 | 0 | 782 |
| residual_surface_production | 782 | 0.794950 | 0.782601 | 0.788995 | 0.794950 | 38550.11 | 240661.58 | 0.01164532 | 0.02389100 | 1804994.81 | 782 | 0 | 0.01423353 | 0.05664367 | -0.01422799 | 0.01679448 | 0.00256650 | 782 | 0 |
| allocation_high_capital_structural_router_v14 | 782 | 0.663696 | 0.651347 | 0.657741 | 0.663696 | 27736.00 | 174130.48 | 0.00842596 | 0.01533476 | 1438184.02 | 782 | 0 | 0.00975509 | 0.04592652 | -0.00794322 | 0.01679448 | 0.00885127 | 782 | 0 |
| residual_surface_challenger | 782 | 0.757711 | 0.745361 | 0.751755 | 0.757711 | 38461.14 | 240576.69 | 0.01164122 | 0.02388231 | 1804994.81 | 782 | 0 | 0.01422672 | 0.05664363 | -0.01422117 | 0.01679448 | 0.00257331 | 768 | 14 |
| allocation_exposure_router | 782 | 0.722505 | 0.710014 | 0.716550 | 0.722505 | 24802.02 | 190746.36 | 0.00922999 | 0.02023900 | 1499064.93 | 782 | 0 | 0.01161685 | 0.05382965 | -0.01019622 | 0.01679448 | 0.00659826 | 782 | 0 |
| weighted_ladder_history_v2 | 782 | 3.065393 | 2.038755 | 2.656538 | 3.471152 | 71721.53 | 369116.88 | 0.01786112 | 0.02377330 | 2257938.10 | 782 | 0 | 0.01684388 | 0.05677770 | 0.00346518 | 0.01679448 | 0.02025967 | 770 | 12 |
| weighted_ladder_history_v3 | 782 | 2.142266 | 1.549958 | 1.881707 | 2.366088 | 44204.08 | 273363.97 | 0.01322775 | 0.02152170 | 1897665.45 | 782 | 0 | 0.01322073 | 0.05573587 | -0.00245735 | 0.01679448 | 0.01433713 | 770 | 12 |
| allocation_b_curve_expert | 782 | 0.735001 | 0.706544 | 0.728437 | 0.735001 | 20872.22 | 174764.00 | 0.00845662 | 0.01220718 | 1349308.59 | 782 | 0 | 0.00871685 | 0.04245752 | -0.00198961 | 0.01679448 | 0.01480487 | 782 | 0 |
### b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 538 | 0.871997 | 0.871997 | 0.871997 | 0.871997 | 253852.17 | 1889713.22 | 0.02103809 | 0.02723167 | 16298830.75 | 538 | 0 | 0.02104186 | 0.09316906 | -0.02102817 | 0.02243000 | 0.00140182 | 0 | 538 |
| bucket_empirical | 538 | 4.920445 | 2.680192 | 3.864386 | 6.151782 | 592341.11 | 3385763.00 | 0.03769355 | 0.03209670 | 24723126.00 | 538 | 0 | 0.02990058 | 0.09643534 | 0.00638263 | 0.02243000 | 0.02881263 | 528 | 10 |
| weighted_ladder_history | 538 | 3.495320 | 2.079830 | 2.834814 | 4.248720 | 388906.50 | 2504417.81 | 0.02788157 | 0.02531869 | 19277225.32 | 538 | 0 | 0.02162355 | 0.09005304 | -0.00440046 | 0.02243000 | 0.01802953 | 528 | 10 |
| selector_managed_production | 538 | 0.871997 | 0.871997 | 0.871997 | 0.871997 | 253852.17 | 1889713.22 | 0.02103809 | 0.02723167 | 16298830.75 | 538 | 0 | 0.02104186 | 0.09316906 | -0.02102817 | 0.02243000 | 0.00140182 | 0 | 538 |
| residual_surface_production | 538 | 0.783184 | 0.783184 | 0.783184 | 0.783184 | 248193.46 | 1853225.50 | 0.02063188 | 0.02640459 | 16108801.79 | 538 | 0 | 0.02036996 | 0.09218917 | -0.02033986 | 0.02243000 | 0.00209014 | 538 | 0 |
| allocation_high_capital_structural_router_v14 | 538 | 0.760627 | 0.694370 | 0.729232 | 0.765531 | 199283.86 | 1509222.83 | 0.01680211 | 0.01442316 | 13755049.09 | 538 | 0 | 0.01414897 | 0.07866319 | -0.01104673 | 0.02243000 | 0.01138326 | 538 | 0 |
| residual_surface_challenger | 538 | 0.749891 | 0.749891 | 0.749891 | 0.749891 | 248069.33 | 1853111.97 | 0.02063061 | 0.02639899 | 16108801.79 | 538 | 0 | 0.02036518 | 0.09218915 | -0.02033507 | 0.02243000 | 0.00209492 | 526 | 12 |
| allocation_exposure_router | 538 | 0.852537 | 0.816819 | 0.851235 | 0.852537 | 214966.62 | 1715038.23 | 0.01909345 | 0.02323588 | 15297420.60 | 538 | 0 | 0.01790850 | 0.09003788 | -0.01593176 | 0.02243000 | 0.00649824 | 538 | 0 |
| weighted_ladder_history_v2 | 538 | 3.948935 | 2.291373 | 3.159553 | 4.896056 | 441847.23 | 2722910.48 | 0.03031404 | 0.02650735 | 20374274.68 | 538 | 0 | 0.02329382 | 0.09038872 | -0.00153338 | 0.02243000 | 0.02089661 | 528 | 10 |
| weighted_ladder_history_v3 | 538 | 2.936113 | 1.796673 | 2.393109 | 3.448705 | 329691.30 | 2247332.31 | 0.02501945 | 0.02412918 | 17987335.80 | 538 | 0 | 0.01980778 | 0.09004490 | -0.00780651 | 0.02243000 | 0.01462349 | 528 | 10 |
| allocation_b_curve_expert | 538 | 1.080280 | 0.910603 | 1.005574 | 1.080280 | 217707.63 | 1660685.17 | 0.01848834 | 0.01745534 | 14911796.78 | 538 | 0 | 0.01517690 | 0.08211650 | -0.00957226 | 0.02243000 | 0.01285774 | 538 | 0 |
### none

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| bucket_empirical | 4342 | 2.756223 | 1.937772 | 2.417882 | 2.917476 | 3637.74 | 14072.01 | 0.02024391 | 0.03477876 | 119760.09 | 4342 | 0 | 0.03466130 | 0.09254779 | 0.00228000 | 0.03495139 | 0.03723138 | 4213 | 129 |
| weighted_ladder_history | 4342 | 1.934424 | 1.465243 | 1.736248 | 2.043165 | 2384.53 | 10511.96 | 0.01512245 | 0.02662258 | 91897.81 | 4342 | 0 | 0.02669071 | 0.08704020 | -0.01005928 | 0.03495139 | 0.02489210 | 4213 | 129 |
| selector_managed_production | 4342 | 0.939978 | 0.939978 | 0.939978 | 0.939978 | 2303.02 | 11324.72 | 0.01629168 | 0.03248653 | 98571.92 | 4342 | 0 | 0.03230944 | 0.09464375 | -0.03230816 | 0.03495139 | 0.00264322 | 0 | 4342 |
| residual_surface_production | 4342 | 0.843932 | 0.843391 | 0.843932 | 0.843932 | 1629.33 | 7813.63 | 0.01124065 | 0.02616952 | 66209.80 | 4342 | 0 | 0.02572312 | 0.07523241 | -0.02526452 | 0.03495139 | 0.00968687 | 4342 | 0 |
| allocation_high_capital_structural_router_v14 | 4342 | 0.843840 | 0.843299 | 0.843840 | 0.843840 | 1628.44 | 7808.23 | 0.01123288 | 0.02616860 | 66155.88 | 4342 | 0 | 0.02572204 | 0.07523209 | -0.02526344 | 0.03495139 | 0.00968795 | 4342 | 0 |
| residual_surface_challenger | 4342 | 0.808678 | 0.808137 | 0.808678 | 0.808678 | 1614.62 | 7797.82 | 0.01121790 | 0.02614657 | 66209.76 | 4342 | 0 | 0.02569864 | 0.07523101 | -0.02523976 | 0.03495139 | 0.00971162 | 4286 | 56 |
| allocation_exposure_router | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |
| weighted_ladder_history_v2 | 4342 | 2.243435 | 1.652632 | 1.985342 | 2.390191 | 2647.69 | 11000.59 | 0.01582539 | 0.02798358 | 95394.19 | 4342 | 0 | 0.02811519 | 0.08771993 | -0.00669105 | 0.03495139 | 0.02826033 | 4213 | 129 |
| weighted_ladder_history_v3 | 4342 | 1.552282 | 1.224342 | 1.425717 | 1.617348 | 2125.64 | 10028.16 | 0.01442645 | 0.02534774 | 88994.99 | 4342 | 0 | 0.02533727 | 0.08688015 | -0.01425332 | 0.03495139 | 0.02069807 | 4213 | 129 |
| allocation_b_curve_expert | 4342 | 0.843134 | 0.832982 | 0.843028 | 0.843134 | 1555.40 | 7289.37 | 0.01048645 | 0.02353725 | 62027.91 | 4342 | 0 | 0.02322833 | 0.07117987 | -0.01805606 | 0.03495139 | 0.01689532 | 4342 | 0 |

## By bucket

### extreme_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 179 | 0.900626 | 0.900626 | 0.900626 | 0.900626 | 1153.87 | 1250.09 | 0.00038575 | 0.00040610 | 5426.65 | 179 | 0 | 0.00040945 | 0.00066161 | -0.00040945 | 0.00043417 | 0.00002472 | 0 | 179 |
| bucket_empirical | 179 | 2.110235 | 1.837687 | 2.093719 | 2.110235 | 1426.77 | 1490.14 | 0.00045983 | 0.00046019 | 4393.10 | 179 | 0 | 0.00045943 | 0.00060880 | 0.00013814 | 0.00043417 | 0.00057231 | 174 | 5 |
| weighted_ladder_history | 179 | 1.250430 | 1.207596 | 1.250430 | 1.250430 | 1007.56 | 1087.06 | 0.00033544 | 0.00033227 | 4390.58 | 179 | 0 | 0.00034574 | 0.00056487 | -0.00004670 | 0.00043417 | 0.00038747 | 174 | 5 |
| selector_managed_production | 179 | 0.900626 | 0.900626 | 0.900626 | 0.900626 | 1153.87 | 1250.09 | 0.00038575 | 0.00040610 | 5426.65 | 179 | 0 | 0.00040945 | 0.00066161 | -0.00040945 | 0.00043417 | 0.00002472 | 0 | 179 |
| residual_surface_production | 179 | 0.900626 | 0.900626 | 0.900626 | 0.900626 | 1153.87 | 1250.09 | 0.00038575 | 0.00040610 | 5426.65 | 179 | 0 | 0.00040945 | 0.00066161 | -0.00040945 | 0.00043417 | 0.00002472 | 179 | 0 |
| allocation_high_capital_structural_router_v14 | 179 | 0.900626 | 0.900626 | 0.900626 | 0.900626 | 1153.87 | 1250.09 | 0.00038575 | 0.00040610 | 5426.65 | 179 | 0 | 0.00040945 | 0.00066161 | -0.00040945 | 0.00043417 | 0.00002472 | 179 | 0 |
| residual_surface_challenger | 179 | 0.636819 | 0.636819 | 0.636819 | 0.636819 | 940.40 | 1024.89 | 0.00031626 | 0.00033704 | 4905.09 | 179 | 0 | 0.00033781 | 0.00058368 | -0.00033150 | 0.00043417 | 0.00010266 | 179 | 0 |
| allocation_exposure_router | 179 | 0.630356 | 0.630356 | 0.630356 | 0.630356 | 957.12 | 1042.03 | 0.00032155 | 0.00034234 | 5152.26 | 179 | 0 | 0.00034455 | 0.00061732 | -0.00033824 | 0.00043417 | 0.00009593 | 179 | 0 |
| weighted_ladder_history_v2 | 179 | 1.503666 | 1.413982 | 1.503666 | 1.503666 | 1121.53 | 1207.02 | 0.00037246 | 0.00036765 | 4251.43 | 179 | 0 | 0.00038016 | 0.00057056 | 0.00000888 | 0.00043417 | 0.00044304 | 174 | 5 |
| weighted_ladder_history_v3 | 179 | 0.961699 | 0.955106 | 0.961699 | 0.961699 | 883.62 | 960.31 | 0.00029633 | 0.00029608 | 4589.89 | 179 | 0 | 0.00031047 | 0.00056524 | -0.00011555 | 0.00043417 | 0.00031862 | 174 | 5 |
| allocation_b_curve_expert | 179 | 0.630356 | 0.630356 | 0.630356 | 0.630356 | 957.12 | 1042.03 | 0.00032155 | 0.00034234 | 5152.26 | 179 | 0 | 0.00034455 | 0.00061732 | -0.00033824 | 0.00043417 | 0.00009593 | 179 | 0 |
### extreme_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 43 | 0.943932 | 0.943932 | 0.943932 | 0.943932 | 1873.48 | 2308.70 | 0.00040490 | 0.00038066 | 8776.60 | 43 | 0 | 0.00038066 | 0.00056821 | -0.00038066 | 0.00039536 | 0.00001471 | 0 | 43 |
| bucket_empirical | 43 | 1.801409 | 1.714220 | 1.801409 | 1.801409 | 1946.73 | 2285.70 | 0.00040086 | 0.00038886 | 6825.02 | 43 | 0 | 0.00038886 | 0.00049927 | 0.00014541 | 0.00039536 | 0.00054077 | 42 | 1 |
| weighted_ladder_history | 43 | 1.131769 | 1.131769 | 1.131769 | 1.131769 | 1423.63 | 1882.60 | 0.00033017 | 0.00030856 | 7211.02 | 43 | 0 | 0.00030856 | 0.00046800 | -0.00003117 | 0.00039536 | 0.00036419 | 42 | 1 |
| selector_managed_production | 43 | 0.943932 | 0.943932 | 0.943932 | 0.943932 | 1873.48 | 2308.70 | 0.00040490 | 0.00038066 | 8776.60 | 43 | 0 | 0.00038066 | 0.00056821 | -0.00038066 | 0.00039536 | 0.00001471 | 0 | 43 |
| residual_surface_production | 43 | 0.937003 | 0.937003 | 0.937003 | 0.937003 | 1854.00 | 2294.46 | 0.00040240 | 0.00037818 | 8721.60 | 43 | 0 | 0.00037818 | 0.00056546 | -0.00037818 | 0.00039536 | 0.00001718 | 43 | 0 |
| allocation_high_capital_structural_router_v14 | 43 | 0.937003 | 0.937003 | 0.937003 | 0.937003 | 1854.00 | 2294.46 | 0.00040240 | 0.00037818 | 8721.60 | 43 | 0 | 0.00037818 | 0.00056546 | -0.00037818 | 0.00039536 | 0.00001718 | 43 | 0 |
| residual_surface_challenger | 43 | 0.860094 | 0.860094 | 0.860094 | 0.860094 | 1752.38 | 2189.04 | 0.00038391 | 0.00036000 | 8555.56 | 43 | 0 | 0.00036000 | 0.00055378 | -0.00036000 | 0.00039536 | 0.00003536 | 42 | 1 |
| allocation_exposure_router | 43 | 0.830433 | 0.830433 | 0.830433 | 0.830433 | 1240.87 | 1705.01 | 0.00029902 | 0.00027571 | 7647.94 | 43 | 0 | 0.00027571 | 0.00047384 | -0.00010571 | 0.00039536 | 0.00028966 | 43 | 0 |
| weighted_ladder_history_v2 | 43 | 1.406705 | 1.385393 | 1.406705 | 1.406705 | 1615.10 | 2058.02 | 0.00036093 | 0.00034112 | 6982.45 | 43 | 0 | 0.00034112 | 0.00047365 | 0.00003389 | 0.00039536 | 0.00042926 | 42 | 1 |
| weighted_ladder_history_v3 | 43 | 0.830433 | 0.830433 | 0.830433 | 0.830433 | 1240.87 | 1705.01 | 0.00029902 | 0.00027571 | 7647.94 | 43 | 0 | 0.00027571 | 0.00047384 | -0.00010571 | 0.00039536 | 0.00028966 | 42 | 1 |
| allocation_b_curve_expert | 43 | 0.830433 | 0.830433 | 0.830433 | 0.830433 | 1240.87 | 1705.01 | 0.00029902 | 0.00027571 | 7647.94 | 43 | 0 | 0.00027571 | 0.00047384 | -0.00010571 | 0.00039536 | 0.00028966 | 43 | 0 |
### extreme_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 271 | 0.921366 | 0.921366 | 0.921366 | 0.921366 | 3830.79 | 4407.80 | 0.00027503 | 0.00029719 | 21501.89 | 271 | 0 | 0.00026783 | 0.00042057 | -0.00026783 | 0.00028292 | 0.00001509 | 0 | 271 |
| bucket_empirical | 271 | 1.837552 | 1.755520 | 1.837552 | 1.837552 | 4466.97 | 4626.99 | 0.00028871 | 0.00030617 | 15967.45 | 271 | 0 | 0.00029671 | 0.00038129 | 0.00013950 | 0.00028292 | 0.00042241 | 267 | 4 |
| weighted_ladder_history | 271 | 1.247557 | 1.232171 | 1.247557 | 1.247557 | 3594.69 | 3979.05 | 0.00024828 | 0.00024844 | 16494.05 | 271 | 0 | 0.00023862 | 0.00034621 | 0.00002988 | 0.00028292 | 0.00031279 | 267 | 4 |
| selector_managed_production | 271 | 0.921366 | 0.921366 | 0.921366 | 0.921366 | 3830.79 | 4407.80 | 0.00027503 | 0.00029719 | 21501.89 | 271 | 0 | 0.00026783 | 0.00042057 | -0.00026783 | 0.00028292 | 0.00001509 | 0 | 271 |
| residual_surface_production | 271 | 0.902963 | 0.902963 | 0.902963 | 0.902963 | 3786.77 | 4365.42 | 0.00027239 | 0.00029519 | 21501.89 | 271 | 0 | 0.00026540 | 0.00041997 | -0.00026540 | 0.00028292 | 0.00001752 | 271 | 0 |
| allocation_high_capital_structural_router_v14 | 271 | 0.902963 | 0.902963 | 0.902963 | 0.902963 | 3786.77 | 4365.42 | 0.00027239 | 0.00029519 | 21501.89 | 271 | 0 | 0.00026540 | 0.00041997 | -0.00026540 | 0.00028292 | 0.00001752 | 271 | 0 |
| residual_surface_challenger | 271 | 0.740207 | 0.740207 | 0.740207 | 0.740207 | 3325.51 | 3938.59 | 0.00024575 | 0.00026648 | 20884.07 | 271 | 0 | 0.00023777 | 0.00040214 | -0.00023777 | 0.00028292 | 0.00004515 | 267 | 4 |
| allocation_exposure_router | 271 | 0.936610 | 0.934492 | 0.936610 | 0.936610 | 3092.51 | 3548.73 | 0.00022143 | 0.00022604 | 16615.05 | 271 | 0 | 0.00021022 | 0.00034009 | -0.00002759 | 0.00028292 | 0.00025532 | 271 | 0 |
| weighted_ladder_history_v2 | 271 | 1.503702 | 1.469966 | 1.503702 | 1.503702 | 4003.86 | 4330.34 | 0.00027020 | 0.00027089 | 16602.14 | 271 | 0 | 0.00026357 | 0.00035866 | 0.00007701 | 0.00028292 | 0.00035992 | 267 | 4 |
| weighted_ladder_history_v3 | 271 | 0.936610 | 0.934492 | 0.936610 | 0.936610 | 3092.51 | 3548.73 | 0.00022143 | 0.00022604 | 16615.05 | 271 | 0 | 0.00021022 | 0.00034009 | -0.00002759 | 0.00028292 | 0.00025532 | 267 | 4 |
| allocation_b_curve_expert | 271 | 0.936610 | 0.934492 | 0.936610 | 0.936610 | 3092.51 | 3548.73 | 0.00022143 | 0.00022604 | 16615.05 | 271 | 0 | 0.00021022 | 0.00034009 | -0.00002759 | 0.00028292 | 0.00025532 | 271 | 0 |
### extreme_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 42 | 0.906986 | 0.906986 | 0.906986 | 0.906986 | 5697.73 | 7123.43 | 0.00023704 | 0.00023163 | 32449.89 | 42 | 0 | 0.00023163 | 0.00035506 | -0.00023163 | 0.00024631 | 0.00001468 | 0 | 42 |
| bucket_empirical | 42 | 1.919287 | 1.834518 | 1.919287 | 1.919287 | 7225.31 | 7767.13 | 0.00025846 | 0.00026009 | 23874.60 | 42 | 0 | 0.00026009 | 0.00032140 | 0.00011283 | 0.00024631 | 0.00035914 | 41 | 1 |
| weighted_ladder_history | 42 | 1.100920 | 1.100920 | 1.100920 | 1.100920 | 4801.11 | 6381.28 | 0.00021234 | 0.00019569 | 27113.78 | 42 | 0 | 0.00019569 | 0.00029762 | -0.00002104 | 0.00024631 | 0.00022528 | 41 | 1 |
| selector_managed_production | 42 | 0.906986 | 0.906986 | 0.906986 | 0.906986 | 5697.73 | 7123.43 | 0.00023704 | 0.00023163 | 32449.89 | 42 | 0 | 0.00023163 | 0.00035506 | -0.00023163 | 0.00024631 | 0.00001468 | 0 | 42 |
| residual_surface_production | 42 | 0.894107 | 0.894107 | 0.894107 | 0.894107 | 5631.02 | 7088.16 | 0.00023586 | 0.00022952 | 32449.89 | 42 | 0 | 0.00022952 | 0.00035229 | -0.00022952 | 0.00024631 | 0.00001679 | 42 | 0 |
| allocation_high_capital_structural_router_v14 | 42 | 0.894107 | 0.894107 | 0.894107 | 0.894107 | 5631.02 | 7088.16 | 0.00023586 | 0.00022952 | 32449.89 | 42 | 0 | 0.00022952 | 0.00035229 | -0.00022952 | 0.00024631 | 0.00001679 | 42 | 0 |
| residual_surface_challenger | 42 | 0.824431 | 0.824431 | 0.824431 | 0.824431 | 5360.50 | 6807.28 | 0.00022652 | 0.00021961 | 32155.71 | 42 | 0 | 0.00021961 | 0.00034605 | -0.00021961 | 0.00024631 | 0.00002670 | 41 | 1 |
| allocation_exposure_router | 42 | 0.818163 | 0.818163 | 0.818163 | 0.818163 | 4115.59 | 5731.14 | 0.00019071 | 0.00017681 | 27825.47 | 42 | 0 | 0.00017681 | 0.00030135 | -0.00006633 | 0.00024631 | 0.00017998 | 42 | 0 |
| weighted_ladder_history_v2 | 42 | 1.361515 | 1.361515 | 1.361515 | 1.361515 | 5675.03 | 7027.37 | 0.00023384 | 0.00021559 | 27311.76 | 42 | 0 | 0.00021559 | 0.00030068 | 0.00001870 | 0.00024631 | 0.00026501 | 41 | 1 |
| weighted_ladder_history_v3 | 42 | 0.818163 | 0.818163 | 0.818163 | 0.818163 | 4115.59 | 5731.14 | 0.00019071 | 0.00017681 | 27825.47 | 42 | 0 | 0.00017681 | 0.00030135 | -0.00006633 | 0.00024631 | 0.00017998 | 41 | 1 |
| allocation_b_curve_expert | 42 | 0.818163 | 0.818163 | 0.818163 | 0.818163 | 4115.59 | 5731.14 | 0.00019071 | 0.00017681 | 27825.47 | 42 | 0 | 0.00017681 | 0.00030135 | -0.00006633 | 0.00024631 | 0.00017998 | 42 | 0 |
### extreme_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 249 | 0.942893 | 0.942893 | 0.942893 | 0.942893 | 599.70 | 578.69 | 0.00054050 | 0.00060970 | 1987.90 | 249 | 0 | 0.00056918 | 0.00075692 | -0.00056918 | 0.00059235 | 0.00002317 | 0 | 249 |
| bucket_empirical | 249 | 1.200416 | 1.191141 | 1.200416 | 1.200416 | 514.65 | 471.19 | 0.00044009 | 0.00043270 | 1425.87 | 249 | 0 | 0.00043641 | 0.00057156 | 0.00005714 | 0.00059235 | 0.00064949 | 241 | 8 |
| weighted_ladder_history | 249 | 0.827758 | 0.827758 | 0.827758 | 0.827758 | 415.88 | 382.87 | 0.00035760 | 0.00037721 | 1496.67 | 249 | 0 | 0.00035965 | 0.00054395 | -0.00009420 | 0.00059235 | 0.00049815 | 241 | 8 |
| selector_managed_production | 249 | 0.942893 | 0.942893 | 0.942893 | 0.942893 | 599.70 | 578.69 | 0.00054050 | 0.00060970 | 1987.90 | 249 | 0 | 0.00056918 | 0.00075692 | -0.00056918 | 0.00059235 | 0.00002317 | 0 | 249 |
| residual_surface_production | 249 | 0.942893 | 0.942893 | 0.942893 | 0.942893 | 599.70 | 578.69 | 0.00054050 | 0.00060970 | 1987.90 | 249 | 0 | 0.00056918 | 0.00075692 | -0.00056918 | 0.00059235 | 0.00002317 | 249 | 0 |
| allocation_high_capital_structural_router_v14 | 249 | 0.942893 | 0.942893 | 0.942893 | 0.942893 | 599.70 | 578.69 | 0.00054050 | 0.00060970 | 1987.90 | 249 | 0 | 0.00056918 | 0.00075692 | -0.00056918 | 0.00059235 | 0.00002317 | 249 | 0 |
| residual_surface_challenger | 249 | 0.758062 | 0.758062 | 0.758062 | 0.758062 | 526.97 | 500.00 | 0.00046700 | 0.00053008 | 1855.83 | 249 | 0 | 0.00049566 | 0.00069016 | -0.00049553 | 0.00059235 | 0.00009682 | 249 | 0 |
| allocation_exposure_router | 249 | 0.656380 | 0.656380 | 0.656380 | 0.656380 | 382.64 | 355.80 | 0.00033231 | 0.00036673 | 1582.67 | 249 | 0 | 0.00033924 | 0.00055737 | -0.00018418 | 0.00059235 | 0.00040816 | 249 | 0 |
| weighted_ladder_history_v2 | 249 | 0.990875 | 0.990551 | 0.990875 | 0.990875 | 450.79 | 417.40 | 0.00038985 | 0.00039671 | 1434.67 | 249 | 0 | 0.00038816 | 0.00054524 | -0.00002095 | 0.00059235 | 0.00057139 | 241 | 8 |
| weighted_ladder_history_v3 | 249 | 0.656520 | 0.656520 | 0.656520 | 0.656520 | 382.70 | 355.95 | 0.00033246 | 0.00036684 | 1583.79 | 249 | 0 | 0.00033939 | 0.00055765 | -0.00018433 | 0.00059235 | 0.00040802 | 241 | 8 |
| allocation_b_curve_expert | 249 | 0.656380 | 0.656380 | 0.656380 | 0.656380 | 382.64 | 355.80 | 0.00033231 | 0.00036673 | 1582.67 | 249 | 0 | 0.00033924 | 0.00055737 | -0.00018418 | 0.00059235 | 0.00040816 | 249 | 0 |
### extreme_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 901 | 0.980641 | 0.980641 | 0.980641 | 0.980641 | 185.01 | 266.38 | 0.00230892 | 0.00728171 | 1347.07 | 901 | 0 | 0.00579963 | 0.01679139 | -0.00579963 | 0.00582458 | 0.00002495 | 0 | 901 |
| bucket_empirical | 901 | 4.308674 | 2.362361 | 3.383951 | 4.850963 | 457.39 | 550.96 | 0.00477565 | 0.00786826 | 2497.55 | 901 | 0 | 0.00648267 | 0.01610782 | -0.00064574 | 0.00582458 | 0.00517885 | 878 | 23 |
| weighted_ladder_history | 901 | 3.657464 | 2.144984 | 2.903637 | 4.147571 | 324.36 | 408.75 | 0.00354303 | 0.00734020 | 1864.75 | 901 | 0 | 0.00594818 | 0.01586537 | -0.00093614 | 0.00582458 | 0.00488845 | 878 | 23 |
| selector_managed_production | 901 | 0.980641 | 0.980641 | 0.980641 | 0.980641 | 185.01 | 266.38 | 0.00230892 | 0.00728171 | 1347.07 | 901 | 0 | 0.00579963 | 0.01679139 | -0.00579963 | 0.00582458 | 0.00002495 | 0 | 901 |
| residual_surface_production | 901 | 0.980641 | 0.980641 | 0.980641 | 0.980641 | 185.01 | 266.38 | 0.00230892 | 0.00728171 | 1347.07 | 901 | 0 | 0.00579963 | 0.01679139 | -0.00579963 | 0.00582458 | 0.00002495 | 901 | 0 |
| allocation_high_capital_structural_router_v14 | 901 | 0.980641 | 0.980641 | 0.980641 | 0.980641 | 185.01 | 266.38 | 0.00230892 | 0.00728171 | 1347.07 | 901 | 0 | 0.00579963 | 0.01679139 | -0.00579963 | 0.00582458 | 0.00002495 | 901 | 0 |
| residual_surface_challenger | 901 | 0.914240 | 0.914240 | 0.914240 | 0.914240 | 176.62 | 256.66 | 0.00222467 | 0.00719964 | 1327.86 | 901 | 0 | 0.00571618 | 0.01676253 | -0.00571618 | 0.00582458 | 0.00010841 | 901 | 0 |
| allocation_exposure_router | 901 | 0.961723 | 0.957271 | 0.961723 | 0.961723 | 182.20 | 264.29 | 0.00229084 | 0.00726849 | 1387.90 | 901 | 0 | 0.00578167 | 0.01677750 | -0.00543648 | 0.00582458 | 0.00038810 | 901 | 0 |
| weighted_ladder_history_v2 | 901 | 4.129552 | 2.334882 | 3.213866 | 4.785820 | 376.04 | 464.35 | 0.00402492 | 0.00773934 | 2061.04 | 901 | 0 | 0.00636407 | 0.01587596 | -0.00020661 | 0.00582458 | 0.00561797 | 878 | 23 |
| weighted_ladder_history_v3 | 901 | 3.013871 | 1.872862 | 2.488723 | 3.310418 | 261.69 | 342.20 | 0.00296613 | 0.00688735 | 1629.58 | 901 | 0 | 0.00547548 | 0.01590841 | -0.00184804 | 0.00582458 | 0.00397654 | 878 | 23 |
| allocation_b_curve_expert | 901 | 0.961723 | 0.957271 | 0.961723 | 0.961723 | 182.20 | 264.29 | 0.00229084 | 0.00726849 | 1387.90 | 901 | 0 | 0.00578167 | 0.01677750 | -0.00543648 | 0.00582458 | 0.00038810 | 901 | 0 |
### high_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 133 | 0.870214 | 0.870214 | 0.870214 | 0.870214 | 1424.56 | 2882.33 | 0.00090451 | 0.00096118 | 9970.64 | 133 | 0 | 0.00091165 | 0.00126570 | -0.00091163 | 0.00098095 | 0.00006932 | 0 | 133 |
| bucket_empirical | 133 | 1.551793 | 1.325611 | 1.534688 | 1.551793 | 1534.77 | 2251.32 | 0.00070649 | 0.00074112 | 7812.20 | 133 | 0 | 0.00068931 | 0.00095226 | 0.00013927 | 0.00098095 | 0.00112023 | 129 | 4 |
| weighted_ladder_history | 133 | 1.171188 | 1.078861 | 1.171188 | 1.171188 | 1171.49 | 2012.99 | 0.00063170 | 0.00066788 | 8116.36 | 133 | 0 | 0.00062257 | 0.00095255 | -0.00010169 | 0.00098095 | 0.00087927 | 129 | 4 |
| selector_managed_production | 133 | 0.870214 | 0.870214 | 0.870214 | 0.870214 | 1424.56 | 2882.33 | 0.00090451 | 0.00096118 | 9970.64 | 133 | 0 | 0.00091165 | 0.00126570 | -0.00091163 | 0.00098095 | 0.00006932 | 0 | 133 |
| residual_surface_production | 133 | 0.683933 | 0.683933 | 0.683933 | 0.683933 | 1112.06 | 2291.11 | 0.00071898 | 0.00078337 | 9230.40 | 133 | 0 | 0.00072525 | 0.00110267 | -0.00068271 | 0.00098095 | 0.00029824 | 133 | 0 |
| allocation_high_capital_structural_router_v14 | 133 | 0.683933 | 0.683933 | 0.683933 | 0.683933 | 1112.06 | 2291.11 | 0.00071898 | 0.00078337 | 9230.40 | 133 | 0 | 0.00072525 | 0.00110267 | -0.00068271 | 0.00098095 | 0.00029824 | 133 | 0 |
| residual_surface_challenger | 133 | 0.683933 | 0.683933 | 0.683933 | 0.683933 | 1112.06 | 2291.11 | 0.00071898 | 0.00078337 | 9230.40 | 133 | 0 | 0.00072525 | 0.00110267 | -0.00068271 | 0.00098095 | 0.00029824 | 133 | 0 |
| allocation_exposure_router | 133 | 0.663113 | 0.663113 | 0.663113 | 0.663113 | 1085.42 | 2208.46 | 0.00069304 | 0.00074821 | 9045.23 | 133 | 0 | 0.00069384 | 0.00106687 | -0.00065130 | 0.00098095 | 0.00032965 | 133 | 0 |
| weighted_ladder_history_v2 | 133 | 1.370379 | 1.220486 | 1.363996 | 1.370379 | 1345.35 | 2149.84 | 0.00067464 | 0.00070758 | 7978.20 | 133 | 0 | 0.00066107 | 0.00095124 | 0.00002858 | 0.00098095 | 0.00100953 | 129 | 4 |
| weighted_ladder_history_v3 | 133 | 0.953017 | 0.915522 | 0.953017 | 0.953017 | 1010.29 | 1923.69 | 0.00060368 | 0.00064173 | 8535.42 | 133 | 0 | 0.00060002 | 0.00097602 | -0.00025984 | 0.00098095 | 0.00072111 | 129 | 4 |
| allocation_b_curve_expert | 133 | 0.663113 | 0.663113 | 0.663113 | 0.663113 | 1085.42 | 2208.46 | 0.00069304 | 0.00074821 | 9045.23 | 133 | 0 | 0.00069384 | 0.00106687 | -0.00065130 | 0.00098095 | 0.00032965 | 133 | 0 |
### high_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 35 | 0.939117 | 0.939117 | 0.939117 | 0.939117 | 3893.50 | 6766.35 | 0.00097046 | 0.00100596 | 25108.24 | 35 | 0 | 0.00100596 | 0.00159032 | -0.00100596 | 0.00104603 | 0.00004007 | 0 | 35 |
| bucket_empirical | 35 | 2.205634 | 1.928865 | 2.181536 | 2.205634 | 6954.95 | 10061.78 | 0.00144310 | 0.00126818 | 44344.62 | 35 | 0 | 0.00126818 | 0.00177871 | 0.00076711 | 0.00104603 | 0.00181315 | 34 | 1 |
| weighted_ladder_history | 35 | 1.201575 | 1.201575 | 1.201575 | 1.201575 | 3372.44 | 5485.59 | 0.00078677 | 0.00085014 | 18588.87 | 35 | 0 | 0.00085014 | 0.00135624 | 0.00010049 | 0.00104603 | 0.00114652 | 34 | 1 |
| selector_managed_production | 35 | 0.939117 | 0.939117 | 0.939117 | 0.939117 | 3893.50 | 6766.35 | 0.00097046 | 0.00100596 | 25108.24 | 35 | 0 | 0.00100596 | 0.00159032 | -0.00100596 | 0.00104603 | 0.00004007 | 0 | 35 |
| residual_surface_production | 35 | 0.822847 | 0.822847 | 0.822847 | 0.822847 | 3550.53 | 6323.50 | 0.00090694 | 0.00094109 | 24952.75 | 35 | 0 | 0.00094109 | 0.00155847 | -0.00094109 | 0.00104603 | 0.00010494 | 35 | 0 |
| allocation_high_capital_structural_router_v14 | 35 | 0.822847 | 0.822847 | 0.822847 | 0.822847 | 3550.53 | 6323.50 | 0.00090694 | 0.00094109 | 24952.75 | 35 | 0 | 0.00094109 | 0.00155847 | -0.00094109 | 0.00104603 | 0.00010494 | 35 | 0 |
| residual_surface_challenger | 35 | 0.822847 | 0.822847 | 0.822847 | 0.822847 | 3550.53 | 6323.50 | 0.00090694 | 0.00094109 | 24952.75 | 35 | 0 | 0.00094109 | 0.00155847 | -0.00094109 | 0.00104603 | 0.00010494 | 35 | 0 |
| allocation_exposure_router | 35 | 0.793063 | 0.793063 | 0.793063 | 0.793063 | 3300.58 | 5630.37 | 0.00080753 | 0.00089196 | 22265.62 | 35 | 0 | 0.00089196 | 0.00147850 | -0.00089196 | 0.00104603 | 0.00015407 | 35 | 0 |
| weighted_ladder_history_v2 | 35 | 1.576766 | 1.562770 | 1.576766 | 1.576766 | 4506.80 | 6783.47 | 0.00097291 | 0.00101533 | 21494.06 | 35 | 0 | 0.00101533 | 0.00142064 | 0.00032619 | 0.00104603 | 0.00137222 | 34 | 1 |
| weighted_ladder_history_v3 | 35 | 0.816480 | 0.816480 | 0.816480 | 0.816480 | 2403.71 | 4377.36 | 0.00062782 | 0.00069884 | 19670.89 | 35 | 0 | 0.00069884 | 0.00134345 | -0.00015216 | 0.00104603 | 0.00089387 | 34 | 1 |
| allocation_b_curve_expert | 35 | 0.793063 | 0.793063 | 0.793063 | 0.793063 | 3300.58 | 5630.37 | 0.00080753 | 0.00089196 | 22265.62 | 35 | 0 | 0.00089196 | 0.00147850 | -0.00089196 | 0.00104603 | 0.00015407 | 35 | 0 |
### high_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 274 | 0.883514 | 0.883514 | 0.883514 | 0.883514 | 6195.47 | 12302.60 | 0.00042041 | 0.00072060 | 50791.75 | 274 | 0 | 0.00057581 | 0.00100211 | -0.00057561 | 0.00061581 | 0.00004021 | 0 | 274 |
| bucket_empirical | 274 | 2.744198 | 1.818239 | 2.463373 | 2.858228 | 13820.46 | 19110.82 | 0.00065306 | 0.00086918 | 79336.94 | 274 | 0 | 0.00077259 | 0.00123276 | 0.00043507 | 0.00061581 | 0.00105088 | 270 | 4 |
| weighted_ladder_history | 274 | 1.826911 | 1.434635 | 1.752331 | 1.936400 | 9010.76 | 13177.74 | 0.00045032 | 0.00069874 | 60780.45 | 274 | 0 | 0.00057479 | 0.00100027 | 0.00016488 | 0.00061581 | 0.00078069 | 270 | 4 |
| selector_managed_production | 274 | 0.883514 | 0.883514 | 0.883514 | 0.883514 | 6195.47 | 12302.60 | 0.00042041 | 0.00072060 | 50791.75 | 274 | 0 | 0.00057581 | 0.00100211 | -0.00057561 | 0.00061581 | 0.00004021 | 0 | 274 |
| residual_surface_production | 274 | 0.701955 | 0.666709 | 0.684957 | 0.701955 | 4572.34 | 9599.64 | 0.00032804 | 0.00062346 | 46961.41 | 274 | 0 | 0.00047362 | 0.00094673 | -0.00046579 | 0.00061581 | 0.00015002 | 274 | 0 |
| allocation_high_capital_structural_router_v14 | 274 | 0.701955 | 0.666709 | 0.684957 | 0.701955 | 4572.34 | 9599.64 | 0.00032804 | 0.00062346 | 46961.41 | 274 | 0 | 0.00047362 | 0.00094673 | -0.00046579 | 0.00061581 | 0.00015002 | 274 | 0 |
| residual_surface_challenger | 274 | 0.701955 | 0.666709 | 0.684957 | 0.701955 | 4572.34 | 9599.64 | 0.00032804 | 0.00062346 | 46961.41 | 274 | 0 | 0.00047362 | 0.00094673 | -0.00046579 | 0.00061581 | 0.00015002 | 274 | 0 |
| allocation_exposure_router | 274 | 0.699674 | 0.664428 | 0.682677 | 0.699674 | 4562.24 | 9514.71 | 0.00032514 | 0.00057998 | 46130.25 | 274 | 0 | 0.00046283 | 0.00090190 | -0.00045500 | 0.00061581 | 0.00016081 | 274 | 0 |
| weighted_ladder_history_v2 | 274 | 2.195197 | 1.613708 | 2.055701 | 2.304686 | 10836.40 | 15450.82 | 0.00052799 | 0.00077884 | 67073.39 | 274 | 0 | 0.00066253 | 0.00108414 | 0.00028497 | 0.00061581 | 0.00090079 | 270 | 4 |
| weighted_ladder_history_v3 | 274 | 1.410475 | 1.198892 | 1.367850 | 1.489043 | 7117.05 | 10802.34 | 0.00036914 | 0.00061824 | 53777.05 | 274 | 0 | 0.00048808 | 0.00093514 | 0.00002039 | 0.00061581 | 0.00063621 | 270 | 4 |
| allocation_b_curve_expert | 274 | 0.699674 | 0.664428 | 0.682677 | 0.699674 | 4562.24 | 9514.71 | 0.00032514 | 0.00057998 | 46130.25 | 274 | 0 | 0.00046283 | 0.00090190 | -0.00045500 | 0.00061581 | 0.00016081 | 274 | 0 |
### high_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 34 | 0.824708 | 0.824708 | 0.824708 | 0.824708 | 11452.05 | 22314.01 | 0.00032354 | 0.00053933 | 73158.88 | 34 | 0 | 0.00053933 | 0.00117585 | -0.00053906 | 0.00057965 | 0.00004059 | 0 | 34 |
| bucket_empirical | 34 | 4.622407 | 2.703371 | 3.578220 | 4.664726 | 45535.05 | 56051.92 | 0.00081273 | 0.00100482 | 186847.86 | 34 | 0 | 0.00100482 | 0.00145949 | 0.00068991 | 0.00057965 | 0.00126956 | 33 | 1 |
| weighted_ladder_history | 34 | 1.893250 | 1.501024 | 1.860040 | 1.893250 | 14119.73 | 21645.14 | 0.00031384 | 0.00053519 | 70241.78 | 34 | 0 | 0.00053519 | 0.00106551 | 0.00000280 | 0.00057965 | 0.00058245 | 33 | 1 |
| selector_managed_production | 34 | 0.824708 | 0.824708 | 0.824708 | 0.824708 | 11452.05 | 22314.01 | 0.00032354 | 0.00053933 | 73158.88 | 34 | 0 | 0.00053933 | 0.00117585 | -0.00053906 | 0.00057965 | 0.00004059 | 0 | 34 |
| residual_surface_production | 34 | 0.730381 | 0.730381 | 0.730381 | 0.730381 | 10165.12 | 20538.67 | 0.00029780 | 0.00051043 | 71602.25 | 34 | 0 | 0.00051043 | 0.00116485 | -0.00050820 | 0.00057965 | 0.00007146 | 34 | 0 |
| allocation_high_capital_structural_router_v14 | 34 | 0.730381 | 0.730381 | 0.730381 | 0.730381 | 10165.12 | 20538.67 | 0.00029780 | 0.00051043 | 71602.25 | 34 | 0 | 0.00051043 | 0.00116485 | -0.00050820 | 0.00057965 | 0.00007146 | 34 | 0 |
| residual_surface_challenger | 34 | 0.730381 | 0.730381 | 0.730381 | 0.730381 | 10165.12 | 20538.67 | 0.00029780 | 0.00051043 | 71602.25 | 34 | 0 | 0.00051043 | 0.00116485 | -0.00050820 | 0.00057965 | 0.00007146 | 34 | 0 |
| allocation_exposure_router | 34 | 0.725698 | 0.725698 | 0.725698 | 0.725698 | 10141.24 | 20337.78 | 0.00029489 | 0.00048983 | 71602.25 | 34 | 0 | 0.00048983 | 0.00109281 | -0.00048761 | 0.00057965 | 0.00009205 | 34 | 0 |
| weighted_ladder_history_v2 | 34 | 2.376200 | 1.783321 | 2.255630 | 2.376200 | 18857.51 | 26677.87 | 0.00038682 | 0.00061738 | 81371.18 | 34 | 0 | 0.00061738 | 0.00108364 | 0.00012579 | 0.00057965 | 0.00070544 | 33 | 1 |
| weighted_ladder_history_v3 | 34 | 1.375570 | 1.155963 | 1.375570 | 1.375570 | 9458.41 | 16773.93 | 0.00024321 | 0.00045589 | 62301.92 | 34 | 0 | 0.00045589 | 0.00107552 | -0.00013104 | 0.00057965 | 0.00044861 | 33 | 1 |
| allocation_b_curve_expert | 34 | 0.725698 | 0.725698 | 0.725698 | 0.725698 | 10141.24 | 20337.78 | 0.00029489 | 0.00048983 | 71602.25 | 34 | 0 | 0.00048983 | 0.00109281 | -0.00048761 | 0.00057965 | 0.00009205 | 34 | 0 |
### high_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 189 | 0.927011 | 0.927011 | 0.927011 | 0.927011 | 797.61 | 1508.99 | 0.00136881 | 0.00147556 | 5045.02 | 189 | 0 | 0.00152112 | 0.00219163 | -0.00152112 | 0.00158803 | 0.00006692 | 0 | 189 |
| bucket_empirical | 189 | 1.490427 | 1.370195 | 1.458786 | 1.490427 | 1039.24 | 1340.84 | 0.00121628 | 0.00121501 | 4049.16 | 189 | 0 | 0.00128414 | 0.00181384 | 0.00036411 | 0.00158803 | 0.00195214 | 184 | 5 |
| weighted_ladder_history | 189 | 1.162431 | 1.110878 | 1.150640 | 1.162431 | 813.72 | 1126.34 | 0.00102171 | 0.00106474 | 3817.57 | 189 | 0 | 0.00112504 | 0.00171797 | 0.00002117 | 0.00158803 | 0.00160920 | 184 | 5 |
| selector_managed_production | 189 | 0.927011 | 0.927011 | 0.927011 | 0.927011 | 797.61 | 1508.99 | 0.00136881 | 0.00147556 | 5045.02 | 189 | 0 | 0.00152112 | 0.00219163 | -0.00152112 | 0.00158803 | 0.00006692 | 0 | 189 |
| residual_surface_production | 189 | 0.703193 | 0.703193 | 0.703193 | 0.703193 | 634.63 | 1270.02 | 0.00115205 | 0.00125230 | 4735.12 | 189 | 0 | 0.00129929 | 0.00202538 | -0.00129298 | 0.00158803 | 0.00029506 | 189 | 0 |
| allocation_high_capital_structural_router_v14 | 189 | 0.703193 | 0.703193 | 0.703193 | 0.703193 | 634.63 | 1270.02 | 0.00115205 | 0.00125230 | 4735.12 | 189 | 0 | 0.00129929 | 0.00202538 | -0.00129298 | 0.00158803 | 0.00029506 | 189 | 0 |
| residual_surface_challenger | 189 | 0.703193 | 0.703193 | 0.703193 | 0.703193 | 634.63 | 1270.02 | 0.00115205 | 0.00125230 | 4735.12 | 189 | 0 | 0.00129929 | 0.00202538 | -0.00129298 | 0.00158803 | 0.00029506 | 189 | 0 |
| allocation_exposure_router | 189 | 0.675519 | 0.675519 | 0.675519 | 0.675519 | 608.11 | 1188.93 | 0.00107849 | 0.00118124 | 4526.16 | 189 | 0 | 0.00122704 | 0.00195421 | -0.00120928 | 0.00158803 | 0.00037876 | 189 | 0 |
| weighted_ladder_history_v2 | 189 | 1.388594 | 1.302822 | 1.366724 | 1.388594 | 956.39 | 1255.25 | 0.00113865 | 0.00117214 | 3830.06 | 189 | 0 | 0.00123267 | 0.00176188 | 0.00026849 | 0.00158803 | 0.00185652 | 184 | 5 |
| weighted_ladder_history_v3 | 189 | 0.908828 | 0.883181 | 0.908828 | 0.908828 | 658.95 | 1018.23 | 0.00092364 | 0.00097864 | 4020.44 | 189 | 0 | 0.00103621 | 0.00171517 | -0.00027893 | 0.00158803 | 0.00130911 | 184 | 5 |
| allocation_b_curve_expert | 189 | 0.675519 | 0.675519 | 0.675519 | 0.675519 | 608.11 | 1188.93 | 0.00107849 | 0.00118124 | 4526.16 | 189 | 0 | 0.00122704 | 0.00195421 | -0.00120928 | 0.00158803 | 0.00037876 | 189 | 0 |
### high_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 683 | 0.977945 | 0.977945 | 0.977945 | 0.977945 | 223.26 | 425.24 | 0.00359610 | 0.00801564 | 1642.31 | 683 | 0 | 0.00786865 | 0.01422144 | -0.00786865 | 0.00793624 | 0.00006759 | 0 | 683 |
| bucket_empirical | 683 | 2.867406 | 2.041694 | 2.591636 | 2.868370 | 663.03 | 819.79 | 0.00693261 | 0.00795009 | 3253.34 | 683 | 0 | 0.00800446 | 0.01203271 | 0.00156643 | 0.00793624 | 0.00950266 | 661 | 22 |
| weighted_ladder_history | 683 | 1.977220 | 1.645243 | 1.883939 | 1.977220 | 407.96 | 523.71 | 0.00442877 | 0.00656877 | 1949.71 | 683 | 0 | 0.00659070 | 0.01123250 | -0.00016075 | 0.00793624 | 0.00777549 | 661 | 22 |
| selector_managed_production | 683 | 0.977945 | 0.977945 | 0.977945 | 0.977945 | 223.26 | 425.24 | 0.00359610 | 0.00801564 | 1642.31 | 683 | 0 | 0.00786865 | 0.01422144 | -0.00786865 | 0.00793624 | 0.00006759 | 0 | 683 |
| residual_surface_production | 683 | 0.901494 | 0.901494 | 0.901494 | 0.901494 | 204.73 | 397.16 | 0.00335861 | 0.00778467 | 1586.97 | 683 | 0 | 0.00763774 | 0.01408330 | -0.00763774 | 0.00793624 | 0.00029849 | 683 | 0 |
| allocation_high_capital_structural_router_v14 | 683 | 0.901494 | 0.901494 | 0.901494 | 0.901494 | 204.73 | 397.16 | 0.00335861 | 0.00778467 | 1586.97 | 683 | 0 | 0.00763774 | 0.01408330 | -0.00763774 | 0.00793624 | 0.00029849 | 683 | 0 |
| residual_surface_challenger | 683 | 0.901494 | 0.901494 | 0.901494 | 0.901494 | 204.73 | 397.16 | 0.00335861 | 0.00778467 | 1586.97 | 683 | 0 | 0.00763774 | 0.01408330 | -0.00763774 | 0.00793624 | 0.00029849 | 683 | 0 |
| allocation_exposure_router | 683 | 0.870248 | 0.870248 | 0.870248 | 0.870248 | 194.34 | 354.59 | 0.00299862 | 0.00718633 | 1365.66 | 683 | 0 | 0.00702983 | 0.01288693 | -0.00699232 | 0.00793624 | 0.00094391 | 683 | 0 |
| weighted_ladder_history_v2 | 683 | 2.342666 | 1.865121 | 2.186271 | 2.343234 | 480.46 | 610.36 | 0.00516153 | 0.00707107 | 2239.44 | 683 | 0 | 0.00712721 | 0.01126613 | 0.00099543 | 0.00793624 | 0.00893167 | 661 | 22 |
| weighted_ladder_history_v3 | 683 | 1.537004 | 1.350774 | 1.499770 | 1.537004 | 323.53 | 425.75 | 0.00360037 | 0.00608231 | 1629.71 | 683 | 0 | 0.00605735 | 0.01138804 | -0.00160598 | 0.00793624 | 0.00633025 | 661 | 22 |
| allocation_b_curve_expert | 683 | 0.870248 | 0.870248 | 0.870248 | 0.870248 | 194.34 | 354.59 | 0.00299862 | 0.00718633 | 1365.66 | 683 | 0 | 0.00702983 | 0.01288693 | -0.00699232 | 0.00793624 | 0.00094391 | 683 | 0 |
### low_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 126 | 0.808503 | 0.808503 | 0.808503 | 0.808503 | 36245.91 | 196803.62 | 0.06024400 | 0.05994365 | 1214722.76 | 126 | 0 | 0.05665011 | 0.12814758 | -0.05660955 | 0.06567989 | 0.00907034 | 0 | 126 |
| bucket_empirical | 126 | 3.723196 | 2.052831 | 2.760042 | 4.971912 | 50380.32 | 227264.31 | 0.06956839 | 0.06825188 | 1230624.39 | 126 | 0 | 0.06554167 | 0.14030031 | -0.01190108 | 0.06567989 | 0.05377881 | 123 | 3 |
| weighted_ladder_history | 126 | 2.426363 | 1.389698 | 1.895478 | 2.668961 | 34098.51 | 185071.77 | 0.05665274 | 0.05648023 | 1230385.32 | 126 | 0 | 0.05291319 | 0.13488083 | -0.03209109 | 0.06567989 | 0.03358880 | 123 | 3 |
| selector_managed_production | 126 | 0.808503 | 0.808503 | 0.808503 | 0.808503 | 36245.91 | 196803.62 | 0.06024400 | 0.05994365 | 1214722.76 | 126 | 0 | 0.05665011 | 0.12814758 | -0.05660955 | 0.06567989 | 0.00907034 | 0 | 126 |
| residual_surface_production | 126 | 0.817947 | 0.802511 | 0.817947 | 0.817947 | 26202.53 | 137478.19 | 0.04208376 | 0.04158968 | 780686.91 | 126 | 0 | 0.03893954 | 0.08002891 | -0.03493827 | 0.06567989 | 0.03074162 | 126 | 0 |
| allocation_high_capital_structural_router_v14 | 126 | 0.817282 | 0.801846 | 0.817282 | 0.817282 | 26198.20 | 137354.48 | 0.04204589 | 0.04156803 | 780686.91 | 126 | 0 | 0.03891480 | 0.08001904 | -0.03491352 | 0.06567989 | 0.03076637 | 126 | 0 |
| residual_surface_challenger | 126 | 0.817947 | 0.802511 | 0.817947 | 0.817947 | 26202.53 | 137478.19 | 0.04208376 | 0.04158968 | 780686.91 | 126 | 0 | 0.03893954 | 0.08002891 | -0.03493827 | 0.06567989 | 0.03074162 | 120 | 6 |
| allocation_exposure_router | 126 | 0.983991 | 0.873559 | 0.980347 | 0.983991 | 23014.81 | 128272.37 | 0.03926574 | 0.03908988 | 777433.86 | 126 | 0 | 0.03625636 | 0.07851357 | -0.02808692 | 0.06567989 | 0.03759297 | 126 | 0 |
| weighted_ladder_history_v2 | 126 | 2.726638 | 1.515535 | 2.057723 | 3.087979 | 36993.81 | 189852.48 | 0.05811617 | 0.05789473 | 1231002.25 | 126 | 0 | 0.05435575 | 0.13643417 | -0.02790906 | 0.06567989 | 0.03777083 | 123 | 3 |
| weighted_ladder_history_v3 | 126 | 2.037469 | 1.226816 | 1.686378 | 2.159121 | 32095.55 | 180455.41 | 0.05523961 | 0.05511176 | 1228826.68 | 126 | 0 | 0.05141336 | 0.13317232 | -0.03702452 | 0.06567989 | 0.02865537 | 123 | 3 |
| allocation_b_curve_expert | 126 | 0.983991 | 0.873559 | 0.980347 | 0.983991 | 23014.81 | 128272.37 | 0.03926574 | 0.03908988 | 777433.86 | 126 | 0 | 0.03625636 | 0.07851357 | -0.02808692 | 0.06567989 | 0.03759297 | 126 | 0 |
### low_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 36 | 0.934000 | 0.934000 | 0.934000 | 0.934000 | 119518.28 | 619446.35 | 0.09784989 | 0.09630018 | 2788129.74 | 36 | 0 | 0.09630018 | 0.18000718 | -0.09630018 | 0.10536986 | 0.00906969 | 0 | 36 |
| bucket_empirical | 36 | 3.827047 | 2.434864 | 3.215229 | 3.827047 | 182374.38 | 750706.13 | 0.11858414 | 0.11878496 | 2512105.86 | 36 | 0 | 0.11878496 | 0.18725907 | 0.02673713 | 0.10536986 | 0.13210699 | 35 | 1 |
| weighted_ladder_history | 36 | 1.855743 | 1.535225 | 1.855743 | 1.855743 | 99411.85 | 534659.09 | 0.08445660 | 0.08364558 | 2645715.92 | 36 | 0 | 0.08364558 | 0.17137725 | -0.02979649 | 0.10536986 | 0.07557337 | 35 | 1 |
| selector_managed_production | 36 | 0.934000 | 0.934000 | 0.934000 | 0.934000 | 119518.28 | 619446.35 | 0.09784989 | 0.09630018 | 2788129.74 | 36 | 0 | 0.09630018 | 0.18000718 | -0.09630018 | 0.10536986 | 0.00906969 | 0 | 36 |
| residual_surface_production | 36 | 0.891298 | 0.891298 | 0.891298 | 0.891298 | 116125.26 | 601061.19 | 0.09494571 | 0.09343934 | 2733569.13 | 36 | 0 | 0.09343934 | 0.17437896 | -0.09343934 | 0.10536986 | 0.01193052 | 36 | 0 |
| allocation_high_capital_structural_router_v14 | 36 | 0.512668 | 0.512668 | 0.512668 | 0.512668 | 71940.65 | 351258.46 | 0.05548600 | 0.05387346 | 1611631.96 | 36 | 0 | 0.05387346 | 0.09514205 | -0.05387346 | 0.10536986 | 0.05149641 | 36 | 0 |
| residual_surface_challenger | 36 | 0.891298 | 0.891298 | 0.891298 | 0.891298 | 116125.26 | 601061.19 | 0.09494571 | 0.09343934 | 2733569.13 | 36 | 0 | 0.09343934 | 0.17437896 | -0.09343934 | 0.10536986 | 0.01193052 | 33 | 3 |
| allocation_exposure_router | 36 | 0.725900 | 0.725900 | 0.725900 | 0.725900 | 90269.71 | 513988.22 | 0.08119136 | 0.08071041 | 2622162.98 | 36 | 0 | 0.08071041 | 0.16816971 | -0.07563807 | 0.10536986 | 0.02973180 | 36 | 0 |
| weighted_ladder_history_v2 | 36 | 2.219818 | 1.738025 | 2.206050 | 2.219818 | 112338.18 | 569347.04 | 0.08993603 | 0.08930368 | 2587028.06 | 36 | 0 | 0.08930368 | 0.17207213 | -0.01711600 | 0.10536986 | 0.08825386 | 35 | 1 |
| weighted_ladder_history_v3 | 36 | 1.432585 | 1.275924 | 1.432585 | 1.432585 | 89028.45 | 501936.19 | 0.07928758 | 0.07818442 | 2703076.93 | 36 | 0 | 0.07818442 | 0.17162493 | -0.04422157 | 0.10536986 | 0.06114830 | 35 | 1 |
| allocation_b_curve_expert | 36 | 0.495659 | 0.495659 | 0.495659 | 0.495659 | 56624.03 | 355872.22 | 0.05621481 | 0.05375447 | 1728410.63 | 36 | 0 | 0.05375447 | 0.09407837 | -0.03540323 | 0.10536986 | 0.06996663 | 36 | 0 |
### low_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 307 | 0.906242 | 0.906242 | 0.906242 | 0.906242 | 188164.47 | 1289734.95 | 0.03011163 | 0.09148561 | 5917513.69 | 307 | 0 | 0.04756544 | 0.08668868 | -0.04755728 | 0.05158808 | 0.00403080 | 0 | 307 |
| bucket_empirical | 307 | 3.733594 | 2.571895 | 3.518278 | 3.733594 | 536618.89 | 2643885.41 | 0.06172718 | 0.09661944 | 12771172.29 | 307 | 0 | 0.06492748 | 0.09778731 | 0.02908174 | 0.05158808 | 0.08066982 | 305 | 2 |
| weighted_ladder_history | 307 | 2.083326 | 1.853706 | 2.081217 | 2.083326 | 177997.98 | 1588266.86 | 0.03708150 | 0.07756366 | 7736169.04 | 307 | 0 | 0.04101226 | 0.07642875 | 0.00052133 | 0.05158808 | 0.05210941 | 305 | 2 |
| selector_managed_production | 307 | 0.906242 | 0.906242 | 0.906242 | 0.906242 | 188164.47 | 1289734.95 | 0.03011163 | 0.09148561 | 5917513.69 | 307 | 0 | 0.04756544 | 0.08668868 | -0.04755728 | 0.05158808 | 0.00403080 | 0 | 307 |
| residual_surface_production | 307 | 0.785150 | 0.785150 | 0.785150 | 0.785150 | 175120.46 | 1185408.72 | 0.02767591 | 0.08511176 | 5611575.38 | 307 | 0 | 0.04346722 | 0.08071245 | -0.04344565 | 0.05158808 | 0.00814242 | 307 | 0 |
| allocation_high_capital_structural_router_v14 | 307 | 0.566934 | 0.499682 | 0.544490 | 0.566934 | 127760.61 | 841396.66 | 0.01964421 | 0.05017280 | 4820213.27 | 307 | 0 | 0.02778744 | 0.05287389 | -0.01851840 | 0.05158808 | 0.03306967 | 307 | 0 |
| residual_surface_challenger | 307 | 0.785150 | 0.785150 | 0.785150 | 0.785150 | 175120.46 | 1185408.72 | 0.02767591 | 0.08511176 | 5611575.38 | 307 | 0 | 0.04346722 | 0.08071245 | -0.04344565 | 0.05158808 | 0.00814242 | 289 | 18 |
| allocation_exposure_router | 307 | 0.632611 | 0.632611 | 0.632611 | 0.632611 | 111771.90 | 924379.66 | 0.02158163 | 0.07220216 | 4768769.90 | 307 | 0 | 0.03441757 | 0.07304774 | -0.03096651 | 0.05158808 | 0.02062157 | 307 | 0 |
| weighted_ladder_history_v2 | 307 | 2.489250 | 2.076659 | 2.481861 | 2.489250 | 230642.55 | 1817806.11 | 0.04244059 | 0.08081732 | 8597992.76 | 307 | 0 | 0.04584614 | 0.07808114 | 0.00850126 | 0.05158808 | 0.06008934 | 305 | 2 |
| weighted_ladder_history_v3 | 307 | 1.600709 | 1.542865 | 1.600709 | 1.600709 | 124447.94 | 1326702.25 | 0.03097471 | 0.07469384 | 6749037.38 | 307 | 0 | 0.03611066 | 0.07589800 | -0.00914633 | 0.05158808 | 0.04244175 | 305 | 2 |
| allocation_b_curve_expert | 307 | 0.719292 | 0.624172 | 0.684595 | 0.719292 | 89194.33 | 922134.46 | 0.02152921 | 0.04061076 | 5093477.42 | 307 | 0 | 0.02558176 | 0.04686670 | -0.00195599 | 0.05158808 | 0.04963209 | 307 | 0 |
### low_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 36 | 0.910833 | 0.910833 | 0.910833 | 0.910833 | 751606.91 | 6083576.97 | 0.04321822 | 0.08864238 | 25582438.66 | 36 | 0 | 0.08864238 | 0.17727004 | -0.08851212 | 0.09758181 | 0.00906969 | 0 | 36 |
| bucket_empirical | 36 | 5.627764 | 2.650281 | 4.031704 | 6.549149 | 1586977.67 | 13001186.80 | 0.09236147 | 0.11979200 | 56075656.47 | 36 | 0 | 0.11979200 | 0.18867082 | 0.02749729 | 0.09758181 | 0.12507910 | 35 | 1 |
| weighted_ladder_history | 36 | 3.265406 | 1.985777 | 2.771523 | 3.444948 | 759169.04 | 7698467.94 | 0.05469053 | 0.08346879 | 30677879.98 | 36 | 0 | 0.08346879 | 0.16956792 | -0.02317397 | 0.09758181 | 0.07440785 | 35 | 1 |
| selector_managed_production | 36 | 0.910833 | 0.910833 | 0.910833 | 0.910833 | 751606.91 | 6083576.97 | 0.04321822 | 0.08864238 | 25582438.66 | 36 | 0 | 0.08864238 | 0.17727004 | -0.08851212 | 0.09758181 | 0.00906969 | 0 | 36 |
| residual_surface_production | 36 | 0.891631 | 0.891631 | 0.891631 | 0.891631 | 737293.80 | 5990284.23 | 0.04255546 | 0.08700024 | 25105808.27 | 36 | 0 | 0.08700024 | 0.17257466 | -0.08683823 | 0.09758181 | 0.01074359 | 36 | 0 |
| allocation_high_capital_structural_router_v14 | 36 | 0.965978 | 0.549312 | 0.688201 | 1.039263 | 368000.44 | 3195454.85 | 0.02270077 | 0.03765354 | 16435836.38 | 36 | 0 | 0.03765354 | 0.05963945 | -0.03163743 | 0.09758181 | 0.06594438 | 36 | 0 |
| residual_surface_challenger | 36 | 0.891631 | 0.891631 | 0.891631 | 0.891631 | 737293.80 | 5990284.23 | 0.04255546 | 0.08700024 | 25105808.27 | 36 | 0 | 0.08700024 | 0.17257466 | -0.08683823 | 0.09758181 | 0.01074359 | 33 | 3 |
| allocation_exposure_router | 36 | 0.747962 | 0.747962 | 0.747962 | 0.747962 | 611745.31 | 5232778.98 | 0.03717408 | 0.07545291 | 23159794.21 | 36 | 0 | 0.07545291 | 0.16613898 | -0.06813155 | 0.09758181 | 0.02945026 | 36 | 0 |
| weighted_ladder_history_v2 | 36 | 3.761679 | 2.190508 | 3.067463 | 4.048126 | 879432.80 | 8466367.49 | 0.06014575 | 0.08906087 | 35768149.51 | 36 | 0 | 0.08906087 | 0.17047082 | -0.01046921 | 0.09758181 | 0.08711260 | 35 | 1 |
| weighted_ladder_history_v3 | 36 | 2.674801 | 1.723708 | 2.391235 | 2.720712 | 642693.94 | 6813854.63 | 0.04840617 | 0.07782005 | 25481733.75 | 36 | 0 | 0.07782005 | 0.16966608 | -0.03753473 | 0.09758181 | 0.06004708 | 35 | 1 |
| allocation_b_curve_expert | 36 | 0.681859 | 0.658390 | 0.681859 | 0.681859 | 395937.80 | 3791708.66 | 0.02693660 | 0.05231212 | 17448519.82 | 36 | 0 | 0.05231212 | 0.10264077 | -0.04412770 | 0.09758181 | 0.05345411 | 36 | 0 |
### low_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 193 | 0.843090 | 0.843090 | 0.843090 | 0.843090 | 10416.40 | 61242.32 | 0.05747583 | 0.05764022 | 355505.04 | 193 | 0 | 0.05862220 | 0.12653205 | -0.05862220 | 0.06997324 | 0.01135104 | 0 | 193 |
| bucket_empirical | 193 | 3.590181 | 2.265728 | 2.872206 | 3.787445 | 16885.91 | 80478.74 | 0.07552918 | 0.07399217 | 364084.97 | 193 | 0 | 0.07767373 | 0.14531689 | 0.00050049 | 0.06997324 | 0.07047373 | 188 | 5 |
| weighted_ladder_history | 193 | 1.648450 | 1.305552 | 1.601184 | 1.648450 | 10300.00 | 55834.96 | 0.05240103 | 0.05116669 | 351562.07 | 193 | 0 | 0.05421025 | 0.13522413 | -0.02879647 | 0.06997324 | 0.04117677 | 188 | 5 |
| selector_managed_production | 193 | 0.843090 | 0.843090 | 0.843090 | 0.843090 | 10416.40 | 61242.32 | 0.05747583 | 0.05764022 | 355505.04 | 193 | 0 | 0.05862220 | 0.12653205 | -0.05862220 | 0.06997324 | 0.01135104 | 0 | 193 |
| residual_surface_production | 193 | 0.646158 | 0.646158 | 0.646158 | 0.646158 | 6075.93 | 37076.21 | 0.03479597 | 0.03420140 | 190874.18 | 193 | 0 | 0.03257950 | 0.05740334 | -0.02796605 | 0.06997324 | 0.04200719 | 193 | 0 |
| allocation_high_capital_structural_router_v14 | 193 | 0.646158 | 0.646158 | 0.646158 | 0.646158 | 6075.93 | 37076.21 | 0.03479597 | 0.03420140 | 190874.18 | 193 | 0 | 0.03257950 | 0.05740334 | -0.02796605 | 0.06997324 | 0.04200719 | 193 | 0 |
| residual_surface_challenger | 193 | 0.646158 | 0.646158 | 0.646158 | 0.646158 | 6075.93 | 37076.21 | 0.03479597 | 0.03420140 | 190874.18 | 193 | 0 | 0.03257950 | 0.05740334 | -0.02796605 | 0.06997324 | 0.04200719 | 182 | 11 |
| allocation_exposure_router | 193 | 0.854565 | 0.788592 | 0.854565 | 0.854565 | 5394.82 | 34256.10 | 0.03214930 | 0.03088956 | 182161.23 | 193 | 0 | 0.03003681 | 0.05423777 | -0.01873254 | 0.06997324 | 0.05124070 | 193 | 0 |
| weighted_ladder_history_v2 | 193 | 1.932820 | 1.453349 | 1.816153 | 1.932820 | 11464.89 | 58320.44 | 0.05473365 | 0.05345529 | 352343.26 | 193 | 0 | 0.05673735 | 0.13750515 | -0.02400721 | 0.06997324 | 0.04596603 | 188 | 5 |
| weighted_ladder_history_v3 | 193 | 1.312080 | 1.118543 | 1.304475 | 1.312080 | 9092.85 | 53506.57 | 0.05021584 | 0.04927853 | 350809.65 | 193 | 0 | 0.05181258 | 0.13276694 | -0.03463967 | 0.06997324 | 0.03533357 | 188 | 5 |
| allocation_b_curve_expert | 193 | 0.854565 | 0.788592 | 0.854565 | 0.854565 | 5394.82 | 34256.10 | 0.03214930 | 0.03088956 | 182161.23 | 193 | 0 | 0.03003681 | 0.05423777 | -0.01873254 | 0.06997324 | 0.05124070 | 193 | 0 |
### low_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 694 | 0.932944 | 0.932944 | 0.932944 | 0.932944 | 1820.80 | 10555.31 | 0.09060692 | 0.12360003 | 59103.74 | 694 | 0 | 0.12858895 | 0.21200755 | -0.12858895 | 0.13962927 | 0.01104033 | 0 | 694 |
| bucket_empirical | 694 | 2.395763 | 1.936782 | 2.282112 | 2.418082 | 4603.26 | 15768.63 | 0.13535813 | 0.13414294 | 77817.60 | 694 | 0 | 0.13681067 | 0.20339626 | 0.01272260 | 0.13962927 | 0.15235188 | 673 | 21 |
| weighted_ladder_history | 694 | 1.145109 | 1.089404 | 1.138086 | 1.145109 | 2775.38 | 10051.38 | 0.08628117 | 0.09851504 | 61441.55 | 694 | 0 | 0.10271037 | 0.19087422 | -0.04320428 | 0.13962927 | 0.09642499 | 673 | 21 |
| selector_managed_production | 694 | 0.932944 | 0.932944 | 0.932944 | 0.932944 | 1820.80 | 10555.31 | 0.09060692 | 0.12360003 | 59103.74 | 694 | 0 | 0.12858895 | 0.21200755 | -0.12858895 | 0.13962927 | 0.01104033 | 0 | 694 |
| residual_surface_production | 694 | 0.750488 | 0.750488 | 0.750488 | 0.750488 | 1119.53 | 6959.67 | 0.05974191 | 0.09685243 | 34637.31 | 694 | 0 | 0.09970958 | 0.17250216 | -0.09902972 | 0.13962927 | 0.04059955 | 694 | 0 |
| allocation_high_capital_structural_router_v14 | 694 | 0.750488 | 0.750488 | 0.750488 | 0.750488 | 1119.53 | 6959.67 | 0.05974191 | 0.09685243 | 34637.31 | 694 | 0 | 0.09970958 | 0.17250216 | -0.09902972 | 0.13962927 | 0.04059955 | 694 | 0 |
| residual_surface_challenger | 694 | 0.750488 | 0.750488 | 0.750488 | 0.750488 | 1119.53 | 6959.67 | 0.05974191 | 0.09685243 | 34637.31 | 694 | 0 | 0.09970958 | 0.17250216 | -0.09902972 | 0.13962927 | 0.04059955 | 655 | 39 |
| allocation_exposure_router | 694 | 0.800425 | 0.796745 | 0.800425 | 0.800425 | 1677.91 | 6924.96 | 0.05944398 | 0.08630879 | 37539.04 | 694 | 0 | 0.08945839 | 0.16330998 | -0.06677862 | 0.13962927 | 0.07285065 | 694 | 0 |
| weighted_ladder_history_v2 | 694 | 1.356889 | 1.266932 | 1.342726 | 1.356889 | 3158.41 | 10835.42 | 0.09301138 | 0.10376720 | 64486.47 | 694 | 0 | 0.10819744 | 0.19223342 | -0.03039658 | 0.13962927 | 0.10923269 | 673 | 21 |
| weighted_ladder_history_v3 | 694 | 0.900256 | 0.876835 | 0.898463 | 0.900256 | 2317.35 | 9246.53 | 0.07937238 | 0.09358070 | 58362.26 | 694 | 0 | 0.09761456 | 0.19089685 | -0.05921391 | 0.13962927 | 0.08041537 | 673 | 21 |
| allocation_b_curve_expert | 694 | 0.800425 | 0.796745 | 0.800425 | 0.800425 | 1677.91 | 6924.96 | 0.05944398 | 0.08630879 | 37539.04 | 694 | 0 | 0.08945839 | 0.16330998 | -0.06677862 | 0.13962927 | 0.07285065 | 694 | 0 |
### mid_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 113 | 0.828429 | 0.828429 | 0.828429 | 0.828429 | 4972.20 | 12945.33 | 0.00398117 | 0.00404607 | 49593.59 | 113 | 0 | 0.00395741 | 0.00602854 | -0.00395379 | 0.00434990 | 0.00039611 | 0 | 113 |
| bucket_empirical | 113 | 1.484635 | 1.290328 | 1.423071 | 1.484635 | 3605.76 | 11178.20 | 0.00343771 | 0.00341238 | 39728.08 | 113 | 0 | 0.00333934 | 0.00497839 | 0.00039168 | 0.00434990 | 0.00474159 | 109 | 4 |
| weighted_ladder_history | 113 | 1.147963 | 1.030108 | 1.127586 | 1.147963 | 3372.27 | 10218.70 | 0.00314263 | 0.00308207 | 39752.58 | 113 | 0 | 0.00305025 | 0.00492847 | -0.00060269 | 0.00434990 | 0.00374721 | 109 | 4 |
| selector_managed_production | 113 | 0.828429 | 0.828429 | 0.828429 | 0.828429 | 4972.20 | 12945.33 | 0.00398117 | 0.00404607 | 49593.59 | 113 | 0 | 0.00395741 | 0.00602854 | -0.00395379 | 0.00434990 | 0.00039611 | 0 | 113 |
| residual_surface_production | 113 | 0.688792 | 0.685215 | 0.688792 | 0.688792 | 3671.30 | 11137.73 | 0.00342526 | 0.00347965 | 46552.50 | 113 | 0 | 0.00337474 | 0.00560344 | -0.00286049 | 0.00434990 | 0.00148942 | 113 | 0 |
| allocation_high_capital_structural_router_v14 | 113 | 0.686007 | 0.682430 | 0.686007 | 0.686007 | 3642.05 | 11068.10 | 0.00340385 | 0.00346808 | 46531.63 | 113 | 0 | 0.00336081 | 0.00559481 | -0.00284656 | 0.00434990 | 0.00150334 | 113 | 0 |
| residual_surface_challenger | 113 | 0.688792 | 0.685215 | 0.688792 | 0.688792 | 3671.30 | 11137.73 | 0.00342526 | 0.00347965 | 46552.50 | 113 | 0 | 0.00337474 | 0.00560344 | -0.00286049 | 0.00434990 | 0.00148942 | 113 | 0 |
| allocation_exposure_router | 113 | 0.776979 | 0.773402 | 0.776979 | 0.776979 | 3631.83 | 10249.06 | 0.00315196 | 0.00316255 | 43921.43 | 113 | 0 | 0.00311748 | 0.00526068 | -0.00232861 | 0.00434990 | 0.00202129 | 113 | 0 |
| weighted_ladder_history_v2 | 113 | 1.340575 | 1.184917 | 1.303662 | 1.340575 | 3485.73 | 10816.41 | 0.00332645 | 0.00326513 | 39434.40 | 113 | 0 | 0.00323907 | 0.00494813 | -0.00007276 | 0.00434990 | 0.00427715 | 109 | 4 |
| weighted_ladder_history_v3 | 113 | 0.926832 | 0.856232 | 0.926832 | 0.926832 | 3285.53 | 9694.22 | 0.00298133 | 0.00291034 | 40928.51 | 113 | 0 | 0.00287981 | 0.00498263 | -0.00124964 | 0.00434990 | 0.00310027 | 109 | 4 |
| allocation_b_curve_expert | 113 | 0.776979 | 0.773402 | 0.776979 | 0.776979 | 3631.83 | 10249.06 | 0.00315196 | 0.00316255 | 43921.43 | 113 | 0 | 0.00311748 | 0.00526068 | -0.00232861 | 0.00434990 | 0.00202129 | 113 | 0 |
### mid_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 34 | 0.947845 | 0.947845 | 0.947845 | 0.947845 | 10939.71 | 42835.19 | 0.00682421 | 0.00666855 | 146271.55 | 34 | 0 | 0.00666855 | 0.00930247 | -0.00666855 | 0.00691225 | 0.00024370 | 0 | 34 |
| bucket_empirical | 34 | 1.836652 | 1.795048 | 1.836652 | 1.836652 | 9909.62 | 38457.39 | 0.00612677 | 0.00643957 | 78630.44 | 34 | 0 | 0.00643957 | 0.00735604 | 0.00261682 | 0.00691225 | 0.00952907 | 33 | 1 |
| weighted_ladder_history | 34 | 1.240532 | 1.240532 | 1.240532 | 1.240532 | 7345.35 | 30012.96 | 0.00478146 | 0.00515473 | 94220.86 | 34 | 0 | 0.00515473 | 0.00702787 | -0.00035396 | 0.00691225 | 0.00655829 | 33 | 1 |
| selector_managed_production | 34 | 0.947845 | 0.947845 | 0.947845 | 0.947845 | 10939.71 | 42835.19 | 0.00682421 | 0.00666855 | 146271.55 | 34 | 0 | 0.00666855 | 0.00930247 | -0.00666855 | 0.00691225 | 0.00024370 | 0 | 34 |
| residual_surface_production | 34 | 0.893378 | 0.893378 | 0.893378 | 0.893378 | 10565.09 | 41581.41 | 0.00662446 | 0.00646425 | 144615.73 | 34 | 0 | 0.00646425 | 0.00914790 | -0.00646425 | 0.00691225 | 0.00044800 | 34 | 0 |
| allocation_high_capital_structural_router_v14 | 34 | 0.756542 | 0.756542 | 0.756542 | 0.756542 | 8388.98 | 36307.53 | 0.00578427 | 0.00554073 | 138623.94 | 34 | 0 | 0.00554073 | 0.00829963 | -0.00554073 | 0.00691225 | 0.00137153 | 34 | 0 |
| residual_surface_challenger | 34 | 0.893378 | 0.893378 | 0.893378 | 0.893378 | 10565.09 | 41581.41 | 0.00662446 | 0.00646425 | 144615.73 | 34 | 0 | 0.00646425 | 0.00914790 | -0.00646425 | 0.00691225 | 0.00044800 | 34 | 0 |
| allocation_exposure_router | 34 | 0.762723 | 0.762723 | 0.762723 | 0.762723 | 9268.04 | 34262.06 | 0.00545840 | 0.00532326 | 124778.06 | 34 | 0 | 0.00532326 | 0.00772389 | -0.00528267 | 0.00691225 | 0.00162958 | 34 | 0 |
| weighted_ladder_history_v2 | 34 | 1.475423 | 1.475423 | 1.475423 | 1.475423 | 8404.84 | 32037.19 | 0.00510394 | 0.00553227 | 86941.11 | 34 | 0 | 0.00553227 | 0.00700845 | 0.00079895 | 0.00691225 | 0.00771121 | 33 | 1 |
| weighted_ladder_history_v3 | 34 | 0.984149 | 0.984149 | 0.984149 | 0.984149 | 6335.67 | 29094.86 | 0.00463519 | 0.00487728 | 101500.61 | 34 | 0 | 0.00487728 | 0.00720898 | -0.00168068 | 0.00691225 | 0.00523157 | 33 | 1 |
| allocation_b_curve_expert | 34 | 0.450595 | 0.450595 | 0.450595 | 0.450595 | 5822.75 | 25400.65 | 0.00404666 | 0.00389070 | 114562.34 | 34 | 0 | 0.00389070 | 0.00684119 | -0.00293242 | 0.00691225 | 0.00397983 | 34 | 0 |
### mid_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 323 | 0.890206 | 0.890206 | 0.890206 | 0.890206 | 241910.94 | 1819857.61 | 0.02498226 | 0.01507559 | 16992137.06 | 323 | 0 | 0.01647382 | 0.11144269 | -0.01647358 | 0.01669454 | 0.00022096 | 0 | 323 |
| bucket_empirical | 323 | 8.616740 | 3.759314 | 6.154049 | 11.441058 | 528934.29 | 2699085.22 | 0.03705193 | 0.02441360 | 20625027.35 | 323 | 0 | 0.02830502 | 0.11139497 | 0.00306144 | 0.01669454 | 0.01975599 | 315 | 8 |
| weighted_ladder_history | 323 | 6.647846 | 3.161046 | 4.912051 | 8.539922 | 498427.29 | 2499602.33 | 0.03431351 | 0.01877680 | 20514190.69 | 323 | 0 | 0.02299979 | 0.11114511 | -0.00342251 | 0.01669454 | 0.01327204 | 315 | 8 |
| selector_managed_production | 323 | 0.890206 | 0.890206 | 0.890206 | 0.890206 | 241910.94 | 1819857.61 | 0.02498226 | 0.01507559 | 16992137.06 | 323 | 0 | 0.01647382 | 0.11144269 | -0.01647358 | 0.01669454 | 0.00022096 | 0 | 323 |
| residual_surface_production | 323 | 0.751283 | 0.751283 | 0.751283 | 0.751283 | 238571.48 | 1809576.75 | 0.02484112 | 0.01472742 | 16980824.46 | 323 | 0 | 0.01614021 | 0.11137740 | -0.01612278 | 0.01669454 | 0.00057176 | 323 | 0 |
| allocation_high_capital_structural_router_v14 | 323 | 0.608891 | 0.608891 | 0.608891 | 0.608891 | 220548.85 | 1731507.11 | 0.02376942 | 0.01393907 | 16422725.41 | 323 | 0 | 0.01542309 | 0.11114544 | -0.01536078 | 0.01669454 | 0.00133376 | 323 | 0 |
| residual_surface_challenger | 323 | 0.751283 | 0.751283 | 0.751283 | 0.751283 | 238571.48 | 1809576.75 | 0.02484112 | 0.01472742 | 16980824.46 | 323 | 0 | 0.01614021 | 0.11137740 | -0.01612278 | 0.01669454 | 0.00057176 | 323 | 0 |
| allocation_exposure_router | 323 | 0.845472 | 0.787412 | 0.843303 | 0.845472 | 226408.02 | 1801895.22 | 0.02473567 | 0.01351725 | 17065533.55 | 323 | 0 | 0.01574125 | 0.11119557 | -0.01329407 | 0.01669454 | 0.00340048 | 323 | 0 |
| weighted_ladder_history_v2 | 323 | 7.315681 | 3.349441 | 5.281566 | 9.691284 | 549169.04 | 2658164.18 | 0.03649018 | 0.02020302 | 21282180.78 | 323 | 0 | 0.02471937 | 0.11124040 | -0.00142987 | 0.01669454 | 0.01526467 | 315 | 8 |
| weighted_ladder_history_v3 | 323 | 5.762534 | 2.876689 | 4.325983 | 7.062271 | 435883.90 | 2307095.04 | 0.03167085 | 0.01716816 | 19607944.68 | 323 | 0 | 0.02088894 | 0.11107274 | -0.00588832 | 0.01669454 | 0.01080622 | 315 | 8 |
| allocation_b_curve_expert | 323 | 1.099629 | 0.920065 | 1.033847 | 1.099629 | 266797.41 | 1833333.71 | 0.02516725 | 0.01308000 | 17258710.16 | 323 | 0 | 0.01520016 | 0.11103595 | -0.01324215 | 0.01669454 | 0.00345239 | 323 | 0 |
### mid_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 33 | 0.869053 | 0.869053 | 0.869053 | 0.869053 | 106822.75 | 502475.84 | 0.00244886 | 0.00528226 | 2258657.39 | 33 | 0 | 0.00528226 | 0.00822005 | -0.00527977 | 0.00552560 | 0.00024583 | 0 | 33 |
| bucket_empirical | 33 | 4.720763 | 2.437779 | 3.509757 | 5.759452 | 430312.91 | 1256640.65 | 0.00612435 | 0.00596486 | 5608552.02 | 33 | 0 | 0.00596486 | 0.00693627 | 0.00211351 | 0.00552560 | 0.00763911 | 32 | 1 |
| weighted_ladder_history | 33 | 3.020468 | 1.990333 | 2.594764 | 3.449247 | 239738.87 | 700496.83 | 0.00341394 | 0.00459046 | 3119503.77 | 33 | 0 | 0.00459046 | 0.00633179 | -0.00056771 | 0.00552560 | 0.00495789 | 32 | 1 |
| selector_managed_production | 33 | 0.869053 | 0.869053 | 0.869053 | 0.869053 | 106822.75 | 502475.84 | 0.00244886 | 0.00528226 | 2258657.39 | 33 | 0 | 0.00528226 | 0.00822005 | -0.00527977 | 0.00552560 | 0.00024583 | 0 | 33 |
| residual_surface_production | 33 | 0.841705 | 0.841705 | 0.841705 | 0.841705 | 104544.68 | 495737.24 | 0.00241602 | 0.00518910 | 2242889.33 | 33 | 0 | 0.00518910 | 0.00814329 | -0.00518210 | 0.00552560 | 0.00034350 | 33 | 0 |
| allocation_high_capital_structural_router_v14 | 33 | 0.706303 | 0.706303 | 0.706303 | 0.706303 | 70767.08 | 324261.23 | 0.00158032 | 0.00436380 | 1151285.94 | 33 | 0 | 0.00436380 | 0.00727104 | -0.00432240 | 0.00552560 | 0.00120321 | 33 | 0 |
| residual_surface_challenger | 33 | 0.841705 | 0.841705 | 0.841705 | 0.841705 | 104544.68 | 495737.24 | 0.00241602 | 0.00518910 | 2242889.33 | 33 | 0 | 0.00518910 | 0.00814329 | -0.00518210 | 0.00552560 | 0.00034350 | 33 | 0 |
| allocation_exposure_router | 33 | 0.753634 | 0.753634 | 0.753634 | 0.753634 | 90146.85 | 399289.01 | 0.00194597 | 0.00437462 | 1698089.10 | 33 | 0 | 0.00437462 | 0.00691501 | -0.00423582 | 0.00552560 | 0.00128978 | 33 | 0 |
| weighted_ladder_history_v2 | 33 | 3.397487 | 2.135446 | 2.857772 | 3.980012 | 273269.01 | 773432.16 | 0.00376939 | 0.00471728 | 3334695.94 | 33 | 0 | 0.00471728 | 0.00621886 | 0.00029247 | 0.00552560 | 0.00581808 | 32 | 1 |
| weighted_ladder_history_v3 | 33 | 2.559045 | 1.769209 | 2.256015 | 2.795642 | 197755.26 | 615599.31 | 0.00300018 | 0.00445286 | 2808793.73 | 33 | 0 | 0.00445286 | 0.00654914 | -0.00155514 | 0.00552560 | 0.00397046 | 32 | 1 |
| allocation_b_curve_expert | 33 | 1.540687 | 1.078223 | 1.275010 | 1.540687 | 91848.91 | 419683.75 | 0.00204537 | 0.00386060 | 2040899.83 | 33 | 0 | 0.00386060 | 0.00631906 | -0.00266466 | 0.00552560 | 0.00286094 | 33 | 0 |
### mid_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 206 | 0.896825 | 0.896825 | 0.896825 | 0.896825 | 1464.82 | 5751.00 | 0.00560044 | 0.00599619 | 20293.20 | 206 | 0 | 0.00579726 | 0.00788957 | -0.00579726 | 0.00616118 | 0.00036392 | 0 | 206 |
| bucket_empirical | 206 | 1.247855 | 1.195000 | 1.247855 | 1.247855 | 1199.44 | 4762.46 | 0.00463778 | 0.00448946 | 14561.57 | 206 | 0 | 0.00461816 | 0.00581571 | 0.00117940 | 0.00616118 | 0.00734058 | 200 | 6 |
| weighted_ladder_history | 206 | 0.979458 | 0.970487 | 0.979458 | 0.979458 | 989.64 | 4171.36 | 0.00406215 | 0.00398585 | 14832.63 | 206 | 0 | 0.00406463 | 0.00570625 | -0.00003974 | 0.00616118 | 0.00612144 | 200 | 6 |
| selector_managed_production | 206 | 0.896825 | 0.896825 | 0.896825 | 0.896825 | 1464.82 | 5751.00 | 0.00560044 | 0.00599619 | 20293.20 | 206 | 0 | 0.00579726 | 0.00788957 | -0.00579726 | 0.00616118 | 0.00036392 | 0 | 206 |
| residual_surface_production | 206 | 0.692886 | 0.692886 | 0.692886 | 0.692886 | 1146.53 | 4919.09 | 0.00479031 | 0.00509542 | 19283.44 | 206 | 0 | 0.00495414 | 0.00732050 | -0.00468914 | 0.00616118 | 0.00147204 | 206 | 0 |
| allocation_high_capital_structural_router_v14 | 206 | 0.692886 | 0.692886 | 0.692886 | 0.692886 | 1146.53 | 4919.09 | 0.00479031 | 0.00509542 | 19283.44 | 206 | 0 | 0.00495414 | 0.00732050 | -0.00468914 | 0.00616118 | 0.00147204 | 206 | 0 |
| residual_surface_challenger | 206 | 0.692886 | 0.692886 | 0.692886 | 0.692886 | 1146.53 | 4919.09 | 0.00479031 | 0.00509542 | 19283.44 | 206 | 0 | 0.00495414 | 0.00732050 | -0.00468914 | 0.00616118 | 0.00147204 | 206 | 0 |
| allocation_exposure_router | 206 | 0.746887 | 0.746887 | 0.746887 | 0.746887 | 827.83 | 3710.08 | 0.00361295 | 0.00359479 | 15355.95 | 206 | 0 | 0.00360308 | 0.00573378 | -0.00112041 | 0.00616118 | 0.00504077 | 206 | 0 |
| weighted_ladder_history_v2 | 206 | 1.179987 | 1.146762 | 1.179987 | 1.179987 | 1132.46 | 4624.85 | 0.00450377 | 0.00442218 | 14600.47 | 206 | 0 | 0.00452246 | 0.00582857 | 0.00083243 | 0.00616118 | 0.00699361 | 200 | 6 |
| weighted_ladder_history_v3 | 206 | 0.747379 | 0.747379 | 0.747379 | 0.747379 | 829.16 | 3713.56 | 0.00361634 | 0.00359808 | 15376.01 | 206 | 0 | 0.00360653 | 0.00573768 | -0.00112386 | 0.00616118 | 0.00503732 | 200 | 6 |
| allocation_b_curve_expert | 206 | 0.746887 | 0.746887 | 0.746887 | 0.746887 | 827.83 | 3710.08 | 0.00361295 | 0.00359479 | 15355.95 | 206 | 0 | 0.00360308 | 0.00573378 | -0.00112041 | 0.00616118 | 0.00504077 | 206 | 0 |
### mid_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 676 | 0.965307 | 0.965307 | 0.965307 | 0.965307 | 413.98 | 1501.70 | 0.01308592 | 0.03033189 | 5000.78 | 676 | 0 | 0.02918626 | 0.05613612 | -0.02918626 | 0.02957210 | 0.00038584 | 0 | 676 |
| bucket_empirical | 676 | 2.533644 | 2.068023 | 2.399644 | 2.533644 | 1020.61 | 2591.86 | 0.02258567 | 0.02793990 | 10648.55 | 676 | 0 | 0.02831593 | 0.04834106 | 0.00232491 | 0.02957210 | 0.03189701 | 653 | 23 |
| weighted_ladder_history | 676 | 1.772158 | 1.524549 | 1.724598 | 1.772158 | 582.65 | 1570.38 | 0.01368440 | 0.02363154 | 5674.69 | 676 | 0 | 0.02365505 | 0.04656641 | -0.00446975 | 0.02957210 | 0.02510235 | 653 | 23 |
| selector_managed_production | 676 | 0.965307 | 0.965307 | 0.965307 | 0.965307 | 413.98 | 1501.70 | 0.01308592 | 0.03033189 | 5000.78 | 676 | 0 | 0.02918626 | 0.05613612 | -0.02918626 | 0.02957210 | 0.00038584 | 0 | 676 |
| residual_surface_production | 676 | 0.852130 | 0.852130 | 0.852130 | 0.852130 | 358.19 | 1365.45 | 0.01189868 | 0.02915658 | 4820.42 | 676 | 0 | 0.02795287 | 0.05541407 | -0.02794497 | 0.02957210 | 0.00162713 | 676 | 0 |
| allocation_high_capital_structural_router_v14 | 676 | 0.852130 | 0.852130 | 0.852130 | 0.852130 | 358.19 | 1365.45 | 0.01189868 | 0.02915658 | 4820.42 | 676 | 0 | 0.02795287 | 0.05541407 | -0.02794497 | 0.02957210 | 0.00162713 | 676 | 0 |
| residual_surface_challenger | 676 | 0.852130 | 0.852130 | 0.852130 | 0.852130 | 358.19 | 1365.45 | 0.01189868 | 0.02915658 | 4820.42 | 676 | 0 | 0.02795287 | 0.05541407 | -0.02794497 | 0.02957210 | 0.00162713 | 676 | 0 |
| allocation_exposure_router | 676 | 0.919809 | 0.904332 | 0.919809 | 0.919809 | 361.38 | 1293.63 | 0.01127280 | 0.02585805 | 4237.26 | 676 | 0 | 0.02489996 | 0.05113434 | -0.02117039 | 0.02957210 | 0.00840171 | 676 | 0 |
| weighted_ladder_history_v2 | 676 | 2.081075 | 1.729265 | 1.987869 | 2.081075 | 685.75 | 1796.08 | 0.01565119 | 0.02455060 | 6796.48 | 676 | 0 | 0.02485632 | 0.04624885 | -0.00076228 | 0.02957210 | 0.02880983 | 653 | 23 |
| weighted_ladder_history_v3 | 676 | 1.401150 | 1.262201 | 1.395222 | 1.401150 | 460.25 | 1320.47 | 0.01150666 | 0.02284233 | 4431.71 | 676 | 0 | 0.02254042 | 0.04741882 | -0.00910410 | 0.02957210 | 0.02046800 | 653 | 23 |
| allocation_b_curve_expert | 676 | 0.919809 | 0.904332 | 0.919809 | 0.919809 | 361.38 | 1293.63 | 0.01127280 | 0.02585805 | 4237.26 | 676 | 0 | 0.02489996 | 0.05113434 | -0.02117039 | 0.02957210 | 0.00840171 | 676 | 0 |
