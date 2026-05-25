# HKIPO ROI Alpha Guard v0.2 - #17

## Scope

Model: `gene:17`

Label: `low_mid_allocation_alpha_guarded`

Starting cash: HK$1,000,000

## Config

| Field | Value |
|---|---:|
| model_kind | `ridge_v1` |
| min_expected_net_pct | 0.10% |
| max_loss_probability | 25.00% |
| default_days_locked | 1 |

## Overall Backtest

| Metric | Value |
|---|---:|
| ROI | 88.10% |
| Net profit | HK$880,978.33 |
| Subscribe count | 40 |
| Wins / losses | 33 / 7 |
| Max drawdown | 6.10% |
| Missing actual allocation | 3 |

## Concentration Guard

| Stress | ROI | Result |
|---|---:|---|
| Original #17 | 88.10% | Pass |
| Remove largest winner | 51.37% | Pass |
| Remove top 2 winners | 25.87% | Fail strict top-2 guard |
| Remove top 3 winners | 10.41% | Fail |

Guard result: **PASS for top-1 concentration**, **FAIL for strict top-2 concentration**.

Interpretation: #17 is materially less concentrated than #16 because it keeps ROI above 40% after removing the single largest winner. It is still not fully stable, because the top two winners remain too important.

## Top Trades

| Stock | Public multiple | Actual allocation | Day-1 return | PnL |
|---|---:|---:|---:|---:|
| 09678 | 90.7x | 8.04% | 44.59% | HK$367,328.00 |
| 02635 | 187.7x | 0.46% | 363.75% | HK$254,921.82 |
| 02629 | 24.5x | 5.78% | 28.76% | HK$154,670.00 |
| 02726 | 49.7x | 1.63% | 35.06% | HK$86,805.00 |
| 06651 | 255.0x | 1.33% | 29.90% | HK$66,780.00 |

## Time Slices

| Period | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| 2025Q2 | 7 | 45.50% | HK$454,989.38 | 3 / 4 |
| 2025Q3 | 7 | 6.42% | HK$64,210.95 | 6 / 1 |
| 2025Q4 | 8 | 34.32% | HK$343,205.65 | 8 / 0 |
| 2026Q1 | 12 | -1.28% | -HK$12,824.84 | 10 / 2 |
| 2026Q2 | 6 | 3.14% | HK$31,397.18 | 6 / 0 |

Time-slice result: **mixed**.

#17 improves trade count and concentration versus #16, but 2026Q1 remains negative. This needs a future negative-slice guard.

## Public Subscription Multiple Buckets

| Bucket | Trades | ROI contribution | Net profit | Wins / losses |
|---|---:|---:|---:|---:|
| <50x | 2 | 24.15% | HK$241,475.00 | 2 / 0 |
| 50x-100x | 2 | 25.30% | HK$252,988.00 | 1 / 1 |
| 100x-200x | 4 | 25.82% | HK$258,195.82 | 3 / 1 |
| 200x-500x | 11 | 5.61% | HK$56,148.45 | 9 / 2 |
| >=500x | 21 | 7.22% | HK$72,171.05 | 18 / 3 |

Interpretation: the largest ROI contribution still comes from low/mid demand buckets, but #17 adds a broader tail of smaller positive trades in hotter buckets.

## Conclusion

#17 is a better high-alpha research champion than #16:

- more trades: 40 vs 9;
- higher raw ROI: 88.10% vs 75.54%;
- lower top-1 concentration risk: removing the largest winner still leaves 51.37% ROI;
- max drawdown remains low at 6.10%.

It is not yet a fully stable production alpha:

- removing the top two winners leaves only 25.87%;
- one quarter, 2026Q1, is negative;
- the model remains partly exposed to a few large winners.

Recommended next step: build #18 with an explicit negative-slice guard and top-2 concentration guard while preserving the low/mid subscription multiple allocation alpha.
