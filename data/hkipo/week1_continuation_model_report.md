# HKIPO Week1 Continuation Model Evaluation

## Executive Summary

- mode: walk_forward
- data_window: `listing_date >= 2025-04-01`
- evaluated_count: 161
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
| always_day1_peak_baseline | 0.0000 | 0.0000 | 0.0000 | 0.5217 | 0.2307 | 0.6358 | 0.0000 | 1.0000 |
| week1_market_prior | 0.0000 | 0.0000 | 0.0000 | 0.5155 | 0.2380 | 0.6297 | 0.0000 | 0.9881 |
| week1_continuation_model_v0 | 0.7647 | 0.3377 | 0.4685 | 0.6335 | 0.2415 | 0.6164 | 0.3529 | 0.9048 |

## Model Diagnostics

- active_count: 140
- fallback_count: 21
- avg_peer_count: 79.36
- avg_shrink: 0.7295
- fallback_reasons: map[insufficient_peers:21]

## Top Bucket Coverage

| bucket | count |
|---|---:|
| hot:extreme:unknown:modest_positive_day1:medium:unknown | 31 |
| hot:high:unknown:modest_positive_day1:medium:unknown | 20 |
| hot:low:unknown:flat_day1:medium:unknown | 17 |
| hot:mid:unknown:modest_positive_day1:large:unknown | 15 |
| hot:high:unknown:modest_positive_day1:large:unknown | 9 |
| hot:mid:unknown:modest_positive_day1:medium:unknown | 8 |
| hot:low:unknown:flat_day1:large:unknown | 7 |
| cold:low:unknown:flat_day1:medium:unknown | 5 |
| hot:mid:unknown:flat_day1:medium:unknown | 4 |
| neutral:extreme:unknown:modest_positive_day1:medium:unknown | 4 |
| cold:mid:unknown:flat_day1:medium:unknown | 3 |
| hot:extreme:unknown:modest_positive_day1:small:unknown | 3 |
| hot:high:unknown:flat_day1:medium:unknown | 3 |
| hot:low:unknown:modest_positive_day1:large:unknown | 3 |
| hot:unknown:unknown:modest_positive_day1:medium:unknown | 3 |
| cold:low:unknown:flat_day1:large:unknown | 2 |
| hot:extreme:unknown:flat_day1:small:unknown | 2 |
| hot:mid:unknown:flat_day1:large:unknown | 2 |
| hot:mid:unknown:flat_day1:small:unknown | 2 |
| neutral:low:unknown:flat_day1:medium:unknown | 2 |

## Leakage Guard

- walk_forward mode uses only earlier listing_date samples and excludes the same stock_code.
