# HKIPO Return Model v1.7 R40 Breakthrough Alpha

- model_key: `r40_topk_boundary_demand_batch_tail_alpha`
- mode: `walk_forward`
- leakage_guard_pass: `true`
- promotion_candidate: `false`
- promotion_reason: `expected_net_profit_error_hkd_worse_than_r39;direction_accuracy_more_than_2ppt_below_r39`

## Baselines

| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |
|---|---:|---:|---:|---:|---:|---:|---:|
| r39_baseline | 163 | 0.4137 | 0.7669 | 0.3531 | 0.6143 | 0.3235 | 452.63 |
| r31_baseline | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| r29_baseline | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00 |
| market_regime_prior_v2 | 163 | 0.4619 | 0.7362 | 0.2886 | 0.6000 | 0.2353 | 456.16 |
| r40_topk_boundary_demand_batch_tail_alpha | 163 | 0.4216 | 0.7423 | 0.5494 | 0.6857 | 0.5882 | 535.78 |

## Top-K Boundary

R39 Top-K 边界共 missed_winners=17 false_positives=17 boundary_k±2=98；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。

| model | selected_top_k | actual_top_k | missed_winners | false_positives | boundary_k±2 | hit_rate |
|---|---:|---:|---:|---:|---:|---:|
| r39_baseline | 43 | 43 | 17 | 17 | 98 | 0.6047 |
| r31_baseline | 0 | 0 | 0 | 0 | 0 | 0.0000 |
| r29_baseline | 0 | 0 | 0 | 0 | 0 | 0.0000 |

## R40 Alpha

- active_samples: `155`
- beats_r39: `true`
- beats_r31: `false`
- beats_r29: `false`
- beats_market_regime_prior_v2: `true`
- next_alpha_direction: `same_batch_rank_and_capital_competition_alpha`

### Component Activation

| component | count |
|---|---:|
| break_probability_penalty | 156 |
| demand_conviction_alpha | 153 |
| same_batch_capital_competition_alpha | 96 |
| tail_probability_bonus | 122 |
| topk_boundary_correction | 48 |
