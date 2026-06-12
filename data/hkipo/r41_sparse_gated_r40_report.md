# HKIPO Return Model v1.8 R41 Sparse Gated R40

- model_key: `r41_sparse_gated_r40_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `loss_avoidance_below_0_50;net_error_hkd_above_400;active_rows_above_70`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |
| r41_sparse_gated_r40_alpha | 163 | 0.4095 | 0.7669 | 0.5506 | 0.7143 | 0.4412 | 453.13 |

## Sparse Gate

- active_rows: `90`
- preserves_r40_ev_rank: `true`
- preserves_r40_top_k: `true`
- preserves_r40_loss_avoidance: `false`
- repairs_direction_accuracy: `true`
- repairs_net_error_hkd: `false`
- beats_r39: `true`
- beats_market_regime_prior_v2: `true`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 16 |
| same_batch_capital_competition_alpha | 63 |
| topk_boundary_correction | 46 |

## Boundary Diagnosis

R39 Top-K 边界共 missed_winners=17 false_positives=17 boundary_k±2=98；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。
