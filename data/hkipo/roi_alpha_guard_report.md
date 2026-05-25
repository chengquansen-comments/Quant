# HKIPO ROI Alpha Guard v0.1

## Scope

Model: `gene:16`

Purpose: verify whether the 40%+ backtest ROI is stable, or mostly explained by a few large winning IPOs.

Starting cash: HK$1,000,000

## Overall

| Metric | Value |
|---|---:|
| ROI | 75.54% |
| Net profit | HK$755,389.28 |
| Subscribe count | 9 |
| Wins / losses | 7 / 2 |
| Max drawdown | 6.41% |

## Concentration Guard

| Stress | ROI | Net profit |
|---|---:|---:|
| Original #16 | 75.54% | HK$755,389.28 |
| Remove largest winner | 38.81% | HK$388,061.28 |
| Remove top 2 winners | 13.31% | HK$133,139.46 |
| Remove top 3 winners | -2.15% | -HK$21,530.54 |

Guard result: **FAIL**

Reason: removing the largest winner already drops ROI below the 40% target. Removing the top two winners collapses the result to 13.31%.

## Top Trades

| Stock | Public multiple | Actual allocation | Day-1 return | PnL |
|---|---:|---:|---:|---:|
| 09678 | 90.7x | 8.04% | 44.59% | HK$367,328.00 |
| 02635 | 187.7x | 0.46% | 363.75% | HK$254,921.82 |
| 02629 | 24.5x | 5.78% | 28.76% | HK$154,670.00 |
| 02726 | 49.7x | 1.63% | 35.06% | HK$86,805.00 |
| 02632 | 67.9x | 1.75% | -36.92% | -HK$114,340.00 |

## Time Slices

| Period | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| 2025Q2 | 2 | 52.20% | HK$521,998.00 | 2 / 0 |
| 2025Q3 | 1 | 0.37% | HK$3,742.46 | 1 / 0 |
| 2025Q4 | 1 | 25.49% | HK$254,921.82 | 1 / 0 |
| 2026Q1 | 5 | -2.53% | -HK$25,273.00 | 3 / 2 |

Time-slice result: **FAIL**

Reason: most profit comes from 2025Q2 and 2025Q4. The latest populated slice, 2026Q1, is negative.

## Public Subscription Multiple Buckets

| Bucket | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| <50x | 2 | 24.15% | HK$241,475.00 | 2 / 0 |
| 50x-100x | 2 | 25.30% | HK$252,988.00 | 1 / 1 |
| 100x-200x | 4 | 25.72% | HK$257,183.82 | 3 / 1 |
| >=200x | 1 | 0.37% | HK$3,742.46 | 1 / 0 |

Interpretation: the alpha is strongest in low/mid public subscription multiple ranges, where realized allocation can be high enough to matter. It is not primarily a very-hot-IPO strategy.

## Conclusion

#16 reaches the 40%+ target in raw backtest, but does **not** pass stability guard.

The model is best described as:

`low/mid multiple excess allocation alpha + a few large winning IPOs`

It should not be considered a stable production ROI model until the next candidate adds:

- single-trade contribution cap;
- time-slice guard;
- explicit low/mid demand allocation-alpha features;
- walk-forward selection rather than full-sample threshold selection.

Recommended next model: `#17 low_mid_allocation_alpha_guarded`.
