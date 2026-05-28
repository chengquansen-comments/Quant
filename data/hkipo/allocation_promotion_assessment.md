# HKIPO Allocation Model Promotion Assessment

## Decision

Do not promote a new allocation model at this point.

No challenger clears the current promotion guard. The best headline candidate is `exp_large_amount_router_v3`, but its improvement is too small and still has concentration risk.

## Baseline

- baseline: `current_allocation_champion:A46:allocation_b_curve_expert`
- high_tier_rows: `989`
- high_tier lots_mae: `86.6997`
- high_tier amount_error_hkd: `443603.96`
- high_tier under_prediction_rate: `63.70%`
- high_tier severe_under_prediction_rate: `25.18%`
- high_tier interval coverage: `3.74%`
- high_tier interval_distance_mae: `84.5099`

## Best Challenger

- model_key: `exp_large_amount_router_v3`
- live_safe: `true`
- active_rows: `171`
- high_tier lots_mae: `85.7370`
- high_tier amount_error_hkd: `438711.16`
- high_tier under_prediction_rate: `61.38%`
- high_tier severe_under_prediction_rate: `23.36%`
- high_tier over_prediction_rate: `37.41%`
- high_tier interval coverage: `4.04%`
- high_tier interval_distance_mae: `83.5436`

## Improvement vs Baseline

- high_tier lots_mae improvement: `1.11%`
- high_tier amount_error_hkd improvement: `1.10%`
- severe_under_prediction_rate improvement: `1.82pp`
- interval_distance_mae improvement: `1.14%`
- interval coverage improvement: `0.30pp`

## Promotion Guard Check

| guard | required | actual | pass |
|---|---:|---:|---|
| high_tier lots_mae improvement | `>=5%` | `1.11%` | false |
| high_tier amount_error_hkd improvement | `>=5%` | `1.10%` | false |
| severe_under_prediction_rate | lower than baseline | `25.18% -> 23.36%` | true |
| interval_distance_mae | improved | `84.5099 -> 83.5436` | true |
| overall no major degradation | no >2% worse | improved | true |
| live_safe | true | true | true |
| leakage_guard_pass | true | true | true |
| drop_top5 stability | positive preferred | `-0.04%` | false |
| top1 contribution concentration | `<=25%` preferred | `38.55%` | false |

## Candidate Observations

- `exp_large_amount_router_v3` is the only candidate with the best headline metrics, but its improvement is not promotion-grade.
- `exp_allocation_capacity_curve_router_v1` has better contribution dispersion, with top1 contribution share `14.86%`, but it worsens high-tier MAE and amount error.
- `exp_allocation_capacity_curve_hybrid_guard_v3` is slightly better than baseline on amount error but still weaker than `exp_large_amount_router_v3` and fails drop-top5 stability.
- Several older residual/uplift candidates are not live-safe because they depend on result-side alignment diagnostics or are too broad.

## Data Blockers

- `margin_subscription_multiple` coverage is only `12/5149 = 0.23%`.
- high-tier margin coverage is only `4/989 = 0.40%`.
- `pool_public_offer_shares` coverage is `3171/5149 = 61.58%`, usable but incomplete.
- Without margin/demand confirmation, current live-safe alpha mainly relies on public heat and capacity proxies, which is not enough for a robust promotion-grade model.

## Final Recommendation

Do not promote.

Recommended action:

1. Keep A46 as allocation champion.
2. Do not write a new challenger gene for the current candidates.
3. Do not migrate allocation runtime changes.
4. Preserve the aligned-label and interval diagnostics tools as research infrastructure.
5. Next promotion attempt should start only after improving live feature coverage, especially `margin_subscription_multiple` or another demand-confirmation proxy.
