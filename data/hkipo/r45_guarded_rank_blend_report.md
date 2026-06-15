# HKIPO Return Model R45 Rank-Preserving EV Calibration

- model_key: `r45_guarded_rank_blend`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- best_variant: `r45_ev_scale_95`
- absolute_r39_pass: `true`
- absolute_r39_guard_reason: `absolute_r39_guard_pass`
- r45_guard_pass: `true`
- r45_guard_reason: `r45_candidate_guard_pass`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 170 | 0.4286 | 0.7706 | 0.3925 | 0.6528 | 0.3143 | 472.33 |
| market_regime_prior_v2 | 170 | 0.4404 | 0.7000 | 0.2861 | 0.6389 | 0.2571 | 433.29 |
| r40_topk_boundary_demand_batch_tail_alpha | 170 | 0.4325 | 0.7412 | 0.5869 | 0.7083 | 0.5429 | 518.48 |
| r41_sparse_gated_r40_alpha | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 455.17 |
| r45_blend_90 | 170 | 0.4225 | 0.7706 | 0.5556 | 0.7083 | 0.4286 | 454.68 |
| r45_blend_95 | 170 | 0.4225 | 0.7706 | 0.5540 | 0.7083 | 0.4286 | 455.14 |
| r45_blend_99 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 455.16 |
| r45_blend_995 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 455.17 |
| r45_ev_scale_95 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 444.45 |
| r45_ev_scale_97 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 448.74 |
| r45_ev_scale_98 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 450.88 |
| r45_ev_scale_99 | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 453.03 |
| r45_guarded_blend_95 | 170 | 0.4225 | 0.7706 | 0.4861 | 0.6806 | 0.4571 | 455.07 |
| r45_guarded_blend_97 | 170 | 0.4225 | 0.7706 | 0.5000 | 0.7083 | 0.4571 | 455.80 |

## Variant Diagnostics

### r45_blend_90

- adjusted_rows: `3`
- active_batch_count: `3`
- risk_penalty_count: `3`
- tail_bonus_count: `0`
- removed_false_positives_count: `1`
- sacrificed_winners_count: `2`
- top_k_overlap_with_r41: `0.9167`
- top_k_overlap_with_actual: `0.7083`

### r45_blend_95

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `1`
- top_k_overlap_with_r41: `0.9722`
- top_k_overlap_with_actual: `0.7083`

### r45_blend_99

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_blend_995

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_ev_scale_95

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_ev_scale_97

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_ev_scale_98

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_ev_scale_99

- adjusted_rows: `0`
- active_batch_count: `0`
- risk_penalty_count: `0`
- tail_bonus_count: `0`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.7361`

### r45_guarded_blend_95

- adjusted_rows: `16`
- active_batch_count: `16`
- risk_penalty_count: `16`
- tail_bonus_count: `0`
- removed_false_positives_count: `3`
- sacrificed_winners_count: `4`
- top_k_overlap_with_r41: `0.8333`
- top_k_overlap_with_actual: `0.6806`

### r45_guarded_blend_97

- adjusted_rows: `17`
- active_batch_count: `17`
- risk_penalty_count: `17`
- tail_bonus_count: `0`
- removed_false_positives_count: `3`
- sacrificed_winners_count: `3`
- top_k_overlap_with_r41: `0.8611`
- top_k_overlap_with_actual: `0.7083`

## Next Step

Treat R45 as a research-only EV calibration candidate. The current best variant preserves R41 ranking and TopK selection, so it improves expected-net-profit calibration rather than live selection behavior. If this remains stable in a segmented review, add a frozen param_pack/score-calibration variant; do not promote or publish automatically.
