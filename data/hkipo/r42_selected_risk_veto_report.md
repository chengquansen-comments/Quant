# HKIPO Return Model v1.9 R42 Selected Risk Veto

- model_key: `r42_selected_risk_veto_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `ev_rank_below_0_45;net_error_hkd_above_380`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |
| r41_sparse_gated_r40_alpha | 147 | 0.3992 | 0.7687 | 0.4522 | 0.6875 | 0.4375 | 365.40 |
| r42_selected_risk_veto_alpha | 147 | 0.3992 | 0.7687 | 0.3955 | 0.6875 | 0.5000 | 390.23 |

## Selected Risk Veto

- active_rows: `31`
- repairs_loss_avoidance: `true`
- repairs_active_rows: `true`
- preserves_r41_top_k: `true`
- preserves_r41_ev_rank: `false`
- preserves_r41_net_error: `false`
- preserves_r41_direction_accuracy: `true`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 31 |
| same_batch_capital_competition_alpha | 45 |
| selected_risk_veto | 31 |
| topk_boundary_correction | 40 |

## Selection Diagnostics

- r41_selected_negative_ipo_count: `9`
- r42_selected_negative_ipo_count: `9`
- removed_false_positives_count: `0`
- sacrificed_winners_count: `0`
- selected_risk_veto_trigger_count: `31`
- top_k_overlap_with_r41: `1.0000`
- top_k_overlap_with_actual: `0.6875`
