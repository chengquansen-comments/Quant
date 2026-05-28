# HKIPO Allocation Aligned Alpha Evaluation

- baseline: `current_allocation_champion:A46:allocation_b_curve_expert`
- rows: `4490`
- high_tier_rows: `989`
- one_to_many_rows: `525`
- best_candidate: `exp_large_amount_router_v3`
- promotion_candidate: `false`
- promotion_reason: `high_tier_lots_mae_not_improved_5pct;high_tier_amount_error_not_improved_5pct`
- leakage_guard_pass: `true`

## Feature Coverage

- public_subscription_multiple: `5149/5149` (`100.00%`)
- margin_subscription_multiple: `12/5149` (`0.23%`)
- pool_public_offer_shares: `3171/5149` (`61.58%`)
- high_tier margin coverage: `4/989` (`0.40%`)
- high_tier pool coverage: `665/989` (`67.24%`)

## Metrics

| model | count | lots_mae | amount_err_hkd | rate_mae | under | severe_under | over | high_lots_mae | high_amount_err | active | live_safe | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| baseline | 4490 | 20.2255 | 102466.61 | 0.020281 | 77.46% | 12.20% | 16.53% | 86.6997 | 443603.96 | 0 | true | - |
| exp_aligned_high_tier_residual_v1 | 4490 | 21.2035 | 109068.56 | 0.020327 | 75.97% | 11.87% | 18.00% | 91.1398 | 473576.45 | 898 | false | false |
| exp_aligned_b_tier_residual_v1 | 4490 | 21.3473 | 110758.18 | 0.020345 | 75.72% | 11.83% | 18.33% | 91.7925 | 481247.19 | 852 | false | false |
| exp_aligned_conservative_combo_v1 | 4490 | 21.0455 | 107677.80 | 0.020322 | 76.44% | 11.96% | 17.57% | 90.4223 | 467262.44 | 869 | false | false |
| exp_aligned_non_extreme_sparse_uplift_v2 | 4490 | 21.6333 | 112036.41 | 0.020350 | 76.55% | 11.94% | 17.44% | 93.0912 | 487050.29 | 335 | false | false |
| exp_aligned_mid_high_demand_uplift_v3 | 4490 | 20.3334 | 104890.39 | 0.020275 | 76.61% | 12.05% | 17.37% | 87.1895 | 454607.77 | 238 | false | false |
| exp_aligned_5_20m_non_extreme_uplift_v4 | 4490 | 20.2183 | 102951.96 | 0.020320 | 76.75% | 12.00% | 17.24% | 86.6669 | 445807.42 | 144 | false | false |
| exp_aligned_5_20m_micro_uplift_v5 | 4490 | 20.1915 | 102511.25 | 0.020283 | 77.17% | 12.05% | 16.82% | 86.5453 | 443806.62 | 144 | false | false |
| exp_aligned_mid_high_micro_uplift_v6 | 4490 | 20.2353 | 103465.04 | 0.020273 | 76.97% | 12.07% | 17.02% | 86.7442 | 448136.77 | 238 | false | false |
| exp_aligned_combo_guarded_v7 | 4490 | 20.1875 | 102490.14 | 0.020282 | 77.08% | 12.07% | 16.90% | 86.5272 | 443710.80 | 161 | false | false |
| exp_structural_pool_share_v1 | 4490 | 20.1893 | 103812.71 | 0.019947 | 74.41% | 10.47% | 19.44% | 86.5352 | 449715.17 | 945 | true | false |
| exp_tier_curve_residual_v2 | 4490 | 21.0631 | 109390.68 | 0.019990 | 73.18% | 10.20% | 20.62% | 90.5026 | 475038.84 | 951 | true | false |
| exp_large_amount_router_v3 | 4490 | 20.0134 | 101388.88 | 0.020078 | 76.95% | 11.80% | 17.04% | 85.7370 | 438711.16 | 171 | true | false |
| exp_mapping_confidence_interval_v4 | 4490 | 20.2499 | 103672.11 | 0.020026 | 75.30% | 10.73% | 18.57% | 86.8105 | 449076.85 | 935 | false | false |
| exp_structural_curve_combo_v5 | 4490 | 20.0491 | 101632.73 | 0.020110 | 76.90% | 11.85% | 17.08% | 85.8990 | 439818.21 | 171 | true | false |
| exp_pool_position_router_v6 | 4490 | 20.0689 | 101631.70 | 0.020112 | 77.06% | 11.89% | 16.93% | 85.9889 | 439813.54 | 171 | false | false |
| exp_pool_position_5_20m_router_v7 | 4490 | 20.1573 | 102127.44 | 0.020215 | 77.10% | 12.03% | 16.88% | 86.3901 | 442064.17 | 144 | false | false |
| exp_live_safe_segment_residual_v8 | 4490 | 20.2139 | 102409.76 | 0.020268 | 77.15% | 12.12% | 16.79% | 86.6472 | 443345.89 | 248 | true | false |
| exp_allocation_capacity_curve_router_v1 | 4490 | 20.2357 | 102790.51 | 0.020303 | 76.97% | 12.03% | 16.99% | 86.7463 | 445074.45 | 334 | true | false |
| exp_allocation_capacity_curve_sparse_v2 | 4490 | 20.2665 | 102797.54 | 0.020308 | 77.15% | 12.09% | 16.84% | 86.8859 | 445106.38 | 89 | true | false |
| exp_allocation_capacity_curve_hybrid_guard_v3 | 4490 | 20.1825 | 102388.84 | 0.020249 | 76.99% | 11.98% | 16.97% | 86.5043 | 443250.90 | 171 | true | false |

