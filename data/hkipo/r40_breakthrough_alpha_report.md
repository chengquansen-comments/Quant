# HKIPO Return Model v1.7 R40 Breakthrough Alpha

- model_key: `r40_topk_boundary_demand_batch_tail_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `expected_net_profit_error_hkd_worse_than_r39;direction_accuracy_more_than_2ppt_below_r39`

## Baselines

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 147 | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| r31_baseline | 147 | 0.4821 | 0.7551 | 0.1451 | 0.5312 | 0.0000 | 515.73 |
| r29_baseline | 147 | 0.5073 | 0.7619 | 0.1138 | 0.5312 | 0.0000 | 574.50 |
| market_regime_prior_v2 | 147 | 0.4719 | 0.7755 | 0.4125 | 0.6562 | 0.4062 | 422.78 |
| r40_topk_boundary_demand_batch_tail_alpha | 147 | 0.4073 | 0.7483 | 0.5071 | 0.6562 | 0.5625 | 441.06 |

## Top-K Boundary

R39 Top-K 边界共 missed_winners=19 false_positives=19 boundary_k±2=90；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。

| model | selected_top_k | actual_top_k | missed_winners | false_positives | boundary_k±2 | hit_rate |
|---|---:|---:|---:|---:|---:|---:|
| r39_baseline | 40 | 40 | 19 | 19 | 90 | 0.5250 |
| r31_baseline | 40 | 40 | 19 | 19 | 90 | 0.5250 |
| r29_baseline | 40 | 40 | 19 | 19 | 90 | 0.5250 |

## R40 Alpha

- active_samples: `141`
- beats_r39: `true`
- beats_r31: `true`
- beats_r29: `true`
- beats_market_regime_prior_v2: `false`
- next_alpha_direction: `same_batch_rank_and_capital_competition_alpha`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 145 |
| demand_conviction_alpha | 143 |
| same_batch_capital_competition_alpha | 89 |
| tail_probability_bonus | 108 |
| topk_boundary_correction | 42 |
