# HKIPO Return Experiment: Rank Score Sidecar

- model_key: `exp_rank_score_sidecar_v1`
- promotion_target: `R44`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `true`
- absolute_r39_guard_reason: `absolute_r39_guard_pass`
- overfit_guard_pass: `true`
- overfit_guard_reason: `overfit_guard_pass`
- r44_promotion_candidate: `true`
- r44_promotion_guard_reason: `r44_promotion_target_guard_pass`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |
| r41_sparse_gated_r40_alpha | 147 | 0.3992 | 0.7687 | 0.4522 | 0.6875 | 0.4375 | 365.40 |
| exp_rank_score_sidecar_v1 | 147 | 0.3992 | 0.7687 | 0.4634 | 0.7031 | 0.5938 | 363.82 |

## Diagnostics

- batch_count: `32`
- risk_penalty_count: `32`
- tail_bonus_count: `0`
- adjusted_rows: `32`
- active_batch_count: `32`
- max_adjusted_rows_per_batch: `1`
- r41_selected_negative_ipo_count: `9`
- exp_selected_negative_ipo_count: `8`
- removed_false_positives_count: `4`
- sacrificed_winners_count: `2`
- top_k_overlap_with_r41: `0.8281`
- top_k_overlap_with_actual: `0.7031`
