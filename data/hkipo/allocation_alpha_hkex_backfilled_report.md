# HKIPO Allocation Alpha Research

- baseline: `current_allocation_champion:A46:allocation_b_curve_expert`
- rows: `4942`
- high_tier_rows: `1392`
- best_candidate: `exp_cluster_offer_proxy_router_v14`
- promotion_candidate: `false`
- promotion_reason: `stability_guard_failed:drop_top1_high_tier_mae_not_improved_5pct;drop_top5_high_tier_mae_not_improved_3pct;overfit_guard_failed:single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- leakage_guard_pass: `true`

## Metrics

| model | count | lots_mae | amount_err_hkd | under_pred | one_lot_acc | high_lots_mae | high_amount_err | active | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 4942 | 19.8294 | 100759.84 | 71.08% | 86.26% | 67.2574 | 344878.12 | 0 | - |
| exp_sparse_high_tier_boundary_alpha_v1 | 4942 | 20.9853 | 108239.55 | 65.94% | 86.69% | 71.4998 | 372125.91 | 1643 | false |
| exp_demand_divergence_curve_v1 | 4942 | 18.9986 | 94719.75 | 73.88% | 85.88% | 64.3276 | 323546.05 | 1639 | false |
| exp_same_batch_capital_pressure_v1 | 4942 | 19.8248 | 100725.66 | 70.38% | 86.20% | 67.2792 | 344963.53 | 861 | false |
| exp_sparse_high_tier_alpha_combo_v1 | 4942 | 20.3722 | 104001.87 | 67.54% | 86.81% | 69.3095 | 357039.89 | 1608 | false |
| exp_sparse_boundary_demand_veto_v2 | 4942 | 19.7036 | 98787.94 | 73.09% | 86.26% | 66.8107 | 337877.31 | 762 | false |
| exp_sparse_low_mid_demand_veto_v3 | 4942 | 19.5729 | 98266.44 | 71.27% | 86.26% | 66.3466 | 336025.81 | 589 | false |
| exp_sparse_low_mid_demand_veto_v4 | 4942 | 19.4443 | 96803.43 | 71.59% | 86.26% | 65.8901 | 330831.72 | 598 | false |
| exp_sparse_low_mid_demand_veto_v5 | 4942 | 19.4013 | 95396.28 | 72.46% | 86.26% | 65.7376 | 325835.92 | 600 | false |
| exp_sparse_high_tier_under_alloc_uplift_v6 | 4942 | 19.8270 | 100745.43 | 71.08% | 86.26% | 67.2488 | 344826.94 | 1 | false |
| exp_sparse_high_tier_under_alloc_uplift_v7 | 4942 | 19.8250 | 100734.31 | 71.08% | 86.26% | 67.2417 | 344787.45 | 2 | false |
| exp_sparse_high_tier_under_alloc_combo_v8 | 4942 | 19.6664 | 99230.01 | 71.17% | 86.26% | 66.6788 | 339446.78 | 600 | false |
| exp_low_mid_high_tier_surface_uplift_v9 | 4942 | 21.4944 | 107249.46 | 71.08% | 86.26% | 73.1686 | 367918.14 | 30 | false |
| exp_low_mid_high_tier_surface_uplift_v10 | 4942 | 21.5103 | 107211.96 | 71.08% | 86.26% | 73.2250 | 367784.98 | 30 | false |
| exp_cluster_low_mid_public_margin_uplift_v11 | 4942 | 22.3827 | 116901.34 | 70.66% | 86.26% | 76.3224 | 402185.06 | 630 | false |
| exp_cluster_low_mid_uncrowded_uplift_v12 | 4942 | 20.0180 | 101657.04 | 71.08% | 86.26% | 67.9271 | 348063.44 | 15 | false |
| exp_cluster_offer_proxy_router_v13 | 4942 | 18.3189 | 92869.32 | 71.19% | 86.26% | 61.8948 | 316864.51 | 435 | false |
| exp_cluster_offer_proxy_router_v14 | 4942 | 17.9261 | 90725.92 | 71.23% | 86.26% | 60.5000 | 309254.81 | 435 | false |
| exp_cluster_offer_proxy_router_capped_v15 | 4942 | 19.4683 | 97842.83 | 71.21% | 86.26% | 65.9752 | 334521.87 | 435 | false |
| exp_cluster_offer_proxy_router_capped_v16 | 4942 | 19.3499 | 96943.20 | 71.19% | 86.26% | 65.5552 | 331327.95 | 435 | false |

## Boundary Diagnostics

- a_tail_rows: `129`, baseline_mae: `11.7776`, best_mae: `11.5747`
- b_head_rows: `128`, baseline_mae: `19.7678`, best_mae: `20.1417`
- boundary_rows: `753`, baseline_mae: `18.6853`, best_mae: `18.7750`

## Error Clusters

| cluster | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| low_mid_crowded | 37 | 149.2845 | -147.9192 | 78.38% | 16.22% | 34.42 | 182.34 | 5.90% | under_allocated_by_baseline |
| low_mid_uncrowded | 384 | 117.4694 | -69.2051 | 31.77% | 40.62% | 132.05 | 201.25 | 48.18% | under_allocated_by_baseline |
| high_tier_low_demand | 366 | 188.5039 | -68.1147 | 34.70% | 38.25% | 286.59 | 354.70 | 73.69% | under_allocated_by_baseline |
| low_mid_public_gt_margin | 687 | 131.0252 | -57.2842 | 27.80% | 43.81% | 158.46 | 215.74 | 96.15% | under_allocated_by_baseline |
| high_tier_mid_demand | 325 | 73.4264 | -53.1260 | 20.62% | 49.54% | 27.47 | 80.59 | 25.49% | under_allocated_by_baseline |
| high_tier_non_boundary | 891 | 90.9294 | -36.5879 | 33.00% | 45.23% | 111.74 | 148.33 | 86.54% | under_allocated_by_baseline |
| high_tier_same_batch_uncrowded | 741 | 61.3390 | -36.0360 | 41.03% | 36.98% | 68.96 | 104.99 | 48.55% | under_allocated_by_baseline |
| high_tier_public_gt_margin | 1388 | 65.4038 | -28.5559 | 41.07% | 36.38% | 79.07 | 107.63 | 96.96% | under_allocated_by_baseline |
| high_tier_boundary | 501 | 25.1579 | -19.7157 | 55.69% | 20.36% | 30.23 | 49.95 | 13.46% | under_allocated_by_baseline |
| high_tier_same_batch_crowded | 310 | 18.9388 | -18.2734 | 64.84% | 20.65% | 5.12 | 23.39 | 6.27% | under_allocated_by_baseline |
| b_head | 128 | 19.7678 | -14.1018 | 50.78% | 21.09% | 21.37 | 35.47 | 2.70% | under_allocated_by_baseline |
| a_tail | 129 | 11.7776 | -10.9694 | 79.84% | 11.63% | 7.42 | 18.38 | 1.62% | under_allocated_by_baseline |
| high_tier_extreme_demand | 339 | 0.6844 | -0.4609 | 60.77% | 22.12% | 0.44 | 0.90 | 0.25% | under_allocated_by_baseline |
| high_tier_high_demand | 362 | 1.4758 | -0.3458 | 47.79% | 35.64% | 2.05 | 2.40 | 0.57% | mixed |

## Error Splits

| split | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| lm_pub_gt_margin_non_boundary | 465 | 172.9641 | -69.8131 | 20.22% | 52.26% | 212.48 | 282.29 | 85.91% | under_allocated_by_baseline |
| lm_pub_gt_margin_tier_gte5x_atail | 351 | 224.7771 | -93.2850 | 19.09% | 57.55% | 263.31 | 356.60 | 84.27% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_gte20m | 335 | 227.7439 | -92.2817 | 17.91% | 59.40% | 268.50 | 360.78 | 81.49% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_small | 391 | 173.9085 | -144.0193 | 42.71% | 28.64% | 101.18 | 245.20 | 72.63% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_gte100 | 189 | 310.1044 | -65.7413 | 23.28% | 50.26% | 511.88 | 577.62 | 62.60% | mixed |
| lm_pub_gt_margin_batch_uncrowded | 384 | 117.4694 | -69.2051 | 31.77% | 40.62% | 132.05 | 201.25 | 48.18% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_mid | 266 | 148.0545 | -27.4678 | 15.04% | 52.26% | 213.83 | 241.30 | 42.07% | mixed |
| lm_pub_gt_margin_baseline_20_100 | 223 | 113.4149 | -97.1342 | 30.94% | 41.70% | 45.49 | 142.62 | 27.01% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_large | 88 | 188.8428 | 146.6597 | 6.82% | 85.23% | 542.79 | 396.13 | 17.75% | over_allocated_by_baseline |
| lm_pub_gt_margin_amount_5_20m | 296 | 43.1021 | -25.6105 | 30.07% | 31.42% | 61.96 | 87.57 | 13.63% | under_allocated_by_baseline |
| lm_pub_gt_margin_boundary | 222 | 43.1802 | -31.0411 | 43.69% | 26.13% | 45.31 | 76.35 | 10.24% | under_allocated_by_baseline |
| lm_pub_gt_margin_tier_2_5x_atail | 191 | 45.3678 | -26.3300 | 27.75% | 35.08% | 66.25 | 92.58 | 9.26% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_5_20 | 155 | 36.2421 | -31.2527 | 25.16% | 50.97% | 10.87 | 42.12 | 6.00% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_crowded | 37 | 149.2845 | -147.9192 | 78.38% | 16.22% | 34.42 | 182.34 | 5.90% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_mid | 208 | 25.9514 | 19.4773 | 8.65% | 54.81% | 103.52 | 84.05 | 5.77% | over_allocated_by_baseline |
| lm_pub_gt_margin_tier_1_2x_atail | 145 | 16.9122 | -10.9114 | 48.97% | 22.07% | 26.09 | 37.01 | 2.62% | under_allocated_by_baseline |
| lm_pub_gt_margin_b_head | 56 | 37.0715 | -24.2458 | 33.93% | 26.79% | 37.75 | 61.99 | 2.22% | under_allocated_by_baseline |
| lm_pub_gt_margin_a_tail | 57 | 17.7028 | -15.9005 | 75.44% | 15.79% | 10.82 | 26.73 | 1.08% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_lt5m | 56 | 17.1763 | -15.3418 | 75.00% | 16.07% | 10.20 | 25.54 | 1.03% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_lt5 | 120 | 4.1292 | -3.5335 | 32.50% | 28.33% | 2.38 | 5.92 | 0.53% | under_allocated_by_baseline |

## Feature Audit

| group | rows | stocks | valid_apps | b_pos | public_final_pct | final_public_shares | pool_public_shares | offer_proxy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all_evaluated | 4942 | 129 | 100.0% | 26.1% | 100.0% | 64.9% | 64.9% | 64.9% |
| high_tier | 1392 | 129 | 100.0% | 92.2% | 100.0% | 68.9% | 68.9% | 68.9% |
| low_mid_public_gt_margin | 687 | 57 | 100.0% | 92.9% | 100.0% | 65.4% | 65.4% | 65.4% |
| v14_active | 435 | 33 | 100.0% | 95.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_top5_stock_rows | 218 | 5 | 100.0% | 33.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_small | 152 | 14 | 100.0% | 94.1% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_mid_large | 283 | 19 | 100.0% | 95.8% | 100.0% | 100.0% | 100.0% | 100.0% |

### V14 Top Contributors

| stock | share | year | high_rows | active | offer_proxy | demand | public | margin | b_pos | valid_apps | base_mae | v14_mae |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 02714 | 54.32% | 2026 | 12 | 12 | 1068412800 | low | 4.90 | 0.00 | true | true | 799.6167 | 224.5528 |
| 06031 | 11.64% | 2025 | 20 | 20 | 1236307380 | low | 51.90 | 0.00 | true | true | 230.9640 | 174.1248 |
| 00501 | 8.33% | 2026 | 16 | 16 | 479984000 | low | 8.30 | 0.00 | true | true | 106.2163 | 39.9619 |
| 03881 | 5.66% | 2025 | 11 | 11 | 142230400 | low | 21.60 | 0.00 | true | true | 255.0060 | 189.5001 |
| 02259 | 4.60% | 2025 | 18 | 17 | 2498426569 | mid | 239.70 | 0.00 | true | true | 96.4688 | 65.8601 |

Feature warnings:
- high_tier final_public_offer_shares coverage 68.9%
- high_tier margin_subscription_multiple coverage 0.6%
- low_mid_public_gt_margin final_public_offer_shares coverage 65.4%
- low_mid_public_gt_margin margin_subscription_multiple coverage 0.3%
- v14_active margin_subscription_multiple coverage 0.0%
- v14_top5_stock_rows b_position coverage 33.0%
- v14_top5_stock_rows margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_small margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_mid_large margin_subscription_multiple coverage 0.0%

Recommendation: feature completeness is insufficient for allocation promotion; prioritize real B-position, margin subscription coverage, and final/pool public shares before another alpha round

## Overfit Guard

- pass: `false`
- reason: `single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- active_ratio: `0.0880`
- high_tier_active_ratio: `0.3125`
- single_stock_contribution_max: `0.5432`
- top5_stock_contribution: `0.8455`
