# HKIPO Allocation Alpha Research

- baseline: `current_allocation_champion:A46:residual_surface_production`
- rows: `5586`
- high_tier_rows: `1572`
- best_candidate: `exp_cluster_low_mid_public_margin_uplift_v11`
- promotion_candidate: `false`
- promotion_reason: `high_tier_lots_mae_not_improved_8pct;high_tier_amount_error_not_improved_8pct;stability_guard_failed:drop_top1_high_tier_mae_not_improved_5pct;drop_top5_high_tier_mae_not_improved_3pct;overfit_guard_failed:single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- leakage_guard_pass: `true`

## Metrics

| model | count | lots_mae | amount_err_hkd | under_pred | one_lot_acc | high_lots_mae | high_amount_err | active | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 5586 | 30.6614 | 208616.31 | 93.38% | 81.56% | 105.9248 | 728728.81 | 0 | - |
| exp_sparse_high_tier_boundary_alpha_v1 | 5586 | 30.0796 | 205726.47 | 87.54% | 84.39% | 103.9580 | 718886.01 | 1856 | false |
| exp_demand_divergence_curve_v1 | 5586 | 30.9582 | 210140.96 | 94.43% | 80.49% | 106.9933 | 734237.10 | 1818 | false |
| exp_same_batch_capital_pressure_v1 | 5586 | 30.6054 | 208331.47 | 92.96% | 81.40% | 105.7704 | 727949.06 | 975 | false |
| exp_sparse_high_tier_alpha_combo_v1 | 5586 | 30.2735 | 206696.31 | 89.35% | 83.12% | 104.6338 | 722314.03 | 1751 | false |
| exp_sparse_boundary_demand_veto_v2 | 5586 | 30.7293 | 208880.61 | 93.41% | 81.56% | 106.1662 | 729667.98 | 199 | false |
| exp_sparse_low_mid_demand_veto_v3 | 5586 | 30.6958 | 208768.90 | 93.38% | 81.56% | 106.0471 | 729271.04 | 190 | false |
| exp_sparse_low_mid_demand_veto_v4 | 5586 | 30.7227 | 208901.84 | 93.41% | 81.56% | 106.1426 | 729743.41 | 198 | false |
| exp_sparse_low_mid_demand_veto_v5 | 5586 | 30.7601 | 209077.56 | 93.43% | 81.56% | 106.2758 | 730367.82 | 205 | false |
| exp_sparse_high_tier_under_alloc_uplift_v6 | 5586 | 30.6143 | 208334.02 | 93.38% | 81.56% | 105.7576 | 727725.73 | 3 | false |
| exp_sparse_high_tier_under_alloc_uplift_v7 | 5586 | 30.0328 | 205938.44 | 93.38% | 81.56% | 103.6913 | 719213.16 | 29 | false |
| exp_sparse_high_tier_under_alloc_combo_v8 | 5586 | 30.1354 | 206418.85 | 93.38% | 81.56% | 104.0558 | 720920.29 | 220 | false |
| exp_low_mid_high_tier_surface_uplift_v9 | 5586 | 30.3201 | 207132.29 | 93.38% | 81.56% | 104.7120 | 723455.44 | 31 | false |
| exp_low_mid_high_tier_surface_uplift_v10 | 5586 | 30.2712 | 206870.30 | 93.38% | 81.56% | 104.5384 | 722524.50 | 31 | false |
| exp_cluster_low_mid_public_margin_uplift_v11 | 5586 | 30.0506 | 205547.30 | 93.13% | 81.56% | 103.7543 | 717823.27 | 632 | false |
| exp_cluster_low_mid_uncrowded_uplift_v12 | 5586 | 30.6226 | 208432.60 | 93.38% | 81.56% | 105.7871 | 728076.00 | 15 | false |
| exp_cluster_offer_proxy_router_v13 | 5586 | 30.7770 | 209491.03 | 93.38% | 81.56% | 106.3357 | 731837.06 | 376 | false |
| exp_cluster_offer_proxy_router_v14 | 5586 | 30.8367 | 209886.78 | 93.34% | 81.56% | 106.5477 | 733243.33 | 376 | false |
| exp_cluster_offer_proxy_router_capped_v15 | 5586 | 30.6516 | 209074.81 | 93.36% | 81.56% | 105.8900 | 730358.08 | 376 | false |
| exp_cluster_offer_proxy_router_capped_v16 | 5586 | 30.6865 | 209301.32 | 93.34% | 81.56% | 106.0142 | 731162.96 | 376 | false |

## Boundary Diagnostics

- a_tail_rows: `144`, baseline_mae: `11.2745`, best_mae: `10.9755`
- b_head_rows: `143`, baseline_mae: `31.0821`, best_mae: `30.8524`
- boundary_rows: `849`, baseline_mae: `28.6186`, best_mae: `28.3441`

## Ladder Mapping Diagnostics

- mode: `result_ladder_observations_to_live_tier_interval_mapping`
- warning: `allotment result ladder rows are observations, not a guaranteed live subscription tier menu; mapping can be 1:1 or 1:N`
- stocks: `150`
- result_rows: `5810`
- sparse_ladder_stocks: `3`
- wide_amount_gap_stocks: `106`
- flat_outcome_region_stocks: `144`
- boundary_gap_stocks: `59`
- max_adjacent_lots_ratio: `200.0000`
- max_adjacent_amount_gap_hkd: `417206400.00`

| stock | rows | min_lots | max_lots | a_tail | b_head | max_lots_ratio | max_amount_gap | boundary_gap | flat_pairs | score | recommendation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 02476 | 40 | 1 | 37507 | 200 | 300 | 2.00 | 367436916 | 2098800 | 29 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 03750 | 33 | 1 | 44210 | 100 | 200 | 2.22 | 263000000 | 2630000 | 10 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 06031 | 47 | 1 | 145106 | 1000 | 1500 | 2.00 | 213000000 | 2130000 | 16 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 09973 | 43 | 1 | 148698 | 1000 | 2000 | 2.00 | 153750000 | 3075000 | 18 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 09980 | 40 | 1 | 20445 | 200 | 300 | 2.00 | 135036000 | 2480000 | 23 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02788 | 38 | 2 | 50000 | 600 | 1000 | 3.33 | 109900000 | 2198000 | 25 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02579 | 39 | 1 | 26056 | 500 | 1000 | 2.00 | 75180800 | 3400000 | 17 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 00600 | 40 | 1 | 52458 | 1000 | 2000 | 2.00 | 63331560 | 2820000 | 20 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 01828 | 21 | 1 | 45671 | 1000 | 2000 | 5.56 | 59549800 | 3800000 | 8 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02698 | 34 | 1 | 20000 | 500 | 1000 | 3.33 | 52400000 | 2620000 | 31 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 03277 | 43 | 1 | 32647 | 1000 | 2000 | 2.00 | 50436236 | 3988000 | 34 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 06613 | 40 | 1 | 72121 | 1250 | 2500 | 2.00 | 44071956 | 4545000 | 20 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |

Mapping recommendation: use amount-based interpolation/bracket routing for live candidates; exact ApplicationLots lookup is allowed only when the live tier exactly equals an observed result row, otherwise evaluate both neighboring result buckets or aggregate a 1:N interval

## Error Clusters

| cluster | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| high_tier_low_demand | 388 | 308.6044 | -307.9094 | 97.68% | 1.29% | 51.71 | 359.62 | 71.91% | under_allocated_by_baseline |
| low_mid_uncrowded | 466 | 213.4752 | -212.9178 | 97.64% | 1.07% | 23.12 | 236.04 | 59.74% | under_allocated_by_baseline |
| low_mid_public_gt_margin | 798 | 199.4142 | -199.0073 | 95.11% | 2.63% | 25.11 | 224.12 | 95.57% | under_allocated_by_baseline |
| high_tier_non_boundary | 1007 | 142.7248 | -142.1296 | 91.66% | 4.17% | 17.99 | 160.12 | 86.31% | under_allocated_by_baseline |
| high_tier_same_batch_uncrowded | 866 | 115.6913 | -114.9231 | 94.00% | 3.23% | 12.91 | 127.83 | 60.17% | under_allocated_by_baseline |
| high_tier_mid_demand | 414 | 110.0266 | -109.8936 | 92.75% | 3.86% | 3.90 | 113.79 | 27.36% | under_allocated_by_baseline |
| high_tier_public_gt_margin | 1568 | 102.2684 | -101.7937 | 92.60% | 3.76% | 13.15 | 114.94 | 96.30% | under_allocated_by_baseline |
| low_mid_crowded | 40 | 71.7556 | -71.7041 | 97.50% | 2.50% | 2.64 | 74.34 | 1.72% | under_allocated_by_baseline |
| high_tier_boundary | 565 | 40.3361 | -40.0797 | 94.34% | 3.01% | 7.33 | 47.41 | 13.69% | under_allocated_by_baseline |
| b_head | 143 | 31.0821 | -31.0821 | 99.30% | 0.00% | 3.50 | 34.59 | 2.67% | under_allocated_by_baseline |
| a_tail | 144 | 11.2745 | -10.7575 | 84.03% | 9.03% | 6.44 | 17.19 | 0.98% | under_allocated_by_baseline |
| high_tier_same_batch_crowded | 339 | 9.7190 | -9.6714 | 89.09% | 4.72% | 0.65 | 10.32 | 1.98% | under_allocated_by_baseline |
| high_tier_high_demand | 378 | 2.0764 | -1.7407 | 89.95% | 6.35% | 0.79 | 2.53 | 0.47% | under_allocated_by_baseline |
| high_tier_extreme_demand | 392 | 1.1209 | -0.3745 | 90.05% | 3.57% | 0.71 | 1.09 | 0.26% | under_allocated_by_baseline |

## Error Splits

| split | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| lm_pub_gt_margin_non_boundary | 540 | 264.4620 | -263.9957 | 95.19% | 2.41% | 32.67 | 296.67 | 85.76% | under_allocated_by_baseline |
| lm_pub_gt_margin_tier_gte5x_atail | 408 | 337.0311 | -336.4140 | 93.63% | 3.19% | 39.88 | 376.30 | 82.58% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_gte20m | 389 | 343.8746 | -343.2273 | 93.32% | 3.34% | 40.36 | 383.59 | 80.33% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_small | 522 | 237.8974 | -237.4287 | 98.28% | 0.96% | 17.77 | 255.20 | 74.58% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_uncrowded | 466 | 213.4752 | -212.9178 | 97.64% | 1.07% | 23.12 | 236.04 | 59.74% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_mid | 292 | 194.4618 | -194.2464 | 90.75% | 5.14% | 31.37 | 225.61 | 34.10% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_20_100 | 157 | 343.2429 | -342.5192 | 97.45% | 1.27% | 47.28 | 389.80 | 32.36% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_gte100 | 34 | 1198.8338 | -1195.2351 | 97.06% | 2.94% | 283.05 | 1478.29 | 24.48% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_5_20 | 226 | 170.0778 | -169.8692 | 96.02% | 1.33% | 10.04 | 179.91 | 23.08% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_lt5 | 381 | 68.3607 | -68.2515 | 93.44% | 3.94% | 1.89 | 70.15 | 15.64% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_5_20m | 345 | 70.4672 | -70.4672 | 100.00% | 0.00% | 10.99 | 81.46 | 14.60% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_large | 68 | 314.3044 | -314.2944 | 98.53% | 1.47% | 99.65 | 413.95 | 12.84% | under_allocated_by_baseline |
| lm_pub_gt_margin_tier_2_5x_atail | 217 | 77.1638 | -77.1638 | 100.00% | 0.00% | 12.41 | 89.57 | 10.06% | under_allocated_by_baseline |
| lm_pub_gt_margin_boundary | 258 | 63.2677 | -62.9850 | 94.96% | 3.10% | 9.28 | 72.27 | 9.80% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_mid | 208 | 65.2760 | -64.8943 | 86.06% | 7.21% | 19.15 | 84.05 | 8.15% | under_allocated_by_baseline |
| lm_pub_gt_margin_tier_1_2x_atail | 173 | 28.2039 | -27.7823 | 92.49% | 4.62% | 6.19 | 33.97 | 2.93% | under_allocated_by_baseline |
| lm_pub_gt_margin_b_head | 65 | 54.4201 | -54.4201 | 100.00% | 0.00% | 4.97 | 59.39 | 2.12% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_crowded | 40 | 71.7556 | -71.7041 | 97.50% | 2.50% | 2.64 | 74.34 | 1.72% | under_allocated_by_baseline |
| lm_pub_gt_margin_a_tail | 66 | 17.3038 | -16.1988 | 80.30% | 12.12% | 8.38 | 24.58 | 0.69% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_lt5m | 64 | 16.4707 | -15.3311 | 79.69% | 12.50% | 8.49 | 23.82 | 0.63% | under_allocated_by_baseline |

## Feature Audit

| group | rows | stocks | valid_apps | b_pos | public_final_pct | final_public_shares | pool_public_shares | offer_proxy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all_evaluated | 5586 | 144 | 100.0% | 26.0% | 100.0% | 60.4% | 60.4% | 60.4% |
| high_tier | 1572 | 144 | 100.0% | 92.2% | 100.0% | 63.4% | 63.4% | 63.4% |
| low_mid_public_gt_margin | 798 | 66 | 100.0% | 93.0% | 100.0% | 54.6% | 54.6% | 54.6% |
| v14_active | 376 | 33 | 100.0% | 94.1% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_top5_stock_rows | 199 | 5 | 100.0% | 23.6% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_small | 147 | 15 | 100.0% | 93.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_mid_large | 229 | 18 | 100.0% | 94.8% | 100.0% | 100.0% | 100.0% | 100.0% |

### V14 Top Contributors

| stock | share | year | high_rows | active | offer_proxy | demand | public | margin | b_pos | valid_apps | base_mae | v14_mae |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 02715 | 23.74% | 2026 | 12 | 12 | 148654080 | low | 18.70 | 0.00 | true | true | 281.4096 | 261.5652 |
| 03317 | 15.12% | 2025 | 8 | 8 | 108000000 | low | 6.20 | 0.00 | true | true | 448.8717 | 429.9117 |
| 02726 | 14.38% | 2026 | 11 | 11 | 163901805 | low | 49.70 | 0.00 | true | true | 63.3567 | 50.2426 |
| 03881 | 13.27% | 2025 | 11 | 11 | 142230400 | low | 21.60 | 0.00 | true | true | 503.7998 | 491.7017 |
| 02581 | 12.89% | 2025 | 7 | 7 | 62578000 | low | 5.30 | 0.00 | true | true | 525.2098 | 506.7452 |

Feature warnings:
- high_tier final_public_offer_shares coverage 63.4%
- high_tier margin_subscription_multiple coverage 0.3%
- low_mid_public_gt_margin final_public_offer_shares coverage 54.6%
- low_mid_public_gt_margin margin_subscription_multiple coverage 0.3%
- v14_active margin_subscription_multiple coverage 0.0%
- v14_top5_stock_rows b_position coverage 23.6%
- v14_top5_stock_rows margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_small margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_mid_large margin_subscription_multiple coverage 0.0%

Recommendation: feature completeness is insufficient for allocation promotion; prioritize real B-position, margin subscription coverage, and final/pool public shares before another alpha round

## Overfit Guard

- pass: `false`
- reason: `single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- active_ratio: `0.1131`
- high_tier_active_ratio: `0.4020`
- single_stock_contribution_max: `0.3054`
- top5_stock_contribution: `0.5461`
