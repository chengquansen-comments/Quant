# HKIPO Return Model R44 Promotion Round

- model_key: `r44_promotion_candidate`
- source_experiment_key: `exp_rank_score_sidecar_v1`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `false`
- overfit_guard_pass: `false`
- beats_r39: `false`
- beats_market_regime_prior_v2: `true`
- promotion_candidate: `false`
- promotion_reason: `does_not_absolutely_dominate_r39;overfit_guard_failed:sacrificed_winners_exceed_removed_false_positives;ev_rank_below_0_45;top_k_below_r41_0_6875;net_error_worse_than_r39;net_error_above_r39_reference_370_31;sacrificed_winners_exceed_removed_false_positives`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| r31_baseline | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| r29_baseline | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |
| r41_sparse_gated_r40_alpha | 163 | 0.4095 | 0.7669 | 0.5506 | 0.7143 | 0.4412 | 453.13 |
| r44_promotion_candidate | 163 | 0.4095 | 0.7669 | 0.3894 | 0.6429 | 0.5882 | 454.90 |

## Promotion Diagnostics

- adjusted_rows: `35`
- active_batch_count: `35`
- max_adjusted_rows_per_batch: `1`
- risk_penalty_count: `35`
- tail_bonus_count: `0`
- r41_selected_negative_ipo_count: `9`
- r44_selected_negative_ipo_count: `9`
- removed_false_positives_count: `2`
- sacrificed_winners_count: `3`
- top_k_overlap_with_r41: `0.8714`
- top_k_overlap_with_actual: `0.6429`

## Next Step

If this report remains stable after segmented/rolling-window review, freeze the R44 param_pack and create a return challenger gene_records row; do not activate champion automatically.
