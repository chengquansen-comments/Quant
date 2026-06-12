# HKIPO Allocation Aligned Alpha Evaluation

- baseline: `current_allocation_champion:A55:allocation_high_capital_structural_router_v14`
- rows: `4490`
- high_tier_rows: `989`
- one_to_many_rows: `525`
- best_candidate: ``
- promotion_candidate: `false`
- promotion_reason: `current_champion_already_active_no_challenger_cleared_guard`
- leakage_guard_pass: `true`

## Feature Coverage

- public_subscription_multiple: `5810/5810` (`100.00%`)
- margin_subscription_multiple: `6/5810` (`0.10%`)
- pool_public_offer_shares: `3443/5810` (`59.26%`)
- high_tier margin coverage: `2/989` (`0.20%`)
- high_tier pool coverage: `666/989` (`67.34%`)

## Metrics

| model | count | lots_mae | amount_err_hkd | rate_mae | under | severe_under | over | high_lots_mae | high_amount_err | active | live_safe | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| baseline | 4490 | 19.8385 | 101941.37 | 0.021331 | 89.60% | 17.57% | 5.84% | 84.7839 | 440496.98 | 0 | true | - |
| exp_aligned_high_tier_residual_v1 | 4490 | 20.3306 | 104533.58 | 0.021253 | 88.69% | 17.15% | 6.75% | 87.0180 | 452265.44 | 813 | false | false |
| exp_aligned_b_tier_residual_v1 | 4490 | 20.8520 | 107428.59 | 0.021266 | 88.08% | 17.02% | 7.35% | 89.3851 | 465408.65 | 792 | false | false |
| exp_aligned_conservative_combo_v1 | 4490 | 20.2265 | 103920.72 | 0.021269 | 89.00% | 17.22% | 6.39% | 86.5457 | 449483.12 | 775 | false | false |
| exp_aligned_non_extreme_sparse_uplift_v2 | 4490 | 20.7003 | 106569.68 | 0.021250 | 88.51% | 17.28% | 6.90% | 88.6966 | 461509.21 | 336 | false | false |
| exp_aligned_mid_high_demand_uplift_v3 | 4490 | 19.8445 | 102358.49 | 0.021296 | 88.62% | 17.33% | 6.79% | 84.8111 | 442390.66 | 238 | false | false |
| exp_aligned_5_20m_non_extreme_uplift_v4 | 4490 | 19.5590 | 100583.05 | 0.021187 | 88.95% | 17.37% | 6.46% | 83.5149 | 434330.30 | 145 | false | false |
| exp_aligned_5_20m_micro_uplift_v5 | 4490 | 19.6974 | 101218.68 | 0.021254 | 89.40% | 17.46% | 6.01% | 84.1435 | 437216.02 | 145 | false | false |
| exp_aligned_mid_high_micro_uplift_v6 | 4490 | 19.7784 | 101798.47 | 0.021309 | 89.09% | 17.39% | 6.35% | 84.5113 | 439848.23 | 238 | false | false |
| exp_aligned_combo_guarded_v7 | 4490 | 19.7145 | 101326.21 | 0.021266 | 89.33% | 17.46% | 6.10% | 84.2209 | 437704.18 | 162 | false | false |
| exp_structural_pool_share_v1 | 4490 | 19.6871 | 101117.01 | 0.020856 | 83.39% | 12.07% | 11.92% | 84.0965 | 436754.44 | 959 | true | false |
| exp_tier_curve_residual_v2 | 4490 | 20.4491 | 106081.09 | 0.020864 | 82.27% | 11.94% | 13.03% | 87.5559 | 459291.08 | 959 | true | false |
| exp_large_amount_router_v3 | 4490 | 19.3217 | 99356.97 | 0.021010 | 88.82% | 17.04% | 6.59% | 82.4376 | 428763.97 | 172 | true | false |
| exp_mapping_confidence_interval_v4 | 4490 | 19.6583 | 100549.71 | 0.020960 | 85.81% | 12.94% | 9.55% | 83.9660 | 434178.93 | 955 | false | false |
| exp_structural_curve_combo_v5 | 4490 | 19.3096 | 99357.09 | 0.021024 | 88.42% | 17.02% | 6.97% | 82.3829 | 428764.53 | 172 | false | false |
| exp_pool_position_router_v6 | 4490 | 19.5304 | 100332.96 | 0.021102 | 88.82% | 17.28% | 6.59% | 83.3852 | 433194.89 | 172 | false | false |
| exp_pool_position_5_20m_router_v7 | 4490 | 19.6186 | 100826.97 | 0.021206 | 88.86% | 17.46% | 6.55% | 83.7858 | 435437.65 | 145 | false | false |
| exp_live_safe_segment_residual_v8 | 4490 | 19.8177 | 101827.49 | 0.021317 | 89.42% | 17.35% | 5.99% | 84.6894 | 439979.97 | 346 | true | false |
| exp_high_capital_structural_router_v9 | 4490 | 19.9780 | 102767.51 | 0.021189 | 88.46% | 17.31% | 6.97% | 85.4172 | 444247.63 | 305 | true | false |
| exp_over_guarded_tier_curve_v10 | 4490 | 19.7923 | 101985.45 | 0.021128 | 88.62% | 17.22% | 6.79% | 84.5742 | 440697.09 | 332 | true | false |
| exp_large_capital_low_mid_curve_v11 | 4490 | 20.3336 | 104573.22 | 0.021337 | 89.09% | 17.51% | 6.35% | 87.0316 | 452445.42 | 164 | true | false |
| exp_high_capital_structural_router_v12 | 4490 | 20.1590 | 103884.75 | 0.021157 | 88.08% | 17.22% | 7.28% | 86.2392 | 449319.80 | 305 | true | false |
| exp_high_capital_sparse_boost_v13 | 4490 | 20.1557 | 105439.66 | 0.021342 | 89.09% | 17.55% | 6.35% | 86.2243 | 456378.99 | 119 | true | false |
| exp_high_capital_structural_router_v14 | 4490 | 20.4302 | 105774.47 | 0.021136 | 87.71% | 17.22% | 7.68% | 87.4704 | 457899.01 | 305 | true | false |
| runtime_high_capital_structural_router_v14 | 4490 | 20.1416 | 103347.41 | 0.021377 | 89.69% | 17.68% | 5.75% | 86.1601 | 446880.32 | 51 | true | false |
| exp_allocation_capacity_curve_router_v1 | 4490 | 19.7024 | 101256.41 | 0.021242 | 89.06% | 17.42% | 6.37% | 84.1663 | 437387.30 | 336 | true | false |
| exp_allocation_capacity_curve_sparse_v2 | 4490 | 19.7451 | 101441.16 | 0.021272 | 89.22% | 17.48% | 6.21% | 84.3598 | 438226.07 | 90 | true | false |
| exp_allocation_capacity_curve_hybrid_guard_v3 | 4490 | 19.5488 | 100517.05 | 0.021169 | 89.00% | 17.31% | 6.41% | 83.4689 | 434030.65 | 172 | true | false |

