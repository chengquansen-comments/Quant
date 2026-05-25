# HKIPO Allocation Calibration Evaluation

## Overview

- mode: walk_forward
- total_rows: 5149
- evaluated_rows: 5149
- skipped_rows: 0
- walk_forward_enabled: true
- leakage_guard_enabled: true
- grouped_by_stock_code: true
- train_stock_count: 135
- test_stock_count: 135
- walk_forward_start_date: 2025-05-23
- walk_forward_end_date: 2026-05-22
- production_model: residual_surface_production
- external_model_name: weighted_ladder_history
- actual_production_model: residual_surface_production
- selector_enabled: true
- selector_policy_version: HKIPO_ALLOCATION_SELECTOR_V0_3
- production_guard_fail_fast_enabled: false
- recommended_ci_command: go run ./tools/hkipo/evaluate_allocation_calibration --mode walk_forward --fail-on-guard
- production_guard_pass: true
- production_guard_reason: production_better_than_selector_rule_and_old_weighted
- best_model: allocation_b_curve_expert
- best_model_by_profit_error: allocation_b_curve_expert
- best_model_by_clipped_mape_20: allocation_exposure_router
- production_model_still_best: false
- selector_vs_rule_improvement_pct: 0.00%
- selector_selected_rule_only_count: 5102
- selector_selected_history_count: 0
- selector_selected_empirical_count: 20
- selector_selected_v2_count: 0
- selector_selected_v3_count: 27
- selector_rule_only_pct: 99.09%
- selector_history_like_pct: 0.91%
- selector_total_rows: 5149
- selector_policy_note: selector 大量选择 rule_only 是保守生产策略结果，不代表 selector 未生效。
- residual_vs_rule_improvement_pct: 9.76%
- residual_vs_selector_improvement_pct: 9.76%
- residual_surface_active_count: 5075
- residual_surface_fallback_count: 74
- residual_surface_active_pct: 98.56%
- residual_surface_avg_neighbors: 1575.98
- residual_surface_avg_effective_neighbors: 109.01
- residual_surface_avg_shrink: 0.7255
- residual_surface_avg_residual: 3.189340
- residual_surface_clipped_count: 3585
- residual_surface_fallback_reason: residual_surface_insufficient_neighbors
- residual_surface_promotion_candidate: true
- residual_surface_promotion_reason: meets_walk_forward_promotion_thresholds
- residual_surface_promotion_guard_pass: true
- residual_surface_promotion_guard_reason: residual_surface_stable_across_segments_and_clip_diagnostics
- residual_surface_segment_win_rate_vs_selector: 85.00%
- residual_surface_segment_win_rate_vs_rule: 95.00%
- residual_surface_bad_segment_count: 2
- residual_surface_high_clip_segment_count: 5
- residual_surface_production_active_count: 3694
- residual_surface_production_fallback_selector_count: 1455
- residual_surface_production_fallback_rule_count: 0
- residual_surface_production_active_pct: 71.74%
- residual_surface_production_vs_selector_improvement_pct: 9.59%
- residual_surface_production_vs_rule_improvement_pct: 9.59%
- primary_metric: amount_weighted_abs_error
- secondary_metric: profit_error_hkd
- primary_metric_definition: sum(abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd) / sum(application_amount_hkd)
- profit_error_definition: abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd * abs(actual_day1_return_pct)
- profit_error_hkd_alias: allocation_profit_exposure_error_hkd when day1 return is unavailable
- profit_error_day1_return_rows: 5149
- profit_error_fallback_rows: 0
- clipped_mape_denominator_floor: 0.00000100
- clipped_mape_row_cap: 20.00
- best_clipped_mape: 0.751777
- best_amount_weighted_abs_error: 0.00904317
- best_profit_error_hkd: 10143.46
- best_vs_rule_improvement_pct: 18.94%
- best_vs_prod_improvement_pct: 8.89%

## Model Metrics

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 5149 | 0.927444 | 0.927444 | 0.927444 | 0.927444 | 16529.47 | 145430.23 | 0.01330414 | 0.02621334 | 1402547.28 | 5149 | 0 | 0.02578543 | 0.08491032 | -0.02578292 | 0.02782557 | 0.00204265 | 0 | 5149 |
| bucket_empirical | 5149 | 2.475455 | 1.759565 | 2.199321 | 2.695181 | 36019.02 | 273949.75 | 0.02506126 | 0.02591007 | 2646798.62 | 5149 | 0 | 0.02570425 | 0.08312368 | -0.00359763 | 0.02782557 | 0.02422794 | 5014 | 135 |
| weighted_ladder_history | 5149 | 1.668105 | 1.302325 | 1.528081 | 1.817557 | 26227.86 | 204095.33 | 0.01867089 | 0.02207641 | 1977523.95 | 5149 | 0 | 0.02166232 | 0.08129844 | -0.01089571 | 0.02782557 | 0.01692986 | 5014 | 135 |
| selector_managed_production | 5149 | 0.924411 | 0.924411 | 0.924411 | 0.924411 | 16529.21 | 145430.13 | 0.01330413 | 0.02620232 | 1402547.28 | 5149 | 0 | 0.02577493 | 0.08491003 | -0.02576720 | 0.02782557 | 0.00205837 | 47 | 5102 |
| residual_surface_production | 5149 | 0.825168 | 0.823041 | 0.824264 | 0.825168 | 14944.40 | 136032.10 | 0.01244439 | 0.02044517 | 1320611.20 | 5149 | 0 | 0.02029303 | 0.06665330 | -0.01990687 | 0.02782557 | 0.00791870 | 5149 | 0 |
| residual_surface_challenger | 5149 | 0.796066 | 0.793939 | 0.795162 | 0.796066 | 14915.46 | 136005.19 | 0.01244192 | 0.02043610 | 1320611.20 | 5149 | 0 | 0.02028544 | 0.06665276 | -0.01990427 | 0.02782557 | 0.00792130 | 5075 | 74 |
| allocation_exposure_router | 5149 | 0.749618 | 0.746064 | 0.748714 | 0.749618 | 13901.57 | 126197.02 | 0.01154466 | 0.01875310 | 1225987.98 | 5149 | 0 | 0.01872578 | 0.06509881 | -0.01715391 | 0.02782557 | 0.01067166 | 5149 | 0 |
| weighted_ladder_history_v2 | 5149 | 1.925454 | 1.458462 | 1.749329 | 2.112511 | 29294.77 | 224980.27 | 0.02058148 | 0.02277206 | 2179757.09 | 5149 | 0 | 0.02243345 | 0.08147132 | -0.00859015 | 0.02782557 | 0.01923542 | 5014 | 135 |
| weighted_ladder_history_v3 | 5149 | 1.364650 | 1.107012 | 1.255984 | 1.469197 | 22627.17 | 179891.64 | 0.01645671 | 0.02146375 | 1744687.66 | 5149 | 0 | 0.02097231 | 0.08136077 | -0.01374253 | 0.02782557 | 0.01408304 | 5014 | 135 |
| allocation_b_curve_expert | 5149 | 0.751777 | 0.735931 | 0.747897 | 0.751777 | 10143.46 | 98852.75 | 0.00904317 | 0.01764023 | 958708.64 | 5149 | 0 | 0.01759531 | 0.06195480 | -0.01520361 | 0.02782557 | 0.01262196 | 5149 | 0 |

## Residual Surface Challenger

- model: rule-prior local weighted residual surface
- rule_prior: rule_only allocation rate
- residual_target: log(actual_allocation_rate / rule_only_allocation_rate)
- fallback: rule_only when effective neighbors are below 30
- active_count: 5075
- fallback_count: 74
- active_pct: 98.56%
- avg_neighbors: 1575.98
- avg_effective_neighbors: 109.01
- avg_shrink: 0.7255
- avg_residual: 3.189340
- clipped_count: 3585
- fallback_reason: residual_surface_insufficient_neighbors
- residual_vs_rule_improvement_pct: 9.76%
- residual_vs_selector_improvement_pct: 9.76%
- promotion_candidate: true
- promotion_reason: meets_walk_forward_promotion_thresholds
- production_active_count: 3694
- production_fallback_selector_count: 1455
- production_fallback_rule_count: 0
- production_active_pct: 71.74%
- production_vs_selector_improvement_pct: 9.59%
- production_vs_rule_improvement_pct: 9.59%


## Residual Surface Promotion Guard

- pass: true
- reason: residual_surface_stable_across_segments_and_clip_diagnostics
- segment_win_rate_vs_selector: 85.00%
- segment_win_rate_vs_rule: 95.00%
- bad_segment_count: 2
- high_clip_segment_count: 5


## Residual Surface Segment Diagnostics

| group_key | rows | residual_profit_error_hkd | selector_profit_error_hkd | rule_only_profit_error_hkd | residual_regret_hkd | vs_selector | vs_rule | clipped_pct | fallback_pct | avg_neighbors | avg_shrink |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual_selected_model=empirical | 20 | 142.10 | 123.56 | 145.46 | 18.54 | -15.00% | 2.31% | 0.00% | 0.00% | 624.00 | 0.2173 |
| actual_selected_model=rule_only | 5102 | 15051.53 | 16680.23 | 16680.23 | -1628.71 | 9.76% | 9.76% | 70.11% | 1.45% | 1560.81 | 0.7288 |
| actual_selected_model=v3 | 27 | 147.81 | 143.69 | 177.73 | 4.12 | -2.87% | 16.83% | 29.63% | 0.00% | 853.30 | 0.4888 |
| allocation_group=A | 3848 | 1413.77 | 2105.60 | 2105.96 | -691.84 | 32.86% | 32.87% | 84.75% | 0.94% | 1857.69 | 0.8297 |
| allocation_group=B | 1301 | 54849.77 | 59190.27 | 59190.27 | -4340.50 | 7.33% | 7.33% | 24.90% | 2.92% | 653.63 | 0.4109 |
| amount_bucket=large_application | 1788 | 41794.63 | 45647.64 | 45647.64 | -3853.01 | 8.44% | 8.44% | 38.20% | 2.46% | 974.21 | 0.5147 |
| amount_bucket=medium_application | 751 | 1485.83 | 2687.75 | 2686.43 | -1201.92 | 44.72% | 44.69% | 80.69% | 1.20% | 1796.54 | 0.8252 |
| amount_bucket=small_application | 2610 | 365.93 | 564.15 | 565.05 | -198.22 | 35.14% | 35.24% | 87.97% | 0.80% | 1880.33 | 0.8389 |
| demand_bucket=extreme_demand | 1407 | 1092.68 | 1207.85 | 1208.81 | -115.17 | 9.54% | 9.61% | 74.84% | 0.00% | 1627.36 | 0.7727 |
| demand_bucket=high_demand | 1308 | 1636.51 | 2048.62 | 2048.62 | -412.11 | 20.12% | 20.12% | 77.37% | 0.46% | 1794.29 | 0.7923 |
| demand_bucket=low_demand | 1235 | 49879.13 | 55061.07 | 55061.07 | -5181.94 | 9.41% | 9.41% | 63.72% | 0.81% | 1430.73 | 0.6585 |
| demand_bucket=mid_demand | 1199 | 9608.88 | 10616.72 | 10616.72 | -1007.84 | 9.49% | 9.49% | 61.13% | 4.84% | 1330.43 | 0.6630 |
| pool=A | 3848 | 1413.77 | 2105.60 | 2105.96 | -691.84 | 32.86% | 32.87% | 84.75% | 0.94% | 1857.69 | 0.8297 |
| pool=B | 1301 | 54849.77 | 59190.27 | 59190.27 | -4340.50 | 7.33% | 7.33% | 24.90% | 2.92% | 653.63 | 0.4109 |
| regime=mechanism_a | 4372 | 12939.16 | 14801.28 | 14801.59 | -1862.12 | 12.58% | 12.58% | 77.08% | 0.00% | 1787.83 | 0.7879 |
| regime=old_pn18 | 777 | 26035.66 | 26251.84 | 26251.84 | -216.18 | 0.82% | 0.82% | 27.67% | 9.52% | 234.71 | 0.3375 |
| residual_active=active | 5075 | 14541.64 | 16178.92 | 16179.19 | -1637.28 | 10.12% | 10.12% | 70.64% | 0.00% | 1575.98 | 0.7255 |
| residual_active=fallback | 74 | 40552.41 | 40552.41 | 40552.41 | 0.00 | 0.00% | 0.00% | 0.00% | 100.00% | 8.70 | 0.0000 |
| residual_clipped=clipped | 3585 | 1527.23 | 2327.46 | 2327.19 | -800.24 | 34.38% | 34.37% | 100.00% | 0.00% | 2029.14 | 0.9161 |
| residual_clipped=not_clipped | 1564 | 45603.97 | 49082.44 | 49083.95 | -3478.47 | 7.09% | 7.09% | 0.00% | 4.73% | 463.09 | 0.2669 |


## Residual Surface Clip Diagnostics

- residual_clip_count: 3585
- residual_clip_pct: 69.63%
- clipped_rows_profit_error_hkd: 1527.23
- unclipped_rows_profit_error_hkd: 45603.97
- clipped_rows_vs_selector_improvement_pct: 34.38%
- unclipped_rows_vs_selector_improvement_pct: 7.09%
- clip_driven_gain_risk: false
- conclusion: both_clipped_and_unclipped_rows_improve


## Residual Surface Bad Segments

| group_key | rows | residual_profit_error_hkd | selector_profit_error_hkd | rule_only_profit_error_hkd | residual_regret_hkd | vs_selector | vs_rule | clipped_pct | fallback_pct | avg_neighbors | avg_shrink |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual_selected_model=empirical | 20 | 142.10 | 123.56 | 145.46 | 18.54 | -15.00% | 2.31% | 0.00% | 0.00% | 624.00 | 0.2173 |
| actual_selected_model=v3 | 27 | 147.81 | 143.69 | 177.73 | 4.12 | -2.87% | 16.83% | 29.63% | 0.00% | 853.30 | 0.4888 |


## Bucket Tuning Recommendations

| bucket | count | production_model | production_clipped_mape | best_model | best_clipped_mape | best_profit_error_hkd | improvement | promote | recommendation |
|---|---:|---|---:|---|---:|---:|---:|---|---|
| mid_demand:large_application:B:b_head | 30 | residual_surface_production | 0.889700 | allocation_b_curve_expert | 0.407828 | 6080.96 | 54.16% | true | evaluate_bucket_override |
| low_demand:large_application:B:b_head | 32 | residual_surface_production | 0.891364 | allocation_b_curve_expert | 0.457723 | 60038.00 | 48.65% | true | evaluate_bucket_override |
| extreme_demand:large_application:B:b_head | 38 | residual_surface_production | 0.937537 | allocation_b_curve_expert | 0.502216 | 1253.65 | 46.43% | true | evaluate_bucket_override |
| extreme_demand:large_application:B:b_mid | 228 | residual_surface_production | 0.900289 | allocation_b_curve_expert | 0.548007 | 2846.99 | 39.13% | true | evaluate_bucket_override |
| extreme_demand:large_application:B:b_top | 35 | residual_surface_production | 0.903872 | weighted_ladder_history | 0.575675 | 3813.83 | 36.31% | true | evaluate_bucket_override |
| extreme_demand:medium_application:A | 212 | residual_surface_production | 0.960815 | weighted_ladder_history | 0.675725 | 408.98 | 29.67% | true | evaluate_bucket_override |
| low_demand:large_application:B:b_top | 32 | residual_surface_production | 0.889378 | allocation_b_curve_expert | 0.639589 | 332723.99 | 28.09% | true | evaluate_bucket_override |
| low_demand:large_application:B:b_mid | 277 | residual_surface_production | 0.780937 | allocation_b_curve_expert | 0.595228 | 70085.76 | 23.78% | true | evaluate_bucket_override |
| extreme_demand:large_application:A | 147 | residual_surface_production | 0.886938 | weighted_ladder_history_v3 | 0.743733 | 938.25 | 16.15% | true | evaluate_bucket_override |
| mid_demand:medium_application:A | 184 | residual_surface_production | 0.712949 | weighted_ladder_history_v3 | 0.624197 | 773.53 | 12.45% | true | evaluate_bucket_override |
| low_demand:small_application:A | 610 | residual_surface_production | 0.742575 | allocation_exposure_router | 0.680630 | 686.21 | 8.34% | true | evaluate_bucket_override |
| mid_demand:large_application:B:b_mid | 265 | residual_surface_production | 0.713489 | allocation_exposure_router | 0.660783 | 28649.33 | 7.39% | true | evaluate_bucket_override |
| high_demand:small_application:A | 660 | residual_surface_production | 0.901785 | allocation_exposure_router | 0.869364 | 195.68 | 3.60% | true | evaluate_bucket_override |
| high_demand:large_application:B:b_head | 34 | residual_surface_production | 0.832481 | weighted_ladder_history_v3 | 0.827652 | 2437.94 | 0.58% | false | keep_production_model |
| high_demand:large_application:B:b_mid | 268 | residual_surface_production | 0.722291 | allocation_exposure_router | 0.719887 | 4716.76 | 0.33% | false | keep_production_model |
| mid_demand:large_application:A | 98 | residual_surface_production | 0.665387 | weighted_ladder_history_v3 | 0.755164 | 3425.18 | -13.49% | false | keep_production_model |
| extreme_demand:small_application:A | 747 | residual_surface_production | 0.951695 | weighted_ladder_history_v3 | 1.084924 | 131.32 | -14.00% | false | keep_production_model |
| low_demand:medium_application:A | 171 | residual_surface_production | 0.635852 | allocation_exposure_router | 0.741692 | 3451.39 | -16.65% | false | keep_production_model |
| low_demand:large_application:A | 113 | residual_surface_production | 0.822690 | allocation_b_curve_expert | 0.961128 | 23151.90 | -16.83% | false | keep_production_model |
| mid_demand:small_application:A | 593 | residual_surface_production | 0.851443 | weighted_ladder_history_v3 | 1.056401 | 355.61 | -24.07% | false | keep_production_model |
| high_demand:medium_application:A | 184 | residual_surface_production | 0.711973 | weighted_ladder_history_v3 | 0.899288 | 657.35 | -26.31% | false | keep_production_model |
| high_demand:large_application:A | 129 | residual_surface_production | 0.693573 | weighted_ladder_history_v3 | 0.945786 | 1015.01 | -36.36% | false | keep_production_model |
| mid_demand:large_application:B:b_top | 29 | residual_surface_production | 0.829417 | allocation_b_curve_expert | 1.247230 | 41558.94 | -50.37% | false | keep_production_model |
| high_demand:large_application:B:b_top | 33 | residual_surface_production | 0.747316 | weighted_ladder_history_v3 | 1.403839 | 9668.83 | -87.85% | false | keep_production_model |

## Walk-forward Metrics By Month

