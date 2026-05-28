# HKIPO Allocation Tier Alignment Audit

- generated_at: `2026-05-25T14:13:20Z`
- input: `data/hkipo/allocation_ladder_results.tsv`
- total_stocks: `135`
- stocks_with_application_tiers: `135`
- stocks_without_application_tiers: `0`
- alignment_records: `4490`
- exact_1_to_1: `3839`
- nearest_1_to_1: `126`
- one_to_many: `525`
- fallback_result_records: `0`
- max_result_tiers_per_application_tier: `6`

## Warnings

- 525 application tiers aggregate multiple result tiers

## Top Mapping Risks

| stock | result_rows | app_tiers | one_to_many | fallback | max_result_per_app_tier | reason |
|---|---:|---:|---:|---:|---:|---|
| 02658 | 47 | 51 | 10 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02635 | 41 | 43 | 9 | 0 | 4 | one_to_many;many_result_tiers_per_application_tier |
| 02670 | 40 | 46 | 9 | 0 | 4 | one_to_many;many_result_tiers_per_application_tier |
| 02632 | 44 | 48 | 9 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02657 | 43 | 48 | 9 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02637 | 42 | 47 | 9 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 06031 | 47 | 57 | 9 | 0 | 2 | one_to_many |
| 02565 | 44 | 40 | 8 | 0 | 6 | one_to_many;many_result_tiers_per_application_tier |
| 02693 | 39 | 41 | 8 | 0 | 5 | one_to_many;many_result_tiers_per_application_tier |
| 01641 | 38 | 41 | 8 | 0 | 4 | one_to_many;many_result_tiers_per_application_tier |
| 02720 | 39 | 41 | 8 | 0 | 4 | one_to_many;many_result_tiers_per_application_tier |
| 02768 | 41 | 46 | 8 | 0 | 4 | one_to_many;many_result_tiers_per_application_tier |
| 09881 | 36 | 40 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02650 | 44 | 46 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02508 | 40 | 47 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02726 | 42 | 49 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 06960 | 40 | 46 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02649 | 41 | 40 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02592 | 39 | 46 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 06636 | 41 | 47 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02652 | 39 | 44 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02408 | 41 | 46 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02677 | 39 | 45 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 03696 | 40 | 47 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |
| 02685 | 40 | 39 | 8 | 0 | 3 | one_to_many;many_result_tiers_per_application_tier |

Recommendation: consume alignment_records as application-tier supervised labels; do not train or backtest directly on raw result-tier keys when stored application tiers exist
