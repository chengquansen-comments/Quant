# HKIPO A-tail Advantage Model

## Overview

- model_version: HKIPO_A_TAIL_ADVANTAGE_V0_1
- mode: walk_forward
- total_rows: 5149
- observation_count: 134
- skipped_stock_count: 1
- walk_forward_enabled: true
- leakage_guard_enabled: true
- grouped_by_stock_code: true
- start_date: 2025-05-23
- end_date: 2026-05-22

## Model Definition

- target_b_head: 预测甲尾真实/期望获配手数是否高于乙头。
- target_b_second: 预测甲尾真实/期望获配手数是否高于乙二；没有乙二披露时跳过。
- allocated_lots: 优先使用官方 actual_allocated_lots；缺失时用 actual_allocation_rate * application_lots 补算。
- primary_signal: predicted_lots_ratio = 甲尾预测获配手数 / 乙头或乙二预测获配手数。
- ratio_zone: <0.50=乙头/乙二明显优；0.50~0.80=乙头/乙二略优；0.80~1.00=接近倒挂；>=1.00=甲尾优势。
- near_zone: predicted_lots_ratio >= 0.80 表示接近倒挂区；advantage: predicted_lots_ratio >= 1.00。
- binary decision: PredictedAdvantage 使用历史样本内 precision>=50% 约束下 F1 最优 probability window，并要求 predicted_lots_ratio 通过高精度 gate。
- features: rolling public-subscription demand bucket, A-tail/B-head amount gap, B-head amount bucket, public_final_pct bucket.
- method: bucket empirical probability with shrinkage to global prior; insufficient buckets fallback to coarser buckets/global.
- leakage guard: walk-forward mode only uses earlier listing_date samples and excludes the same stock_code.

## Metrics

### A-tail vs B-head

| metric | value |
|---|---:|
| count | 134 |
| positive_count | 23 |
| positive_rate | 17.16% |
| predicted_count | 2 |
| accuracy | 84.33% |
| precision | 100.00% |
| recall | 8.70% |
| f1 | 0.1600 |
| brier_score | 0.146223 |
| mean_probability | 13.33% |
| mean_decision_threshold | 22.43% |
| mean_decision_max_probability | 24.50% |
| mean_decision_lots_ratio_gate | 0.80 |
| ratio_mae | 0.4460 |
| log_ratio_mae | 0.8523 |
| mean_actual_lots_ratio | 0.6913 |
| mean_predicted_lots_ratio | 0.3879 |
| near_zone_threshold | 0.80 |
| near_zone_actual_count | 44 |
| near_zone_predicted_count | 12 |
| near_zone_precision | 50.00% |
| near_zone_recall | 13.64% |
| near_zone_f1 | 0.2143 |

### A-tail vs B-second

| metric | value |
|---|---:|
| count | 129 |
| positive_count | 18 |
| positive_rate | 13.95% |
| predicted_count | 0 |
| accuracy | 86.05% |
| precision | 0.00% |
| recall | 0.00% |
| f1 | 0.0000 |
| brier_score | 0.123088 |
| mean_probability | 9.45% |
| mean_decision_threshold | 22.33% |
| mean_decision_max_probability | 24.50% |
| mean_decision_lots_ratio_gate | 0.80 |
| ratio_mae | 0.3617 |
| log_ratio_mae | 0.8674 |
| mean_actual_lots_ratio | 0.5740 |
| mean_predicted_lots_ratio | 0.3141 |
| near_zone_threshold | 0.80 |
| near_zone_actual_count | 25 |
| near_zone_predicted_count | 2 |
| near_zone_precision | 50.00% |
| near_zone_recall | 4.00% |
| near_zone_f1 | 0.0741 |

## Fallback Distribution

| target | level | count |
|---|---:|---:|
| b_head | demand_amount_gap | 13 |
| b_head | demand_only | 43 |
| b_head | exact_bucket | 36 |
| b_head | global | 42 |
| b_second | demand_amount_gap | 9 |
| b_second | demand_only | 36 |
| b_second | exact_bucket | 40 |
| b_second | global | 44 |

