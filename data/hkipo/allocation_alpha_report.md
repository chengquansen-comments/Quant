# HKIPO Allocation Alpha Research

- baseline: `current_allocation_champion:A46:allocation_b_curve_expert`
- rows: `4942`
- high_tier_rows: `1392`
- best_candidate: `exp_sparse_low_mid_demand_veto_v4`
- promotion_candidate: `false`
- promotion_reason: `high_tier_lots_mae_not_improved_8pct;high_tier_amount_error_not_improved_8pct;stability_guard_failed:drop_top1_high_tier_mae_not_improved_5pct;drop_top5_high_tier_mae_not_improved_3pct;overfit_guard_failed:single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- leakage_guard_pass: `true`

## Metrics

| model | count | lots_mae | amount_err_hkd | under_pred | one_lot_acc | high_lots_mae | high_amount_err | active | guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 4942 | 19.8294 | 100759.84 | 71.08% | 86.26% | 67.2574 | 344878.12 | 0 | - |
| exp_sparse_high_tier_boundary_alpha_v1 | 4942 | 20.9853 | 108239.55 | 65.94% | 86.69% | 71.4998 | 372125.91 | 1643 | false |
| exp_demand_divergence_curve_v1 | 4942 | 18.9986 | 94719.75 | 73.88% | 85.88% | 64.3276 | 323546.05 | 1639 | false |
| exp_same_batch_capital_pressure_v1 | 4942 | 19.8248 | 100725.97 | 70.42% | 86.20% | 67.2793 | 344964.37 | 861 | false |
| exp_sparse_high_tier_alpha_combo_v1 | 4942 | 20.3722 | 104001.96 | 67.54% | 86.81% | 69.3096 | 357040.21 | 1608 | false |
| exp_sparse_boundary_demand_veto_v2 | 4942 | 19.7586 | 99022.42 | 73.11% | 86.26% | 67.0061 | 338709.78 | 765 | false |
| exp_sparse_low_mid_demand_veto_v3 | 4942 | 19.5810 | 98300.89 | 71.27% | 86.26% | 66.3753 | 336148.12 | 591 | false |
| exp_sparse_low_mid_demand_veto_v4 | 4942 | 19.4577 | 96860.85 | 71.59% | 86.26% | 65.9379 | 331035.57 | 600 | false |
| exp_sparse_low_mid_demand_veto_v5 | 4942 | 19.4211 | 95480.56 | 72.46% | 86.26% | 65.8078 | 326135.14 | 602 | false |
| exp_sparse_high_tier_under_alloc_uplift_v6 | 4942 | 19.8270 | 100745.43 | 71.08% | 86.26% | 67.2488 | 344826.94 | 1 | false |
| exp_sparse_high_tier_under_alloc_uplift_v7 | 4942 | 19.8250 | 100734.31 | 71.08% | 86.26% | 67.2417 | 344787.45 | 2 | false |
| exp_sparse_high_tier_under_alloc_combo_v8 | 4942 | 19.6712 | 99250.11 | 71.17% | 86.26% | 66.6956 | 339518.13 | 602 | false |
| exp_low_mid_high_tier_surface_uplift_v9 | 4942 | 21.4944 | 107249.46 | 71.08% | 86.26% | 73.1686 | 367918.14 | 30 | false |
| exp_low_mid_high_tier_surface_uplift_v10 | 4942 | 21.5103 | 107211.96 | 71.08% | 86.26% | 73.2250 | 367784.98 | 30 | false |
| exp_cluster_low_mid_public_margin_uplift_v11 | 4942 | 22.4096 | 117016.07 | 70.66% | 86.26% | 76.4180 | 402592.39 | 630 | false |
| exp_cluster_low_mid_uncrowded_uplift_v12 | 4942 | 20.0180 | 101657.04 | 71.08% | 86.26% | 67.9271 | 348063.44 | 15 | false |
| exp_cluster_offer_proxy_router_v13 | 4942 | 18.4862 | 93581.98 | 71.17% | 86.26% | 62.4888 | 319394.66 | 415 | false |
| exp_cluster_offer_proxy_router_v14 | 4942 | 18.1561 | 91705.83 | 71.21% | 86.26% | 61.3166 | 312733.77 | 415 | false |
| exp_cluster_offer_proxy_router_capped_v15 | 4942 | 19.5432 | 98162.04 | 71.21% | 86.26% | 66.2413 | 335655.17 | 415 | false |
| exp_cluster_offer_proxy_router_capped_v16 | 4942 | 19.4518 | 97376.93 | 71.19% | 86.26% | 65.9166 | 332867.81 | 415 | false |

## Boundary Diagnostics

- a_tail_rows: `129`, baseline_mae: `11.7776`, best_mae: `11.8582`
- b_head_rows: `128`, baseline_mae: `19.7678`, best_mae: `19.9789`
- boundary_rows: `753`, baseline_mae: `18.6853`, best_mae: `18.9601`

## Ladder Mapping Diagnostics

- mode: `result_ladder_observations_to_live_tier_interval_mapping`
- warning: `allotment result ladder rows are observations, not a guaranteed live subscription tier menu; mapping can be 1:1 or 1:N`
- stocks: `135`
- result_rows: `5149`
- sparse_ladder_stocks: `5`
- wide_amount_gap_stocks: `94`
- flat_outcome_region_stocks: `130`
- boundary_gap_stocks: `54`
- max_adjacent_lots_ratio: `200.0000`
- max_adjacent_amount_gap_hkd: `417206400.00`

| stock | rows | min_lots | max_lots | a_tail | b_head | max_lots_ratio | max_amount_gap | boundary_gap | flat_pairs | score | recommendation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 02476 | 40 | 1 | 37507 | 200 | 300 | 2.00 | 367436916 | 2098800 | 29 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 06031 | 47 | 1 | 145106 | 1000 | 1500 | 2.00 | 213000000 | 2130000 | 16 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 09973 | 43 | 1 | 148698 | 1000 | 2000 | 2.00 | 153750000 | 3075000 | 18 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 09980 | 40 | 1 | 20445 | 200 | 300 | 2.00 | 135036000 | 2480000 | 23 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02788 | 38 | 2 | 50000 | 600 | 1000 | 3.33 | 109900000 | 2198000 | 25 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02579 | 39 | 1 | 26056 | 500 | 1000 | 2.00 | 75180800 | 3400000 | 17 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 00600 | 40 | 1 | 52458 | 1000 | 2000 | 2.00 | 63331560 | 2820000 | 20 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 01828 | 21 | 1 | 45671 | 1000 | 2000 | 5.56 | 59549800 | 3800000 | 8 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 02698 | 34 | 1 | 20000 | 500 | 1000 | 3.33 | 52400000 | 2620000 | 31 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 03277 | 43 | 1 | 32647 | 1000 | 2000 | 2.00 | 50436236 | 3988000 | 34 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 06687 | 40 | 1 | 34083 | 1000 | 2000 | 2.00 | 43093980 | 3060000 | 31 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |
| 03696 | 40 | 1 | 9469 | 400 | 600 | 2.00 | 41714725 | 2405000 | 36 | 5.00 | 1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots |

Mapping recommendation: use amount-based interpolation/bracket routing for live candidates; exact ApplicationLots lookup is allowed only when the live tier exactly equals an observed result row, otherwise evaluate both neighboring result buckets or aggregate a 1:N interval

## Error Clusters

| cluster | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| low_mid_crowded | 37 | 149.2845 | -147.9192 | 78.38% | 16.22% | 34.42 | 182.34 | 5.90% | under_allocated_by_baseline |
| high_tier_low_demand | 366 | 188.5039 | -68.1147 | 34.70% | 38.25% | 286.59 | 354.70 | 73.69% | under_allocated_by_baseline |
| low_mid_uncrowded | 404 | 123.0880 | -61.7205 | 30.69% | 42.57% | 146.18 | 207.90 | 53.12% | under_allocated_by_baseline |
| low_mid_public_gt_margin | 687 | 131.0252 | -57.2842 | 27.80% | 43.81% | 158.46 | 215.74 | 96.15% | under_allocated_by_baseline |
| high_tier_mid_demand | 325 | 73.4264 | -53.1260 | 20.62% | 49.54% | 27.47 | 80.59 | 25.49% | under_allocated_by_baseline |
| high_tier_non_boundary | 891 | 90.9294 | -36.5879 | 33.00% | 45.23% | 111.74 | 148.33 | 86.54% | under_allocated_by_baseline |
| high_tier_same_batch_uncrowded | 761 | 65.7969 | -32.9343 | 40.21% | 38.11% | 78.12 | 111.05 | 53.48% | under_allocated_by_baseline |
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
| lm_pub_gt_margin_offer_proxy_small | 411 | 176.6849 | -133.0216 | 41.12% | 31.14% | 116.58 | 249.60 | 77.56% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_gte100 | 189 | 310.1044 | -65.7413 | 23.28% | 50.26% | 511.88 | 577.62 | 62.60% | mixed |
| lm_pub_gt_margin_batch_uncrowded | 404 | 123.0880 | -61.7205 | 30.69% | 42.57% | 146.18 | 207.90 | 53.12% | under_allocated_by_baseline |
| lm_pub_gt_margin_batch_mid | 246 | 141.3139 | -36.3664 | 15.45% | 50.00% | 197.27 | 233.64 | 37.13% | under_allocated_by_baseline |
| lm_pub_gt_margin_baseline_20_100 | 223 | 113.4149 | -97.1342 | 30.94% | 41.70% | 45.49 | 142.62 | 27.01% | under_allocated_by_baseline |
| lm_pub_gt_margin_amount_5_20m | 296 | 43.1021 | -25.6105 | 30.07% | 31.42% | 61.96 | 87.57 | 13.63% | under_allocated_by_baseline |
| lm_pub_gt_margin_offer_proxy_large | 68 | 176.4543 | 165.6820 | 5.88% | 86.76% | 579.63 | 413.95 | 12.82% | over_allocated_by_baseline |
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
| all_evaluated | 4942 | 129 | 100.0% | 26.1% | 100.0% | 64.0% | 64.0% | 64.0% |
| high_tier | 1392 | 129 | 100.0% | 92.2% | 100.0% | 67.5% | 67.5% | 67.5% |
| low_mid_public_gt_margin | 687 | 57 | 100.0% | 92.9% | 100.0% | 62.4% | 62.4% | 62.4% |
| v14_active | 415 | 32 | 100.0% | 95.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_top5_stock_rows | 216 | 5 | 100.0% | 31.9% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_small | 152 | 14 | 100.0% | 94.1% | 100.0% | 100.0% | 100.0% | 100.0% |
| v14_active_offer_proxy_mid_large | 263 | 18 | 100.0% | 95.8% | 100.0% | 100.0% | 100.0% | 100.0% |

### V14 Top Contributors

| stock | share | year | high_rows | active | offer_proxy | demand | public | margin | b_pos | valid_apps | base_mae | v14_mae |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 02714 | 61.47% | 2026 | 12 | 12 | 1068412800 | low | 4.90 | 0.00 | true | true | 799.6167 | 224.5528 |
| 00501 | 9.43% | 2026 | 16 | 16 | 479984000 | low | 8.30 | 0.00 | true | true | 106.2163 | 39.9619 |
| 03881 | 6.41% | 2025 | 11 | 11 | 142230400 | low | 21.60 | 0.00 | true | true | 255.0060 | 189.5001 |
| 02259 | 5.21% | 2025 | 18 | 17 | 2498426569 | mid | 239.70 | 0.00 | true | true | 96.4688 | 65.8601 |
| 07618 | 4.94% | 2025 | 17 | 17 | 297806100 | low | 59.50 | 0.00 | true | true | 74.7046 | 43.6787 |

Feature warnings:
- high_tier final_public_offer_shares coverage 67.5%
- high_tier margin_subscription_multiple coverage 0.6%
- low_mid_public_gt_margin final_public_offer_shares coverage 62.4%
- low_mid_public_gt_margin margin_subscription_multiple coverage 0.3%
- v14_active margin_subscription_multiple coverage 0.0%
- v14_top5_stock_rows b_position coverage 31.9%
- v14_top5_stock_rows margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_small margin_subscription_multiple coverage 0.0%
- v14_active_offer_proxy_mid_large margin_subscription_multiple coverage 0.0%

Recommendation: feature completeness is insufficient for allocation promotion; prioritize real B-position, margin subscription coverage, and final/pool public shares before another alpha round

## Overfit Guard

- pass: `false`
- reason: `single_stock_contribution_gt_20pct;top5_stock_contribution_gt_50pct`
- active_ratio: `0.1214`
- high_tier_active_ratio: `0.4310`
- single_stock_contribution_max: `0.2087`
- top5_stock_contribution: `0.5709`