## High-Tier Interval Diagnostics

| model | coverage | interval_distance_mae | avg_width | one_to_many_coverage | one_to_many_distance_mae |
|---|---:|---:|---:|---:|---:|
| baseline | 2.02% | 82.7496 | 4.9126 | 7.09% | 24.1437 |
| exp_aligned_high_tier_residual_v1 | 2.33% | 84.9069 | 4.9126 | 7.80% | 23.6750 |
| exp_aligned_b_tier_residual_v1 | 1.62% | 87.1860 | 4.9126 | 5.32% | 24.0936 |
| exp_aligned_conservative_combo_v1 | 2.43% | 84.4625 | 4.9126 | 8.51% | 23.8183 |
| exp_aligned_non_extreme_sparse_uplift_v2 | 1.92% | 86.5367 | 4.9126 | 6.38% | 23.9384 |
| exp_aligned_mid_high_demand_uplift_v3 | 2.02% | 82.5029 | 4.9126 | 7.09% | 25.4744 |
| exp_aligned_5_20m_non_extreme_uplift_v4 | 2.43% | 81.4864 | 4.9126 | 8.51% | 23.0389 |
| exp_aligned_5_20m_micro_uplift_v5 | 2.33% | 82.1178 | 4.9126 | 8.16% | 23.6752 |
| exp_aligned_mid_high_micro_uplift_v6 | 2.53% | 82.3103 | 4.9126 | 8.87% | 24.2218 |
| exp_aligned_combo_guarded_v7 | 2.33% | 82.1900 | 4.9126 | 8.16% | 23.9240 |
| exp_structural_pool_share_v1 | 4.35% | 81.8951 | 4.9126 | 15.25% | 21.0028 |
| exp_tier_curve_residual_v2 | 4.35% | 85.2759 | 4.9126 | 14.89% | 22.2914 |
| exp_large_amount_router_v3 | 2.63% | 80.4274 | 4.9126 | 9.22% | 22.1393 |
| exp_mapping_confidence_interval_v4 | 2.53% | 81.9334 | 4.9126 | 8.87% | 22.1913 |
| exp_structural_curve_combo_v5 | 2.43% | 80.3556 | 4.9126 | 8.51% | 22.7603 |
| exp_pool_position_router_v6 | 2.43% | 81.3622 | 4.9126 | 8.51% | 23.1045 |
| exp_pool_position_5_20m_router_v7 | 2.43% | 81.7607 | 4.9126 | 8.51% | 23.3922 |
| exp_live_safe_segment_residual_v8 | 2.02% | 82.6567 | 4.9126 | 7.09% | 24.0766 |
| exp_high_capital_structural_router_v9 | 1.92% | 83.2715 | 4.9126 | 6.74% | 23.3887 |
| exp_over_guarded_tier_curve_v10 | 2.22% | 82.4058 | 4.9126 | 7.80% | 23.0199 |
| exp_large_capital_low_mid_curve_v11 | 1.92% | 84.8829 | 4.9126 | 6.74% | 24.5049 |
| exp_high_capital_structural_router_v12 | 1.82% | 83.9959 | 4.9126 | 6.38% | 23.7084 |
| exp_high_capital_sparse_boost_v13 | 1.62% | 83.9663 | 4.9126 | 5.67% | 25.0485 |
| exp_high_capital_structural_router_v14 | 2.33% | 85.1716 | 4.9126 | 7.80% | 24.2885 |
| runtime_high_capital_structural_router_v14 | 1.92% | 84.1060 | 4.9126 | 6.74% | 24.5718 |
| exp_allocation_capacity_curve_router_v1 | 2.53% | 82.1472 | 4.9126 | 8.87% | 23.5059 |
| exp_allocation_capacity_curve_sparse_v2 | 2.12% | 82.3257 | 4.9126 | 7.45% | 23.7802 |
| exp_allocation_capacity_curve_hybrid_guard_v3 | 2.33% | 81.4434 | 4.9126 | 8.16% | 23.0124 |

