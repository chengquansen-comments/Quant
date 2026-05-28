# R39 Return Model Analysis

## Code Path

- Step -> scoreCandidate -> expectedReturn
- gene_records.param_pack -> hkipo.DecodeParams
- gene_records.window_scores -> CalibrationReport JSON decode
- bundle assembly: decision -> return -> allocation

## Target

- target: R39
- role: champion
- return_model_version: 
- leakage_guard_pass: true

## Core Metrics

| model | mae | direction | ev_rank | top_k | loss_avoid | net_err_hkd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| r39_baseline | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| current_production | 0.4041 | 0.7687 | 0.1674 | 0.5156 | 0.3125 | 370.31 |
| market_regime_prior_v2 | 0.5067 | 0.7619 | 0.1138 | 0.5312 | 0.0000 | 573.21 |
| heuristic_rule_baseline | 0.5215 | 0.7755 | 0.0656 | 0.5000 | 0.0000 | 378.58 |
| recent_reference_return | 0.4466 | 0.7755 | 0.1500 | 0.5625 | 0.0938 | 425.84 |

## Error Diagnosis

- overestimate_to_loss_rate: 14.97%
- underestimate_big_winner_rate: 10.20%
- same_batch_top1_miss_rate: 20.69%
- cold_break_failure_rate: 0.00%
- extreme_demand_misjudge_rate: 3.40%
- divergence_break_failure_rate: 0.00%

## Segment Highlights

### market_regime

| bucket | count | mae | bias | over_loss | miss_top | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| hot | 116 | 0.4381 | 0.0020 | 68.00% | 11.21% | 32.00% |
| neutral | 23 | 0.3244 | -0.0144 | 71.43% | 8.70% | 28.57% |
| cold | 8 | 0.1403 | 0.0379 | 0.00% | 0.00% | 0.00% |

### demand_divergence

| bucket | count | mae | bias | over_loss | miss_top | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| extreme_unknown | 39 | 0.6612 | -0.0510 | 100.00% | 25.64% | 0.00% |
| high_unknown | 35 | 0.3844 | -0.0429 | 66.67% | 11.43% | 33.33% |
| mid_unknown | 37 | 0.2940 | 0.0104 | 77.78% | 2.70% | 22.22% |
| low_unknown | 36 | 0.2579 | 0.0918 | 53.33% | 0.00% | 46.67% |

### public_subscription_multiple

| bucket | count | mae | bias | over_loss | miss_top | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| extreme | 39 | 0.6612 | -0.0510 | 100.00% | 25.64% | 0.00% |
| high | 35 | 0.3844 | -0.0429 | 66.67% | 11.43% | 33.33% |
| mid | 37 | 0.2940 | 0.0104 | 77.78% | 2.70% | 22.22% |
| low | 36 | 0.2579 | 0.0918 | 53.33% | 0.00% | 46.67% |

### same_batch_size

| bucket | count | mae | bias | over_loss | miss_top | loss_avoid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| pair | 34 | 0.5046 | 0.0122 | 70.00% | 8.82% | 30.00% |
| 3_to_4 | 41 | 0.4136 | 0.1377 | 83.33% | 12.20% | 16.67% |
| solo | 55 | 0.4061 | -0.0893 | 50.00% | 12.73% | 50.00% |
| 5_plus | 17 | 0.1738 | -0.0558 | 0.00% | 0.00% | 0.00% |

## Challenger Search

| challenger | mae | ev_rank | top_k | loss_avoid | vs_r39 | vs_prior |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| r39_plus_market_state_alpha | 0.4068 | 0.1862 | 0.5469 | 0.3750 | false | false |
| r39_plus_break_tail_guard | 0.4098 | 0.1692 | 0.5156 | 0.3750 | false | false |
| r39_plus_demand_divergence_alpha | 0.4110 | 0.1612 | 0.5312 | 0.3750 | false | false |
| r39_plus_state_residual_alpha_v2 | 0.4133 | 0.1656 | 0.5156 | 0.3438 | false | false |
| r39_plus_hot_extreme_rank_alpha_v3 | 0.4041 | 0.1674 | 0.5156 | 0.3125 | false | false |
| r39_plus_same_batch_rank_alpha | 0.4041 | 0.1674 | 0.5156 | 0.3125 | false | false |
| r39_alpha_combo | 0.4236 | 0.1674 | 0.5156 | 0.3125 | false | false |

## Recommendation

- promotion_recommendation: do_not_promote
- recommendation_reason: ev_rank_correlation_lift_below_20pct; expected_net_profit_error_hkd_worse_than_base
- next_best_alpha_direction: market_state_alpha
