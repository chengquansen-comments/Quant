# HK IPO Prospectus Feature Backfill Report

- Output: `data/hkipo/prospectus_feature_backfill.tsv`
- Rows: 163
- Manual sample rows: 5

## Coverage

| Field | Non-empty rows | Coverage |
|---|---:|---:|
| `stock_code` | 163 | 100.0% |
| `name` | 163 | 100.0% |
| `name_zh` | 163 | 100.0% |
| `industry` | 163 | 100.0% |
| `listing_date` | 163 | 100.0% |
| `prospectus_path` | 163 | 100.0% |
| `prospectus_url` | 162 | 99.4% |
| `allotment_result_path` | 161 | 98.8% |
| `allotment_result_url` | 160 | 98.2% |
| `offer_price_hkd` | 163 | 100.0% |
| `board_lot_size` | 163 | 100.0% |
| `offer_size_hkd` | 161 | 98.8% |
| `market_cap_hkd` | 158 | 96.9% |
| `offer_to_market_cap_pct` | 156 | 95.7% |
| `public_offer_pct` | 163 | 100.0% |
| `estimated_final_public_offer_pct` | 163 | 100.0% |
| `estimated_final_public_offer_hkd` | 161 | 98.8% |
| `public_subscription_multiple` | 159 | 97.5% |
| `one_lot_success_rate` | 157 | 96.3% |
| `actual_day1_return_pct` | 156 | 95.7% |
| `cornerstone_pct` | 120 | 73.6% |
| `old_share_pct` | 1 | 0.6% |
| `price_to_sales` | 4 | 2.5% |
| `price_to_earnings` | 2 | 1.2% |
| `revenue_growth` | 4 | 2.5% |
| `gross_margin` | 141 | 86.5% |
| `net_margin` | 4 | 2.5% |
| `operating_cash_flow_margin` | 4 | 2.5% |
| `scarcity_score` | 159 | 97.5% |
| `float_pressure` | 156 | 95.7% |
| `scarcity_adjusted_float` | 154 | 94.5% |
| `old_share_pressure` | 1 | 0.6% |
| `use_of_proceeds_growth_pct` | 5 | 3.1% |
| `quality_x_demand` | 139 | 85.3% |
| `sample_label` | 5 | 3.1% |
| `confidence` | 163 | 100.0% |

## Notes

- Stable fields come from cached HKEX document references, event data, allotment ladders, high-confidence prospectus PDF parsing, and verified manual prospectus overrides.
- Auto prospectus parsing is limited to explicit global-offering market capitalization rows, cornerstone HKD commitment amounts, and overall gross-margin tables or revenue/gross-profit rows.
- Manual override rows are source-traced by prospectus page references in `data/hkipo/prospectus_feature_manual_overrides.tsv`.
- Remaining empty prospectus fields stay empty when the PDF only exposes H-share/A-share market cap splits, non-HKD cornerstone commitments, missing latest-year revenue, or product-level rather than overall margin tables.