### 2025-05

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| bucket_empirical | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| weighted_ladder_history | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| selector_managed_production | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| residual_surface_production | 91 | 0.964652 | 0.964652 | 0.964652 | 0.964652 | 27388.85 | 97404.21 | 0.02442528 | 0.02731370 | 795266.76 | 91 | 0 | 0.01666833 | 0.03317848 | -0.01666833 | 0.01730949 | 0.00064116 | 91 | 0 |
| residual_surface_challenger | 91 | 0.964652 | 0.964652 | 0.964652 | 0.964652 | 27388.85 | 97404.21 | 0.02442528 | 0.02731370 | 795266.76 | 91 | 0 | 0.01666833 | 0.03317848 | -0.01666833 | 0.01730949 | 0.00064116 | 31 | 60 |
| allocation_exposure_router | 91 | 0.964652 | 0.964652 | 0.964652 | 0.964652 | 27388.85 | 97404.21 | 0.02442528 | 0.02731370 | 795266.76 | 91 | 0 | 0.01666833 | 0.03317848 | -0.01666833 | 0.01730949 | 0.00064116 | 91 | 0 |
| weighted_ladder_history_v2 | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| weighted_ladder_history_v3 | 91 | 0.966539 | 0.966539 | 0.966539 | 0.966539 | 27390.03 | 97410.68 | 0.02442690 | 0.02732478 | 795266.76 | 91 | 0 | 0.01668185 | 0.03318356 | -0.01668185 | 0.01730949 | 0.00062765 | 0 | 91 |
| allocation_b_curve_expert | 91 | 0.964652 | 0.964652 | 0.964652 | 0.964652 | 27388.85 | 97404.21 | 0.02442528 | 0.02731370 | 795266.76 | 91 | 0 | 0.01666833 | 0.03317848 | -0.01666833 | 0.01730949 | 0.00064116 | 91 | 0 |
### 2025-06

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 498 | 0.934354 | 0.934354 | 0.934354 | 0.934354 | 28940.31 | 152165.96 | 0.05555123 | 0.04071256 | 1399407.62 | 498 | 0 | 0.04099787 | 0.07665353 | -0.04099787 | 0.04227466 | 0.00127679 | 0 | 498 |
| bucket_empirical | 498 | 0.939421 | 0.932219 | 0.939421 | 0.939421 | 16698.97 | 89110.51 | 0.03253157 | 0.02971439 | 803628.06 | 498 | 0 | 0.02995948 | 0.06102961 | -0.00755663 | 0.04227466 | 0.03471803 | 454 | 44 |
| weighted_ladder_history | 498 | 0.655744 | 0.655744 | 0.655744 | 0.655744 | 19073.19 | 106761.45 | 0.03897540 | 0.02686027 | 989105.49 | 498 | 0 | 0.02717859 | 0.06097579 | -0.02016842 | 0.04227466 | 0.02210624 | 454 | 44 |
| selector_managed_production | 498 | 0.934354 | 0.934354 | 0.934354 | 0.934354 | 28940.31 | 152165.96 | 0.05555123 | 0.04071256 | 1399407.62 | 498 | 0 | 0.04099787 | 0.07665353 | -0.04099787 | 0.04227466 | 0.00127679 | 0 | 498 |
| residual_surface_production | 498 | 0.883988 | 0.883988 | 0.883988 | 0.883988 | 28729.36 | 151153.92 | 0.05518176 | 0.03931449 | 1393987.97 | 498 | 0 | 0.03956986 | 0.07519511 | -0.03947222 | 0.04227466 | 0.00280244 | 498 | 0 |
| residual_surface_challenger | 498 | 0.882064 | 0.882064 | 0.882064 | 0.882064 | 28728.50 | 151152.82 | 0.05518136 | 0.03931291 | 1393987.97 | 498 | 0 | 0.03956825 | 0.07519507 | -0.03947061 | 0.04227466 | 0.00280405 | 484 | 14 |
| allocation_exposure_router | 498 | 0.592401 | 0.592401 | 0.592401 | 0.592401 | 20702.41 | 115160.67 | 0.04204171 | 0.02744204 | 1078816.47 | 498 | 0 | 0.02775306 | 0.06340686 | -0.02453480 | 0.04227466 | 0.01773986 | 498 | 0 |
| weighted_ladder_history_v2 | 498 | 0.723048 | 0.723048 | 0.723048 | 0.723048 | 17684.78 | 99495.64 | 0.03632287 | 0.02655314 | 918124.87 | 498 | 0 | 0.02687462 | 0.05937744 | -0.01644956 | 0.04227466 | 0.02582510 | 454 | 44 |
| weighted_ladder_history_v3 | 498 | 0.595232 | 0.595232 | 0.595232 | 0.595232 | 20709.73 | 115177.07 | 0.04204769 | 0.02746124 | 1078816.47 | 498 | 0 | 0.02777215 | 0.06341106 | -0.02455389 | 0.04227466 | 0.01772077 | 454 | 44 |
| allocation_b_curve_expert | 498 | 0.613068 | 0.613068 | 0.613068 | 0.613068 | 25070.29 | 130869.44 | 0.04777651 | 0.02836253 | 1228329.28 | 498 | 0 | 0.02866976 | 0.06440082 | -0.02534048 | 0.04227466 | 0.01693418 | 498 | 0 |
### 2025-07

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 188 | 0.947847 | 0.947847 | 0.947847 | 0.947847 | 18579.33 | 460937.84 | 0.05390175 | 0.04113197 | 4193188.33 | 188 | 0 | 0.03298403 | 0.04887689 | -0.03298403 | 0.03389581 | 0.00091178 | 0 | 188 |
| bucket_empirical | 188 | 1.886622 | 1.566500 | 1.833849 | 1.886622 | 31884.26 | 369379.79 | 0.04319502 | 0.03897328 | 3026490.14 | 188 | 0 | 0.03866510 | 0.04854775 | 0.02910142 | 0.03389581 | 0.06299724 | 188 | 0 |
| weighted_ladder_history | 188 | 1.214783 | 1.114392 | 1.213810 | 1.214783 | 18898.33 | 309650.73 | 0.03621034 | 0.02815172 | 2694023.09 | 188 | 0 | 0.02527098 | 0.03251324 | 0.01076446 | 0.03389581 | 0.04466027 | 188 | 0 |
| selector_managed_production | 188 | 0.947847 | 0.947847 | 0.947847 | 0.947847 | 18579.33 | 460937.84 | 0.05390175 | 0.04113197 | 4193188.33 | 188 | 0 | 0.03298403 | 0.04887689 | -0.03298403 | 0.03389581 | 0.00091178 | 0 | 188 |
| residual_surface_production | 188 | 0.850958 | 0.850958 | 0.850958 | 0.850958 | 18299.96 | 458305.21 | 0.05359390 | 0.03841678 | 4180523.64 | 188 | 0 | 0.03068478 | 0.04645411 | -0.03061941 | 0.03389581 | 0.00327640 | 188 | 0 |
| residual_surface_challenger | 188 | 0.826406 | 0.826406 | 0.826406 | 0.826406 | 18247.50 | 458248.01 | 0.05358721 | 0.03836086 | 4180523.64 | 188 | 0 | 0.03062084 | 0.04645089 | -0.03055547 | 0.03389581 | 0.00334035 | 188 | 0 |
| allocation_exposure_router | 188 | 0.955113 | 0.916037 | 0.955113 | 0.955113 | 13654.71 | 287333.18 | 0.03360054 | 0.02496466 | 2592154.99 | 188 | 0 | 0.02048391 | 0.02983345 | 0.00239351 | 0.03389581 | 0.03628932 | 188 | 0 |
| weighted_ladder_history_v2 | 188 | 1.426723 | 1.270276 | 1.415033 | 1.426723 | 23723.13 | 328244.42 | 0.03838468 | 0.03085095 | 2787317.14 | 188 | 0 | 0.02929417 | 0.03661729 | 0.01759334 | 0.03389581 | 0.05148915 | 188 | 0 |
| weighted_ladder_history_v3 | 188 | 0.955113 | 0.916037 | 0.955113 | 0.955113 | 13654.71 | 287333.18 | 0.03360054 | 0.02496466 | 2592154.99 | 188 | 0 | 0.02048391 | 0.02983345 | 0.00239351 | 0.03389581 | 0.03628932 | 188 | 0 |
| allocation_b_curve_expert | 188 | 0.950084 | 0.911008 | 0.950084 | 0.950084 | 13475.35 | 359361.34 | 0.04202347 | 0.02623840 | 3307265.47 | 188 | 0 | 0.02099200 | 0.03170528 | -0.00650560 | 0.03389581 | 0.02739021 | 188 | 0 |
### 2025-08

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 151 | 0.953479 | 0.953479 | 0.953479 | 0.953479 | 1197.71 | 846.57 | 0.00020485 | 0.00146370 | 3904.20 | 151 | 0 | 0.00142626 | 0.00234644 | -0.00142626 | 0.00145304 | 0.00002678 | 0 | 151 |
| bucket_empirical | 151 | 3.172694 | 2.342704 | 2.923867 | 3.183116 | 11105.37 | 6460.57 | 0.00156327 | 0.00343536 | 49191.39 | 151 | 0 | 0.00337721 | 0.00644591 | 0.00303242 | 0.00145304 | 0.00448546 | 151 | 0 |
| weighted_ladder_history | 151 | 1.767949 | 1.575639 | 1.741647 | 1.767949 | 5438.32 | 3094.19 | 0.00074870 | 0.00230467 | 23965.00 | 151 | 0 | 0.00226016 | 0.00444689 | 0.00183234 | 0.00145304 | 0.00328538 | 151 | 0 |
| selector_managed_production | 151 | 0.819812 | 0.819812 | 0.819812 | 0.819812 | 1182.17 | 838.61 | 0.00020292 | 0.00108969 | 3904.20 | 151 | 0 | 0.00106577 | 0.00194989 | -0.00090624 | 0.00145304 | 0.00054680 | 39 | 112 |
| residual_surface_production | 151 | 0.806735 | 0.806735 | 0.806735 | 0.806735 | 1155.65 | 823.70 | 0.00019931 | 0.00106250 | 3828.24 | 151 | 0 | 0.00103912 | 0.00190692 | -0.00087959 | 0.00145304 | 0.00057345 | 151 | 0 |
| residual_surface_challenger | 151 | 0.902310 | 0.902310 | 0.902310 | 0.902310 | 1156.71 | 816.62 | 0.00019760 | 0.00141280 | 3800.86 | 151 | 0 | 0.00137537 | 0.00230008 | -0.00137537 | 0.00145304 | 0.00007767 | 151 | 0 |
| allocation_exposure_router | 151 | 0.890548 | 0.890548 | 0.890548 | 0.890548 | 1557.48 | 921.68 | 0.00022302 | 0.00137509 | 5305.01 | 151 | 0 | 0.00133758 | 0.00229567 | -0.00126795 | 0.00145304 | 0.00018510 | 151 | 0 |
| weighted_ladder_history_v2 | 151 | 2.176785 | 1.823779 | 2.099055 | 2.176785 | 6925.98 | 3950.94 | 0.00095601 | 0.00273932 | 30715.03 | 151 | 0 | 0.00269046 | 0.00531730 | 0.00233840 | 0.00145304 | 0.00379144 | 151 | 0 |
| weighted_ladder_history_v3 | 151 | 1.316988 | 1.240658 | 1.314852 | 1.316988 | 3886.24 | 2219.61 | 0.00053708 | 0.00180263 | 17093.54 | 151 | 0 | 0.00176389 | 0.00339619 | 0.00121043 | 0.00145304 | 0.00266347 | 151 | 0 |
| allocation_b_curve_expert | 151 | 0.890548 | 0.890548 | 0.890548 | 0.890548 | 1557.48 | 921.68 | 0.00022302 | 0.00137509 | 5305.01 | 151 | 0 | 0.00133758 | 0.00229567 | -0.00126795 | 0.00145304 | 0.00018510 | 151 | 0 |
### 2025-09

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 403 | 0.931895 | 0.931895 | 0.931895 | 0.931895 | 14006.12 | 39420.84 | 0.00166589 | 0.01242976 | 353665.34 | 403 | 0 | 0.01210707 | 0.03946342 | -0.01210707 | 0.01228864 | 0.00018157 | 0 | 403 |
| bucket_empirical | 403 | 4.357836 | 2.759185 | 3.888005 | 4.359470 | 94054.59 | 183168.66 | 0.00774056 | 0.01318193 | 1716502.33 | 403 | 0 | 0.01329691 | 0.03447880 | 0.00033207 | 0.01228864 | 0.01262071 | 403 | 0 |
| weighted_ladder_history | 403 | 2.968194 | 2.217742 | 2.810029 | 2.968194 | 50734.29 | 99943.37 | 0.00422353 | 0.01186101 | 930792.39 | 403 | 0 | 0.01177770 | 0.03463347 | -0.00289170 | 0.01228864 | 0.00939694 | 403 | 0 |
| selector_managed_production | 403 | 0.931895 | 0.931895 | 0.931895 | 0.931895 | 14006.12 | 39420.84 | 0.00166589 | 0.01242976 | 353665.34 | 403 | 0 | 0.01210707 | 0.03946342 | -0.01210707 | 0.01228864 | 0.00018157 | 0 | 403 |
| residual_surface_production | 403 | 0.824143 | 0.824143 | 0.824143 | 0.824143 | 13608.46 | 38599.51 | 0.00163119 | 0.01199922 | 348388.11 | 403 | 0 | 0.01166631 | 0.03912291 | -0.01166007 | 0.01228864 | 0.00062856 | 403 | 0 |
| residual_surface_challenger | 403 | 0.800154 | 0.800154 | 0.800154 | 0.800154 | 13603.63 | 38586.91 | 0.00163065 | 0.01198882 | 348388.11 | 403 | 0 | 0.01165592 | 0.03912259 | -0.01164968 | 0.01228864 | 0.00063896 | 403 | 0 |
| allocation_exposure_router | 403 | 0.762243 | 0.762243 | 0.762243 | 0.762243 | 13555.13 | 38341.53 | 0.00162028 | 0.01181462 | 348388.11 | 403 | 0 | 0.01149624 | 0.03908225 | -0.01134390 | 0.01228864 | 0.00094473 | 403 | 0 |
| weighted_ladder_history_v2 | 403 | 3.501570 | 2.426873 | 3.206397 | 3.502533 | 61446.09 | 121669.40 | 0.00514165 | 0.01233199 | 1138229.04 | 403 | 0 | 0.01230669 | 0.03424999 | -0.00149133 | 0.01228864 | 0.01079730 | 403 | 0 |
| weighted_ladder_history_v3 | 403 | 2.327699 | 1.921601 | 2.264597 | 2.327699 | 38149.01 | 74518.36 | 0.00314909 | 0.01139689 | 691513.61 | 403 | 0 | 0.01124892 | 0.03525052 | -0.00462999 | 0.01228864 | 0.00765864 | 403 | 0 |
| allocation_b_curve_expert | 403 | 0.764622 | 0.764622 | 0.764622 | 0.764622 | 23040.03 | 46927.68 | 0.00198313 | 0.01176092 | 436588.47 | 403 | 0 | 0.01144416 | 0.03907669 | -0.01076849 | 0.01228864 | 0.00152014 | 403 | 0 |
### 2025-10

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 366 | 0.946055 | 0.946055 | 0.946055 | 0.946055 | 2550.03 | 69988.82 | 0.00721458 | 0.00864574 | 683484.67 | 366 | 0 | 0.00967023 | 0.03985724 | -0.00967023 | 0.00992544 | 0.00025520 | 0 | 366 |
| bucket_empirical | 366 | 2.160420 | 1.872193 | 2.152899 | 2.160420 | 13582.68 | 443855.76 | 0.04575350 | 0.00887540 | 4381934.67 | 366 | 0 | 0.00982392 | 0.03274096 | 0.00095843 | 0.00992544 | 0.01088386 | 366 | 0 |
| weighted_ladder_history | 366 | 1.438166 | 1.374519 | 1.438166 | 1.438166 | 9961.03 | 335689.52 | 0.03460352 | 0.00824528 | 3315128.57 | 366 | 0 | 0.00916542 | 0.03310282 | -0.00152325 | 0.00992544 | 0.00840218 | 366 | 0 |
| selector_managed_production | 366 | 0.946055 | 0.946055 | 0.946055 | 0.946055 | 2550.03 | 69988.82 | 0.00721458 | 0.00864574 | 683484.67 | 366 | 0 | 0.00967023 | 0.03985724 | -0.00967023 | 0.00992544 | 0.00025520 | 0 | 366 |
| residual_surface_production | 366 | 0.899693 | 0.899693 | 0.899693 | 0.899693 | 2479.36 | 68250.79 | 0.00703542 | 0.00815643 | 666739.38 | 366 | 0 | 0.00911037 | 0.03864921 | -0.00911037 | 0.00992544 | 0.00081506 | 366 | 0 |
| residual_surface_challenger | 366 | 0.818816 | 0.818816 | 0.818816 | 0.818816 | 2435.38 | 68194.57 | 0.00702963 | 0.00810315 | 666739.38 | 366 | 0 | 0.00905744 | 0.03864525 | -0.00905617 | 0.00992544 | 0.00086927 | 366 | 0 |
| allocation_exposure_router | 366 | 0.718132 | 0.718132 | 0.718132 | 0.718132 | 2266.55 | 68003.51 | 0.00700993 | 0.00807451 | 666739.38 | 366 | 0 | 0.00902925 | 0.03864506 | -0.00901933 | 0.00992544 | 0.00090611 | 366 | 0 |
| weighted_ladder_history_v2 | 366 | 1.690921 | 1.562158 | 1.690921 | 1.690921 | 12017.08 | 404464.81 | 0.04169301 | 0.00858126 | 3994952.16 | 366 | 0 | 0.00952500 | 0.03301523 | -0.00027393 | 0.00992544 | 0.00965150 | 366 | 0 |
| weighted_ladder_history_v3 | 366 | 1.158518 | 1.146635 | 1.158518 | 1.158518 | 7597.84 | 255628.21 | 0.02635064 | 0.00790120 | 2523438.20 | 366 | 0 | 0.00880072 | 0.03361226 | -0.00306542 | 0.00992544 | 0.00686002 | 366 | 0 |
| allocation_b_curve_expert | 366 | 0.730164 | 0.730164 | 0.730164 | 0.730164 | 1905.19 | 55175.37 | 0.00568758 | 0.00820454 | 539943.00 | 366 | 0 | 0.00917953 | 0.03871685 | -0.00786319 | 0.00992544 | 0.00206224 | 366 | 0 |
### 2025-11

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 430 | 0.908352 | 0.908352 | 0.908352 | 0.908352 | 5107.23 | 114901.48 | 0.00764895 | 0.01974664 | 1047863.58 | 430 | 0 | 0.01989033 | 0.04453293 | -0.01986082 | 0.02092668 | 0.00106587 | 0 | 430 |
| bucket_empirical | 430 | 2.365143 | 1.674357 | 2.162656 | 2.392471 | 18892.28 | 565519.48 | 0.03764644 | 0.01446703 | 5506415.65 | 430 | 0 | 0.01489293 | 0.03447451 | 0.00567526 | 0.02092668 | 0.02660195 | 430 | 0 |
| weighted_ladder_history | 430 | 1.470521 | 1.220897 | 1.424776 | 1.471698 | 14024.72 | 354915.57 | 0.02362661 | 0.01119778 | 3428617.56 | 430 | 0 | 0.01145964 | 0.03194419 | -0.00041343 | 0.02092668 | 0.02051325 | 430 | 0 |
| selector_managed_production | 430 | 0.918976 | 0.918976 | 0.918976 | 0.918976 | 5109.53 | 114903.06 | 0.00764906 | 0.01974737 | 1047863.58 | 430 | 0 | 0.01989119 | 0.04453293 | -0.01985518 | 0.02092668 | 0.00107150 | 8 | 422 |
| residual_surface_production | 430 | 0.902138 | 0.899124 | 0.902138 | 0.902138 | 4917.38 | 110066.59 | 0.00732709 | 0.01791096 | 1012077.31 | 430 | 0 | 0.01804355 | 0.04149815 | -0.01719115 | 0.02092668 | 0.00373553 | 430 | 0 |
| residual_surface_challenger | 430 | 0.835307 | 0.832293 | 0.835307 | 0.835307 | 4887.28 | 110037.31 | 0.00732515 | 0.01789321 | 1012077.31 | 430 | 0 | 0.01802497 | 0.04149741 | -0.01717865 | 0.02092668 | 0.00374803 | 430 | 0 |
| allocation_exposure_router | 430 | 0.861263 | 0.858250 | 0.861263 | 0.861263 | 4831.83 | 109990.58 | 0.00732204 | 0.01789573 | 1012077.31 | 430 | 0 | 0.01801390 | 0.04149646 | -0.01705811 | 0.02092668 | 0.00386857 | 430 | 0 |
| weighted_ladder_history_v2 | 430 | 1.734669 | 1.370468 | 1.671989 | 1.742718 | 16112.87 | 422183.70 | 0.02810462 | 0.01212122 | 4094396.60 | 430 | 0 | 0.01243146 | 0.03197356 | 0.00251983 | 0.02092668 | 0.02344652 | 430 | 0 |
| weighted_ladder_history_v3 | 430 | 1.172204 | 1.059263 | 1.152216 | 1.172204 | 11653.69 | 278936.72 | 0.01856872 | 0.01110990 | 2690163.50 | 430 | 0 | 0.01132297 | 0.03274966 | -0.00406847 | 0.02092668 | 0.01685821 | 430 | 0 |
| allocation_b_curve_expert | 430 | 0.959452 | 0.918422 | 0.949623 | 0.959452 | 13377.86 | 154921.14 | 0.01031305 | 0.01721938 | 1471001.29 | 430 | 0 | 0.01733016 | 0.04094832 | -0.01337885 | 0.02092668 | 0.00754783 | 430 | 0 |
### 2025-12

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 987 | 0.911238 | 0.911238 | 0.911238 | 0.911238 | 28789.88 | 273361.23 | 0.04742800 | 0.04944512 | 2662509.00 | 987 | 0 | 0.04645727 | 0.13808137 | -0.04645727 | 0.05348444 | 0.00702717 | 0 | 987 |
| bucket_empirical | 987 | 1.668336 | 1.461421 | 1.637811 | 1.669460 | 29816.42 | 283566.93 | 0.04919868 | 0.04584584 | 2770777.03 | 987 | 0 | 0.04235463 | 0.14717189 | -0.03029026 | 0.05348444 | 0.02319417 | 987 | 0 |
| weighted_ladder_history | 987 | 1.098156 | 1.023117 | 1.095898 | 1.098156 | 27400.48 | 263503.23 | 0.04571764 | 0.04458322 | 2583324.29 | 987 | 0 | 0.04105013 | 0.14440672 | -0.03404107 | 0.05348444 | 0.01944336 | 987 | 0 |
| selector_managed_production | 987 | 0.911238 | 0.911238 | 0.911238 | 0.911238 | 28789.88 | 273361.23 | 0.04742800 | 0.04944512 | 2662509.00 | 987 | 0 | 0.04645727 | 0.13808137 | -0.04645727 | 0.05348444 | 0.00702717 | 0 | 987 |
| residual_surface_production | 987 | 0.764872 | 0.764872 | 0.764872 | 0.764872 | 25158.98 | 256075.66 | 0.04442896 | 0.02646262 | 2516401.90 | 987 | 0 | 0.02613114 | 0.08774124 | -0.02488754 | 0.05348444 | 0.02859690 | 987 | 0 |
| residual_surface_challenger | 987 | 0.720385 | 0.720385 | 0.720385 | 0.720385 | 25138.01 | 256048.28 | 0.04442421 | 0.02644446 | 2516401.90 | 987 | 0 | 0.02611286 | 0.08774071 | -0.02486873 | 0.05348444 | 0.02861571 | 987 | 0 |
| allocation_exposure_router | 987 | 0.692733 | 0.692733 | 0.692733 | 0.692733 | 25093.61 | 255978.92 | 0.04441218 | 0.02639764 | 2516401.90 | 987 | 0 | 0.02606784 | 0.08773868 | -0.02478737 | 0.05348444 | 0.02869707 | 987 | 0 |
| weighted_ladder_history_v2 | 987 | 1.296454 | 1.172822 | 1.290068 | 1.296454 | 28414.65 | 270915.05 | 0.04700359 | 0.04513045 | 2649282.78 | 987 | 0 | 0.04157407 | 0.14578605 | -0.03217847 | 0.05348444 | 0.02130597 | 987 | 0 |
| weighted_ladder_history_v3 | 987 | 0.873145 | 0.848814 | 0.873145 | 0.873145 | 26431.92 | 256872.24 | 0.04456717 | 0.04415952 | 2525046.51 | 987 | 0 | 0.04067115 | 0.14283374 | -0.03636921 | 0.05348444 | 0.01711523 | 987 | 0 |
| allocation_b_curve_expert | 987 | 0.631204 | 0.631204 | 0.631204 | 0.631204 | 8376.30 | 175141.94 | 0.03038702 | 0.02153011 | 1721273.44 | 987 | 0 | 0.02149600 | 0.07519102 | -0.01950401 | 0.05348444 | 0.03398043 | 987 | 0 |
### 2026-01

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 457 | 0.907604 | 0.907604 | 0.907604 | 0.907604 | 28784.26 | 154999.81 | 0.00928629 | 0.01720555 | 1461184.76 | 457 | 0 | 0.01838452 | 0.07047636 | -0.01838417 | 0.01961450 | 0.00123032 | 0 | 457 |
| bucket_empirical | 457 | 3.304482 | 1.972406 | 2.622995 | 4.373299 | 67190.79 | 252202.72 | 0.01510988 | 0.01903904 | 2223816.31 | 457 | 0 | 0.02030867 | 0.06066802 | 0.00325650 | 0.01961450 | 0.02287099 | 457 | 0 |
| weighted_ladder_history | 457 | 2.498247 | 1.601681 | 2.031768 | 3.419214 | 50736.66 | 214079.22 | 0.01282584 | 0.01555382 | 1930676.13 | 457 | 0 | 0.01663379 | 0.06090958 | -0.00399958 | 0.01961450 | 0.01561492 | 457 | 0 |
| selector_managed_production | 457 | 0.907604 | 0.907604 | 0.907604 | 0.907604 | 28784.26 | 154999.81 | 0.00928629 | 0.01720555 | 1461184.76 | 457 | 0 | 0.01838452 | 0.07047636 | -0.01838417 | 0.01961450 | 0.00123032 | 0 | 457 |
| residual_surface_production | 457 | 0.765566 | 0.765566 | 0.765566 | 0.765566 | 25411.95 | 138174.70 | 0.00827827 | 0.01450941 | 1309041.07 | 457 | 0 | 0.01549566 | 0.06406522 | -0.01503714 | 0.01961450 | 0.00457735 | 457 | 0 |
| residual_surface_challenger | 457 | 0.765566 | 0.765566 | 0.765566 | 0.765566 | 25411.95 | 138174.70 | 0.00827827 | 0.01450941 | 1309041.07 | 457 | 0 | 0.01549566 | 0.06406522 | -0.01503714 | 0.01961450 | 0.00457735 | 457 | 0 |
| allocation_exposure_router | 457 | 0.795575 | 0.795575 | 0.795575 | 0.795575 | 25399.24 | 138180.03 | 0.00827859 | 0.01450407 | 1309041.07 | 457 | 0 | 0.01549251 | 0.06406512 | -0.01487978 | 0.01961450 | 0.00473471 | 457 | 0 |
| weighted_ladder_history_v2 | 457 | 2.776490 | 1.765816 | 2.266417 | 3.821747 | 55566.72 | 227313.29 | 0.01361871 | 0.01616355 | 2043531.26 | 457 | 0 | 0.01728015 | 0.06008667 | -0.00184189 | 0.01961450 | 0.01777260 | 457 | 0 |
| weighted_ladder_history_v3 | 457 | 2.156654 | 1.376699 | 1.724273 | 2.930418 | 44866.89 | 197993.24 | 0.01186210 | 0.01493306 | 1791636.52 | 457 | 0 | 0.01597488 | 0.06218583 | -0.00669669 | 0.01961450 | 0.01291780 | 457 | 0 |
| allocation_b_curve_expert | 457 | 0.943919 | 0.841199 | 0.919648 | 0.943919 | 9990.89 | 52832.53 | 0.00316528 | 0.01348434 | 468600.68 | 457 | 0 | 0.01440094 | 0.06338779 | -0.01113059 | 0.01961450 | 0.00848391 | 457 | 0 |
### 2026-02

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 437 | 0.925558 | 0.925558 | 0.925558 | 0.925558 | 10125.23 | 260967.88 | 0.01355886 | 0.04565736 | 2447533.11 | 437 | 0 | 0.04864557 | 0.14980778 | -0.04864557 | 0.05094422 | 0.00229864 | 0 | 437 |
| bucket_empirical | 437 | 4.359678 | 2.545236 | 3.483614 | 5.212210 | 55761.13 | 704930.71 | 0.03662541 | 0.05204259 | 5896717.12 | 437 | 0 | 0.05289523 | 0.13062424 | -0.01499528 | 0.05094422 | 0.03594894 | 437 | 0 |
| weighted_ladder_history | 437 | 3.000744 | 1.916050 | 2.439215 | 3.637468 | 43231.66 | 436182.51 | 0.02266232 | 0.04360210 | 3537524.27 | 437 | 0 | 0.04565494 | 0.13414066 | -0.02850419 | 0.05094422 | 0.02244003 | 437 | 0 |
| selector_managed_production | 437 | 0.925558 | 0.925558 | 0.925558 | 0.925558 | 10125.23 | 260967.88 | 0.01355886 | 0.04565736 | 2447533.11 | 437 | 0 | 0.04864557 | 0.14980778 | -0.04864557 | 0.05094422 | 0.00229864 | 0 | 437 |
| residual_surface_production | 437 | 0.750427 | 0.750427 | 0.750427 | 0.750427 | 8896.74 | 231890.55 | 0.01204812 | 0.03930656 | 2201152.52 | 437 | 0 | 0.04194382 | 0.13172657 | -0.04194288 | 0.05094422 | 0.00900133 | 437 | 0 |
| residual_surface_challenger | 437 | 0.721630 | 0.721630 | 0.721630 | 0.721630 | 8825.55 | 231852.79 | 0.01204615 | 0.03929346 | 2201152.52 | 437 | 0 | 0.04193083 | 0.13172644 | -0.04192989 | 0.05094422 | 0.00901432 | 437 | 0 |
| allocation_exposure_router | 437 | 0.672458 | 0.672458 | 0.672458 | 0.672458 | 8690.26 | 231736.19 | 0.01204010 | 0.03921774 | 2201152.52 | 437 | 0 | 0.04184815 | 0.13172538 | -0.04176577 | 0.05094422 | 0.00917844 | 437 | 0 |
| weighted_ladder_history_v2 | 437 | 3.367076 | 2.113083 | 2.723839 | 4.224757 | 48848.59 | 480237.13 | 0.02495122 | 0.04464824 | 3877995.60 | 437 | 0 | 0.04650155 | 0.13218244 | -0.02548298 | 0.05094422 | 0.02546124 | 437 | 0 |
| weighted_ladder_history_v3 | 437 | 2.544892 | 1.625788 | 2.054132 | 2.891245 | 36220.74 | 381146.57 | 0.01980287 | 0.04256697 | 3123270.88 | 437 | 0 | 0.04487550 | 0.13674463 | -0.03228070 | 0.05094422 | 0.01866352 | 437 | 0 |
| allocation_b_curve_expert | 437 | 0.642402 | 0.642402 | 0.642402 | 0.642402 | 4981.28 | 126230.45 | 0.00655844 | 0.03819506 | 1180135.53 | 437 | 0 | 0.04082070 | 0.13133040 | -0.03693029 | 0.05094422 | 0.01401392 | 437 | 0 |
### 2026-03

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 615 | 0.925153 | 0.925153 | 0.925153 | 0.925153 | 11191.58 | 43817.84 | 0.00657929 | 0.01553849 | 401539.29 | 615 | 0 | 0.01559310 | 0.03190683 | -0.01559295 | 0.01637914 | 0.00078619 | 0 | 615 |
| bucket_empirical | 615 | 2.518004 | 1.719086 | 2.107295 | 2.855693 | 24973.76 | 95716.31 | 0.01437188 | 0.02579721 | 877808.53 | 615 | 0 | 0.02584227 | 0.04454520 | 0.01963093 | 0.01637914 | 0.03601007 | 615 | 0 |
| weighted_ladder_history | 615 | 1.501213 | 1.163604 | 1.374340 | 1.590297 | 12114.52 | 51193.56 | 0.00768676 | 0.01316790 | 473984.84 | 615 | 0 | 0.01319507 | 0.02447916 | 0.00455866 | 0.01637914 | 0.02093780 | 615 | 0 |
| selector_managed_production | 615 | 0.925153 | 0.925153 | 0.925153 | 0.925153 | 11191.58 | 43817.84 | 0.00657929 | 0.01553849 | 401539.29 | 615 | 0 | 0.01559310 | 0.03190683 | -0.01559295 | 0.01637914 | 0.00078619 | 0 | 615 |
| residual_surface_production | 615 | 0.845154 | 0.829451 | 0.837581 | 0.845154 | 8741.27 | 34489.42 | 0.00517861 | 0.01313698 | 317218.98 | 615 | 0 | 0.01320069 | 0.02937171 | -0.01304311 | 0.01637914 | 0.00333603 | 615 | 0 |
| residual_surface_challenger | 615 | 0.818625 | 0.802922 | 0.811052 | 0.818625 | 8712.05 | 34458.05 | 0.00517391 | 0.01311476 | 317218.98 | 615 | 0 | 0.01317877 | 0.02936596 | -0.01302118 | 0.01637914 | 0.00335796 | 615 | 0 |
| allocation_exposure_router | 615 | 0.796648 | 0.780945 | 0.789075 | 0.796648 | 8693.87 | 34403.87 | 0.00516577 | 0.01309528 | 317218.98 | 615 | 0 | 0.01315903 | 0.02936511 | -0.01299538 | 0.01637914 | 0.00338376 | 615 | 0 |
| weighted_ladder_history_v2 | 615 | 1.740817 | 1.312600 | 1.566635 | 1.850718 | 14883.92 | 61452.70 | 0.00922717 | 0.01505064 | 571319.65 | 615 | 0 | 0.01507341 | 0.02683767 | 0.00758140 | 0.01637914 | 0.02396054 | 615 | 0 |
| weighted_ladder_history_v3 | 615 | 1.218358 | 0.984991 | 1.137652 | 1.272582 | 8874.34 | 39532.43 | 0.00593583 | 0.01114505 | 367490.28 | 615 | 0 | 0.01118004 | 0.02270213 | 0.00078023 | 0.01637914 | 0.01715937 | 615 | 0 |
| allocation_b_curve_expert | 615 | 0.751278 | 0.735576 | 0.743706 | 0.751278 | 4411.19 | 13001.45 | 0.00195218 | 0.01205639 | 111062.94 | 615 | 0 | 0.01213079 | 0.02876479 | -0.01170268 | 0.01637914 | 0.00467646 | 615 | 0 |
### 2026-04

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 315 | 0.942123 | 0.942123 | 0.942123 | 0.942123 | 8210.94 | 14507.91 | 0.00078491 | 0.00555270 | 109746.96 | 315 | 0 | 0.00566237 | 0.01243478 | -0.00566237 | 0.00576982 | 0.00010745 | 0 | 315 |
| bucket_empirical | 315 | 2.651877 | 1.654409 | 2.278589 | 2.802971 | 50157.78 | 143160.92 | 0.00774532 | 0.00675403 | 1334579.64 | 315 | 0 | 0.00685811 | 0.01168017 | 0.00259321 | 0.00576982 | 0.00836303 | 315 | 0 |
| weighted_ladder_history | 315 | 2.075842 | 1.327989 | 1.775544 | 2.123804 | 37354.00 | 108588.85 | 0.00587490 | 0.00544860 | 1020531.93 | 315 | 0 | 0.00554038 | 0.01057108 | 0.00085593 | 0.00576982 | 0.00662575 | 315 | 0 |
| selector_managed_production | 315 | 0.942123 | 0.942123 | 0.942123 | 0.942123 | 8210.94 | 14507.91 | 0.00078491 | 0.00555270 | 109746.96 | 315 | 0 | 0.00566237 | 0.01243478 | -0.00566237 | 0.00576982 | 0.00010745 | 0 | 315 |
| residual_surface_production | 315 | 0.769901 | 0.769901 | 0.769901 | 0.769901 | 6505.74 | 10945.20 | 0.00059216 | 0.00520670 | 85309.56 | 315 | 0 | 0.00530975 | 0.01224456 | -0.00530975 | 0.00576982 | 0.00046006 | 315 | 0 |
| residual_surface_challenger | 315 | 0.767715 | 0.767715 | 0.767715 | 0.767715 | 6460.96 | 10933.53 | 0.00059153 | 0.00520350 | 85309.56 | 315 | 0 | 0.00530659 | 0.01224198 | -0.00530659 | 0.00576982 | 0.00046323 | 315 | 0 |
| allocation_exposure_router | 315 | 0.720832 | 0.720832 | 0.720832 | 0.720832 | 5972.49 | 10658.67 | 0.00057666 | 0.00503298 | 85309.56 | 315 | 0 | 0.00513037 | 0.01219475 | -0.00508383 | 0.00576982 | 0.00068599 | 315 | 0 |
| weighted_ladder_history_v2 | 315 | 2.365885 | 1.466164 | 1.986824 | 2.490411 | 43648.60 | 126730.31 | 0.00685639 | 0.00598973 | 1189912.20 | 315 | 0 | 0.00608547 | 0.01089132 | 0.00183367 | 0.00576982 | 0.00760349 | 315 | 0 |
| weighted_ladder_history_v3 | 315 | 1.691637 | 1.166210 | 1.490119 | 1.691637 | 29600.70 | 86031.18 | 0.00465448 | 0.00485699 | 808806.60 | 315 | 0 | 0.00494502 | 0.01039409 | -0.00036625 | 0.00576982 | 0.00540356 | 315 | 0 |
| allocation_b_curve_expert | 315 | 0.684979 | 0.684979 | 0.684979 | 0.684979 | 2605.67 | 3757.79 | 0.00020330 | 0.00497557 | 21190.89 | 315 | 0 | 0.00507133 | 0.01219181 | -0.00495224 | 0.00576982 | 0.00081758 | 315 | 0 |
### 2026-05

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 211 | 0.963025 | 0.963025 | 0.963025 | 0.963025 | 1392.51 | 1324.98 | 0.00024657 | 0.00826685 | 8100.39 | 211 | 0 | 0.00265395 | 0.00825117 | -0.00265395 | 0.00267462 | 0.00002067 | 0 | 211 |
| bucket_empirical | 211 | 1.643340 | 1.459459 | 1.640614 | 1.643340 | 1526.49 | 1479.61 | 0.00027534 | 0.00689792 | 7979.13 | 211 | 0 | 0.00247653 | 0.00709412 | -0.00012109 | 0.00267462 | 0.00255353 | 211 | 0 |
| weighted_ladder_history | 211 | 0.996685 | 0.989985 | 0.996685 | 0.996685 | 1041.97 | 982.51 | 0.00018284 | 0.00680340 | 5460.54 | 211 | 0 | 0.00206597 | 0.00708409 | -0.00061775 | 0.00267462 | 0.00205687 | 211 | 0 |
| selector_managed_production | 211 | 0.963025 | 0.963025 | 0.963025 | 0.963025 | 1392.51 | 1324.98 | 0.00024657 | 0.00826685 | 8100.39 | 211 | 0 | 0.00265395 | 0.00825117 | -0.00265395 | 0.00267462 | 0.00002067 | 0 | 211 |
| residual_surface_production | 211 | 0.922426 | 0.922426 | 0.922426 | 0.922426 | 1278.79 | 1202.14 | 0.00022371 | 0.00817283 | 7199.53 | 211 | 0 | 0.00261858 | 0.00821985 | -0.00261858 | 0.00267462 | 0.00005603 | 211 | 0 |
| residual_surface_challenger | 211 | 0.840906 | 0.840906 | 0.840906 | 0.840906 | 1165.12 | 1100.54 | 0.00020480 | 0.00810725 | 6968.77 | 211 | 0 | 0.00258410 | 0.00819584 | -0.00258410 | 0.00267462 | 0.00009052 | 211 | 0 |
| allocation_exposure_router | 211 | 0.779231 | 0.779231 | 0.779231 | 0.779231 | 967.84 | 928.60 | 0.00017281 | 0.00810105 | 5715.60 | 211 | 0 | 0.00255469 | 0.00819447 | -0.00251573 | 0.00267462 | 0.00015889 | 211 | 0 |
| weighted_ladder_history_v2 | 211 | 1.220714 | 1.190721 | 1.220714 | 1.220714 | 1208.23 | 1162.85 | 0.00021640 | 0.00677040 | 6251.23 | 211 | 0 | 0.00220154 | 0.00700506 | -0.00031232 | 0.00267462 | 0.00236230 | 211 | 0 |
| weighted_ladder_history_v3 | 211 | 0.739280 | 0.739280 | 0.739280 | 0.739280 | 846.50 | 772.24 | 0.00014371 | 0.00687337 | 4648.69 | 211 | 0 | 0.00194459 | 0.00722167 | -0.00099954 | 0.00267462 | 0.00167508 | 211 | 0 |
| allocation_b_curve_expert | 211 | 0.776627 | 0.776627 | 0.776627 | 0.776627 | 967.17 | 867.16 | 0.00016137 | 0.00804000 | 5126.27 | 211 | 0 | 0.00254688 | 0.00819294 | -0.00250792 | 0.00267462 | 0.00016670 | 211 | 0 |

