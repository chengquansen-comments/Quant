# HKIPO Week1 Continuation Model Evaluation

## Executive Summary

- mode: walk_forward
- evaluated_count: 147
- leakage_guard_pass: true
- promotion_candidate: true
- promotion_reason: high_precision_continuation_guard_pass
- recommended_next_action: promote_week1_continuation_signal_to_live_research_page

## Tuned Signal Thresholds

- signal_min_probability: 0.8000
- signal_min_delta: 0.0300
- high_precision_min_offer_price_hkd: 60.00
- high_precision_max_recent_return: 0.3600

## Target

- week1_outperform_day1 = actual_week1_return_pct > actual_day1_return_pct; week1_delta = actual_week1_return_pct - actual_day1_return_pct

## Feature Families

- market_state: recent IPO return, momentum, break-rate
- demand_structure: public/margin subscription buckets and divergence
- predicted_day1_return_bucket: live-safe heuristic return prediction bucket
- issuance_structure: offer size, mechanism, 18C flag
- peer_alpha: historical week1_delta from similar earlier IPOs only
- high_precision_overlay: offer_price and recent IPO environment rule tuned for precision-first continuation hints

## Fallback Chain

- exact_bucket
- market_state+demand+day1_bucket
- demand+offer_size
- demand+day1_bucket
- global_historical_prior
- day1_peak_baseline

## Metrics

| model | precision | recall | f1 | accuracy | delta_mae | week1_mae | top_decile_capture | day1_peak_avoidance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| always_day1_peak_baseline | 0.0000 | 0.0000 | 0.0000 | 0.5102 | 0.2120 | 0.6256 | 0.0000 | 1.0000 |
| week1_market_prior | 0.0000 | 0.0000 | 0.0000 | 0.5034 | 0.2202 | 0.6173 | 0.0000 | 0.9867 |
| week1_continuation_model_v0 | 0.7500 | 0.3333 | 0.4615 | 0.6190 | 0.2259 | 0.6058 | 0.3333 | 0.8933 |

## Model Diagnostics

- active_count: 126
- fallback_count: 21
- avg_peer_count: 72.35
- avg_shrink: 0.7039
- fallback_reasons: map[insufficient_peers:21]

## Top Bucket Coverage

| bucket | count |
|---|---:|
| hot:extreme:unknown:modest_positive_day1:medium:unknown | 27 |
| hot:high:unknown:modest_positive_day1:medium:unknown | 19 |
| hot:low:unknown:flat_day1:medium:unknown | 14 |
| hot:mid:unknown:modest_positive_day1:large:unknown | 14 |
| hot:high:unknown:modest_positive_day1:large:unknown | 9 |
| hot:low:unknown:flat_day1:large:unknown | 7 |
| hot:mid:unknown:modest_positive_day1:medium:unknown | 7 |
| neutral:low:unknown:flat_day1:medium:unknown | 5 |
| neutral:extreme:unknown:modest_positive_day1:medium:unknown | 4 |
| hot:extreme:unknown:modest_positive_day1:small:unknown | 3 |
| hot:high:unknown:flat_day1:medium:unknown | 3 |
| hot:low:unknown:modest_positive_day1:large:unknown | 3 |
| hot:mid:unknown:flat_day1:medium:unknown | 3 |
| neutral:mid:unknown:flat_day1:medium:unknown | 3 |
| neutral:mid:unknown:flat_day1:small:unknown | 3 |
| cold:low:unknown:flat_day1:large:unknown | 2 |
| cold:low:unknown:flat_day1:medium:unknown | 2 |
| hot:extreme:unknown:flat_day1:small:unknown | 2 |
| neutral:mid:unknown:flat_day1:large:unknown | 2 |
| cold:high:unknown:flat_day1:medium:unknown | 1 |

## Leakage Guard

- walk_forward mode uses only earlier listing_date samples and excludes the same stock_code.
