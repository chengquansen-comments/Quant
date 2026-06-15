# HK IPO Prospectus Feature Backfill Report

- Output: `data/hkipo/prospectus_feature_backfill.tsv`
- Rows: 172
- Manual sample rows: 5

## Coverage

| Field | Non-empty rows | Coverage |
|---|---:|---:|
| `stock_code` | 172 | 100.0% |
| `name` | 172 | 100.0% |
| `name_zh` | 172 | 100.0% |
| `industry` | 172 | 100.0% |
| `sponsors` | 172 | 100.0% |
| `sponsor_score` | 172 | 100.0% |
| `underwriter_score` | 172 | 100.0% |
| `listing_date` | 172 | 100.0% |
| `prospectus_path` | 168 | 97.7% |
| `prospectus_url` | 167 | 97.1% |
| `allotment_result_path` | 162 | 94.2% |
| `allotment_result_url` | 161 | 93.6% |
| `offer_price_hkd` | 172 | 100.0% |
| `board_lot_size` | 172 | 100.0% |
| `offer_size_hkd` | 172 | 100.0% |
| `market_cap_hkd` | 167 | 97.1% |
| `offer_to_market_cap_pct` | 167 | 97.1% |
| `public_offer_pct` | 172 | 100.0% |
| `estimated_final_public_offer_pct` | 172 | 100.0% |
| `estimated_final_public_offer_hkd` | 172 | 100.0% |
| `public_subscription_multiple` | 165 | 95.9% |
| `one_lot_success_rate` | 161 | 93.6% |
| `actual_day1_return_pct` | 158 | 91.9% |
| `cornerstone_pct` | 125 | 72.7% |
| `old_share_pct` | 1 | 0.6% |
| `price_to_sales` | 4 | 2.3% |
| `price_to_earnings` | 2 | 1.2% |
| `revenue_growth` | 11 | 6.4% |
| `gross_margin` | 144 | 83.7% |
| `net_margin` | 11 | 6.4% |
| `operating_cash_flow_margin` | 11 | 6.4% |
| `scarcity_score` | 165 | 95.9% |
| `float_pressure` | 167 | 97.1% |
| `scarcity_adjusted_float` | 160 | 93.0% |
| `old_share_pressure` | 1 | 0.6% |
| `use_of_proceeds_growth_pct` | 5 | 2.9% |
| `quality_x_demand` | 140 | 81.4% |
| `sample_label` | 5 | 2.9% |
| `confidence` | 172 | 100.0% |

## Notes

- Stable fields come from cached HKEX document references, event data, allotment ladders, high-confidence prospectus PDF parsing, and verified manual prospectus overrides.
- Auto prospectus parsing is limited to explicit global-offering market capitalization rows, cornerstone HKD commitment amounts, and overall gross-margin tables or revenue/gross-profit rows.
- Manual override rows are source-traced by prospectus page references in `data/hkipo/prospectus_feature_manual_overrides.tsv`.
- Remaining empty prospectus fields stay empty when the PDF only exposes H-share/A-share market cap splits, non-HKD cornerstone commitments, missing latest-year revenue, or product-level rather than overall margin tables.
