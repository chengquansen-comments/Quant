# HKIPO Return Model v1.8 R41 Sparse Gated R40

- model_key: `r41_sparse_gated_r40_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `loss_avoidance_below_0_50;net_error_hkd_above_400;active_rows_above_70`

## Metrics

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 170 | 0.4286 | 0.7706 | 0.3925 | 0.6528 | 0.3143 | 472.33 |
| market_regime_prior_v2 | 170 | 0.4404 | 0.7000 | 0.2861 | 0.6389 | 0.2571 | 433.29 |
| r40_topk_boundary_demand_batch_tail_alpha | 170 | 0.4325 | 0.7412 | 0.5869 | 0.7083 | 0.5429 | 518.48 |
| r41_sparse_gated_r40_alpha | 170 | 0.4225 | 0.7706 | 0.5679 | 0.7361 | 0.4286 | 455.17 |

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
| same_batch_capital_competition_alpha | 65 |
| topk_boundary_correction | 44 |

## Boundary Diagnosis

R39 Top-K 边界共 missed_winners=16 false_positives=16 boundary_k±2=100；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。