## High-Tier Interval Diagnostics

| model | coverage | interval_distance_mae | avg_width | one_to_many_coverage | one_to_many_distance_mae |
|---|---:|---:|---:|---:|---:|
| baseline | 3.74% | 84.5099 | 4.9126 | 12.77% | 25.5563 |
| exp_aligned_high_tier_residual_v1 | 3.54% | 88.8343 | 4.9126 | 12.06% | 26.2022 |
| exp_aligned_b_tier_residual_v1 | 3.24% | 89.4462 | 4.9126 | 10.99% | 27.1452 |
| exp_aligned_conservative_combo_v1 | 3.84% | 88.1550 | 4.9126 | 13.12% | 25.6009 |
| exp_aligned_non_extreme_sparse_uplift_v2 | 3.64% | 90.7482 | 4.9126 | 12.41% | 26.7257 |
| exp_aligned_mid_high_demand_uplift_v3 | 3.13% | 84.9557 | 4.9126 | 10.64% | 27.8874 |
| exp_aligned_5_20m_non_extreme_uplift_v4 | 4.04% | 84.5078 | 4.9126 | 13.83% | 25.3916 |
| exp_aligned_5_20m_micro_uplift_v5 | 3.94% | 84.3698 | 4.9126 | 13.48% | 25.3339 |
| exp_aligned_mid_high_micro_uplift_v6 | 3.54% | 84.5039 | 4.9126 | 12.06% | 26.4687 |
| exp_aligned_combo_guarded_v7 | 3.74% | 84.3382 | 4.9126 | 12.77% | 25.4366 |
| exp_structural_pool_share_v1 | 5.36% | 84.5201 | 4.9126 | 18.44% | 22.5011 |
| exp_tier_curve_residual_v2 | 5.66% | 88.4447 | 4.9126 | 19.50% | 23.4233 |
| exp_large_amount_router_v3 | 4.04% | 83.5436 | 4.9126 | 13.83% | 24.4661 |
| exp_mapping_confidence_interval_v4 | 4.04% | 84.5746 | 4.9126 | 13.83% | 23.5871 |
| exp_structural_curve_combo_v5 | 3.74% | 83.7077 | 4.9126 | 12.77% | 24.8504 |
| exp_pool_position_router_v6 | 3.94% | 83.7999 | 4.9126 | 13.48% | 24.9547 |
| exp_pool_position_5_20m_router_v7 | 3.94% | 84.2015 | 4.9126 | 13.48% | 25.2426 |
| exp_live_safe_segment_residual_v8 | 4.45% | 84.4651 | 4.9126 | 15.25% | 25.5554 |
| exp_allocation_capacity_curve_router_v1 | 3.74% | 84.5555 | 4.9126 | 12.77% | 25.1393 |
| exp_allocation_capacity_curve_sparse_v2 | 3.84% | 84.7002 | 4.9126 | 13.12% | 25.3329 |
| exp_allocation_capacity_curve_hybrid_guard_v3 | 3.94% | 84.3146 | 4.9126 | 13.48% | 25.0059 |

## Baseline Error Segments

| segment | count | lots_mae | amount_err_hkd | bias | under | over | pred_mean | actual_mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| high_tier | 989 | 86.6997 | 443603.96 | -48.56 | 63.70% | 35.09% | 91.50 | 140.06 |
| high_tier_exact | 707 | 108.0247 | 563498.80 | -60.09 | 60.82% | 38.33% | 109.83 | 169.92 |
| high_tier_one_to_many | 282 | 33.2359 | 143016.55 | -19.66 | 70.92% | 26.95% | 45.54 | 65.20 |
| high_amount_4_5m | 84 | 14.3182 | 82123.43 | -13.58 | 85.71% | 13.10% | 5.85 | 19.42 |
| high_amount_5_20m | 457 | 28.9118 | 107238.44 | -22.46 | 74.18% | 24.29% | 33.04 | 55.50 |
| high_amount_gte20m | 448 | 159.2200 | 854504.42 | -81.75 | 48.88% | 50.22% | 167.20 | 248.94 |
| high_demand_low | 108 | 324.4059 | 1660221.84 | -57.38 | 62.96% | 36.11% | 586.49 | 643.86 |
| high_demand_mid | 103 | 228.4994 | 835039.92 | -197.15 | 61.17% | 38.83% | 163.19 | 360.33 |
| high_demand_high | 142 | 173.7462 | 1142030.72 | -148.40 | 57.75% | 42.25% | 47.31 | 195.71 |
| high_demand_extreme | 636 | 3.9351 | 17677.49 | -0.71 | 65.57% | 32.70% | 5.70 | 6.41 |

Next step: do not publish; aligned labels are ready, but alpha did not clear promotion guard
