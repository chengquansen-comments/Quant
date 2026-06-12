# HKIPO Return Experiment: Rank Score Sidecar

- model_key: `exp_rank_score_sidecar_v1`
- promotion_target: `R44`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- absolute_r39_pass: `false`
- absolute_r39_guard_reason: `ev_rank_lift_below_20pct_vs_r39;top_k_lift_below_5pct_vs_r39;net_error_hkd_worse_than_r39;same_batch_best_pick_below_r39`
- overfit_guard_pass: `false`
- overfit_guard_reason: `sacrificed_winners_exceed_removed_false_positives`
- r44_promotion_candidate: `false`
- r44_promotion_guard_reason: `ev_rank_below_0_45;top_k_below_0_6562;net_error_hkd_worse_than_r39`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |
| r41_sparse_gated_r40_alpha | 163 | 0.4095 | 0.7669 | 0.5506 | 0.7143 | 0.4412 | 453.13 |
| exp_rank_score_sidecar_v1 | 163 | 0.4095 | 0.7669 | 0.3894 | 0.6429 | 0.5882 | 454.90 |

## Diagnostics

- batch_count: `35`
- risk_penalty_count: `35`
- tail_bonus_count: `0`
- adjusted_rows: `35`
- active_batch_count: `35`
- max_adjusted_rows_per_batch: `1`
- r41_selected_negative_ipo_count: `9`
- exp_selected_negative_ipo_count: `9`
- removed_false_positives_count: `2`
- sacrificed_winners_count: `3`
- top_k_overlap_with_r41: `0.8714`
- top_k_overlap_with_actual: `0.6429`