## Recent Examples

| stock | listing_date | target | actual | predicted | actual_zone | predicted_zone | probability | min_p | max_p | ratio_gate | a_tail_lots | compare_lots | lots_ratio | a_tail_rate | compare_rate | fallback |
|---|---:|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 06872 | 2026-05-22 | b_head | false | false | b_side_clearly_better | near_inversion | 28.65% | 20.00% | 24.50% | 0.80 | 0.0672 | 0.2738 | 0.25 | 0.000336 | 0.000068 | demand_only |
| 01511 | 2026-05-20 | b_head | false | false | b_side_clearly_better | near_inversion | 28.78% | 25.96% | 24.50% | 0.80 | 0.2000 | 1.4000 | 0.14 | 0.001000 | 0.000700 | demand_only |
| 07688 | 2026-05-20 | b_head | false | false | b_side_clearly_better | b_side_slightly_better | 16.01% | 25.96% | 24.50% | 0.80 | 0.1400 | 0.4000 | 0.35 | 0.000700 | 0.000200 | demand_only |
| 06871 | 2026-05-18 | b_head | false | false | b_side_slightly_better | near_inversion | 28.85% | 26.03% | 24.50% | 0.80 | 0.2141 | 0.4000 | 0.54 | 0.000214 | 0.000200 | demand_only |
| 07630 | 2026-05-13 | b_head | false | false | b_side_slightly_better | b_side_slightly_better | 19.88% | 23.68% | 24.50% | 0.80 | 0.4902 | 0.6344 | 0.77 | 0.000490 | 0.000423 | exact_bucket |
| 07666 | 2026-05-13 | b_head | true | false | a_tail_advantage | near_inversion | 22.38% | 23.68% | 24.50% | 0.80 | 1.1321 | 0.3638 | 3.11 | 0.001415 | 0.000364 | demand_amount_gap |
| 01236 | 2026-05-11 | b_head | true | true | a_tail_advantage | near_inversion | 23.68% | 20.00% | 24.50% | 0.80 | 0.1066 | 0.1000 | 1.07 | 0.000213 | 0.000100 | demand_only |
| 01187 | 2026-05-06 | b_head | false | false | b_side_clearly_better | b_side_clearly_better | 15.91% | 20.00% | 24.50% | 0.80 | 0.4399 | 6.0000 | 0.07 | 0.002199 | 0.003000 | demand_only |
| 01609 | 2026-05-05 | b_head | true | true | a_tail_advantage | near_inversion | 20.00% | 20.00% | 24.50% | 0.80 | 0.1719 | 0.1524 | 1.13 | 0.000172 | 0.000127 | exact_bucket |
| 06810 | 2026-04-29 | b_head | false | false | b_side_slightly_better | b_side_slightly_better | 21.13% | 20.00% | 24.50% | 0.80 | 1.0000 | 2.0000 | 0.50 | 0.000667 | 0.000400 | demand_only |
| 01879 | 2026-04-28 | b_head | false | false | b_side_slightly_better | b_side_slightly_better | 21.11% | 20.00% | 24.50% | 0.80 | 0.9189 | 1.6000 | 0.57 | 0.000919 | 0.000800 | demand_only |
| 02493 | 2026-04-28 | b_head | false | false | b_side_slightly_better | b_side_clearly_better | 16.67% | 20.00% | 24.50% | 0.80 | 1.3204 | 2.0000 | 0.66 | 0.002641 | 0.002000 | demand_only |

## Recommendations

- 甲尾优势模型只作为分档选择解释和中签模型诊断，不直接改 optimizer 目标。
- walk-forward 下只使用更早上市股票，且按 stock_code 整体排除当前股票，避免同票档位泄漏。
- 甲尾优于乙二当前没有稳定高精度触发样本，先禁用为硬信号，仅保留为诊断。