## Baseline Error Segments

| segment | count | lots_mae | amount_err_hkd | bias | under | over | pred_mean | actual_mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| high_tier | 989 | 84.7839 | 440496.98 | -58.13 | 90.09% | 9.50% | 81.93 | 140.06 |
| high_tier_exact | 707 | 106.1257 | 561261.73 | -71.71 | 89.11% | 10.61% | 98.21 | 169.92 |
| high_tier_one_to_many | 282 | 31.2782 | 137728.61 | -24.08 | 92.55% | 6.74% | 41.12 | 65.20 |
| high_amount_4_5m | 84 | 14.6060 | 82598.03 | -14.29 | 89.29% | 9.52% | 5.14 | 19.42 |
| high_amount_5_20m | 457 | 33.7251 | 129575.72 | -33.70 | 98.47% | 0.88% | 21.80 | 55.50 |
| high_amount_gte20m | 448 | 150.0269 | 824770.48 | -91.28 | 81.70% | 18.30% | 157.67 | 248.94 |
| high_demand_low | 108 | 295.7522 | 1620436.34 | -75.51 | 75.93% | 24.07% | 568.35 | 643.86 |
| high_demand_mid | 103 | 236.6675 | 854758.79 | -218.50 | 75.73% | 24.27% | 141.83 | 360.33 |
| high_demand_high | 142 | 168.5533 | 1102422.75 | -164.42 | 88.03% | 11.97% | 31.29 | 195.71 |
| high_demand_extreme | 636 | 5.6584 | 25251.89 | -5.48 | 95.28% | 4.09% | 0.94 | 6.41 |

Next step: current allocation champion is already active; monitor new labels before opening another promotion round
