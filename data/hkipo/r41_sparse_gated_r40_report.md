# HKIPO Return Model v1.8 R41 Sparse Gated R40

- model_key: `r41_sparse_gated_r40_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `loss_avoidance_below_0_50;active_rows_above_70`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |
| r41_sparse_gated_r40_alpha | 147 | 0.3992 | 0.7687 | 0.4522 | 0.6875 | 0.4375 | 365.40 |

## Sparse Gate

- active_rows: `80`
- preserves_r40_ev_rank: `true`
- preserves_r40_top_k: `true`
- preserves_r40_loss_avoidance: `false`
- repairs_direction_accuracy: `true`
- repairs_net_error_hkd: `true`
- beats_r39: `true`
- beats_market_regime_prior_v2: `true`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 12 |
| same_batch_capital_competition_alpha | 60 |
| topk_boundary_correction | 40 |

## Boundary Diagnosis

R39 Top-K 边界共 missed_winners=19 false_positives=19 boundary_k±2=90；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。