## By regime

### mechanism_a

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 4372 | 0.924965 | 0.924965 | 0.924965 | 0.924965 | 14801.59 | 132095.36 | 0.01090690 | 0.02387634 | 1276860.47 | 4372 | 0 | 0.02393257 | 0.08772776 | -0.02392961 | 0.02613758 | 0.00220797 | 0 | 4372 |
| bucket_empirical | 4372 | 2.707146 | 1.878614 | 2.384207 | 2.965923 | 38577.11 | 294575.12 | 0.02432258 | 0.02486606 | 2850968.24 | 4372 | 0 | 0.02485002 | 0.08711485 | -0.00428042 | 0.02613758 | 0.02185716 | 4372 | 0 |
| weighted_ladder_history | 4372 | 1.817515 | 1.391045 | 1.652648 | 1.993529 | 27333.81 | 212863.89 | 0.01757582 | 0.02112631 | 2069463.83 | 4372 | 0 | 0.02098246 | 0.08539433 | -0.01065045 | 0.02613758 | 0.01548713 | 4372 | 0 |
| selector_managed_production | 4372 | 0.921394 | 0.921394 | 0.921394 | 0.921394 | 14801.28 | 132095.24 | 0.01090689 | 0.02386329 | 1276860.47 | 4372 | 0 | 0.02392021 | 0.08772743 | -0.02391110 | 0.02613758 | 0.00222648 | 47 | 4325 |
| residual_surface_production | 4372 | 0.814456 | 0.811951 | 0.813391 | 0.814456 | 12970.88 | 121255.60 | 0.01001187 | 0.01732443 | 1180330.87 | 4372 | 0 | 0.01772586 | 0.06687638 | -0.01728500 | 0.02613758 | 0.00885258 | 4372 | 0 |
| residual_surface_challenger | 4372 | 0.781457 | 0.778952 | 0.780392 | 0.781457 | 12939.16 | 121226.49 | 0.01000947 | 0.01731632 | 1180330.87 | 4372 | 0 | 0.01771986 | 0.06687584 | -0.01728488 | 0.02613758 | 0.00885270 | 4372 | 0 |
| allocation_exposure_router | 4372 | 0.754214 | 0.751709 | 0.753149 | 0.754214 | 12856.80 | 121124.43 | 0.01000104 | 0.01726454 | 1180330.87 | 4372 | 0 | 0.01766474 | 0.06687209 | -0.01716385 | 0.02613758 | 0.00897374 | 4372 | 0 |
| weighted_ladder_history_v2 | 4372 | 2.103821 | 1.560562 | 1.896897 | 2.324122 | 30896.46 | 237488.62 | 0.01960904 | 0.02186673 | 2307110.59 | 4372 | 0 | 0.02175227 | 0.08564487 | -0.00865241 | 0.02613758 | 0.01748517 | 4372 | 0 |
| weighted_ladder_history_v3 | 4372 | 1.478188 | 1.176443 | 1.350210 | 1.601316 | 23132.26 | 184359.75 | 0.01522228 | 0.02047204 | 1794346.44 | 4372 | 0 | 0.02030806 | 0.08530423 | -0.01314373 | 0.02613758 | 0.01299385 | 4372 | 0 |
| allocation_b_curve_expert | 4372 | 0.754618 | 0.737637 | 0.750049 | 0.754618 | 7940.96 | 84033.88 | 0.00693854 | 0.01578583 | 815888.27 | 4372 | 0 | 0.01620709 | 0.06310311 | -0.01439249 | 0.02613758 | 0.01174510 | 4372 | 0 |
### old_pn18

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 777 | 0.941388 | 0.941388 | 0.941388 | 0.941388 | 26251.84 | 220462.47 | 0.05136894 | 0.03889988 | 2050714.49 | 777 | 0 | 0.03621105 | 0.06687988 | -0.03621105 | 0.03732350 | 0.00111245 | 0 | 777 |
| bucket_empirical | 777 | 1.171779 | 1.089707 | 1.159010 | 1.171779 | 21625.25 | 157895.50 | 0.03679050 | 0.03157751 | 1461207.33 | 777 | 0 | 0.03051082 | 0.05555565 | 0.00024430 | 0.03732350 | 0.03756779 | 642 | 135 |
| weighted_ladder_history | 777 | 0.827406 | 0.803116 | 0.827171 | 0.827406 | 20004.93 | 154756.65 | 0.03605913 | 0.02723412 | 1437562.73 | 777 | 0 | 0.02548768 | 0.05260925 | -0.01227568 | 0.03732350 | 0.02504781 | 642 | 135 |
| selector_managed_production | 777 | 0.941388 | 0.941388 | 0.941388 | 0.941388 | 26251.84 | 220462.47 | 0.05136894 | 0.03889988 | 2050714.49 | 777 | 0 | 0.03621105 | 0.06687988 | -0.03621105 | 0.03732350 | 0.00111245 | 0 | 777 |
| residual_surface_production | 777 | 0.885443 | 0.885443 | 0.885443 | 0.885443 | 26048.90 | 219176.08 | 0.05106920 | 0.03738635 | 2043860.36 | 777 | 0 | 0.03473790 | 0.06538391 | -0.03465950 | 0.03732350 | 0.00266399 | 777 | 0 |
| residual_surface_challenger | 777 | 0.878270 | 0.878270 | 0.878270 | 0.878270 | 26035.66 | 219161.54 | 0.05106581 | 0.03737206 | 2043860.36 | 777 | 0 | 0.03472140 | 0.06538333 | -0.03464300 | 0.03732350 | 0.00268050 | 703 | 74 |
| allocation_exposure_router | 777 | 0.723758 | 0.714303 | 0.723758 | 0.723758 | 19780.27 | 154739.30 | 0.03605508 | 0.02683385 | 1443723.67 | 777 | 0 | 0.02469603 | 0.05404696 | -0.01709803 | 0.03732350 | 0.02022547 | 777 | 0 |
| weighted_ladder_history_v2 | 777 | 0.921824 | 0.883971 | 0.918995 | 0.921824 | 20282.45 | 154598.65 | 0.03602231 | 0.02768666 | 1437607.96 | 777 | 0 | 0.02626630 | 0.05208730 | -0.00823987 | 0.03732350 | 0.02908363 | 642 | 135 |
| weighted_ladder_history_v3 | 777 | 0.725794 | 0.716339 | 0.725794 | 0.725794 | 19785.10 | 154750.57 | 0.03605771 | 0.02684732 | 1443723.67 | 777 | 0 | 0.02470985 | 0.05405048 | -0.01711185 | 0.03732350 | 0.02021165 | 642 | 135 |
| allocation_b_curve_expert | 777 | 0.735788 | 0.726333 | 0.735788 | 0.735788 | 22536.37 | 182235.13 | 0.04246176 | 0.02770695 | 1710072.64 | 777 | 0 | 0.02540650 | 0.05504875 | -0.01976761 | 0.03732350 | 0.01755589 | 777 | 0 |

## By demand

### extreme_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1407 | 0.951683 | 0.951683 | 0.951683 | 0.951683 | 1208.81 | 1062.77 | 0.00026832 | 0.00341964 | 6601.40 | 1407 | 0 | 0.00244320 | 0.00705447 | -0.00244320 | 0.00246621 | 0.00002301 | 0 | 1407 |
| bucket_empirical | 1407 | 1.636077 | 1.433634 | 1.620066 | 1.638521 | 1138.69 | 1004.56 | 0.00025362 | 0.00294021 | 5749.72 | 1407 | 0 | 0.00205365 | 0.00642987 | -0.00104266 | 0.00246621 | 0.00142355 | 1368 | 39 |
| weighted_ladder_history | 1407 | 1.032808 | 0.964222 | 1.028053 | 1.032808 | 857.67 | 738.27 | 0.00018639 | 0.00282452 | 5135.69 | 1407 | 0 | 0.00191393 | 0.00645547 | -0.00140256 | 0.00246621 | 0.00106366 | 1368 | 39 |
| selector_managed_production | 1407 | 0.940584 | 0.940584 | 0.940584 | 0.940584 | 1207.85 | 1062.40 | 0.00026822 | 0.00338049 | 6601.40 | 1407 | 0 | 0.00240477 | 0.00704150 | -0.00238567 | 0.00246621 | 0.00008055 | 47 | 1360 |
| residual_surface_production | 1407 | 0.936401 | 0.936401 | 0.936401 | 0.936401 | 1198.56 | 1053.36 | 0.00026594 | 0.00337920 | 6561.66 | 1407 | 0 | 0.00240331 | 0.00704121 | -0.00238420 | 0.00246621 | 0.00008201 | 1407 | 0 |
| residual_surface_challenger | 1407 | 0.829901 | 0.829901 | 0.829901 | 0.829901 | 1092.68 | 954.89 | 0.00024108 | 0.00334697 | 6203.14 | 1407 | 0 | 0.00237553 | 0.00702227 | -0.00237471 | 0.00246621 | 0.00009150 | 1407 | 0 |
| allocation_exposure_router | 1407 | 0.745874 | 0.745874 | 0.745874 | 0.745874 | 863.56 | 742.14 | 0.00018737 | 0.00329897 | 5173.26 | 1407 | 0 | 0.00232757 | 0.00701722 | -0.00230131 | 0.00246621 | 0.00016490 | 1407 | 0 |
| weighted_ladder_history_v2 | 1407 | 1.195299 | 1.080899 | 1.186343 | 1.195299 | 906.25 | 784.72 | 0.00019812 | 0.00280886 | 5191.04 | 1407 | 0 | 0.00191206 | 0.00638604 | -0.00124574 | 0.00246621 | 0.00122047 | 1368 | 39 |
| weighted_ladder_history_v3 | 1407 | 0.858015 | 0.834922 | 0.857054 | 0.858015 | 821.19 | 707.11 | 0.00017852 | 0.00286630 | 5129.00 | 1407 | 0 | 0.00194002 | 0.00655024 | -0.00159820 | 0.00246621 | 0.00086802 | 1368 | 39 |
| allocation_b_curve_expert | 1407 | 0.745874 | 0.745874 | 0.745874 | 0.745874 | 863.56 | 742.14 | 0.00018737 | 0.00329897 | 5173.26 | 1407 | 0 | 0.00232757 | 0.00701722 | -0.00230131 | 0.00246621 | 0.00016490 | 1407 | 0 |
### high_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1308 | 0.936148 | 0.936148 | 0.936148 | 0.936148 | 2048.62 | 4039.35 | 0.00047370 | 0.00456677 | 26574.83 | 1308 | 0 | 0.00449290 | 0.01029602 | -0.00449285 | 0.00455399 | 0.00006113 | 0 | 1308 |
| bucket_empirical | 1308 | 2.568707 | 1.846049 | 2.331782 | 2.594197 | 4860.62 | 6514.87 | 0.00076400 | 0.00458484 | 46451.11 | 1308 | 0 | 0.00457839 | 0.00873122 | 0.00097181 | 0.00455399 | 0.00552580 | 1271 | 37 |
| weighted_ladder_history | 1308 | 1.747203 | 1.464647 | 1.680304 | 1.770139 | 2760.12 | 4071.02 | 0.00047741 | 0.00378313 | 28450.31 | 1308 | 0 | 0.00376878 | 0.00815159 | -0.00007610 | 0.00455399 | 0.00447788 | 1271 | 37 |
| selector_managed_production | 1308 | 0.936148 | 0.936148 | 0.936148 | 0.936148 | 2048.62 | 4039.35 | 0.00047370 | 0.00456677 | 26574.83 | 1308 | 0 | 0.00449290 | 0.01029602 | -0.00449285 | 0.00455399 | 0.00006113 | 0 | 1308 |
| residual_surface_production | 1308 | 0.812073 | 0.804690 | 0.808513 | 0.812073 | 1636.51 | 3365.43 | 0.00039467 | 0.00438851 | 22846.42 | 1308 | 0 | 0.00431125 | 0.01020163 | -0.00430514 | 0.00455399 | 0.00024884 | 1308 | 0 |
| residual_surface_challenger | 1308 | 0.812073 | 0.804690 | 0.808513 | 0.812073 | 1636.51 | 3365.43 | 0.00039467 | 0.00438851 | 22846.42 | 1308 | 0 | 0.00431125 | 0.01020163 | -0.00430514 | 0.00455399 | 0.00024884 | 1302 | 6 |
| allocation_exposure_router | 1308 | 0.787406 | 0.780023 | 0.783846 | 0.787406 | 1614.31 | 3276.66 | 0.00038426 | 0.00398473 | 22443.99 | 1308 | 0 | 0.00397293 | 0.00932905 | -0.00394559 | 0.00455399 | 0.00060839 | 1308 | 0 |
| weighted_ladder_history_v2 | 1308 | 2.081938 | 1.667347 | 1.964108 | 2.105171 | 3362.96 | 4779.83 | 0.00056053 | 0.00408876 | 32662.31 | 1308 | 0 | 0.00408375 | 0.00817803 | 0.00059418 | 0.00455399 | 0.00514817 | 1271 | 37 |
| weighted_ladder_history_v3 | 1308 | 1.357861 | 1.203067 | 1.329489 | 1.374319 | 2144.99 | 3354.57 | 0.00039339 | 0.00348619 | 24259.06 | 1308 | 0 | 0.00345881 | 0.00826179 | -0.00090969 | 0.00455399 | 0.00364430 | 1271 | 37 |
| allocation_b_curve_expert | 1308 | 0.787406 | 0.780023 | 0.783846 | 0.787406 | 1614.31 | 3276.66 | 0.00038426 | 0.00398473 | 22443.99 | 1308 | 0 | 0.00397293 | 0.00932905 | -0.00394559 | 0.00455399 | 0.00060839 | 1308 | 0 |
### low_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1235 | 0.901637 | 0.901637 | 0.901637 | 0.901637 | 55061.07 | 461567.87 | 0.03205346 | 0.08497336 | 3750241.48 | 1235 | 0 | 0.08317012 | 0.16155703 | -0.08316015 | 0.09124605 | 0.00808590 | 0 | 1235 |
| bucket_empirical | 1235 | 2.519479 | 1.791218 | 2.255741 | 2.672980 | 70250.63 | 818672.36 | 0.05685249 | 0.08387691 | 6823473.90 | 1235 | 0 | 0.08247764 | 0.15870008 | -0.01419700 | 0.09124605 | 0.07704906 | 1220 | 15 |
| weighted_ladder_history | 1235 | 1.462678 | 1.244949 | 1.402537 | 1.483158 | 55289.26 | 586102.75 | 0.04070175 | 0.07082732 | 4832344.58 | 1235 | 0 | 0.06890434 | 0.15481581 | -0.03926551 | 0.09124605 | 0.05198054 | 1220 | 15 |
| selector_managed_production | 1235 | 0.901637 | 0.901637 | 0.901637 | 0.901637 | 55061.07 | 461567.87 | 0.03205346 | 0.08497336 | 3750241.48 | 1235 | 0 | 0.08317012 | 0.16155703 | -0.08316015 | 0.09124605 | 0.00808590 | 0 | 1235 |
| residual_surface_production | 1235 | 0.751392 | 0.750670 | 0.751392 | 0.751392 | 49879.13 | 425803.05 | 0.02956978 | 0.06169676 | 3555182.74 | 1235 | 0 | 0.06131774 | 0.12085124 | -0.05980984 | 0.09124605 | 0.03143621 | 1235 | 0 |
| residual_surface_challenger | 1235 | 0.751392 | 0.750670 | 0.751392 | 0.751392 | 49879.13 | 425803.05 | 0.02956978 | 0.06169676 | 3555182.74 | 1235 | 0 | 0.06131774 | 0.12085124 | -0.05980984 | 0.09124605 | 0.03143621 | 1225 | 10 |
| allocation_exposure_router | 1235 | 0.734002 | 0.727332 | 0.734002 | 0.734002 | 46440.44 | 387810.54 | 0.02693140 | 0.05620079 | 3223552.34 | 1235 | 0 | 0.05639973 | 0.11769647 | -0.05071876 | 0.09124605 | 0.04052729 | 1235 | 0 |
| weighted_ladder_history_v2 | 1235 | 1.694925 | 1.382576 | 1.611143 | 1.728165 | 58694.93 | 647248.96 | 0.04494803 | 0.07271417 | 5335803.18 | 1235 | 0 | 0.07100301 | 0.15522998 | -0.03240893 | 0.09124605 | 0.05883712 | 1220 | 15 |
| weighted_ladder_history_v3 | 1235 | 1.183597 | 1.059129 | 1.147087 | 1.193169 | 51447.38 | 516795.61 | 0.03588874 | 0.06924813 | 4276703.01 | 1235 | 0 | 0.06711426 | 0.15485472 | -0.04770736 | 0.09124605 | 0.04353869 | 1220 | 15 |
| allocation_b_curve_expert | 1235 | 0.688756 | 0.668849 | 0.685333 | 0.688756 | 28831.64 | 272129.07 | 0.01889793 | 0.05166354 | 2347109.77 | 1235 | 0 | 0.05183025 | 0.11044928 | -0.04311101 | 0.09124605 | 0.04813504 | 1235 | 0 |
### mid_demand

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1199 | 0.916086 | 0.916086 | 0.916086 | 0.916086 | 10616.72 | 143457.18 | 0.00789949 | 0.01723988 | 1355885.32 | 1199 | 0 | 0.01729758 | 0.06247641 | -0.01729711 | 0.01764672 | 0.00034961 | 0 | 1199 |
| bucket_empirical | 1199 | 3.313370 | 2.015088 | 2.676446 | 4.068180 | 75681.88 | 324914.10 | 0.01789144 | 0.01761888 | 2981066.93 | 1199 | 0 | 0.01802610 | 0.05999033 | -0.00066305 | 0.01764672 | 0.01698366 | 1155 | 44 |
| weighted_ladder_history | 1199 | 2.538916 | 1.581102 | 2.078103 | 3.134611 | 51666.43 | 267461.49 | 0.01472780 | 0.01541559 | 2481123.00 | 1199 | 0 | 0.01569636 | 0.05978862 | -0.00461730 | 0.01764672 | 0.01302941 | 1155 | 44 |
| selector_managed_production | 1199 | 0.916086 | 0.916086 | 0.916086 | 0.916086 | 10616.72 | 143457.18 | 0.00789949 | 0.01723988 | 1355885.32 | 1199 | 0 | 0.01729758 | 0.06247641 | -0.01729711 | 0.01764672 | 0.00034961 | 0 | 1199 |
| residual_surface_production | 1199 | 0.784916 | 0.784579 | 0.784916 | 0.784916 | 9608.88 | 140682.62 | 0.00774671 | 0.01639300 | 1344262.76 | 1199 | 0 | 0.01646442 | 0.06215603 | -0.01638833 | 0.01764672 | 0.00125838 | 1199 | 0 |
| residual_surface_challenger | 1199 | 0.784916 | 0.784579 | 0.784916 | 0.784916 | 9608.88 | 140682.62 | 0.00774671 | 0.01639300 | 1344262.76 | 1199 | 0 | 0.01646442 | 0.06215603 | -0.01638833 | 0.01764672 | 0.00125838 | 1141 | 58 |
| allocation_exposure_router | 1199 | 0.728873 | 0.728536 | 0.728873 | 0.728873 | 9089.82 | 138042.01 | 0.00760130 | 0.01523875 | 1325170.21 | 1199 | 0 | 0.01525763 | 0.06146537 | -0.01441956 | 0.01764672 | 0.00322716 | 1199 | 0 |
| weighted_ladder_history_v2 | 1199 | 2.849016 | 1.751813 | 2.318010 | 3.592731 | 60614.43 | 293340.14 | 0.01615282 | 0.01618128 | 2716817.66 | 1199 | 0 | 0.01650485 | 0.05969782 | -0.00269400 | 0.01764672 | 0.01495272 | 1155 | 44 |
| weighted_ladder_history_v3 | 1199 | 2.153069 | 1.370837 | 1.756097 | 2.574225 | 40874.64 | 235727.08 | 0.01298034 | 0.01465214 | 2193580.95 | 1199 | 0 | 0.01488456 | 0.06001988 | -0.00700848 | 0.01764672 | 0.01063824 | 1155 | 44 |
| allocation_b_curve_expert | 1199 | 0.784748 | 0.745259 | 0.775497 | 0.784748 | 11088.43 | 139769.28 | 0.00769642 | 0.01507599 | 1351365.74 | 1199 | 0 | 0.01510958 | 0.06136458 | -0.01388031 | 0.01764672 | 0.00376640 | 1199 | 0 |

