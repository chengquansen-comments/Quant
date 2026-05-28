# HKIPO Allocation Lot Interval Model

- model_key: `allocation_lot_interval_model_v0`
- mode: `walk_forward`
- baseline_name: `current_allocation_champion:A46:allocation_b_curve_expert`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `high_tier_lots_mae_not_improved_15pct;overall_amount_error_worse_than_3pct`
- next_step: `do not enter allocation promotion; inspect high-tier buckets and add stronger B-curve/valid-applicant proxy`

## Metrics

| model | count | lots_mae | lots_rmse | amount_err_hkd | rate_mae | clipped_mape | under_pred | severe_under | one_lot_acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_current | 4942 | 19.8294 | 210.3265 | 100759.84 | 0.017595 | 0.8083 | 71.08% | 63.25% | 86.26% |
| allocation_lot_interval_model_v0 | 4942 | 22.6413 | 260.1784 | 142818.70 | 0.018292 | 0.9880 | 45.71% | 31.55% | 88.39% |
| baseline_high_tier | 1392 | 67.2574 | 396.1226 | 344878.12 | 0.010252 | 0.7098 | 41.16% | 32.40% | 84.84% |
| allocation_lot_interval_model_v0_high_tier | 1392 | 77.0172 | 490.1113 | 491811.07 | 0.010139 | 0.9739 | 32.97% | 19.76% | 88.94% |

## Guaranteed One Lot

| model | stocks | exact | median_abs_lots_err | mean_abs_lots_err |
|---|---:|---:|---:|---:|
| baseline_current | 98 | 7.14% | 135.00 | 803.82 |
| allocation_lot_interval_model_v0 | 102 | 4.90% | 949.50 | 2033.97 |

## Top Bucket Diagnostics

| bucket | count | median_uplift | p05 | p95 |
|---|---:|---:|---:|---:|
| small_application | 2612 | 9.836 | 1.556 | 30.000 |
| large_application | 1301 | 1.344 | 0.478 | 13.309 |
| medium_application | 1236 | 2.795 | 0.386 | 30.000 |
| extreme_demand:small_application | 747 | 18.906 | 3.024 | 30.000 |
| extreme_demand:small_application:a | 747 | 18.906 | 3.024 | 30.000 |
| high_demand:small_application | 661 | 15.080 | 3.264 | 30.000 |
| high_demand:small_application:a | 661 | 15.080 | 3.264 | 30.000 |
| low_demand:small_application | 610 | 4.097 | 1.116 | 30.000 |
| low_demand:small_application:a | 610 | 4.097 | 1.116 | 30.000 |
| mid_demand:small_application | 594 | 7.227 | 1.676 | 30.000 |
| mid_demand:small_application:a | 594 | 7.227 | 1.676 | 30.000 |
| extreme_demand:medium_application | 359 | 3.972 | 1.026 | 30.000 |
| extreme_demand:medium_application:a | 353 | 3.972 | 1.026 | 29.399 |
| low_demand:large_application | 341 | 1.725 | 0.785 | 8.002 |
| low_demand:large_application:b | 341 | 1.725 | 0.785 | 8.002 |
| high_demand:large_application | 335 | 1.071 | 0.368 | 22.263 |
| high_demand:large_application:b | 335 | 1.071 | 0.368 | 22.263 |
| mid_demand:large_application | 324 | 1.466 | 0.420 | 12.370 |
| mid_demand:large_application:b | 324 | 1.466 | 0.420 | 12.370 |
| high_demand:medium_application | 312 | 3.229 | 0.943 | 30.000 |
| high_demand:medium_application:a | 305 | 3.285 | 0.933 | 30.000 |
| extreme_demand:large_application | 301 | 1.215 | 0.685 | 6.370 |
| extreme_demand:large_application:b | 301 | 1.215 | 0.685 | 6.370 |
| low_demand:large_application:b:b_mid | 285 | 1.675 | 0.792 | 7.770 |
| low_demand:medium_application | 284 | 1.576 | 0.198 | 11.455 |
| mid_demand:medium_application | 281 | 2.489 | 0.312 | 30.000 |
| mid_demand:medium_application:a | 278 | 2.566 | 0.311 | 30.000 |
| high_demand:large_application:b:b_mid | 275 | 1.071 | 0.380 | 21.830 |
| low_demand:medium_application:a | 274 | 1.570 | 0.194 | 11.112 |
| mid_demand:large_application:b:b_mid | 267 | 1.442 | 0.438 | 11.425 |
