# HKIPO Return Model v1.9 R42 Selected Risk Veto

- model_key: `r42_selected_risk_veto_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `net_error_hkd_above_380;same_batch_capital_competition_alpha_above_45;topk_boundary_correction_outside_35_45`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |
| r41_sparse_gated_r40_alpha | 163 | 0.4095 | 0.7669 | 0.5506 | 0.7143 | 0.4412 | 453.13 |
| r42_selected_risk_veto_alpha | 163 | 0.4095 | 0.7669 | 0.4988 | 0.7143 | 0.5294 | 478.09 |

## Selected Risk Veto

- active_rows: `35`
- repairs_loss_avoidance: `true`
- repairs_active_rows: `true`
- preserves_r41_top_k: `true`
- preserves_r41_ev_rank: `true`
- preserves_r41_net_error: `false`
- preserves_r41_direction_accuracy: `true`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 35 |
| same_batch_capital_competition_alpha | 48 |
| selected_risk_veto | 35 |
| topk_boundary_correction | 46 |

## Selection Diagnostics

- r41_selected_negative_ipo_count: `9`
- r42_selected_negative_ipo_count: `8`
- removed_false_positives_count: `1`
- sacrificed_winners_count: `0`
- selected_risk_veto_trigger_count: `35`
- top_k_overlap_with_r41: `0.9714`
- top_k_overlap_with_actual: `0.7143`
