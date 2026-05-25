# HKIPO ROI Alpha Guard v0.4 - #19

## Scope

Model: `gene:19`

Label: `recent_slice_guarded_threshold_alpha`

Starting cash: HK$1,000,000

## Guard Definition

Recent time-slice deterioration guard:

- evaluate populated quarterly slices;
- the minimum quarterly ROI must be non-negative;
- keep existing concentration requirements: drop-top-1 and drop-top-2 stresses should remain above 40% where possible;
- preserve sufficient trade count and drawdown control.

## Selected Threshold

| Field | Value |
|---|---:|
| model_kind | `ridge_v1` |
| min_expected_net_pct | 0.04% |
| max_loss_probability | 24.00% |
| default_days_locked | 1 |

## Overall Backtest

| Metric | Value |
|---|---:|
| ROI | 104.05% |
| Net profit | HK$1,040,497.73 |
| Subscribe count | 58 |
| Wins / losses | 52 / 6 |
| Max drawdown | 5.70% |
| Missing actual allocation | 4 |

## Concentration Guard

| Stress | ROI | Net profit |
|---|---:|---:|
| Original #19 | 104.05% | HK$1,040,497.73 |
| Remove largest winner | 67.32% | HK$673,169.73 |
| Remove top 2 winners | 41.82% | HK$418,247.91 |
| Remove top 3 winners | 26.36% | HK$263,577.91 |
| Remove top 4 winners | 17.68% | HK$176,772.91 |

Concentration result: **PASS**.

## Time-Slice Guard

| Period | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| 2025Q2 | 5 | 52.24% | HK$522,438.10 | 3 / 2 |
| 2025Q3 | 13 | 7.20% | HK$71,986.84 | 11 / 2 |
| 2025Q4 | 19 | 38.72% | HK$387,154.15 | 19 / 0 |
| 2026Q1 | 13 | 0.03% | HK$269.96 | 11 / 2 |
| 2026Q2 | 8 | 5.86% | HK$58,648.67 | 8 / 0 |

Recent time-slice result: **PASS**.

The weakest populated slice is 2026Q1. It is only marginally positive, but it no longer deteriorates into a negative quarter.

## Public Subscription Multiple Buckets

| Bucket | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| <50x | 2 | 24.15% | HK$241,475.00 | 2 / 0 |
| 50x-100x | 2 | 25.30% | HK$252,988.00 | 1 / 1 |
| 100x-200x | 4 | 25.82% | HK$258,195.82 | 3 / 1 |
| 200x-500x | 9 | 13.18% | HK$131,789.79 | 9 / 0 |
| >=500x | 41 | 15.60% | HK$156,049.11 | 37 / 4 |

## Comparison

| Model | ROI | Subscribe count | Drop-top-2 ROI | Min quarter ROI | Max drawdown |
|---|---:|---:|---:|---:|---:|
| #18 | 102.71% | 54 | 40.49% | -0.30% | 5.73% |
| #19 | 104.05% | 58 | 41.82% | 0.03% | 5.70% |

## Conclusion

#19 improves #18 while passing the recent time-slice deterioration guard.

It is now the strongest threshold-search model in this line:

- raw ROI improves to 104.05%;
- drop-top-2 ROI remains above 40%;
- weakest quarterly slice is non-negative;
- max drawdown remains below 6%.

Remaining caveat: the weakest slice is only slightly positive, so the next step should turn this manual guard into a reusable automated evaluation command before further model promotion.
