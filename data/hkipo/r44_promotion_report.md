# HKIPO Return Model R44 Promotion Round

- model_key: `r44_promotion_candidate`
- source_experiment_key: `exp_rank_score_sidecar_v1`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `true`
- overfit_guard_pass: `true`
- beats_r39: `true`
- beats_market_regime_prior_v2: `true`
- promotion_candidate: `true`
- promotion_reason: `r44_formal_promotion_guard_pass`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| r31_baseline | 147 | 0.4821 | 0.7551 | 0.1451 | 0.5312 | 0.0000 | 515.73 |
| r29_baseline | 147 | 0.5073 | 0.7619 | 0.1138 | 0.5312 | 0.0000 | 574.50 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |
| r41_sparse_gated_r40_alpha | 147 | 0.3992 | 0.7687 | 0.4522 | 0.6875 | 0.4375 | 365.40 |
| r44_promotion_candidate | 147 | 0.3992 | 0.7687 | 0.4634 | 0.7031 | 0.5938 | 363.82 |

## Promotion Diagnostics

- adjusted_rows: `32`
- active_batch_count: `32`
- max_adjusted_rows_per_batch: `1`
- risk_penalty_count: `32`
- tail_bonus_count: `0`
- r41_selected_negative_ipo_count: `9`
- r44_selected_negative_ipo_count: `8`
- removed_false_positives_count: `4`
- sacrificed_winners_count: `2`
- top_k_overlap_with_r41: `0.8281`
- top_k_overlap_with_actual: `0.7031`

## Next Step

If this report remains stable after segmented/rolling-window review, freeze the R44 param_pack and create a return challenger gene_records row; do not activate champion automatically.
