# HKIPO ROI Alpha Guard v0.3 - #18

## Scope

Model: `gene:18`

Label: `threshold_optimized_low_mid_allocation_alpha`

Starting cash: HK$1,000,000

## Threshold Search

The threshold search scanned:

- `min_expected_net_pct`: 0.05% to 0.40%
- `max_loss_probability`: 18% to 30%
- `max_application_hkd`: no cap

Selection guard:

- drop-top-1 ROI >= 40%;
- subscribe count >= 20;
- max drawdown <= 12%.

Selected threshold:

| Field | Value |
|---|---:|
| model_kind | `ridge_v1` |
| min_expected_net_pct | 0.05% |
| max_loss_probability | 24.00% |
| default_days_locked | 1 |

## Overall Backtest

| Metric | Value |
|---|---:|
| ROI | 102.71% |
| Net profit | HK$1,027,110.74 |
| Subscribe count | 54 |
| Wins / losses | 48 / 6 |
| Max drawdown | 5.73% |
| Missing actual allocation | 4 |

## Concentration Guard

| Stress | ROI | Net profit |
|---|---:|---:|
| Original #18 | 102.71% | HK$1,027,110.74 |
| Remove largest winner | 65.98% | HK$659,782.74 |
| Remove top 2 winners | 40.49% | HK$404,860.92 |
| Remove top 3 winners | 25.02% | HK$250,190.92 |
| Remove top 4 winners | 16.34% | HK$163,385.92 |

Guard result: **PASS**.

#18 is the first version in this line that still clears 40% ROI after removing the two largest winners.

## Top Trades

| Stock | Public multiple | Actual allocation | Day-1 return | PnL |
|---|---:|---:|---:|---:|
| 09678 | 90.7x | 8.04% | 44.59% | HK$367,328.00 |
| 02635 | 187.7x | 0.46% | 363.75% | HK$254,921.82 |
| 02629 | 24.5x | 5.78% | 28.76% | HK$154,670.00 |
| 02726 | 49.7x | 1.63% | 35.06% | HK$86,805.00 |
| 06651 | 255.0x | 1.32% | 29.90% | HK$72,317.73 |

## Time Slices

| Period | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| 2025Q2 | 5 | 52.24% | HK$522,438.10 | 3 / 2 |
| 2025Q3 | 12 | 6.86% | HK$68,628.62 | 10 / 2 |
| 2025Q4 | 16 | 38.04% | HK$380,362.87 | 16 / 0 |
| 2026Q1 | 13 | -0.30% | -HK$2,967.50 | 11 / 2 |
| 2026Q2 | 8 | 5.86% | HK$58,648.67 | 8 / 0 |

Time-slice result: **near pass**.

The only negative slice is 2026Q1, and the loss is small at -0.30% of starting capital.

## Public Subscription Multiple Buckets

| Bucket | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| <50x | 2 | 24.15% | HK$241,475.00 | 2 / 0 |
| 50x-100x | 2 | 25.30% | HK$252,988.00 | 1 / 1 |
| 100x-200x | 4 | 25.82% | HK$258,195.82 | 3 / 1 |
| 200x-500x | 9 | 13.18% | HK$131,789.79 | 9 / 0 |
| >=500x | 37 | 14.27% | HK$142,662.15 | 33 / 4 |

Interpretation: low/mid public subscription multiple buckets still provide the strongest per-trade alpha, while hotter buckets add many small positive outcomes.

## Conclusion

#18 improves on #17:

- ROI: 102.71% vs 88.10%;
- subscribe count: 54 vs 40;
- max drawdown: 5.73% vs 6.10%;
- drop-top-1 ROI: 65.98% vs 51.37%;
- drop-top-2 ROI: 40.49% vs 25.87%.

#18 is the current best threshold-optimized high-alpha champion.

Remaining weakness:

- 2026Q1 is still slightly negative;
- the model remains sensitive to the top two winners, though it now passes the 40% top-2 stress threshold.

Recommended next step: build a time-slice deterioration guard that prevents future versions from accepting negative recent-period behavior.