## By application_amount

### large_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1788 | 0.883537 | 0.883537 | 0.883537 | 0.883537 | 45647.64 | 408758.34 | 0.01324425 | 0.01928785 | 3559894.19 | 1788 | 0 | 0.01610305 | 0.06993590 | -0.01609581 | 0.01757185 | 0.00147604 | 0 | 1788 |
| bucket_empirical | 1788 | 3.379574 | 2.046492 | 2.781583 | 3.992494 | 101076.98 | 777564.78 | 0.02519401 | 0.02129592 | 6419822.98 | 1788 | 0 | 0.01953056 | 0.07239822 | 0.00097586 | 0.01757185 | 0.01854771 | 1744 | 44 |
| weighted_ladder_history | 1788 | 2.361381 | 1.564666 | 2.002162 | 2.791768 | 73644.79 | 578811.55 | 0.01875418 | 0.01857498 | 4770454.22 | 1788 | 0 | 0.01623121 | 0.06998732 | -0.00394128 | 0.01757185 | 0.01363057 | 1744 | 44 |
| selector_managed_production | 1788 | 0.883537 | 0.883537 | 0.883537 | 0.883537 | 45647.64 | 408758.34 | 0.01324425 | 0.01928785 | 3559894.19 | 1788 | 0 | 0.01610305 | 0.06993590 | -0.01609581 | 0.01757185 | 0.00147604 | 0 | 1788 |
| residual_surface_production | 1788 | 0.788709 | 0.782583 | 0.786104 | 0.788709 | 41867.59 | 385684.17 | 0.01249662 | 0.01672526 | 3405537.46 | 1788 | 0 | 0.01421320 | 0.06342341 | -0.01390902 | 0.01757185 | 0.00366283 | 1788 | 0 |
| residual_surface_challenger | 1788 | 0.747092 | 0.740966 | 0.744487 | 0.747092 | 41794.63 | 385618.65 | 0.01249450 | 0.01671443 | 3405537.46 | 1788 | 0 | 0.01420435 | 0.06342335 | -0.01389954 | 0.01757185 | 0.00367231 | 1744 | 44 |
| allocation_exposure_router | 1788 | 0.689740 | 0.680135 | 0.687136 | 0.689740 | 39016.07 | 357849.08 | 0.01159473 | 0.01542526 | 3166914.90 | 1788 | 0 | 0.01316184 | 0.06208680 | -0.01181220 | 0.01757185 | 0.00575965 | 1788 | 0 |
| weighted_ladder_history_v2 | 1788 | 2.687621 | 1.730949 | 2.264222 | 3.226080 | 82322.39 | 638561.31 | 0.02069014 | 0.01929919 | 5234719.12 | 1788 | 0 | 0.01720214 | 0.07064663 | -0.00201985 | 0.01757185 | 0.01555200 | 1744 | 44 |
| weighted_ladder_history_v3 | 1788 | 1.967776 | 1.350316 | 1.670012 | 2.268847 | 63452.71 | 509532.89 | 0.01650947 | 0.01781541 | 4246227.32 | 1788 | 0 | 0.01518078 | 0.06941546 | -0.00628902 | 0.01757185 | 0.01128283 | 1744 | 44 |
| allocation_b_curve_expert | 1788 | 0.695956 | 0.650954 | 0.684784 | 0.695956 | 28193.63 | 279104.33 | 0.00904331 | 0.01103101 | 2528430.94 | 1788 | 0 | 0.00990635 | 0.05200413 | -0.00619580 | 0.01757185 | 0.01137605 | 1788 | 0 |
### medium_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 751 | 0.902344 | 0.902344 | 0.902344 | 0.902344 | 2686.43 | 14303.34 | 0.01346369 | 0.01427982 | 110569.83 | 751 | 0 | 0.01408361 | 0.06115128 | -0.01408361 | 0.01645529 | 0.00237167 | 0 | 751 |
| bucket_empirical | 751 | 1.516399 | 1.256496 | 1.403699 | 1.545696 | 2993.95 | 15432.57 | 0.01452663 | 0.01510128 | 121591.29 | 751 | 0 | 0.01524524 | 0.07089674 | -0.00438038 | 0.01645529 | 0.01207491 | 723 | 28 |
| weighted_ladder_history | 751 | 0.981524 | 0.916313 | 0.973852 | 0.981524 | 2409.21 | 12846.23 | 0.01209212 | 0.01266707 | 103179.67 | 751 | 0 | 0.01278298 | 0.06809116 | -0.00830354 | 0.01645529 | 0.00815175 | 723 | 28 |
| selector_managed_production | 751 | 0.908426 | 0.908426 | 0.908426 | 0.908426 | 2687.75 | 14304.24 | 0.01346454 | 0.01428016 | 110569.83 | 751 | 0 | 0.01408411 | 0.06115128 | -0.01408038 | 0.01645529 | 0.00237490 | 8 | 743 |
| residual_surface_production | 751 | 0.765125 | 0.765125 | 0.765125 | 0.765125 | 1505.25 | 8107.21 | 0.00763129 | 0.00810730 | 56328.19 | 751 | 0 | 0.00737193 | 0.02262311 | -0.00611598 | 0.01645529 | 0.01033931 | 751 | 0 |
| residual_surface_challenger | 751 | 0.708147 | 0.708147 | 0.708147 | 0.708147 | 1485.83 | 8086.81 | 0.00761209 | 0.00808373 | 56328.19 | 751 | 0 | 0.00735216 | 0.02262261 | -0.00609988 | 0.01645529 | 0.01035541 | 742 | 9 |
| allocation_exposure_router | 751 | 0.656370 | 0.655081 | 0.656370 | 0.656370 | 1243.73 | 7401.48 | 0.00696699 | 0.00734827 | 52570.23 | 751 | 0 | 0.00665829 | 0.02206358 | -0.00452863 | 0.01645529 | 0.01192665 | 751 | 0 |
| weighted_ladder_history_v2 | 751 | 1.152418 | 1.051301 | 1.133500 | 1.152418 | 2555.07 | 13271.19 | 0.01249213 | 0.01304134 | 105091.01 | 751 | 0 | 0.01321474 | 0.06934317 | -0.00740890 | 0.01645529 | 0.00904639 | 723 | 28 |
| weighted_ladder_history_v3 | 751 | 0.794616 | 0.762443 | 0.794177 | 0.794616 | 2246.90 | 12412.44 | 0.01168380 | 0.01229689 | 102119.25 | 751 | 0 | 0.01233632 | 0.06659579 | -0.00940388 | 0.01645529 | 0.00705141 | 723 | 28 |
| allocation_b_curve_expert | 751 | 0.656370 | 0.655081 | 0.656370 | 0.656370 | 1243.73 | 7401.48 | 0.00696699 | 0.00734827 | 52570.23 | 751 | 0 | 0.00665829 | 0.02206358 | -0.00452863 | 0.01645529 | 0.01192665 | 751 | 0 |
### small_application

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 2610 | 0.964745 | 0.964745 | 0.964745 | 0.964745 | 565.05 | 2765.72 | 0.02376514 | 0.03643190 | 20746.50 | 2610 | 0 | 0.03578550 | 0.09897861 | -0.03578550 | 0.03812164 | 0.00233614 | 0 | 2610 |
| bucket_empirical | 2610 | 2.132039 | 1.707756 | 2.029369 | 2.137199 | 953.20 | 3330.10 | 0.02861470 | 0.03383414 | 24627.15 | 2610 | 0 | 0.03294306 | 0.09270448 | -0.00650551 | 0.03812164 | 0.03161613 | 2547 | 63 |
| weighted_ladder_history | 2610 | 1.390727 | 1.233677 | 1.362781 | 1.390727 | 598.10 | 2423.10 | 0.02082107 | 0.02855714 | 18602.98 | 2610 | 0 | 0.02793787 | 0.09137523 | -0.01640576 | 0.03812164 | 0.02171588 | 2547 | 63 |
| selector_managed_production | 2610 | 0.957011 | 0.957011 | 0.957011 | 0.957011 | 564.15 | 2765.26 | 0.02376119 | 0.03641112 | 20746.50 | 2610 | 0 | 0.03576464 | 0.09897811 | -0.03575541 | 0.03812164 | 0.00236623 | 39 | 2571 |
| residual_surface_production | 2610 | 0.867422 | 0.867422 | 0.867422 | 0.867422 | 367.44 | 1815.12 | 0.01559687 | 0.02928629 | 12296.48 | 2610 | 0 | 0.02817598 | 0.07656070 | -0.02798393 | 0.03812164 | 0.01013771 | 2610 | 0 |
| residual_surface_challenger | 2610 | 0.854914 | 0.854914 | 0.854914 | 0.854914 | 365.93 | 1812.80 | 0.01557690 | 0.02928187 | 12296.48 | 2610 | 0 | 0.02817276 | 0.07655984 | -0.02798993 | 0.03812164 | 0.01013171 | 2589 | 21 |
| allocation_exposure_router | 2610 | 0.817469 | 0.817409 | 0.817469 | 0.817469 | 338.85 | 1684.21 | 0.01447196 | 0.02718098 | 11654.72 | 2610 | 0 | 0.02600969 | 0.07469683 | -0.02444609 | 0.03812164 | 0.01367555 | 2610 | 0 |
| weighted_ladder_history_v2 | 2610 | 1.625759 | 1.388949 | 1.573796 | 1.625908 | 661.87 | 2570.54 | 0.02208802 | 0.02927750 | 19431.95 | 2610 | 0 | 0.02866979 | 0.09105996 | -0.01343108 | 0.03812164 | 0.02469056 | 2547 | 63 |
| weighted_ladder_history_v3 | 2610 | 1.115495 | 1.039481 | 1.105231 | 1.115495 | 523.53 | 2258.81 | 0.01940936 | 0.02804722 | 17949.94 | 2610 | 0 | 0.02742475 | 0.09209776 | -0.02009701 | 0.03812164 | 0.01802462 | 2547 | 63 |
| allocation_b_curve_expert | 2610 | 0.817469 | 0.817409 | 0.817469 | 0.817469 | 338.85 | 1684.21 | 0.01447196 | 0.02718098 | 11654.72 | 2610 | 0 | 0.02600969 | 0.07469683 | -0.02444609 | 0.03812164 | 0.01367555 | 2610 | 0 |

## By allocation_pool

### A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 3848 | 0.938006 | 0.938006 | 0.938006 | 0.938006 | 2105.96 | 10549.87 | 0.01517509 | 0.02866592 | 92486.78 | 3848 | 0 | 0.02874081 | 0.08869462 | -0.02873938 | 0.03104187 | 0.00230249 | 0 | 3848 |
| bucket_empirical | 3848 | 2.008888 | 1.601716 | 1.888343 | 2.056127 | 2644.30 | 11942.14 | 0.01717774 | 0.02710394 | 103940.30 | 3848 | 0 | 0.02725904 | 0.08615253 | -0.00593596 | 0.03104187 | 0.02510591 | 3743 | 105 |
| weighted_ladder_history | 3848 | 1.303646 | 1.148516 | 1.268187 | 1.310088 | 2028.83 | 9888.34 | 0.01422353 | 0.02297156 | 88444.73 | 3848 | 0 | 0.02310090 | 0.08450998 | -0.01383959 | 0.03104187 | 0.01720228 | 3743 | 105 |
| selector_managed_production | 3848 | 0.933948 | 0.933948 | 0.933948 | 0.933948 | 2105.60 | 10549.74 | 0.01517490 | 0.02865188 | 92486.78 | 3848 | 0 | 0.02872676 | 0.08869424 | -0.02871834 | 0.03104187 | 0.00232352 | 47 | 3801 |
| residual_surface_production | 3848 | 0.835915 | 0.835579 | 0.835915 | 0.835915 | 1425.96 | 6953.42 | 0.01000190 | 0.02206367 | 59102.62 | 3848 | 0 | 0.02174706 | 0.06532001 | -0.02123494 | 0.03104187 | 0.00980693 | 3848 | 0 |
| residual_surface_challenger | 3848 | 0.806248 | 0.805911 | 0.806248 | 0.806248 | 1413.77 | 6940.01 | 0.00998262 | 0.02205369 | 59100.73 | 3848 | 0 | 0.02173852 | 0.06531927 | -0.02123308 | 0.03104187 | 0.00980878 | 3812 | 36 |
| allocation_exposure_router | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |
| weighted_ladder_history_v2 | 3848 | 1.523182 | 1.298247 | 1.464641 | 1.533051 | 2153.90 | 10245.09 | 0.01473669 | 0.02356124 | 90657.49 | 3848 | 0 | 0.02373463 | 0.08457171 | -0.01154882 | 0.03104187 | 0.01949305 | 3743 | 105 |
| weighted_ladder_history_v3 | 3848 | 1.050151 | 0.966335 | 1.033244 | 1.053223 | 1888.63 | 9504.55 | 0.01367149 | 0.02252499 | 86308.38 | 3848 | 0 | 0.02260938 | 0.08469957 | -0.01667864 | 0.03104187 | 0.01436323 | 3743 | 105 |
| allocation_b_curve_expert | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |
### B

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1301 | 0.896202 | 0.896202 | 0.896202 | 0.896202 | 59190.27 | 544369.21 | 0.01321078 | 0.02269562 | 4554404.79 | 1301 | 0 | 0.01704423 | 0.07257149 | -0.01703853 | 0.01831265 | 0.00127413 | 0 | 1301 |
| bucket_empirical | 1301 | 3.855430 | 2.226439 | 3.119108 | 4.585326 | 134732.25 | 1048896.16 | 0.02545466 | 0.02392327 | 8062898.55 | 1301 | 0 | 0.02110562 | 0.07343760 | 0.00331850 | 0.01831265 | 0.02163116 | 1271 | 30 |
| weighted_ladder_history | 1301 | 2.746072 | 1.757250 | 2.296776 | 3.318513 | 97801.95 | 778506.17 | 0.01889282 | 0.02106612 | 5961683.87 | 1301 | 0 | 0.01740739 | 0.07095385 | -0.00218852 | 0.01831265 | 0.01612414 | 1271 | 30 |
| selector_managed_production | 1301 | 0.896202 | 0.896202 | 0.896202 | 0.896202 | 59190.27 | 544369.21 | 0.01321078 | 0.02269562 | 4554404.79 | 1301 | 0 | 0.01704423 | 0.07257149 | -0.01703853 | 0.01831265 | 0.00127413 | 0 | 1301 |
| residual_surface_production | 1301 | 0.793382 | 0.785959 | 0.789802 | 0.793382 | 54928.20 | 517811.31 | 0.01256627 | 0.02147670 | 4392778.96 | 1301 | 0 | 0.01599243 | 0.07044928 | -0.01597882 | 0.01831265 | 0.00233384 | 1301 | 0 |
| residual_surface_challenger | 1301 | 0.765952 | 0.758529 | 0.762373 | 0.765952 | 54849.77 | 517744.48 | 0.01256465 | 0.02146948 | 4392778.96 | 1301 | 0 | 0.01598763 | 0.07044926 | -0.01597402 | 0.01831265 | 0.00233863 | 1263 | 38 |
| allocation_exposure_router | 1301 | 0.680129 | 0.672706 | 0.676550 | 0.680129 | 51088.00 | 479848.95 | 0.01164500 | 0.01948480 | 4079315.79 | 1301 | 0 | 0.01464352 | 0.06883544 | -0.01340214 | 0.01831265 | 0.00491051 | 1301 | 0 |
| weighted_ladder_history_v2 | 1301 | 3.115266 | 1.932333 | 2.591357 | 3.826393 | 109570.01 | 860107.84 | 0.02087314 | 0.02177823 | 6531186.80 | 1301 | 0 | 0.01858493 | 0.07151884 | 0.00016077 | 0.01831265 | 0.01847342 | 1271 | 30 |
| weighted_ladder_history_v3 | 1301 | 2.294850 | 1.523095 | 1.914787 | 2.699534 | 83966.03 | 683849.74 | 0.01659570 | 0.02034593 | 5317569.07 | 1301 | 0 | 0.01613029 | 0.07056688 | -0.00505833 | 0.01831265 | 0.01325432 | 1271 | 30 |
| allocation_b_curve_expert | 1301 | 0.688672 | 0.632602 | 0.673318 | 0.688672 | 36214.42 | 371627.88 | 0.00901868 | 0.01226422 | 3282982.20 | 1301 | 0 | 0.01016942 | 0.05619050 | -0.00568337 | 0.01831265 | 0.01262928 | 1301 | 0 |

## By b_position

