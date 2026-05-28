# HKIPO Return Experiment: Top-K Boundary Swap

- model_key: `exp_topk_boundary_swap_v1`
- promotion_target: `R44`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `false`
- absolute_r39_guard_reason: `net_error_hkd_worse_than_r39`
- r44_promotion_candidate: `false`
- r44_promotion_guard_reason: `ev_rank_below_0_45;loss_avoidance_below_0_50;net_error_hkd_worse_than_r39`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |
| r41_sparse_gated_r40_alpha | 147 | 0.3992 | 0.7687 | 0.4522 | 0.6875 | 0.4375 | 365.40 |
| exp_topk_boundary_swap_v1 | 147 | 0.3992 | 0.7687 | 0.3897 | 0.6562 | 0.4375 | 407.77 |

## Boundary Swap Diagnostics

- batch_count: `32`
- swap_count: `1`
- adjusted_rows: `5`
- r41_selected_negative_ipo_count: `9`
- exp_selected_negative_ipo_count: `9`
- removed_false_positives_count: `1`
- sacrificed_winners_count: `2`
- top_k_overlap_with_r41: `0.9062`
- top_k_overlap_with_actual: `0.6562`
