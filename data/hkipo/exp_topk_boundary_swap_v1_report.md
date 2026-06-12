# HKIPO Return Experiment: Top-K Boundary Swap

- model_key: `exp_topk_boundary_swap_v1`
- promotion_target: `R44`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `false`
- absolute_r39_guard_reason: `net_error_hkd_worse_than_r39`
- r44_promotion_candidate: `false`
- r44_promotion_guard_reason: `net_error_hkd_worse_than_r39`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |
| r41_sparse_gated_r40_alpha | 163 | 0.4095 | 0.7669 | 0.5506 | 0.7143 | 0.4412 | 453.13 |
| exp_topk_boundary_swap_v1 | 163 | 0.4095 | 0.7669 | 0.4506 | 0.6571 | 0.5000 | 489.19 |

## Boundary Swap Diagnostics

- batch_count: `35`
- swap_count: `1`
- adjusted_rows: `9`
- r41_selected_negative_ipo_count: `9`
- exp_selected_negative_ipo_count: `9`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `2`
- top_k_overlap_with_r41: `0.9429`
- top_k_overlap_with_actual: `0.6571`