### b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 134 | 0.938977 | 0.938977 | 0.938977 | 0.938977 | 30425.77 | 145569.57 | 0.02284982 | 0.02254258 | 1111195.35 | 134 | 0 | 0.02254258 | 0.08582022 | -0.02254258 | 0.02449312 | 0.00195054 | 0 | 134 |
| bucket_empirical | 134 | 2.131937 | 1.766546 | 2.018015 | 2.131937 | 33745.01 | 157312.63 | 0.02469311 | 0.02453543 | 1066084.41 | 134 | 0 | 0.02453543 | 0.08900427 | 0.00076446 | 0.02449312 | 0.02525758 | 130 | 4 |
| weighted_ladder_history | 134 | 1.192225 | 1.138292 | 1.192225 | 1.192225 | 26637.47 | 127533.77 | 0.02001877 | 0.01980818 | 923459.33 | 134 | 0 | 0.01980818 | 0.08527164 | -0.00824584 | 0.02449312 | 0.01624727 | 130 | 4 |
| selector_managed_production | 134 | 0.938977 | 0.938977 | 0.938977 | 0.938977 | 30425.77 | 145569.57 | 0.02284982 | 0.02254258 | 1111195.35 | 134 | 0 | 0.02254258 | 0.08582022 | -0.02254258 | 0.02449312 | 0.00195054 | 0 | 134 |
| residual_surface_production | 134 | 0.889145 | 0.889145 | 0.889145 | 0.889145 | 29443.82 | 140793.74 | 0.02210016 | 0.02179766 | 1077152.70 | 134 | 0 | 0.02179766 | 0.08291964 | -0.02179766 | 0.02449312 | 0.00269546 | 134 | 0 |
| residual_surface_challenger | 134 | 0.867150 | 0.867150 | 0.867150 | 0.867150 | 29415.88 | 140758.74 | 0.02209467 | 0.02179183 | 1077152.70 | 134 | 0 | 0.02179183 | 0.08291961 | -0.02179183 | 0.02449312 | 0.00270129 | 128 | 6 |
| allocation_exposure_router | 134 | 0.722567 | 0.722567 | 0.722567 | 0.722567 | 26933.04 | 129116.67 | 0.02026723 | 0.02002734 | 1006651.35 | 134 | 0 | 0.02002734 | 0.08146385 | -0.01955094 | 0.02449312 | 0.00494218 | 134 | 0 |
| weighted_ladder_history_v2 | 134 | 1.463090 | 1.372312 | 1.463090 | 1.463090 | 27632.53 | 132613.45 | 0.02081612 | 0.02074134 | 925222.38 | 134 | 0 | 0.02074134 | 0.08595264 | -0.00557100 | 0.02449312 | 0.01892212 | 130 | 4 |
| weighted_ladder_history_v3 | 134 | 0.907720 | 0.885033 | 0.907720 | 0.907720 | 25802.42 | 122835.42 | 0.01928127 | 0.01894736 | 934763.99 | 134 | 0 | 0.01894736 | 0.08480076 | -0.01129510 | 0.02449312 | 0.01319802 | 130 | 4 |
| allocation_b_curve_expert | 134 | 0.546435 | 0.546435 | 0.546435 | 0.546435 | 16905.20 | 86086.78 | 0.01351290 | 0.01301105 | 683429.30 | 134 | 0 | 0.01301105 | 0.04710690 | -0.00921152 | 0.02449312 | 0.01528160 | 134 | 0 |
### b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 1038 | 0.893410 | 0.893410 | 0.893410 | 0.893410 | 47092.29 | 477998.27 | 0.01250909 | 0.02408213 | 3923406.24 | 1038 | 0 | 0.01584650 | 0.06877234 | -0.01584396 | 0.01693759 | 0.00109363 | 0 | 1038 |
| bucket_empirical | 1038 | 4.049804 | 2.284986 | 3.266041 | 4.915614 | 121739.96 | 936315.18 | 0.02450312 | 0.02511516 | 6819150.16 | 1038 | 0 | 0.02017556 | 0.06855261 | 0.00393501 | 0.01693759 | 0.02087260 | 1016 | 22 |
| weighted_ladder_history | 1038 | 3.020390 | 1.867808 | 2.483916 | 3.724078 | 91220.45 | 730763.37 | 0.01912389 | 0.02239068 | 5327379.13 | 1038 | 0 | 0.01676591 | 0.06653949 | -0.00065317 | 0.01693759 | 0.01628442 | 1016 | 22 |
| selector_managed_production | 1038 | 0.893410 | 0.893410 | 0.893410 | 0.893410 | 47092.29 | 477998.27 | 0.01250909 | 0.02408213 | 3923406.24 | 1038 | 0 | 0.01584650 | 0.06877234 | -0.01584396 | 0.01693759 | 0.00109363 | 0 | 1038 |
| residual_surface_production | 1038 | 0.774792 | 0.765488 | 0.770305 | 0.774792 | 42407.02 | 448330.85 | 0.01173270 | 0.02240030 | 3746988.73 | 1038 | 0 | 0.01467659 | 0.06680642 | -0.01466518 | 0.01693759 | 0.00227241 | 1038 | 0 |
| residual_surface_challenger | 1038 | 0.745252 | 0.735948 | 0.740765 | 0.745252 | 42320.02 | 448258.56 | 0.01173081 | 0.02239353 | 3746988.73 | 1038 | 0 | 0.01467162 | 0.06680641 | -0.01466021 | 0.01693759 | 0.00227737 | 1012 | 26 |
| allocation_exposure_router | 1038 | 0.672832 | 0.663528 | 0.668345 | 0.672832 | 39224.10 | 416646.60 | 0.01090353 | 0.02004953 | 3480752.13 | 1038 | 0 | 0.01342712 | 0.06512494 | -0.01199373 | 0.01693759 | 0.00494386 | 1038 | 0 |
| weighted_ladder_history_v2 | 1038 | 3.402100 | 2.032882 | 2.782308 | 4.271929 | 103146.93 | 807732.90 | 0.02113816 | 0.02320781 | 5834967.62 | 1038 | 0 | 0.01802239 | 0.06706115 | 0.00164786 | 0.01693759 | 0.01858545 | 1016 | 22 |
| weighted_ladder_history_v3 | 1038 | 2.544831 | 1.634986 | 2.085084 | 3.044795 | 76902.91 | 639527.86 | 0.01673628 | 0.02158527 | 4741431.96 | 1038 | 0 | 0.01538965 | 0.06620318 | -0.00351821 | 0.01693759 | 0.01341937 | 1016 | 22 |
| allocation_b_curve_expert | 1038 | 0.697974 | 0.637168 | 0.683383 | 0.697974 | 31325.90 | 352224.20 | 0.00921761 | 0.01045407 | 3120978.11 | 1038 | 0 | 0.00949422 | 0.05768609 | -0.00452315 | 0.01693759 | 0.01241444 | 1038 | 0 |
### b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 129 | 0.874240 | 0.874240 | 0.874240 | 0.874240 | 186416.15 | 1492680.75 | 0.01470814 | 0.02097030 | 12206856.88 | 129 | 0 | 0.02097030 | 0.08606782 | -0.02093324 | 0.02295714 | 0.00202390 | 0 | 129 |
| bucket_empirical | 129 | 4.081691 | 2.233059 | 3.080581 | 4.476143 | 344176.34 | 2880921.33 | 0.02838719 | 0.02502659 | 21962761.43 | 129 | 0 | 0.02502659 | 0.09136527 | 0.00101080 | 0.02295714 | 0.02396794 | 125 | 4 |
| weighted_ladder_history | 129 | 2.152848 | 1.510597 | 1.938309 | 2.263826 | 224682.84 | 1838873.08 | 0.01811935 | 0.02007525 | 13755010.08 | 129 | 0 | 0.02007525 | 0.08714778 | -0.00825061 | 0.02295714 | 0.01470652 | 125 | 4 |
| selector_managed_production | 129 | 0.874240 | 0.874240 | 0.874240 | 0.874240 | 186416.15 | 1492680.75 | 0.01470814 | 0.02097030 | 12206856.88 | 129 | 0 | 0.02097030 | 0.08606782 | -0.02093324 | 0.02295714 | 0.00202390 | 0 | 129 |
| residual_surface_production | 129 | 0.843489 | 0.843489 | 0.843489 | 0.843489 | 182152.17 | 1468517.26 | 0.01447005 | 0.02055009 | 12016001.38 | 129 | 0 | 0.02055009 | 0.08366414 | -0.02050461 | 0.02295714 | 0.00245253 | 129 | 0 |
| residual_surface_challenger | 129 | 0.827399 | 0.827399 | 0.827399 | 0.827399 | 182090.20 | 1468461.32 | 0.01446950 | 0.02054776 | 12016001.38 | 129 | 0 | 0.02054776 | 0.08366413 | -0.02050228 | 0.02295714 | 0.00245486 | 123 | 6 |
| allocation_exposure_router | 129 | 0.694768 | 0.694768 | 0.694768 | 0.694768 | 171642.28 | 1352733.96 | 0.01332918 | 0.01883882 | 11136206.73 | 129 | 0 | 0.01883882 | 0.08225762 | -0.01834782 | 0.02295714 | 0.00460932 | 129 | 0 |
| weighted_ladder_history_v2 | 129 | 2.523467 | 1.704989 | 2.226864 | 2.696288 | 246366.75 | 2037235.28 | 0.02007392 | 0.02087148 | 15269602.17 | 129 | 0 | 0.02087148 | 0.08788996 | -0.00585126 | 0.02295714 | 0.01710587 | 125 | 4 |
| weighted_ladder_history_v3 | 129 | 1.724265 | 1.285554 | 1.590595 | 1.782649 | 201217.50 | 1623245.34 | 0.01599466 | 0.01916358 | 12537617.17 | 129 | 0 | 0.01916358 | 0.08651491 | -0.01097241 | 0.02295714 | 0.01198473 | 125 | 4 |
| allocation_b_curve_expert | 129 | 0.761576 | 0.685371 | 0.724131 | 0.761576 | 95607.60 | 824368.34 | 0.00812292 | 0.01265066 | 6762803.71 | 129 | 0 | 0.01265066 | 0.05255122 | -0.01135422 | 0.02295714 | 0.01160292 | 129 | 0 |
### none

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 3848 | 0.938006 | 0.938006 | 0.938006 | 0.938006 | 2105.96 | 10549.87 | 0.01517509 | 0.02866592 | 92486.78 | 3848 | 0 | 0.02874081 | 0.08869462 | -0.02873938 | 0.03104187 | 0.00230249 | 0 | 3848 |
| bucket_empirical | 3848 | 2.008888 | 1.601716 | 1.888343 | 2.056127 | 2644.30 | 11942.14 | 0.01717774 | 0.02710394 | 103940.30 | 3848 | 0 | 0.02725904 | 0.08615253 | -0.00593596 | 0.03104187 | 0.02510591 | 3743 | 105 |
| weighted_ladder_history | 3848 | 1.303646 | 1.148516 | 1.268187 | 1.310088 | 2028.83 | 9888.34 | 0.01422353 | 0.02297156 | 88444.73 | 3848 | 0 | 0.02310090 | 0.08450998 | -0.01383959 | 0.03104187 | 0.01720228 | 3743 | 105 |
| selector_managed_production | 3848 | 0.933948 | 0.933948 | 0.933948 | 0.933948 | 2105.60 | 10549.74 | 0.01517490 | 0.02865188 | 92486.78 | 3848 | 0 | 0.02872676 | 0.08869424 | -0.02871834 | 0.03104187 | 0.00232352 | 47 | 3801 |
| residual_surface_production | 3848 | 0.835915 | 0.835579 | 0.835915 | 0.835915 | 1425.96 | 6953.42 | 0.01000190 | 0.02206367 | 59102.62 | 3848 | 0 | 0.02174706 | 0.06532001 | -0.02123494 | 0.03104187 | 0.00980693 | 3848 | 0 |
| residual_surface_challenger | 3848 | 0.806248 | 0.805911 | 0.806248 | 0.806248 | 1413.77 | 6940.01 | 0.00998262 | 0.02205369 | 59100.73 | 3848 | 0 | 0.02173852 | 0.06531927 | -0.02123308 | 0.03104187 | 0.00980878 | 3812 | 36 |
| allocation_exposure_router | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |
| weighted_ladder_history_v2 | 3848 | 1.523182 | 1.298247 | 1.464641 | 1.533051 | 2153.90 | 10245.09 | 0.01473669 | 0.02356124 | 90657.49 | 3848 | 0 | 0.02373463 | 0.08457171 | -0.01154882 | 0.03104187 | 0.01949305 | 3743 | 105 |
| weighted_ladder_history_v3 | 3848 | 1.050151 | 0.966335 | 1.033244 | 1.053223 | 1888.63 | 9504.55 | 0.01367149 | 0.02252499 | 86308.38 | 3848 | 0 | 0.02260938 | 0.08469957 | -0.01667864 | 0.03104187 | 0.01436323 | 3743 | 105 |
| allocation_b_curve_expert | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |

## By b_rank_pct

### b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 134 | 0.938977 | 0.938977 | 0.938977 | 0.938977 | 30425.77 | 145569.57 | 0.02284982 | 0.02254258 | 1111195.35 | 134 | 0 | 0.02254258 | 0.08582022 | -0.02254258 | 0.02449312 | 0.00195054 | 0 | 134 |
| bucket_empirical | 134 | 2.131937 | 1.766546 | 2.018015 | 2.131937 | 33745.01 | 157312.63 | 0.02469311 | 0.02453543 | 1066084.41 | 134 | 0 | 0.02453543 | 0.08900427 | 0.00076446 | 0.02449312 | 0.02525758 | 130 | 4 |
| weighted_ladder_history | 134 | 1.192225 | 1.138292 | 1.192225 | 1.192225 | 26637.47 | 127533.77 | 0.02001877 | 0.01980818 | 923459.33 | 134 | 0 | 0.01980818 | 0.08527164 | -0.00824584 | 0.02449312 | 0.01624727 | 130 | 4 |
| selector_managed_production | 134 | 0.938977 | 0.938977 | 0.938977 | 0.938977 | 30425.77 | 145569.57 | 0.02284982 | 0.02254258 | 1111195.35 | 134 | 0 | 0.02254258 | 0.08582022 | -0.02254258 | 0.02449312 | 0.00195054 | 0 | 134 |
| residual_surface_production | 134 | 0.889145 | 0.889145 | 0.889145 | 0.889145 | 29443.82 | 140793.74 | 0.02210016 | 0.02179766 | 1077152.70 | 134 | 0 | 0.02179766 | 0.08291964 | -0.02179766 | 0.02449312 | 0.00269546 | 134 | 0 |
| residual_surface_challenger | 134 | 0.867150 | 0.867150 | 0.867150 | 0.867150 | 29415.88 | 140758.74 | 0.02209467 | 0.02179183 | 1077152.70 | 134 | 0 | 0.02179183 | 0.08291961 | -0.02179183 | 0.02449312 | 0.00270129 | 128 | 6 |
| allocation_exposure_router | 134 | 0.722567 | 0.722567 | 0.722567 | 0.722567 | 26933.04 | 129116.67 | 0.02026723 | 0.02002734 | 1006651.35 | 134 | 0 | 0.02002734 | 0.08146385 | -0.01955094 | 0.02449312 | 0.00494218 | 134 | 0 |
| weighted_ladder_history_v2 | 134 | 1.463090 | 1.372312 | 1.463090 | 1.463090 | 27632.53 | 132613.45 | 0.02081612 | 0.02074134 | 925222.38 | 134 | 0 | 0.02074134 | 0.08595264 | -0.00557100 | 0.02449312 | 0.01892212 | 130 | 4 |
| weighted_ladder_history_v3 | 134 | 0.907720 | 0.885033 | 0.907720 | 0.907720 | 25802.42 | 122835.42 | 0.01928127 | 0.01894736 | 934763.99 | 134 | 0 | 0.01894736 | 0.08480076 | -0.01129510 | 0.02449312 | 0.01319802 | 130 | 4 |
| allocation_b_curve_expert | 134 | 0.546435 | 0.546435 | 0.546435 | 0.546435 | 16905.20 | 86086.78 | 0.01351290 | 0.01301105 | 683429.30 | 134 | 0 | 0.01301105 | 0.04710690 | -0.00921152 | 0.02449312 | 0.01528160 | 134 | 0 |
### b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 692 | 0.910784 | 0.910784 | 0.910784 | 0.910784 | 34745.08 | 253948.80 | 0.01299227 | 0.02340405 | 1930905.55 | 692 | 0 | 0.01530111 | 0.06088089 | -0.01530103 | 0.01646419 | 0.00116316 | 0 | 692 |
| bucket_empirical | 692 | 3.656713 | 2.138798 | 3.022922 | 4.143185 | 62500.84 | 404249.75 | 0.02068182 | 0.02406305 | 2504531.47 | 692 | 0 | 0.01908142 | 0.06109873 | 0.00424746 | 0.01646419 | 0.02071165 | 676 | 16 |
| weighted_ladder_history | 692 | 2.684105 | 1.756067 | 2.288082 | 3.141619 | 49875.99 | 331375.36 | 0.01695350 | 0.02138268 | 2150831.99 | 692 | 0 | 0.01580279 | 0.05865790 | -0.00000129 | 0.01646419 | 0.01646290 | 676 | 16 |
| selector_managed_production | 692 | 0.910784 | 0.910784 | 0.910784 | 0.910784 | 34745.08 | 253948.80 | 0.01299227 | 0.02340405 | 1930905.55 | 692 | 0 | 0.01530111 | 0.06088089 | -0.01530103 | 0.01646419 | 0.00116316 | 0 | 692 |
| residual_surface_production | 692 | 0.786866 | 0.772911 | 0.780136 | 0.786866 | 30717.68 | 228885.93 | 0.01171003 | 0.02155966 | 1777171.04 | 692 | 0 | 0.01391119 | 0.05791315 | -0.01390576 | 0.01646419 | 0.00255842 | 692 | 0 |
| residual_surface_challenger | 692 | 0.757290 | 0.743335 | 0.750560 | 0.757290 | 30643.45 | 228823.07 | 0.01170682 | 0.02155256 | 1777171.04 | 692 | 0 | 0.01390591 | 0.05791312 | -0.01390048 | 0.01646419 | 0.00256370 | 674 | 18 |
| allocation_exposure_router | 692 | 0.670911 | 0.656955 | 0.664181 | 0.670911 | 28194.06 | 208191.44 | 0.01065128 | 0.01919151 | 1610322.54 | 692 | 0 | 0.01268064 | 0.05596729 | -0.01133343 | 0.01646419 | 0.00513075 | 692 | 0 |
| weighted_ladder_history_v2 | 692 | 3.057445 | 1.917843 | 2.579990 | 3.627989 | 55541.32 | 364616.80 | 0.01865416 | 0.02221807 | 2307804.70 | 692 | 0 | 0.01705977 | 0.05930981 | 0.00231789 | 0.01646419 | 0.01878207 | 676 | 16 |
| weighted_ladder_history_v3 | 692 | 2.222726 | 1.531224 | 1.904165 | 2.547907 | 43334.01 | 292644.00 | 0.01497196 | 0.02059281 | 1982966.85 | 692 | 0 | 0.01443732 | 0.05820457 | -0.00288823 | 0.01646419 | 0.01357596 | 676 | 16 |
| allocation_b_curve_expert | 692 | 0.608077 | 0.584874 | 0.601347 | 0.608077 | 18602.33 | 158247.08 | 0.00809608 | 0.00947746 | 1317070.44 | 692 | 0 | 0.00814195 | 0.04357961 | -0.00297373 | 0.01646419 | 0.01349046 | 692 | 0 |
### b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 475 | 0.862892 | 0.862892 | 0.862892 | 0.862892 | 102917.66 | 1079969.38 | 0.01307636 | 0.02427614 | 8758629.87 | 475 | 0 | 0.01803256 | 0.08335168 | -0.01801706 | 0.01926204 | 0.00124498 | 0 | 475 |
| bucket_empirical | 475 | 4.631136 | 2.483856 | 3.569861 | 5.921571 | 268451.05 | 2239564.59 | 0.02711684 | 0.02639158 | 15320048.89 | 475 | 0 | 0.02308699 | 0.08425035 | 0.00268566 | 0.01926204 | 0.02194771 | 465 | 10 |
| weighted_ladder_history | 475 | 3.274698 | 1.933585 | 2.621040 | 4.176056 | 187698.37 | 1613547.91 | 0.01953697 | 0.02328039 | 10973048.11 | 475 | 0 | 0.01906776 | 0.08200733 | -0.00366617 | 0.01926204 | 0.01559587 | 465 | 10 |
| selector_managed_production | 475 | 0.862892 | 0.862892 | 0.862892 | 0.862892 | 102917.66 | 1079969.38 | 0.01307636 | 0.02427614 | 8758629.87 | 475 | 0 | 0.01803256 | 0.08335168 | -0.01801706 | 0.01926204 | 0.00124498 | 0 | 475 |
| residual_surface_production | 475 | 0.775858 | 0.775858 | 0.775858 | 0.775858 | 97388.39 | 1045088.60 | 0.01265402 | 0.02348372 | 8561553.04 | 475 | 0 | 0.01738677 | 0.08226702 | -0.01735740 | 0.01926204 | 0.00190464 | 475 | 0 |
| residual_surface_challenger | 475 | 0.750023 | 0.750023 | 0.750023 | 0.750023 | 97289.57 | 1045007.00 | 0.01265303 | 0.02347919 | 8561553.04 | 475 | 0 | 0.01738297 | 0.08226701 | -0.01735360 | 0.01926204 | 0.00190844 | 461 | 14 |
| allocation_exposure_router | 475 | 0.681587 | 0.681587 | 0.681587 | 0.681587 | 91255.11 | 974554.47 | 0.01179999 | 0.02151362 | 7973507.70 | 475 | 0 | 0.01598434 | 0.08088592 | -0.01468132 | 0.01926204 | 0.00458072 | 475 | 0 |
| weighted_ladder_history_v2 | 475 | 3.665589 | 2.111427 | 2.926207 | 4.782137 | 211396.26 | 1787190.05 | 0.02163945 | 0.02398734 | 12057465.41 | 475 | 0 | 0.02019853 | 0.08246664 | -0.00136486 | 0.01926204 | 0.01789718 | 465 | 10 |
| weighted_ladder_history_v3 | 475 | 2.791240 | 1.691252 | 2.214362 | 3.425910 | 159568.73 | 1412039.83 | 0.01709710 | 0.02251363 | 9901833.46 | 475 | 0 | 0.01780197 | 0.08170054 | -0.00646041 | 0.01926204 | 0.01280163 | 465 | 10 |
| allocation_b_curve_expert | 475 | 0.846212 | 0.726442 | 0.813963 | 0.846212 | 67319.69 | 763042.65 | 0.00923898 | 0.01555830 | 6519687.32 | 475 | 0 | 0.01232148 | 0.07249179 | -0.00863558 | 0.01926204 | 0.01062646 | 475 | 0 |
### none

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 3848 | 0.938006 | 0.938006 | 0.938006 | 0.938006 | 2105.96 | 10549.87 | 0.01517509 | 0.02866592 | 92486.78 | 3848 | 0 | 0.02874081 | 0.08869462 | -0.02873938 | 0.03104187 | 0.00230249 | 0 | 3848 |
| bucket_empirical | 3848 | 2.008888 | 1.601716 | 1.888343 | 2.056127 | 2644.30 | 11942.14 | 0.01717774 | 0.02710394 | 103940.30 | 3848 | 0 | 0.02725904 | 0.08615253 | -0.00593596 | 0.03104187 | 0.02510591 | 3743 | 105 |
| weighted_ladder_history | 3848 | 1.303646 | 1.148516 | 1.268187 | 1.310088 | 2028.83 | 9888.34 | 0.01422353 | 0.02297156 | 88444.73 | 3848 | 0 | 0.02310090 | 0.08450998 | -0.01383959 | 0.03104187 | 0.01720228 | 3743 | 105 |
| selector_managed_production | 3848 | 0.933948 | 0.933948 | 0.933948 | 0.933948 | 2105.60 | 10549.74 | 0.01517490 | 0.02865188 | 92486.78 | 3848 | 0 | 0.02872676 | 0.08869424 | -0.02871834 | 0.03104187 | 0.00232352 | 47 | 3801 |
| residual_surface_production | 3848 | 0.835915 | 0.835579 | 0.835915 | 0.835915 | 1425.96 | 6953.42 | 0.01000190 | 0.02206367 | 59102.62 | 3848 | 0 | 0.02174706 | 0.06532001 | -0.02123494 | 0.03104187 | 0.00980693 | 3848 | 0 |
| residual_surface_challenger | 3848 | 0.806248 | 0.805911 | 0.806248 | 0.806248 | 1413.77 | 6940.01 | 0.00998262 | 0.02205369 | 59100.73 | 3848 | 0 | 0.02173852 | 0.06531927 | -0.02123308 | 0.03104187 | 0.00980878 | 3812 | 36 |
| allocation_exposure_router | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |
| weighted_ladder_history_v2 | 3848 | 1.523182 | 1.298247 | 1.464641 | 1.533051 | 2153.90 | 10245.09 | 0.01473669 | 0.02356124 | 90657.49 | 3848 | 0 | 0.02373463 | 0.08457171 | -0.01154882 | 0.03104187 | 0.01949305 | 3743 | 105 |
| weighted_ladder_history_v3 | 3848 | 1.050151 | 0.966335 | 1.033244 | 1.053223 | 1888.63 | 9504.55 | 0.01367149 | 0.02252499 | 86308.38 | 3848 | 0 | 0.02260938 | 0.08469957 | -0.01667864 | 0.03104187 | 0.01436323 | 3743 | 105 |
| allocation_b_curve_expert | 3848 | 0.773112 | 0.770866 | 0.773112 | 0.773112 | 1328.92 | 6628.11 | 0.00953397 | 0.02042262 | 57082.92 | 3848 | 0 | 0.02010598 | 0.06378597 | -0.01842238 | 0.03104187 | 0.01261949 | 3848 | 0 |

## By bucket

### extreme_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 147 | 0.893175 | 0.893175 | 0.893175 | 0.893175 | 1264.42 | 1184.28 | 0.00036456 | 0.00039572 | 5169.66 | 147 | 0 | 0.00038791 | 0.00064486 | -0.00038791 | 0.00041305 | 0.00002514 | 0 | 147 |
| bucket_empirical | 147 | 1.994291 | 1.776902 | 1.994291 | 1.994291 | 1434.31 | 1458.54 | 0.00044899 | 0.00047300 | 5054.80 | 147 | 0 | 0.00045021 | 0.00065734 | 0.00009622 | 0.00041305 | 0.00050927 | 143 | 4 |
| weighted_ladder_history | 147 | 0.921494 | 0.921494 | 0.921494 | 0.921494 | 963.09 | 905.85 | 0.00027885 | 0.00029743 | 4617.00 | 147 | 0 | 0.00029458 | 0.00057611 | -0.00012050 | 0.00041305 | 0.00029256 | 143 | 4 |
| selector_managed_production | 147 | 0.893175 | 0.893175 | 0.893175 | 0.893175 | 1264.42 | 1184.28 | 0.00036456 | 0.00039572 | 5169.66 | 147 | 0 | 0.00038791 | 0.00064486 | -0.00038791 | 0.00041305 | 0.00002514 | 0 | 147 |
| residual_surface_production | 147 | 0.886938 | 0.886938 | 0.886938 | 0.886938 | 1255.06 | 1174.64 | 0.00036159 | 0.00039296 | 5121.41 | 147 | 0 | 0.00038450 | 0.00063574 | -0.00038450 | 0.00041305 | 0.00002855 | 147 | 0 |
| residual_surface_challenger | 147 | 0.623496 | 0.623496 | 0.623496 | 0.623496 | 1061.81 | 969.16 | 0.00029834 | 0.00033129 | 4729.80 | 147 | 0 | 0.00031931 | 0.00057626 | -0.00031163 | 0.00041305 | 0.00010143 | 147 | 0 |
| allocation_exposure_router | 147 | 0.626705 | 0.626705 | 0.626705 | 0.626705 | 1083.52 | 992.84 | 0.00030563 | 0.00033858 | 4961.85 | 147 | 0 | 0.00032799 | 0.00061167 | -0.00032031 | 0.00041305 | 0.00009274 | 147 | 0 |
| weighted_ladder_history_v2 | 147 | 1.096260 | 1.089199 | 1.096260 | 1.096260 | 1018.52 | 976.50 | 0.00030060 | 0.00031889 | 4533.44 | 147 | 0 | 0.00031416 | 0.00057728 | -0.00007940 | 0.00041305 | 0.00033366 | 143 | 4 |
| weighted_ladder_history_v3 | 147 | 0.743733 | 0.743733 | 0.743733 | 0.743733 | 938.25 | 857.43 | 0.00026395 | 0.00028422 | 4726.92 | 147 | 0 | 0.00028233 | 0.00057938 | -0.00017124 | 0.00041305 | 0.00024181 | 143 | 4 |
| allocation_b_curve_expert | 147 | 0.626705 | 0.626705 | 0.626705 | 0.626705 | 1083.52 | 992.84 | 0.00030563 | 0.00033858 | 4961.85 | 147 | 0 | 0.00032799 | 0.00061167 | -0.00032031 | 0.00041305 | 0.00009274 | 147 | 0 |
### extreme_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 38 | 0.938588 | 0.938588 | 0.938588 | 0.938588 | 1898.76 | 1809.25 | 0.00030618 | 0.00031343 | 5339.29 | 38 | 0 | 0.00031343 | 0.00040788 | -0.00031343 | 0.00032957 | 0.00001614 | 0 | 38 |
| bucket_empirical | 38 | 1.152308 | 1.152308 | 1.152308 | 1.152308 | 1652.50 | 1466.04 | 0.00024810 | 0.00024704 | 3799.37 | 38 | 0 | 0.00024704 | 0.00030694 | 0.00002658 | 0.00032957 | 0.00035615 | 37 | 1 |
| weighted_ladder_history | 38 | 0.609783 | 0.609783 | 0.609783 | 0.609783 | 1269.22 | 1157.83 | 0.00019594 | 0.00019330 | 4255.86 | 38 | 0 | 0.00019330 | 0.00029569 | -0.00010693 | 0.00032957 | 0.00022264 | 37 | 1 |
| selector_managed_production | 38 | 0.938588 | 0.938588 | 0.938588 | 0.938588 | 1898.76 | 1809.25 | 0.00030618 | 0.00031343 | 5339.29 | 38 | 0 | 0.00031343 | 0.00040788 | -0.00031343 | 0.00032957 | 0.00001614 | 0 | 38 |
| residual_surface_production | 38 | 0.937537 | 0.937537 | 0.937537 | 0.937537 | 1888.81 | 1804.77 | 0.00030542 | 0.00031259 | 5315.04 | 38 | 0 | 0.00031259 | 0.00040626 | -0.00031259 | 0.00032957 | 0.00001698 | 38 | 0 |
| residual_surface_challenger | 38 | 0.859976 | 0.859976 | 0.859976 | 0.859976 | 1790.28 | 1681.33 | 0.00028453 | 0.00029202 | 5069.90 | 38 | 0 | 0.00029202 | 0.00038454 | -0.00029202 | 0.00032957 | 0.00003755 | 38 | 0 |
| allocation_exposure_router | 38 | 0.502216 | 0.502216 | 0.502216 | 0.502216 | 1253.65 | 1152.62 | 0.00019506 | 0.00019447 | 4478.48 | 38 | 0 | 0.00019447 | 0.00031193 | -0.00015095 | 0.00032957 | 0.00017862 | 38 | 0 |
| weighted_ladder_history_v2 | 38 | 0.735754 | 0.735754 | 0.735754 | 0.735754 | 1323.57 | 1198.23 | 0.00020278 | 0.00019883 | 4054.15 | 38 | 0 | 0.00019883 | 0.00028677 | -0.00006873 | 0.00032957 | 0.00026084 | 37 | 1 |
| weighted_ladder_history_v3 | 38 | 0.502278 | 0.502278 | 0.502278 | 0.502278 | 1253.82 | 1152.84 | 0.00019510 | 0.00019451 | 4480.64 | 38 | 0 | 0.00019451 | 0.00031203 | -0.00015099 | 0.00032957 | 0.00017858 | 37 | 1 |
| allocation_b_curve_expert | 38 | 0.502216 | 0.502216 | 0.502216 | 0.502216 | 1253.65 | 1152.62 | 0.00019506 | 0.00019447 | 4478.48 | 38 | 0 | 0.00019447 | 0.00031193 | -0.00015095 | 0.00032957 | 0.00017862 | 38 | 0 |
### extreme_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 228 | 0.920293 | 0.920293 | 0.920293 | 0.920293 | 4145.44 | 3566.52 | 0.00022796 | 0.00024773 | 14831.40 | 228 | 0 | 0.00023008 | 0.00031474 | -0.00023008 | 0.00024526 | 0.00001518 | 0 | 228 |
| bucket_empirical | 228 | 1.296514 | 1.252021 | 1.296514 | 1.296514 | 3892.69 | 3235.59 | 0.00020681 | 0.00021527 | 10731.32 | 228 | 0 | 0.00021098 | 0.00026539 | 0.00006441 | 0.00024526 | 0.00030967 | 224 | 4 |
| weighted_ladder_history | 228 | 0.698827 | 0.692768 | 0.698827 | 0.698827 | 3041.96 | 2497.03 | 0.00015960 | 0.00016668 | 11792.43 | 228 | 0 | 0.00015619 | 0.00024411 | -0.00004266 | 0.00024526 | 0.00020261 | 224 | 4 |
| selector_managed_production | 228 | 0.920293 | 0.920293 | 0.920293 | 0.920293 | 4145.44 | 3566.52 | 0.00022796 | 0.00024773 | 14831.40 | 228 | 0 | 0.00023008 | 0.00031474 | -0.00023008 | 0.00024526 | 0.00001518 | 0 | 228 |
| residual_surface_production | 228 | 0.900289 | 0.900289 | 0.900289 | 0.900289 | 4103.70 | 3526.01 | 0.00022537 | 0.00024513 | 14831.40 | 228 | 0 | 0.00022716 | 0.00031357 | -0.00022716 | 0.00024526 | 0.00001810 | 228 | 0 |
| residual_surface_challenger | 228 | 0.765804 | 0.765804 | 0.765804 | 0.765804 | 3707.61 | 3196.89 | 0.00020434 | 0.00021985 | 14305.20 | 228 | 0 | 0.00020455 | 0.00029383 | -0.00020455 | 0.00024526 | 0.00004072 | 228 | 0 |
| allocation_exposure_router | 228 | 0.548007 | 0.548007 | 0.548007 | 0.548007 | 2846.99 | 2353.89 | 0.00015045 | 0.00015995 | 12212.01 | 228 | 0 | 0.00014759 | 0.00024939 | -0.00007888 | 0.00024526 | 0.00016638 | 228 | 0 |
| weighted_ladder_history_v2 | 228 | 0.844544 | 0.827220 | 0.844544 | 0.844544 | 3233.94 | 2660.37 | 0.00017004 | 0.00017613 | 11398.79 | 228 | 0 | 0.00016713 | 0.00024309 | -0.00001310 | 0.00024526 | 0.00023216 | 224 | 4 |
| weighted_ladder_history_v3 | 228 | 0.548138 | 0.548138 | 0.548138 | 0.548138 | 2847.38 | 2354.39 | 0.00015049 | 0.00016006 | 12212.01 | 228 | 0 | 0.00014766 | 0.00024953 | -0.00007895 | 0.00024526 | 0.00016632 | 224 | 4 |
| allocation_b_curve_expert | 228 | 0.548007 | 0.548007 | 0.548007 | 0.548007 | 2846.99 | 2353.89 | 0.00015045 | 0.00015995 | 12212.01 | 228 | 0 | 0.00014759 | 0.00024939 | -0.00007888 | 0.00024526 | 0.00016638 | 228 | 0 |
### extreme_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 35 | 0.905894 | 0.905894 | 0.905894 | 0.905894 | 6202.86 | 5592.20 | 0.00019669 | 0.00019890 | 22608.94 | 35 | 0 | 0.00019890 | 0.00027611 | -0.00019890 | 0.00021376 | 0.00001486 | 0 | 35 |
| bucket_empirical | 35 | 1.309556 | 1.268902 | 1.309556 | 1.309556 | 5620.70 | 5163.54 | 0.00018161 | 0.00018610 | 16722.14 | 35 | 0 | 0.00018610 | 0.00023393 | 0.00004470 | 0.00021376 | 0.00025846 | 34 | 1 |
| weighted_ladder_history | 35 | 0.575675 | 0.575675 | 0.575675 | 0.575675 | 3813.83 | 3557.91 | 0.00012514 | 0.00012506 | 17509.62 | 35 | 0 | 0.00012506 | 0.00021628 | -0.00006889 | 0.00021376 | 0.00014487 | 34 | 1 |
| selector_managed_production | 35 | 0.905894 | 0.905894 | 0.905894 | 0.905894 | 6202.86 | 5592.20 | 0.00019669 | 0.00019890 | 22608.94 | 35 | 0 | 0.00019890 | 0.00027611 | -0.00019890 | 0.00021376 | 0.00001486 | 0 | 35 |
| residual_surface_production | 35 | 0.903872 | 0.903872 | 0.903872 | 0.903872 | 6184.72 | 5574.06 | 0.00019605 | 0.00019739 | 22608.94 | 35 | 0 | 0.00019739 | 0.00027224 | -0.00019739 | 0.00021376 | 0.00001637 | 35 | 0 |
| residual_surface_challenger | 35 | 0.844569 | 0.844569 | 0.844569 | 0.844569 | 5956.30 | 5367.89 | 0.00018880 | 0.00018879 | 22344.73 | 35 | 0 | 0.00018879 | 0.00026537 | -0.00018879 | 0.00021376 | 0.00002496 | 35 | 0 |
| allocation_exposure_router | 35 | 0.488786 | 0.488786 | 0.488786 | 0.488786 | 3855.33 | 3590.28 | 0.00012628 | 0.00012670 | 18564.64 | 35 | 0 | 0.00012670 | 0.00022490 | -0.00009715 | 0.00021376 | 0.00011661 | 35 | 0 |
| weighted_ladder_history_v2 | 35 | 0.711524 | 0.711524 | 0.711524 | 0.711524 | 4018.47 | 3790.27 | 0.00013331 | 0.00013201 | 17299.55 | 35 | 0 | 0.00013201 | 0.00021181 | -0.00004405 | 0.00021376 | 0.00016970 | 34 | 1 |
| weighted_ladder_history_v3 | 35 | 0.488934 | 0.488934 | 0.488934 | 0.488934 | 3855.80 | 3590.88 | 0.00012630 | 0.00012676 | 18564.64 | 35 | 0 | 0.00012676 | 0.00022500 | -0.00009721 | 0.00021376 | 0.00011655 | 34 | 1 |
| allocation_b_curve_expert | 35 | 0.488786 | 0.488786 | 0.488786 | 0.488786 | 3855.33 | 3590.28 | 0.00012628 | 0.00012670 | 18564.64 | 35 | 0 | 0.00012670 | 0.00022490 | -0.00009715 | 0.00021376 | 0.00011661 | 35 | 0 |
### extreme_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 212 | 0.940669 | 0.940669 | 0.940669 | 0.940669 | 641.23 | 546.76 | 0.00051936 | 0.00057814 | 1883.66 | 212 | 0 | 0.00054760 | 0.00073165 | -0.00054760 | 0.00057116 | 0.00002357 | 0 | 212 |
| bucket_empirical | 212 | 1.052837 | 1.052600 | 1.052837 | 1.052837 | 495.77 | 407.99 | 0.00038754 | 0.00038527 | 1373.23 | 212 | 0 | 0.00038705 | 0.00054678 | -0.00002222 | 0.00057116 | 0.00054895 | 203 | 9 |
| weighted_ladder_history | 212 | 0.675725 | 0.675725 | 0.675725 | 0.675725 | 408.98 | 342.31 | 0.00032515 | 0.00034596 | 1476.84 | 212 | 0 | 0.00033261 | 0.00053719 | -0.00019422 | 0.00057116 | 0.00037695 | 203 | 9 |
| selector_managed_production | 212 | 0.962217 | 0.962217 | 0.962217 | 0.962217 | 645.89 | 549.97 | 0.00052240 | 0.00057935 | 1883.66 | 212 | 0 | 0.00054934 | 0.00073200 | -0.00053616 | 0.00057116 | 0.00003500 | 8 | 204 |
| residual_surface_production | 212 | 0.960815 | 0.960815 | 0.960815 | 0.960815 | 640.44 | 544.02 | 0.00051675 | 0.00057406 | 1826.37 | 212 | 0 | 0.00054555 | 0.00071954 | -0.00053236 | 0.00057116 | 0.00003880 | 212 | 0 |
| residual_surface_challenger | 212 | 0.758973 | 0.758973 | 0.758973 | 0.758973 | 571.65 | 471.74 | 0.00044810 | 0.00049157 | 1752.96 | 212 | 0 | 0.00047549 | 0.00066172 | -0.00047534 | 0.00057116 | 0.00009582 | 212 | 0 |
| allocation_exposure_router | 212 | 0.593886 | 0.593886 | 0.593886 | 0.593886 | 412.58 | 346.89 | 0.00032950 | 0.00035942 | 1554.27 | 212 | 0 | 0.00034216 | 0.00056079 | -0.00025982 | 0.00057116 | 0.00031135 | 212 | 0 |
| weighted_ladder_history_v2 | 212 | 0.760848 | 0.760848 | 0.760848 | 0.760848 | 415.68 | 345.77 | 0.00032844 | 0.00034277 | 1412.61 | 212 | 0 | 0.00033230 | 0.00052263 | -0.00014087 | 0.00057116 | 0.00043029 | 203 | 9 |
| weighted_ladder_history_v3 | 212 | 0.595685 | 0.595685 | 0.595685 | 0.595685 | 413.21 | 347.68 | 0.00033026 | 0.00035995 | 1554.27 | 212 | 0 | 0.00034300 | 0.00056147 | -0.00026066 | 0.00057116 | 0.00031050 | 203 | 9 |
| allocation_b_curve_expert | 212 | 0.593886 | 0.593886 | 0.593886 | 0.593886 | 412.58 | 346.89 | 0.00032950 | 0.00035942 | 1554.27 | 212 | 0 | 0.00034216 | 0.00056079 | -0.00025982 | 0.00057116 | 0.00031135 | 212 | 0 |
### extreme_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 747 | 0.978715 | 0.978715 | 0.978715 | 0.978715 | 193.54 | 170.91 | 0.00149364 | 0.00736310 | 564.92 | 747 | 0 | 0.00427461 | 0.00966742 | -0.00427461 | 0.00430017 | 0.00002556 | 0 | 747 |
| bucket_empirical | 747 | 1.874659 | 1.551684 | 1.844502 | 1.879263 | 186.27 | 185.24 | 0.00161891 | 0.00641088 | 690.32 | 747 | 0 | 0.00358400 | 0.00881321 | -0.00199963 | 0.00430017 | 0.00230055 | 727 | 20 |
| weighted_ladder_history | 747 | 1.300931 | 1.173594 | 1.291974 | 1.300931 | 138.14 | 127.41 | 0.00111349 | 0.00627272 | 430.75 | 747 | 0 | 0.00338923 | 0.00884989 | -0.00254124 | 0.00430017 | 0.00175893 | 727 | 20 |
| selector_managed_production | 747 | 0.951695 | 0.951695 | 0.951695 | 0.951695 | 190.39 | 169.30 | 0.00147959 | 0.00728983 | 566.95 | 747 | 0 | 0.00420174 | 0.00964959 | -0.00416950 | 0.00430017 | 0.00013068 | 39 | 708 |
| residual_surface_production | 747 | 0.951695 | 0.951695 | 0.951695 | 0.951695 | 190.39 | 169.30 | 0.00147959 | 0.00728983 | 566.95 | 747 | 0 | 0.00420174 | 0.00964959 | -0.00416950 | 0.00430017 | 0.00013068 | 747 | 0 |
| residual_surface_challenger | 747 | 0.907995 | 0.907995 | 0.907995 | 0.907995 | 185.12 | 161.18 | 0.00140864 | 0.00727424 | 536.63 | 747 | 0 | 0.00419048 | 0.00962573 | -0.00419048 | 0.00430017 | 0.00010969 | 747 | 0 |
| allocation_exposure_router | 747 | 0.897293 | 0.897293 | 0.897293 | 0.897293 | 182.86 | 158.72 | 0.00138712 | 0.00724949 | 524.84 | 747 | 0 | 0.00416152 | 0.00962074 | -0.00416152 | 0.00430017 | 0.00013865 | 747 | 0 |
| weighted_ladder_history_v2 | 747 | 1.491189 | 1.282390 | 1.474319 | 1.491189 | 145.87 | 137.21 | 0.00119918 | 0.00622344 | 467.48 | 747 | 0 | 0.00337798 | 0.00875477 | -0.00228124 | 0.00430017 | 0.00201894 | 727 | 20 |
| weighted_ladder_history_v3 | 747 | 1.084924 | 1.041428 | 1.083115 | 1.084924 | 131.32 | 118.96 | 0.00103966 | 0.00636965 | 410.22 | 747 | 0 | 0.00344028 | 0.00897956 | -0.00286625 | 0.00430017 | 0.00143392 | 727 | 20 |
| allocation_b_curve_expert | 747 | 0.897293 | 0.897293 | 0.897293 | 0.897293 | 182.86 | 158.72 | 0.00138712 | 0.00724949 | 524.84 | 747 | 0 | 0.00416152 | 0.00962074 | -0.00416152 | 0.00430017 | 0.00013865 | 747 | 0 |
### high_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 129 | 0.871432 | 0.871432 | 0.871432 | 0.871432 | 1450.07 | 2950.15 | 0.00092221 | 0.00098212 | 10278.91 | 129 | 0 | 0.00093219 | 0.00128442 | -0.00093217 | 0.00100207 | 0.00006990 | 0 | 129 |
| bucket_empirical | 129 | 1.530194 | 1.296998 | 1.512559 | 1.530194 | 1531.87 | 2262.81 | 0.00070735 | 0.00074308 | 8066.76 | 129 | 0 | 0.00068977 | 0.00095959 | 0.00012268 | 0.00100207 | 0.00112474 | 125 | 4 |
| weighted_ladder_history | 129 | 1.156287 | 1.061097 | 1.156287 | 1.156287 | 1170.76 | 2032.61 | 0.00063539 | 0.00067295 | 8458.51 | 129 | 0 | 0.00062651 | 0.00096326 | -0.00012020 | 0.00100207 | 0.00088186 | 125 | 4 |
| selector_managed_production | 129 | 0.871432 | 0.871432 | 0.871432 | 0.871432 | 1450.07 | 2950.15 | 0.00092221 | 0.00098212 | 10278.91 | 129 | 0 | 0.00093219 | 0.00128442 | -0.00093217 | 0.00100207 | 0.00006990 | 0 | 129 |
| residual_surface_production | 129 | 0.693573 | 0.693573 | 0.693573 | 0.693573 | 1149.43 | 2391.05 | 0.00074744 | 0.00081522 | 9763.78 | 129 | 0 | 0.00075752 | 0.00114639 | -0.00072088 | 0.00100207 | 0.00028119 | 129 | 0 |
| residual_surface_challenger | 129 | 0.693573 | 0.693573 | 0.693573 | 0.693573 | 1149.43 | 2391.05 | 0.00074744 | 0.00081522 | 9763.78 | 129 | 0 | 0.00075752 | 0.00114639 | -0.00072088 | 0.00100207 | 0.00028119 | 129 | 0 |
| allocation_exposure_router | 129 | 0.667545 | 0.667545 | 0.667545 | 0.667545 | 1117.41 | 2278.04 | 0.00071211 | 0.00077020 | 9455.76 | 129 | 0 | 0.00071460 | 0.00108808 | -0.00067796 | 0.00100207 | 0.00032411 | 129 | 0 |
| weighted_ladder_history_v2 | 129 | 1.350107 | 1.195567 | 1.343526 | 1.350107 | 1341.65 | 2164.05 | 0.00067648 | 0.00071053 | 8282.57 | 129 | 0 | 0.00066274 | 0.00095994 | 0.00001064 | 0.00100207 | 0.00101270 | 125 | 4 |
| weighted_ladder_history_v3 | 129 | 0.945786 | 0.907128 | 0.945786 | 0.945786 | 1015.01 | 1952.61 | 0.00061038 | 0.00065014 | 8864.29 | 129 | 0 | 0.00060759 | 0.00098905 | -0.00027893 | 0.00100207 | 0.00072313 | 125 | 4 |
| allocation_b_curve_expert | 129 | 0.667545 | 0.667545 | 0.667545 | 0.667545 | 1117.41 | 2278.04 | 0.00071211 | 0.00077020 | 9455.76 | 129 | 0 | 0.00071460 | 0.00108808 | -0.00067796 | 0.00100207 | 0.00032411 | 129 | 0 |
### high_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 34 | 0.939116 | 0.939116 | 0.939116 | 0.939116 | 3929.57 | 6874.76 | 0.00098429 | 0.00102174 | 25108.24 | 34 | 0 | 0.00102174 | 0.00161152 | -0.00102174 | 0.00106209 | 0.00004035 | 0 | 34 |
| bucket_empirical | 34 | 2.235742 | 1.950832 | 2.210935 | 2.235742 | 7060.77 | 10243.68 | 0.00146664 | 0.00128810 | 44344.62 | 34 | 0 | 0.00128810 | 0.00180183 | 0.00077229 | 0.00106209 | 0.00183439 | 33 | 1 |
| weighted_ladder_history | 34 | 1.214737 | 1.214737 | 1.214737 | 1.214737 | 3408.65 | 5574.18 | 0.00079808 | 0.00086405 | 18588.87 | 34 | 0 | 0.00086405 | 0.00137452 | 0.00009235 | 0.00106209 | 0.00115445 | 33 | 1 |
| selector_managed_production | 34 | 0.939116 | 0.939116 | 0.939116 | 0.939116 | 3929.57 | 6874.76 | 0.00098429 | 0.00102174 | 25108.24 | 34 | 0 | 0.00102174 | 0.00161152 | -0.00102174 | 0.00106209 | 0.00004035 | 0 | 34 |
| residual_surface_production | 34 | 0.832481 | 0.832481 | 0.832481 | 0.832481 | 3611.66 | 6470.61 | 0.00092643 | 0.00096280 | 25010.35 | 34 | 0 | 0.00096280 | 0.00158464 | -0.00096280 | 0.00106209 | 0.00009929 | 34 | 0 |
| residual_surface_challenger | 34 | 0.832481 | 0.832481 | 0.832481 | 0.832481 | 3611.66 | 6470.61 | 0.00092643 | 0.00096280 | 25010.35 | 34 | 0 | 0.00096280 | 0.00158464 | -0.00096280 | 0.00106209 | 0.00009929 | 33 | 1 |
| allocation_exposure_router | 34 | 0.801651 | 0.801651 | 0.801651 | 0.801651 | 3353.35 | 5752.68 | 0.00082364 | 0.00091167 | 22298.93 | 34 | 0 | 0.00091167 | 0.00150204 | -0.00091167 | 0.00106209 | 0.00015043 | 34 | 0 |
| weighted_ladder_history_v2 | 34 | 1.593493 | 1.579084 | 1.593493 | 1.593493 | 4555.15 | 6885.74 | 0.00098587 | 0.00103037 | 21494.06 | 34 | 0 | 0.00103037 | 0.00143879 | 0.00032095 | 0.00106209 | 0.00138305 | 33 | 1 |
| weighted_ladder_history_v3 | 34 | 0.827652 | 0.827652 | 0.827652 | 0.827652 | 2437.94 | 4463.99 | 0.00063913 | 0.00071298 | 19670.89 | 34 | 0 | 0.00071298 | 0.00136255 | -0.00016306 | 0.00106209 | 0.00089903 | 33 | 1 |
| allocation_b_curve_expert | 34 | 0.801651 | 0.801651 | 0.801651 | 0.801651 | 3353.35 | 5752.68 | 0.00082364 | 0.00091167 | 22298.93 | 34 | 0 | 0.00091167 | 0.00150204 | -0.00091167 | 0.00106209 | 0.00015043 | 34 | 0 |
### high_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 268 | 0.883801 | 0.883801 | 0.883801 | 0.883801 | 6260.04 | 12492.41 | 0.00042326 | 0.00073586 | 51719.49 | 268 | 0 | 0.00058384 | 0.00101271 | -0.00058363 | 0.00062406 | 0.00004043 | 0 | 268 |
| bucket_empirical | 268 | 2.766906 | 1.820217 | 2.479794 | 2.883489 | 13990.03 | 19377.16 | 0.00065653 | 0.00088356 | 80543.91 | 268 | 0 | 0.00078105 | 0.00124506 | 0.00043597 | 0.00062406 | 0.00106003 | 264 | 4 |
| weighted_ladder_history | 268 | 1.843126 | 1.442067 | 1.766876 | 1.955066 | 9126.48 | 13373.43 | 0.00045311 | 0.00071233 | 61795.70 | 268 | 0 | 0.00058206 | 0.00101068 | 0.00016297 | 0.00062406 | 0.00078703 | 264 | 4 |
| selector_managed_production | 268 | 0.883801 | 0.883801 | 0.883801 | 0.883801 | 6260.04 | 12492.41 | 0.00042326 | 0.00073586 | 51719.49 | 268 | 0 | 0.00058384 | 0.00101271 | -0.00058363 | 0.00062406 | 0.00004043 | 0 | 268 |
| residual_surface_production | 268 | 0.722291 | 0.686256 | 0.704913 | 0.722291 | 4727.39 | 9940.20 | 0.00033679 | 0.00064717 | 48376.35 | 268 | 0 | 0.00048839 | 0.00096346 | -0.00048076 | 0.00062406 | 0.00014330 | 268 | 0 |
| residual_surface_challenger | 268 | 0.722291 | 0.686256 | 0.704913 | 0.722291 | 4727.39 | 9940.20 | 0.00033679 | 0.00064717 | 48376.35 | 268 | 0 | 0.00048839 | 0.00096346 | -0.00048076 | 0.00062406 | 0.00014330 | 264 | 4 |
| allocation_exposure_router | 268 | 0.719887 | 0.683852 | 0.702509 | 0.719887 | 4716.76 | 9850.72 | 0.00033376 | 0.00060098 | 47488.12 | 268 | 0 | 0.00047701 | 0.00091673 | -0.00046938 | 0.00062406 | 0.00015468 | 268 | 0 |
| weighted_ladder_history_v2 | 268 | 2.213031 | 1.618523 | 2.070412 | 2.324971 | 10968.97 | 15669.65 | 0.00053091 | 0.00079273 | 68137.48 | 268 | 0 | 0.00067019 | 0.00109514 | 0.00028418 | 0.00062406 | 0.00090824 | 264 | 4 |
| weighted_ladder_history_v3 | 268 | 1.425651 | 1.209330 | 1.382071 | 1.505978 | 7220.41 | 10979.53 | 0.00037200 | 0.00063204 | 54803.76 | 268 | 0 | 0.00049537 | 0.00094521 | 0.00001721 | 0.00062406 | 0.00064127 | 264 | 4 |
| allocation_b_curve_expert | 268 | 0.719887 | 0.683852 | 0.702509 | 0.719887 | 4716.76 | 9850.72 | 0.00033376 | 0.00060098 | 47488.12 | 268 | 0 | 0.00047701 | 0.00091673 | -0.00046938 | 0.00062406 | 0.00015468 | 268 | 0 |
### high_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 33 | 0.823824 | 0.823824 | 0.823824 | 0.823824 | 11652.11 | 22820.44 | 0.00032553 | 0.00055028 | 73158.88 | 33 | 0 | 0.00055028 | 0.00119313 | -0.00055001 | 0.00059091 | 0.00004090 | 0 | 33 |
| bucket_empirical | 33 | 4.706796 | 2.729609 | 3.630968 | 4.750398 | 46598.62 | 57385.18 | 0.00081858 | 0.00102368 | 186847.86 | 33 | 0 | 0.00102368 | 0.00147994 | 0.00069922 | 0.00059091 | 0.00129013 | 32 | 1 |
| weighted_ladder_history | 33 | 1.928140 | 1.524028 | 1.893924 | 1.928140 | 14419.90 | 22153.58 | 0.00031601 | 0.00054673 | 70241.78 | 33 | 0 | 0.00054673 | 0.00108120 | -0.00000180 | 0.00059091 | 0.00058911 | 32 | 1 |
| selector_managed_production | 33 | 0.823824 | 0.823824 | 0.823824 | 0.823824 | 11652.11 | 22820.44 | 0.00032553 | 0.00055028 | 73158.88 | 33 | 0 | 0.00055028 | 0.00119313 | -0.00055001 | 0.00059091 | 0.00004090 | 0 | 33 |
| residual_surface_production | 33 | 0.747316 | 0.747316 | 0.747316 | 0.747316 | 10511.96 | 21248.13 | 0.00030310 | 0.00052631 | 71798.99 | 33 | 0 | 0.00052631 | 0.00118556 | -0.00052417 | 0.00059091 | 0.00006674 | 33 | 0 |
| residual_surface_challenger | 33 | 0.747316 | 0.747316 | 0.747316 | 0.747316 | 10511.96 | 21248.13 | 0.00030310 | 0.00052631 | 71798.99 | 33 | 0 | 0.00052631 | 0.00118556 | -0.00052417 | 0.00059091 | 0.00006674 | 32 | 1 |
| allocation_exposure_router | 33 | 0.742401 | 0.742401 | 0.742401 | 0.742401 | 10486.90 | 21037.28 | 0.00030009 | 0.00050469 | 71798.99 | 33 | 0 | 0.00050469 | 0.00111112 | -0.00050256 | 0.00059091 | 0.00008835 | 33 | 0 |
| weighted_ladder_history_v2 | 33 | 2.418471 | 1.807626 | 2.294248 | 2.418471 | 19260.06 | 27291.23 | 0.00038930 | 0.00062989 | 81371.18 | 33 | 0 | 0.00062989 | 0.00109936 | 0.00012341 | 0.00059091 | 0.00071432 | 32 | 1 |
| weighted_ladder_history_v3 | 33 | 1.403839 | 1.177578 | 1.403839 | 1.403839 | 9668.83 | 17194.23 | 0.00024527 | 0.00046691 | 62301.92 | 33 | 0 | 0.00046691 | 0.00109157 | -0.00013780 | 0.00059091 | 0.00045310 | 32 | 1 |
| allocation_b_curve_expert | 33 | 0.742401 | 0.742401 | 0.742401 | 0.742401 | 10486.90 | 21037.28 | 0.00030009 | 0.00050469 | 71798.99 | 33 | 0 | 0.00050469 | 0.00111112 | -0.00050256 | 0.00059091 | 0.00008835 | 33 | 0 |
### high_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 184 | 0.927810 | 0.927810 | 0.927810 | 0.927810 | 806.03 | 1534.69 | 0.00139936 | 0.00150605 | 5045.02 | 184 | 0 | 0.00154970 | 0.00221978 | -0.00154970 | 0.00161706 | 0.00006736 | 0 | 184 |
| bucket_empirical | 184 | 1.469382 | 1.345882 | 1.436880 | 1.469382 | 1032.38 | 1336.74 | 0.00121886 | 0.00121858 | 4049.16 | 184 | 0 | 0.00128923 | 0.00182930 | 0.00034419 | 0.00161706 | 0.00196124 | 179 | 5 |
| weighted_ladder_history | 184 | 1.146253 | 1.093298 | 1.134141 | 1.146253 | 808.76 | 1125.68 | 0.00102641 | 0.00107096 | 3817.57 | 184 | 0 | 0.00113225 | 0.00173536 | -0.00000161 | 0.00161706 | 0.00161544 | 179 | 5 |
| selector_managed_production | 184 | 0.927810 | 0.927810 | 0.927810 | 0.927810 | 806.03 | 1534.69 | 0.00139936 | 0.00150605 | 5045.02 | 184 | 0 | 0.00154970 | 0.00221978 | -0.00154970 | 0.00161706 | 0.00006736 | 0 | 184 |
| residual_surface_production | 184 | 0.711973 | 0.711973 | 0.711973 | 0.711973 | 648.84 | 1308.89 | 0.00119347 | 0.00129475 | 4810.86 | 184 | 0 | 0.00133915 | 0.00207113 | -0.00133296 | 0.00161706 | 0.00028410 | 184 | 0 |
| residual_surface_challenger | 184 | 0.711973 | 0.711973 | 0.711973 | 0.711973 | 648.84 | 1308.89 | 0.00119347 | 0.00129475 | 4810.86 | 184 | 0 | 0.00133915 | 0.00207113 | -0.00133296 | 0.00161706 | 0.00028410 | 184 | 0 |
| allocation_exposure_router | 184 | 0.681244 | 0.681244 | 0.681244 | 0.681244 | 619.86 | 1216.46 | 0.00110919 | 0.00121375 | 4544.95 | 184 | 0 | 0.00125770 | 0.00198825 | -0.00123975 | 0.00161706 | 0.00037731 | 184 | 0 |
| weighted_ladder_history_v2 | 184 | 1.367737 | 1.279634 | 1.345272 | 1.367737 | 949.26 | 1251.11 | 0.00114078 | 0.00117557 | 3830.06 | 184 | 0 | 0.00123739 | 0.00177709 | 0.00024701 | 0.00161706 | 0.00186406 | 179 | 5 |
| weighted_ladder_history_v3 | 184 | 0.899288 | 0.872943 | 0.899288 | 0.899288 | 657.35 | 1023.36 | 0.00093312 | 0.00098979 | 4020.44 | 184 | 0 | 0.00104778 | 0.00173537 | -0.00030309 | 0.00161706 | 0.00131396 | 179 | 5 |
| allocation_b_curve_expert | 184 | 0.681244 | 0.681244 | 0.681244 | 0.681244 | 619.86 | 1216.46 | 0.00110919 | 0.00121375 | 4544.95 | 184 | 0 | 0.00125770 | 0.00198825 | -0.00123975 | 0.00161706 | 0.00037731 | 184 | 0 |
### high_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 660 | 0.977841 | 0.977841 | 0.977841 | 0.977841 | 224.86 | 432.92 | 0.00364355 | 0.00811053 | 1672.36 | 660 | 0 | 0.00797266 | 0.01441426 | -0.00797266 | 0.00804083 | 0.00006818 | 0 | 660 |
| bucket_empirical | 660 | 2.907935 | 2.053718 | 2.622555 | 2.908932 | 671.17 | 831.08 | 0.00699455 | 0.00807030 | 3300.82 | 660 | 0 | 0.00814460 | 0.01220915 | 0.00155425 | 0.00804083 | 0.00959508 | 638 | 22 |
| weighted_ladder_history | 660 | 2.009671 | 1.666125 | 1.913139 | 2.009671 | 413.25 | 531.65 | 0.00447444 | 0.00668290 | 1976.67 | 660 | 0 | 0.00672272 | 0.01140601 | -0.00019772 | 0.00804083 | 0.00784311 | 638 | 22 |
| selector_managed_production | 660 | 0.977841 | 0.977841 | 0.977841 | 0.977841 | 224.86 | 432.92 | 0.00364355 | 0.00811053 | 1672.36 | 660 | 0 | 0.00797266 | 0.01441426 | -0.00797266 | 0.00804083 | 0.00006818 | 0 | 660 |
| residual_surface_production | 660 | 0.901785 | 0.901785 | 0.901785 | 0.901785 | 206.45 | 405.35 | 0.00341152 | 0.00788576 | 1622.46 | 660 | 0 | 0.00774848 | 0.01429073 | -0.00774848 | 0.00804083 | 0.00029235 | 660 | 0 |
| residual_surface_challenger | 660 | 0.901785 | 0.901785 | 0.901785 | 0.901785 | 206.45 | 405.35 | 0.00341152 | 0.00788576 | 1622.46 | 660 | 0 | 0.00774848 | 0.01429073 | -0.00774848 | 0.00804083 | 0.00029235 | 660 | 0 |
| allocation_exposure_router | 660 | 0.869364 | 0.869364 | 0.869364 | 0.869364 | 195.68 | 361.15 | 0.00303950 | 0.00726756 | 1398.74 | 660 | 0 | 0.00711744 | 0.01306244 | -0.00707863 | 0.00804083 | 0.00096221 | 660 | 0 |
| weighted_ladder_history_v2 | 660 | 2.379193 | 1.885006 | 2.217348 | 2.379781 | 486.17 | 618.88 | 0.00520859 | 0.00718661 | 2269.84 | 660 | 0 | 0.00726204 | 0.01143808 | 0.00096852 | 0.00804083 | 0.00900936 | 638 | 22 |
| weighted_ladder_history_v3 | 660 | 1.563735 | 1.371016 | 1.525204 | 1.563735 | 328.39 | 433.17 | 0.00364561 | 0.00619201 | 1654.05 | 660 | 0 | 0.00618264 | 0.01156393 | -0.00165552 | 0.00804083 | 0.00638531 | 638 | 22 |
| allocation_b_curve_expert | 660 | 0.869364 | 0.869364 | 0.869364 | 0.869364 | 195.68 | 361.15 | 0.00303950 | 0.00726756 | 1398.74 | 660 | 0 | 0.00711744 | 0.01306244 | -0.00707863 | 0.00804083 | 0.00096221 | 660 | 0 |
### low_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 113 | 0.802023 | 0.802023 | 0.802023 | 0.802023 | 32874.59 | 184769.81 | 0.05728869 | 0.05469571 | 1186481.78 | 113 | 0 | 0.05376189 | 0.12930615 | -0.05371667 | 0.06193489 | 0.00821822 | 0 | 113 |
| bucket_empirical | 113 | 3.466263 | 1.858989 | 2.551169 | 4.761014 | 41111.21 | 212649.14 | 0.06593280 | 0.06065613 | 1226471.73 | 113 | 0 | 0.06170295 | 0.14428185 | -0.02315408 | 0.06193489 | 0.03878081 | 111 | 2 |
| weighted_ladder_history | 113 | 2.380388 | 1.371223 | 1.882929 | 2.599739 | 33601.03 | 183247.97 | 0.05681683 | 0.05316250 | 1226486.63 | 113 | 0 | 0.05278986 | 0.13969829 | -0.03612683 | 0.06193489 | 0.02580806 | 111 | 2 |
| selector_managed_production | 113 | 0.802023 | 0.802023 | 0.802023 | 0.802023 | 32874.59 | 184769.81 | 0.05728869 | 0.05469571 | 1186481.78 | 113 | 0 | 0.05376189 | 0.12930615 | -0.05371667 | 0.06193489 | 0.00821822 | 0 | 113 |
| residual_surface_production | 113 | 0.822690 | 0.814800 | 0.822690 | 0.822690 | 23698.49 | 127781.25 | 0.03961913 | 0.03700756 | 745865.92 | 113 | 0 | 0.03671992 | 0.08047434 | -0.03239123 | 0.06193489 | 0.02954366 | 113 | 0 |
| residual_surface_challenger | 113 | 0.822690 | 0.814800 | 0.822690 | 0.822690 | 23698.49 | 127781.25 | 0.03961913 | 0.03700756 | 745865.92 | 113 | 0 | 0.03671992 | 0.08047434 | -0.03239123 | 0.06193489 | 0.02954366 | 111 | 2 |
| allocation_exposure_router | 113 | 0.961128 | 0.898185 | 0.961128 | 0.961128 | 23151.90 | 125056.50 | 0.03877432 | 0.03567725 | 745814.37 | 113 | 0 | 0.03582212 | 0.08006862 | -0.02916613 | 0.06193489 | 0.03276876 | 113 | 0 |
| weighted_ladder_history_v2 | 113 | 2.662242 | 1.469588 | 2.031324 | 2.994890 | 35042.60 | 188239.94 | 0.05836462 | 0.05439932 | 1232487.36 | 113 | 0 | 0.05431294 | 0.14161791 | -0.03337996 | 0.06193489 | 0.02855493 | 111 | 2 |
| weighted_ladder_history_v3 | 113 | 2.012773 | 1.231600 | 1.677015 | 2.117380 | 31939.00 | 177691.89 | 0.05509415 | 0.05177384 | 1218985.72 | 113 | 0 | 0.05111965 | 0.13742080 | -0.03949530 | 0.06193489 | 0.02243959 | 111 | 2 |
| allocation_b_curve_expert | 113 | 0.961128 | 0.898185 | 0.961128 | 0.961128 | 23151.90 | 125056.50 | 0.03877432 | 0.03567725 | 745814.37 | 113 | 0 | 0.03582212 | 0.08006862 | -0.02916613 | 0.06193489 | 0.03276876 | 113 | 0 |
### low_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 32 | 0.934272 | 0.934272 | 0.934272 | 0.934272 | 109999.88 | 560986.18 | 0.08800762 | 0.08684399 | 2427786.69 | 32 | 0 | 0.08684399 | 0.17537433 | -0.08684399 | 0.09471332 | 0.00786933 | 0 | 32 |
| bucket_empirical | 32 | 3.259347 | 2.107702 | 2.808657 | 3.259347 | 121100.75 | 608093.85 | 0.09539789 | 0.09482860 | 2301709.78 | 32 | 0 | 0.09482860 | 0.18198107 | -0.00036076 | 0.09471332 | 0.09435256 | 31 | 1 |
| weighted_ladder_history | 32 | 1.748737 | 1.522892 | 1.748737 | 1.748737 | 98635.43 | 497299.28 | 0.07801641 | 0.07675703 | 2276818.56 | 32 | 0 | 0.07675703 | 0.17434244 | -0.03403330 | 0.09471332 | 0.06068002 | 31 | 1 |
| selector_managed_production | 32 | 0.934272 | 0.934272 | 0.934272 | 0.934272 | 109999.88 | 560986.18 | 0.08800762 | 0.08684399 | 2427786.69 | 32 | 0 | 0.08684399 | 0.17537433 | -0.08684399 | 0.09471332 | 0.00786933 | 0 | 32 |
| residual_surface_production | 32 | 0.891364 | 0.891364 | 0.891364 | 0.891364 | 106578.93 | 542492.62 | 0.08510635 | 0.08396425 | 2354151.78 | 32 | 0 | 0.08396425 | 0.16943669 | -0.08396425 | 0.09471332 | 0.01074907 | 32 | 0 |
| residual_surface_challenger | 32 | 0.891364 | 0.891364 | 0.891364 | 0.891364 | 106578.93 | 542492.62 | 0.08510635 | 0.08396425 | 2354151.78 | 32 | 0 | 0.08396425 | 0.16943669 | -0.08396425 | 0.09471332 | 0.01074907 | 31 | 1 |
| allocation_exposure_router | 32 | 0.788899 | 0.788899 | 0.788899 | 0.788899 | 97741.44 | 498609.69 | 0.07822199 | 0.07731483 | 2326524.43 | 32 | 0 | 0.07731483 | 0.16650652 | -0.07537159 | 0.09471332 | 0.01934173 | 32 | 0 |
| weighted_ladder_history_v2 | 32 | 2.082872 | 1.718047 | 2.082872 | 2.082872 | 100399.01 | 515499.56 | 0.08087168 | 0.08012270 | 2260322.71 | 32 | 0 | 0.08012270 | 0.17573664 | -0.02420576 | 0.09471332 | 0.07050756 | 31 | 1 |
| weighted_ladder_history_v3 | 32 | 1.371620 | 1.276619 | 1.371620 | 1.371620 | 97359.71 | 479857.31 | 0.07528011 | 0.07363817 | 2312711.08 | 32 | 0 | 0.07363817 | 0.17337056 | -0.04526160 | 0.09471332 | 0.04945172 | 31 | 1 |
| allocation_b_curve_expert | 32 | 0.457723 | 0.457723 | 0.457723 | 0.457723 | 60038.00 | 326987.31 | 0.05129784 | 0.04935863 | 1517205.09 | 32 | 0 | 0.04935863 | 0.09607465 | -0.03394335 | 0.09471332 | 0.06076997 | 32 | 0 |
### low_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 277 | 0.900083 | 0.900083 | 0.900083 | 0.900083 | 134826.58 | 1200867.96 | 0.02730725 | 0.08184454 | 5725249.17 | 277 | 0 | 0.04418669 | 0.08280245 | -0.04417765 | 0.04800422 | 0.00382657 | 0 | 277 |
| bucket_empirical | 277 | 3.390433 | 2.426055 | 3.279479 | 3.390433 | 171272.75 | 2231809.67 | 0.05075044 | 0.08096090 | 11163915.72 | 277 | 0 | 0.05121890 | 0.08181859 | 0.01476738 | 0.04800422 | 0.06277160 | 273 | 4 |
| weighted_ladder_history | 277 | 2.196120 | 2.006672 | 2.196120 | 2.196120 | 136424.13 | 1643755.21 | 0.03737832 | 0.07197556 | 7998658.84 | 277 | 0 | 0.04105946 | 0.07546590 | 0.00059270 | 0.04800422 | 0.04859692 | 273 | 4 |
| selector_managed_production | 277 | 0.900083 | 0.900083 | 0.900083 | 0.900083 | 134826.58 | 1200867.96 | 0.02730725 | 0.08184454 | 5725249.17 | 277 | 0 | 0.04418669 | 0.08280245 | -0.04417765 | 0.04800422 | 0.00382657 | 0 | 277 |
| residual_surface_production | 277 | 0.780937 | 0.780937 | 0.780937 | 0.780937 | 122066.55 | 1102010.61 | 0.02505927 | 0.07553643 | 5408082.62 | 277 | 0 | 0.04022175 | 0.07662437 | -0.04020246 | 0.04800422 | 0.00780176 | 277 | 0 |
| residual_surface_challenger | 277 | 0.780937 | 0.780937 | 0.780937 | 0.780937 | 122066.55 | 1102010.61 | 0.02505927 | 0.07553643 | 5408082.62 | 277 | 0 | 0.04022175 | 0.07662437 | -0.04020246 | 0.04800422 | 0.00780176 | 273 | 4 |
| allocation_exposure_router | 277 | 0.741575 | 0.741575 | 0.741575 | 0.741575 | 112669.08 | 992449.62 | 0.02256790 | 0.06727257 | 4635188.86 | 277 | 0 | 0.03619235 | 0.07109521 | -0.03090630 | 0.04800422 | 0.01709792 | 277 | 0 |
| weighted_ladder_history_v2 | 277 | 2.580266 | 2.193837 | 2.578127 | 2.580266 | 146768.67 | 1832663.97 | 0.04167403 | 0.07425201 | 9030578.44 | 277 | 0 | 0.04421315 | 0.07694875 | 0.00737269 | 0.04800422 | 0.05537691 | 273 | 4 |
| weighted_ladder_history_v3 | 277 | 1.730744 | 1.690801 | 1.730744 | 1.730744 | 124686.91 | 1425607.07 | 0.03241772 | 0.06993198 | 6865537.03 | 277 | 0 | 0.03780099 | 0.07456867 | -0.00785299 | 0.04800422 | 0.04015123 | 273 | 4 |
| allocation_b_curve_expert | 277 | 0.595228 | 0.536215 | 0.579970 | 0.595228 | 70085.76 | 736685.94 | 0.01675194 | 0.02957458 | 4185224.54 | 277 | 0 | 0.02189843 | 0.04104626 | -0.00492366 | 0.04800422 | 0.04308056 | 277 | 0 |
### low_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 32 | 0.908577 | 0.908577 | 0.908577 | 0.908577 | 657147.89 | 5725008.18 | 0.03831288 | 0.07897679 | 25582438.66 | 32 | 0 | 0.07897679 | 0.17261300 | -0.07883025 | 0.08669958 | 0.00786933 | 0 | 32 |
| bucket_empirical | 32 | 5.243192 | 2.381334 | 3.598403 | 5.614909 | 863036.86 | 10375637.58 | 0.06943581 | 0.09373256 | 43692956.88 | 32 | 0 | 0.09373256 | 0.18330084 | 0.00094272 | 0.08669958 | 0.08764230 | 31 | 1 |
| weighted_ladder_history | 32 | 3.055176 | 1.933364 | 2.679526 | 3.070998 | 662835.01 | 6812819.80 | 0.04559273 | 0.07576953 | 23300681.90 | 32 | 0 | 0.07576953 | 0.17484916 | -0.03263730 | 0.08669958 | 0.05406228 | 31 | 1 |
| selector_managed_production | 32 | 0.908577 | 0.908577 | 0.908577 | 0.908577 | 657147.89 | 5725008.18 | 0.03831288 | 0.07897679 | 25582438.66 | 32 | 0 | 0.07897679 | 0.17261300 | -0.07883025 | 0.08669958 | 0.00786933 | 0 | 32 |
| residual_surface_production | 32 | 0.889378 | 0.889378 | 0.889378 | 0.889378 | 643086.67 | 5634630.81 | 0.03770806 | 0.07738059 | 25160661.31 | 32 | 0 | 0.07738059 | 0.16778366 | -0.07720600 | 0.08669958 | 0.00949358 | 32 | 0 |
| residual_surface_challenger | 32 | 0.889378 | 0.889378 | 0.889378 | 0.889378 | 643086.67 | 5634630.81 | 0.03770806 | 0.07738059 | 25160661.31 | 32 | 0 | 0.07738059 | 0.16778366 | -0.07720600 | 0.08669958 | 0.00949358 | 31 | 1 |
| allocation_exposure_router | 32 | 0.787839 | 0.787839 | 0.787839 | 0.787839 | 605998.28 | 5185424.07 | 0.03470188 | 0.07107609 | 22942372.13 | 32 | 0 | 0.07107609 | 0.16499913 | -0.06913784 | 0.08669958 | 0.01756174 | 32 | 0 |
| weighted_ladder_history_v2 | 32 | 3.490278 | 2.110222 | 2.996441 | 3.598443 | 693977.62 | 7487757.03 | 0.05010955 | 0.07871935 | 27786663.99 | 32 | 0 | 0.07871935 | 0.17634201 | -0.02394864 | 0.08669958 | 0.06275094 | 31 | 1 |
| weighted_ladder_history_v3 | 32 | 2.448418 | 1.732674 | 2.235526 | 2.448418 | 628042.78 | 6079134.81 | 0.04068277 | 0.07239855 | 20444013.58 | 32 | 0 | 0.07239855 | 0.17357053 | -0.04251893 | 0.08669958 | 0.04418065 | 31 | 1 |
| allocation_b_curve_expert | 32 | 0.639589 | 0.639589 | 0.639589 | 0.639589 | 332723.99 | 3106418.99 | 0.02078877 | 0.04641056 | 14120122.40 | 32 | 0 | 0.04641056 | 0.10524539 | -0.04186693 | 0.08669958 | 0.04483265 | 32 | 0 |
### low_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 171 | 0.841678 | 0.841678 | 0.841678 | 0.841678 | 8547.31 | 54708.17 | 0.05138389 | 0.05374160 | 329074.62 | 171 | 0 | 0.05385260 | 0.12789634 | -0.05385260 | 0.06377209 | 0.00991949 | 0 | 171 |
| bucket_empirical | 171 | 2.608134 | 1.627335 | 2.148150 | 2.736798 | 10239.90 | 61121.18 | 0.05740723 | 0.05912044 | 350741.05 | 171 | 0 | 0.06066792 | 0.14844028 | -0.02002810 | 0.06377209 | 0.04374399 | 166 | 5 |
| weighted_ladder_history | 171 | 1.369366 | 1.143817 | 1.348706 | 1.369366 | 8243.72 | 50728.08 | 0.04764565 | 0.04950454 | 342076.01 | 171 | 0 | 0.05072316 | 0.14255765 | -0.03556267 | 0.06377209 | 0.02820942 | 166 | 5 |
| selector_managed_production | 171 | 0.841678 | 0.841678 | 0.841678 | 0.841678 | 8547.31 | 54708.17 | 0.05138389 | 0.05374160 | 329074.62 | 171 | 0 | 0.05385260 | 0.12789634 | -0.05385260 | 0.06377209 | 0.00991949 | 0 | 171 |
| residual_surface_production | 171 | 0.635852 | 0.635852 | 0.635852 | 0.635852 | 3860.96 | 28522.11 | 0.02678900 | 0.02833941 | 138145.71 | 171 | 0 | 0.02540383 | 0.04679934 | -0.02019707 | 0.06377209 | 0.04357501 | 171 | 0 |
| residual_surface_challenger | 171 | 0.635852 | 0.635852 | 0.635852 | 0.635852 | 3860.96 | 28522.11 | 0.02678900 | 0.02833941 | 138145.71 | 171 | 0 | 0.02540383 | 0.04679934 | -0.02019707 | 0.06377209 | 0.04357501 | 171 | 0 |
| allocation_exposure_router | 171 | 0.741692 | 0.736027 | 0.741692 | 0.741692 | 3451.39 | 27071.35 | 0.02542639 | 0.02681385 | 133815.07 | 171 | 0 | 0.02401075 | 0.04579065 | -0.01661768 | 0.06377209 | 0.04715441 | 171 | 0 |
| weighted_ladder_history_v2 | 171 | 1.579269 | 1.247461 | 1.520357 | 1.579269 | 8589.18 | 51991.27 | 0.04883209 | 0.05054654 | 343845.90 | 171 | 0 | 0.05205205 | 0.14518031 | -0.03274743 | 0.06377209 | 0.03102465 | 166 | 5 |
| weighted_ladder_history_v3 | 171 | 1.111991 | 0.999039 | 1.110061 | 1.111991 | 7816.04 | 49285.37 | 0.04629060 | 0.04828282 | 339781.68 | 171 | 0 | 0.04917241 | 0.13941859 | -0.03903566 | 0.06377209 | 0.02473643 | 166 | 5 |
| allocation_b_curve_expert | 171 | 0.741692 | 0.736027 | 0.741692 | 0.741692 | 3451.39 | 27071.35 | 0.02542639 | 0.02681385 | 133815.07 | 171 | 0 | 0.02401075 | 0.04579065 | -0.01661768 | 0.06377209 | 0.04715441 | 171 | 0 |
### low_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 610 | 0.935527 | 0.935527 | 0.935527 | 0.935527 | 1521.82 | 9852.45 | 0.08543378 | 0.11038429 | 59351.54 | 610 | 0 | 0.11456595 | 0.19715605 | -0.11456595 | 0.12407020 | 0.00950426 | 0 | 610 |
| bucket_empirical | 610 | 1.742045 | 1.488766 | 1.666857 | 1.757405 | 2340.96 | 11292.80 | 0.09792356 | 0.10357638 | 64143.17 | 610 | 0 | 0.10539614 | 0.18552039 | -0.02557584 | 0.12407020 | 0.09849437 | 608 | 2 |
| weighted_ladder_history | 610 | 0.887232 | 0.853315 | 0.883120 | 0.887232 | 1506.72 | 8543.23 | 0.07408113 | 0.08599754 | 55178.52 | 610 | 0 | 0.08885840 | 0.18283493 | -0.05960669 | 0.12407020 | 0.06446351 | 608 | 2 |
| selector_managed_production | 610 | 0.935527 | 0.935527 | 0.935527 | 0.935527 | 1521.82 | 9852.45 | 0.08543378 | 0.11038429 | 59351.54 | 610 | 0 | 0.11456595 | 0.19715605 | -0.11456595 | 0.12407020 | 0.00950426 | 0 | 610 |
| residual_surface_production | 610 | 0.742575 | 0.742575 | 0.742575 | 0.742575 | 755.47 | 5943.14 | 0.05153487 | 0.08189653 | 30899.87 | 610 | 0 | 0.08349105 | 0.14868278 | -0.08271757 | 0.12407020 | 0.04135264 | 610 | 0 |
| residual_surface_challenger | 610 | 0.742575 | 0.742575 | 0.742575 | 0.742575 | 755.47 | 5943.14 | 0.05153487 | 0.08189653 | 30899.87 | 610 | 0 | 0.08349105 | 0.14868278 | -0.08271757 | 0.12407020 | 0.04135264 | 608 | 2 |
| allocation_exposure_router | 610 | 0.680630 | 0.680373 | 0.680630 | 0.680630 | 686.21 | 5553.78 | 0.04815862 | 0.07512129 | 29628.58 | 610 | 0 | 0.07660023 | 0.14523197 | -0.07100807 | 0.12407020 | 0.05306213 | 610 | 0 |
| weighted_ladder_history_v2 | 610 | 1.031590 | 0.980170 | 1.022232 | 1.031590 | 1614.28 | 8915.92 | 0.07731281 | 0.08793833 | 55915.91 | 610 | 0 | 0.09068929 | 0.18226704 | -0.05107308 | 0.12407020 | 0.07299712 | 608 | 2 |
| weighted_ladder_history_v3 | 610 | 0.725396 | 0.710439 | 0.725385 | 0.725396 | 1378.21 | 8122.45 | 0.07043245 | 0.08473860 | 55055.49 | 610 | 0 | 0.08779845 | 0.18417458 | -0.07015781 | 0.12407020 | 0.05391239 | 608 | 2 |
| allocation_b_curve_expert | 610 | 0.680630 | 0.680373 | 0.680630 | 0.680630 | 686.21 | 5553.78 | 0.04815862 | 0.07512129 | 29628.58 | 610 | 0 | 0.07660023 | 0.14523197 | -0.07100807 | 0.12407020 | 0.05306213 | 610 | 0 |
### mid_demand:large_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 98 | 0.810864 | 0.810864 | 0.810864 | 0.810864 | 5343.68 | 12264.56 | 0.00376854 | 0.00382350 | 54398.64 | 98 | 0 | 0.00372792 | 0.00609860 | -0.00372375 | 0.00413339 | 0.00040965 | 0 | 98 |
| bucket_empirical | 98 | 1.474692 | 1.264769 | 1.417831 | 1.474692 | 3928.10 | 11594.50 | 0.00356265 | 0.00358933 | 47058.26 | 98 | 0 | 0.00341465 | 0.00541855 | 0.00014201 | 0.00413339 | 0.00427540 | 94 | 4 |
| weighted_ladder_history | 98 | 0.978619 | 0.858687 | 0.962957 | 0.978619 | 3541.21 | 9960.55 | 0.00306058 | 0.00305670 | 46911.99 | 98 | 0 | 0.00290831 | 0.00532362 | -0.00085916 | 0.00413339 | 0.00327424 | 94 | 4 |
| selector_managed_production | 98 | 0.810864 | 0.810864 | 0.810864 | 0.810864 | 5343.68 | 12264.56 | 0.00376854 | 0.00382350 | 54398.64 | 98 | 0 | 0.00372792 | 0.00609860 | -0.00372375 | 0.00413339 | 0.00040965 | 0 | 98 |
| residual_surface_production | 98 | 0.665387 | 0.661263 | 0.665387 | 0.665387 | 3948.51 | 10310.11 | 0.00316799 | 0.00324260 | 52461.86 | 98 | 0 | 0.00309651 | 0.00576403 | -0.00276694 | 0.00413339 | 0.00136645 | 98 | 0 |
| residual_surface_challenger | 98 | 0.665387 | 0.661263 | 0.665387 | 0.665387 | 3948.51 | 10310.11 | 0.00316799 | 0.00324260 | 52461.86 | 98 | 0 | 0.00309651 | 0.00576403 | -0.00276694 | 0.00413339 | 0.00136645 | 94 | 4 |
| allocation_exposure_router | 98 | 0.628174 | 0.624049 | 0.628174 | 0.628174 | 3833.21 | 9994.65 | 0.00307106 | 0.00316411 | 51091.82 | 98 | 0 | 0.00299837 | 0.00565098 | -0.00258887 | 0.00413339 | 0.00154452 | 98 | 0 |
| weighted_ladder_history_v2 | 98 | 1.187320 | 1.026192 | 1.153764 | 1.187320 | 3665.84 | 10749.98 | 0.00330315 | 0.00332399 | 46893.41 | 98 | 0 | 0.00315696 | 0.00535773 | -0.00039200 | 0.00413339 | 0.00374139 | 94 | 4 |
| weighted_ladder_history_v3 | 98 | 0.755164 | 0.686726 | 0.755164 | 0.755164 | 3425.18 | 9175.29 | 0.00281930 | 0.00278833 | 47962.21 | 98 | 0 | 0.00266660 | 0.00534325 | -0.00142607 | 0.00413339 | 0.00270732 | 94 | 4 |
| allocation_b_curve_expert | 98 | 0.628174 | 0.624049 | 0.628174 | 0.628174 | 3833.21 | 9994.65 | 0.00307106 | 0.00316411 | 51091.82 | 98 | 0 | 0.00299837 | 0.00565098 | -0.00258887 | 0.00413339 | 0.00154452 | 98 | 0 |
### mid_demand:large_application:B:b_head

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 30 | 0.944330 | 0.944330 | 0.944330 | 0.944330 | 11709.96 | 41742.37 | 0.00667231 | 0.00650163 | 152501.01 | 30 | 0 | 0.00650163 | 0.00936873 | -0.00650163 | 0.00675389 | 0.00025226 | 0 | 30 |
| bucket_empirical | 30 | 2.052584 | 1.971823 | 2.052584 | 2.052584 | 11458.22 | 40563.16 | 0.00648382 | 0.00666834 | 85325.78 | 30 | 0 | 0.00666834 | 0.00742607 | 0.00289047 | 0.00675389 | 0.00964435 | 29 | 1 |
| weighted_ladder_history | 30 | 1.310860 | 1.310860 | 1.310860 | 1.310860 | 8298.79 | 31414.30 | 0.00502142 | 0.00537826 | 102553.04 | 30 | 0 | 0.00537826 | 0.00737356 | -0.00049847 | 0.00675389 | 0.00625542 | 29 | 1 |
| selector_managed_production | 30 | 0.944330 | 0.944330 | 0.944330 | 0.944330 | 11709.96 | 41742.37 | 0.00667231 | 0.00650163 | 152501.01 | 30 | 0 | 0.00650163 | 0.00936873 | -0.00650163 | 0.00675389 | 0.00025226 | 0 | 30 |
| residual_surface_production | 30 | 0.889700 | 0.889700 | 0.889700 | 0.889700 | 11345.83 | 40600.52 | 0.00648979 | 0.00631391 | 152241.83 | 30 | 0 | 0.00631391 | 0.00924881 | -0.00631391 | 0.00675389 | 0.00043998 | 30 | 0 |
| residual_surface_challenger | 30 | 0.889700 | 0.889700 | 0.889700 | 0.889700 | 11345.83 | 40600.52 | 0.00648979 | 0.00631391 | 152241.83 | 30 | 0 | 0.00631391 | 0.00924881 | -0.00631391 | 0.00675389 | 0.00043998 | 26 | 4 |
| allocation_exposure_router | 30 | 0.841297 | 0.841297 | 0.841297 | 0.841297 | 10654.94 | 36891.09 | 0.00589686 | 0.00570675 | 143115.60 | 30 | 0 | 0.00570675 | 0.00818552 | -0.00570675 | 0.00675389 | 0.00104714 | 30 | 0 |
| weighted_ladder_history_v2 | 30 | 1.575493 | 1.575493 | 1.575493 | 1.575493 | 9494.03 | 33152.27 | 0.00529923 | 0.00576082 | 94744.85 | 30 | 0 | 0.00576082 | 0.00737459 | 0.00065900 | 0.00675389 | 0.00741289 | 29 | 1 |
| weighted_ladder_history_v3 | 30 | 1.017197 | 1.017197 | 1.017197 | 1.017197 | 7049.27 | 30297.61 | 0.00484292 | 0.00502972 | 112109.79 | 30 | 0 | 0.00502972 | 0.00756002 | -0.00179634 | 0.00675389 | 0.00495755 | 29 | 1 |
| allocation_b_curve_expert | 30 | 0.407828 | 0.407828 | 0.407828 | 0.407828 | 6080.96 | 27754.79 | 0.00443647 | 0.00418725 | 144957.37 | 30 | 0 | 0.00418725 | 0.00796394 | -0.00371411 | 0.00675389 | 0.00303977 | 30 | 0 |
### mid_demand:large_application:B:b_mid

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 265 | 0.873022 | 0.873022 | 0.873022 | 0.873022 | 33630.14 | 601360.93 | 0.00995647 | 0.01452494 | 5349755.59 | 265 | 0 | 0.01509444 | 0.10657415 | -0.01509415 | 0.01532407 | 0.00022993 | 0 | 265 |
| bucket_empirical | 265 | 8.405324 | 3.496299 | 5.741680 | 11.678783 | 280327.06 | 1312275.80 | 0.02172679 | 0.02008571 | 8661873.00 | 265 | 0 | 0.02451762 | 0.10681129 | -0.00051906 | 0.01532407 | 0.01480501 | 255 | 10 |
| weighted_ladder_history | 265 | 7.069997 | 3.164193 | 5.045753 | 9.713123 | 202859.94 | 1128523.71 | 0.01868448 | 0.01825801 | 7663796.17 | 265 | 0 | 0.02202995 | 0.10671631 | -0.00330611 | 0.01532407 | 0.01201796 | 255 | 10 |
| selector_managed_production | 265 | 0.873022 | 0.873022 | 0.873022 | 0.873022 | 33630.14 | 601360.93 | 0.00995647 | 0.01452494 | 5349755.59 | 265 | 0 | 0.01509444 | 0.10657415 | -0.01509415 | 0.01532407 | 0.00022993 | 0 | 265 |
| residual_surface_production | 265 | 0.713489 | 0.713489 | 0.713489 | 0.713489 | 30201.77 | 591104.07 | 0.00978666 | 0.01421362 | 5336631.88 | 265 | 0 | 0.01475544 | 0.10650674 | -0.01473865 | 0.01532407 | 0.00058543 | 265 | 0 |
| residual_surface_challenger | 265 | 0.713489 | 0.713489 | 0.713489 | 0.713489 | 30201.77 | 591104.07 | 0.00978666 | 0.01421362 | 5336631.88 | 265 | 0 | 0.01475544 | 0.10650674 | -0.01473865 | 0.01532407 | 0.00058543 | 247 | 18 |
| allocation_exposure_router | 265 | 0.660783 | 0.660783 | 0.660783 | 0.660783 | 28649.33 | 582618.67 | 0.00964617 | 0.01315346 | 5317678.45 | 265 | 0 | 0.01415314 | 0.10643593 | -0.01413083 | 0.01532407 | 0.00119325 | 265 | 0 |
| weighted_ladder_history_v2 | 265 | 7.664143 | 3.321014 | 5.382900 | 10.958038 | 236734.22 | 1230086.04 | 0.02036601 | 0.01925638 | 8103920.77 | 265 | 0 | 0.02355653 | 0.10688751 | -0.00152803 | 0.01532407 | 0.01379604 | 255 | 10 |
| weighted_ladder_history_v3 | 265 | 6.245542 | 2.942217 | 4.488794 | 8.122654 | 161142.19 | 1001726.21 | 0.01658515 | 0.01704307 | 7113640.43 | 265 | 0 | 0.02014022 | 0.10655677 | -0.00552166 | 0.01532407 | 0.00980241 | 255 | 10 |
| allocation_b_curve_expert | 265 | 0.912238 | 0.772191 | 0.888610 | 0.912238 | 42223.86 | 597622.79 | 0.00989458 | 0.01271464 | 5492699.56 | 265 | 0 | 0.01368921 | 0.10617197 | -0.01202791 | 0.01532407 | 0.00329617 | 265 | 0 |
### mid_demand:large_application:B:b_top

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 29 | 0.855519 | 0.855519 | 0.855519 | 0.855519 | 83356.25 | 289888.06 | 0.00168082 | 0.00526865 | 961251.34 | 29 | 0 | 0.00526865 | 0.00849316 | -0.00526581 | 0.00552079 | 0.00025498 | 0 | 29 |
| bucket_empirical | 29 | 5.434386 | 2.668043 | 4.020335 | 6.729232 | 518865.17 | 1294621.20 | 0.00750645 | 0.00650669 | 6981420.75 | 29 | 0 | 0.00650669 | 0.00741301 | 0.00260647 | 0.00552079 | 0.00812725 | 28 | 1 |
| weighted_ladder_history | 29 | 3.316364 | 2.157165 | 2.815480 | 3.792567 | 247035.34 | 632717.21 | 0.00366861 | 0.00491941 | 3163136.19 | 29 | 0 | 0.00491941 | 0.00687152 | -0.00060225 | 0.00552079 | 0.00491854 | 28 | 1 |
| selector_managed_production | 29 | 0.855519 | 0.855519 | 0.855519 | 0.855519 | 83356.25 | 289888.06 | 0.00168082 | 0.00526865 | 961251.34 | 29 | 0 | 0.00526865 | 0.00849316 | -0.00526581 | 0.00552079 | 0.00025498 | 0 | 29 |
| residual_surface_production | 29 | 0.829417 | 0.829417 | 0.829417 | 0.829417 | 81224.02 | 283940.01 | 0.00164634 | 0.00518988 | 945306.43 | 29 | 0 | 0.00518988 | 0.00844314 | -0.00518265 | 0.00552079 | 0.00033814 | 29 | 0 |
| residual_surface_challenger | 29 | 0.829417 | 0.829417 | 0.829417 | 0.829417 | 81224.02 | 283940.01 | 0.00164634 | 0.00518988 | 945306.43 | 29 | 0 | 0.00518988 | 0.00844314 | -0.00518265 | 0.00552079 | 0.00033814 | 25 | 4 |
| allocation_exposure_router | 29 | 0.786463 | 0.786463 | 0.786463 | 0.786463 | 78238.09 | 267214.53 | 0.00154936 | 0.00464424 | 945306.43 | 29 | 0 | 0.00464424 | 0.00747741 | -0.00463700 | 0.00552079 | 0.00088378 | 29 | 0 |
| weighted_ladder_history_v2 | 29 | 3.762948 | 2.340051 | 3.129858 | 4.412346 | 303372.34 | 764201.95 | 0.00443098 | 0.00510328 | 4002157.09 | 29 | 0 | 0.00510328 | 0.00682180 | 0.00031078 | 0.00552079 | 0.00583156 | 28 | 1 |
| weighted_ladder_history_v3 | 29 | 2.780738 | 1.876486 | 2.421053 | 3.040449 | 186402.20 | 488732.57 | 0.00283376 | 0.00467255 | 2305444.14 | 29 | 0 | 0.00467255 | 0.00706280 | -0.00161675 | 0.00552079 | 0.00390404 | 28 | 1 |
| allocation_b_curve_expert | 29 | 1.247230 | 0.908252 | 1.080665 | 1.247230 | 41558.94 | 210973.04 | 0.00122326 | 0.00433477 | 792604.92 | 29 | 0 | 0.00433477 | 0.00778359 | -0.00361958 | 0.00552079 | 0.00190121 | 29 | 0 |
### mid_demand:medium_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 184 | 0.889098 | 0.889098 | 0.889098 | 0.889098 | 1476.45 | 5371.81 | 0.00518063 | 0.00521152 | 20792.23 | 184 | 0 | 0.00525415 | 0.00744574 | -0.00525415 | 0.00562103 | 0.00036688 | 0 | 184 |
| bucket_empirical | 184 | 1.082920 | 1.057397 | 1.082920 | 1.082920 | 1099.85 | 4378.74 | 0.00422289 | 0.00389946 | 15833.09 | 184 | 0 | 0.00410701 | 0.00580763 | 0.00041587 | 0.00562103 | 0.00603689 | 175 | 9 |
| weighted_ladder_history | 184 | 0.808689 | 0.805098 | 0.808689 | 0.808689 | 891.96 | 3768.05 | 0.00363395 | 0.00327714 | 16316.83 | 184 | 0 | 0.00351908 | 0.00577993 | -0.00061559 | 0.00562103 | 0.00500544 | 175 | 9 |
| selector_managed_production | 184 | 0.889098 | 0.889098 | 0.889098 | 0.889098 | 1476.45 | 5371.81 | 0.00518063 | 0.00521152 | 20792.23 | 184 | 0 | 0.00525415 | 0.00744574 | -0.00525415 | 0.00562103 | 0.00036688 | 0 | 184 |
| residual_surface_production | 184 | 0.712949 | 0.712949 | 0.712949 | 0.712949 | 1168.80 | 4647.11 | 0.00448172 | 0.00436155 | 20133.96 | 184 | 0 | 0.00451199 | 0.00697285 | -0.00424606 | 0.00562103 | 0.00137497 | 184 | 0 |
| residual_surface_challenger | 184 | 0.712949 | 0.712949 | 0.712949 | 0.712949 | 1168.80 | 4647.11 | 0.00448172 | 0.00436155 | 20133.96 | 184 | 0 | 0.00451199 | 0.00697285 | -0.00424606 | 0.00562103 | 0.00137497 | 175 | 9 |
| allocation_exposure_router | 184 | 0.624197 | 0.624197 | 0.624197 | 0.624197 | 773.53 | 3434.46 | 0.00331222 | 0.00297994 | 16835.37 | 184 | 0 | 0.00320970 | 0.00582529 | -0.00150101 | 0.00562103 | 0.00412002 | 184 | 0 |
| weighted_ladder_history_v2 | 184 | 0.991563 | 0.975320 | 0.991563 | 0.991563 | 1018.04 | 4199.19 | 0.00404974 | 0.00373345 | 16094.31 | 184 | 0 | 0.00394155 | 0.00585352 | 0.00010948 | 0.00562103 | 0.00573051 | 175 | 9 |
| weighted_ladder_history_v3 | 184 | 0.624197 | 0.624197 | 0.624197 | 0.624197 | 773.53 | 3434.46 | 0.00331222 | 0.00297994 | 16835.37 | 184 | 0 | 0.00320970 | 0.00582529 | -0.00150101 | 0.00562103 | 0.00412002 | 175 | 9 |
| allocation_b_curve_expert | 184 | 0.624197 | 0.624197 | 0.624197 | 0.624197 | 773.53 | 3434.46 | 0.00331222 | 0.00297994 | 16835.37 | 184 | 0 | 0.00320970 | 0.00582529 | -0.00150101 | 0.00562103 | 0.00412002 | 184 | 0 |
### mid_demand:small_application:A

| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rule_only | 593 | 0.962627 | 0.962627 | 0.962627 | 0.962627 | 427.45 | 1340.88 | 0.01144035 | 0.02587522 | 4261.73 | 593 | 0 | 0.02539601 | 0.05277469 | -0.02539601 | 0.02579338 | 0.00039737 | 0 | 593 |
| bucket_empirical | 593 | 1.993875 | 1.744579 | 1.974944 | 1.993875 | 805.63 | 1882.06 | 0.01605762 | 0.02288380 | 7666.27 | 593 | 0 | 0.02299671 | 0.04644866 | -0.00153489 | 0.02579338 | 0.02425849 | 574 | 19 |
| weighted_ladder_history | 593 | 1.332896 | 1.219321 | 1.332846 | 1.332896 | 448.60 | 1124.54 | 0.00959455 | 0.01986570 | 3818.15 | 593 | 0 | 0.01980685 | 0.04602582 | -0.00747073 | 0.02579338 | 0.01832265 | 574 | 19 |
| selector_managed_production | 593 | 0.962627 | 0.962627 | 0.962627 | 0.962627 | 427.45 | 1340.88 | 0.01144035 | 0.02587522 | 4261.73 | 593 | 0 | 0.02539601 | 0.05277469 | -0.02539601 | 0.02579338 | 0.00039737 | 0 | 593 |
| residual_surface_production | 593 | 0.851443 | 0.851443 | 0.851443 | 0.851443 | 370.47 | 1211.05 | 0.01033260 | 0.02472357 | 4030.60 | 593 | 0 | 0.02421090 | 0.05209395 | -0.02420189 | 0.02579338 | 0.00159149 | 593 | 0 |
| residual_surface_challenger | 593 | 0.851443 | 0.851443 | 0.851443 | 0.851443 | 370.47 | 1211.05 | 0.01033260 | 0.02472357 | 4030.60 | 593 | 0 | 0.02421090 | 0.05209395 | -0.02420189 | 0.02579338 | 0.00159149 | 574 | 19 |
| allocation_exposure_router | 593 | 0.799919 | 0.799919 | 0.799919 | 0.799919 | 337.41 | 1097.90 | 0.00936723 | 0.02332453 | 3596.13 | 593 | 0 | 0.02251771 | 0.05054051 | -0.02143139 | 0.02579338 | 0.00436199 | 593 | 0 |
| weighted_ladder_history_v2 | 593 | 1.567920 | 1.391574 | 1.550217 | 1.567920 | 527.74 | 1280.69 | 0.01092679 | 0.02050029 | 4471.93 | 593 | 0 | 0.02055883 | 0.04560486 | -0.00478194 | 0.02579338 | 0.02101144 | 574 | 19 |
| weighted_ladder_history_v3 | 593 | 1.056401 | 1.006510 | 1.056401 | 1.056401 | 355.61 | 954.53 | 0.00814399 | 0.01936483 | 3237.46 | 593 | 0 | 0.01917557 | 0.04678818 | -0.01083172 | 0.02579338 | 0.01496166 | 574 | 19 |
| allocation_b_curve_expert | 593 | 0.799919 | 0.799919 | 0.799919 | 0.799919 | 337.41 | 1097.90 | 0.00936723 | 0.02332453 | 3596.13 | 593 | 0 | 0.02251771 | 0.05054051 | -0.02143139 | 0.02579338 | 0.00436199 | 593 | 0 |
