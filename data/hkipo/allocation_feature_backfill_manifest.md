# HKIPO Allocation Feature Backfill Manifest

- generated_at: `2026-05-25T12:20:59Z`
- parsed_rows: `5149`
- total_stocks: `135`
- high_tier_rows: `1436`
- v14_like_rows: `724`
- next_step: `backfill margin_subscription_multiple first for v14_like/top contributor stocks, then final/pool public shares for high_tier stocks; rerun evaluate_allocation_alpha after backfill`

## Coverage

| group | rows | stocks | margin | b_position | final_shares | pool_shares | public_final_pct | valid_apps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 5149 | 135 | 0.2% | 25.8% | 61.6% | 61.6% | 100.0% | 100.0% |
| high_tier | 1436 | 135 | 0.6% | 92.1% | 65.9% | 65.9% | 100.0% | 100.0% |
| v14_like | 724 | 62 | 0.3% | 92.7% | 60.2% | 60.2% | 100.0% | 100.0% |
| top_contributor | 216 | 5 | 0.0% | 31.9% | 100.0% | 100.0% | 100.0% | 100.0% |

## Priority Stocks

| stock | date | score | reason | high_tier | v14_like | missing_fields | public | margin | offer_proxy |
|---|---|---:|---|---:|---:|---|---:|---:|---:|
| 02714 | 2026-02-06 | 1794.7 | v14_top_contributor_share=61.47%;v14_like_rows=12;missing_margin_rows=12 | 12 | 12 | margin_subscription_multiple | 4.90 | 0.00 | 1068412800 |
| 00501 | 2026-01-12 | 1334.3 | v14_top_contributor_share=9.43%;v14_like_rows=16;missing_margin_rows=16 | 16 | 16 | margin_subscription_multiple | 8.30 | 0.00 | 479984000 |
| 02259 | 2025-09-30 | 1322.1 | v14_top_contributor_share=5.21%;v14_like_rows=18;missing_margin_rows=18 | 18 | 18 | margin_subscription_multiple | 239.70 | 0.00 | 2498426569 |
| 07618 | 2025-12-11 | 1304.4 | v14_top_contributor_share=4.94%;v14_like_rows=17;missing_margin_rows=17 | 17 | 17 | margin_subscription_multiple | 59.50 | 0.00 | 297806100 |
| 03881 | 2025-12-19 | 1229.1 | v14_top_contributor_share=6.41%;v14_like_rows=11;missing_margin_rows=11 | 11 | 11 | margin_subscription_multiple | 21.60 | 0.00 | 142230400 |
| 06031 | 2025-10-28 | 420.0 | v14_like_rows=20;missing_margin_rows=20;missing_public_share_rows=40 | 20 | 20 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 51.90 | 0.00 | 0 |
| 02026 | 2025-11-06 | 357.0 | v14_like_rows=17;missing_margin_rows=17;missing_public_share_rows=34 | 17 | 17 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 14.90 | 0.00 | 0 |
| 02476 | 2026-04-21 | 357.0 | v14_like_rows=17;missing_margin_rows=17;missing_public_share_rows=34 | 17 | 17 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 387.00 | 0.00 | 0 |
| 02590 | 2025-07-09 | 357.0 | v14_like_rows=17;missing_margin_rows=17;missing_public_share_rows=34 | 17 | 17 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 132.60 | 0.00 | 0 |
| 02525 | 2025-09-16 | 336.0 | v14_like_rows=16;missing_margin_rows=16;missing_public_share_rows=32 | 16 | 16 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 167.70 | 0.00 | 0 |
| 09973 | 2025-09-25 | 336.0 | v14_like_rows=16;missing_margin_rows=16;missing_public_share_rows=32 | 16 | 16 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 307.20 | 0.00 | 0 |
| 09927 | 2025-11-05 | 315.0 | v14_like_rows=21;missing_margin_rows=21 | 21 | 21 | margin_subscription_multiple | 131.70 | 0.00 | 1428339850 |
| 06809 | 2026-02-09 | 300.0 | v14_like_rows=20;missing_margin_rows=20 | 20 | 20 | margin_subscription_multiple | 706.30 | 0.00 | 704298210 |
| 09903 | 2026-01-08 | 285.0 | v14_like_rows=19;missing_margin_rows=19 | 19 | 19 | margin_subscription_multiple | 413.20 | 0.00 | 367746720 |
| 02565 | 2025-05-27 | 273.0 | v14_like_rows=13;missing_margin_rows=13;missing_public_share_rows=26 | 13 | 13 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 742.80 | 0.00 | 0 |
| 02658 | 2025-12-05 | 273.0 | v14_like_rows=13;missing_margin_rows=13;missing_public_share_rows=26 | 13 | 13 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 59.60 | 0.00 | 0 |
| 03200 | 2026-02-06 | 270.0 | v14_like_rows=18;missing_margin_rows=18 | 18 | 18 | margin_subscription_multiple | 445.40 | 0.00 | 483330160 |
| 03296 | 2026-04-23 | 270.0 | v14_like_rows=18;missing_margin_rows=18 | 18 | 18 | margin_subscription_multiple | 530.30 | 0.00 | 454925730 |
| 03986 | 2026-01-13 | 255.0 | v14_like_rows=17;missing_margin_rows=17 | 17 | 17 | margin_subscription_multiple | 541.20 | 0.00 | 468439200 |
| 09980 | 2026-02-03 | 255.0 | v14_like_rows=17;missing_margin_rows=17 | 17 | 17 | margin_subscription_multiple | 56.50 | 0.00 | 1014072000 |
| 02788 | 2025-11-24 | 252.0 | v14_like_rows=12;missing_margin_rows=12;missing_public_share_rows=24 | 12 | 12 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 446.20 | 0.00 | 0 |
| 06938 | 2026-01-09 | 240.0 | v14_like_rows=16;missing_margin_rows=16 | 16 | 16 | margin_subscription_multiple | 100.10 | 0.00 | 159347936 |
| 00664 | 2026-03-31 | 231.0 | v14_like_rows=11;missing_margin_rows=11;missing_public_share_rows=22 | 11 | 11 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 58.60 | 0.00 | 0 |
| 06168 | 2025-06-26 | 231.0 | v14_like_rows=11;missing_margin_rows=11;missing_public_share_rows=22 | 11 | 11 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 710.10 | 0.00 | 0 |
| 06651 | 2025-12-30 | 231.0 | v14_like_rows=11;missing_margin_rows=11;missing_public_share_rows=22 | 11 | 11 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 255.00 | 0.00 | 0 |
| 00470 | 2026-02-11 | 225.0 | v14_like_rows=15;missing_margin_rows=15 | 15 | 15 | margin_subscription_multiple | 78.50 | 0.00 | 428761280 |
| 02676 | 2025-12-08 | 225.0 | v14_like_rows=15;missing_margin_rows=15 | 15 | 15 | margin_subscription_multiple | 24.30 | 0.00 | 221200400 |
| 06600 | 2025-12-30 | 225.0 | v14_like_rows=15;missing_margin_rows=15 | 15 | 15 | margin_subscription_multiple | 253.50 | 0.00 | 164005740 |
| 09981 | 2026-02-13 | 225.0 | v14_like_rows=15;missing_margin_rows=15 | 15 | 15 | margin_subscription_multiple | 568.60 | 0.00 | 281239910 |
| 03636 | 2026-01-09 | 210.0 | v14_like_rows=14;missing_margin_rows=14 | 14 | 14 | margin_subscription_multiple | 142.50 | 0.00 | 110298000 |
| 00600 | 2026-02-10 | 195.0 | v14_like_rows=13;missing_margin_rows=13 | 13 | 13 | margin_subscription_multiple | 103.80 | 0.00 | 295863120 |
| 02513 | 2026-01-08 | 195.0 | missing_margin_rows=15;missing_public_share_rows=30 | 15 | 0 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 1158.50 | 0.00 | 0 |
| 02579 | 2025-11-17 | 195.0 | v14_like_rows=13;missing_margin_rows=13 | 13 | 13 | margin_subscription_multiple | 26.90 | 0.00 | 354368400 |
| 02655 | 2025-12-16 | 195.0 | missing_margin_rows=15;missing_public_share_rows=30 | 15 | 0 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 1889.70 | 0.00 | 0 |
| 03268 | 2026-03-10 | 195.0 | v14_like_rows=13;missing_margin_rows=13 | 13 | 13 | margin_subscription_multiple | 173.10 | 0.00 | 101010000 |
| 00800 | 2025-11-06 | 189.0 | v14_like_rows=9;missing_margin_rows=9;missing_public_share_rows=18 | 9 | 9 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 72.40 | 0.00 | 0 |
| 02592 | 2025-07-03 | 189.0 | v14_like_rows=9;missing_margin_rows=9;missing_public_share_rows=18 | 9 | 9 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 77.80 | 0.00 | 0 |
| 06883 | 2025-06-26 | 189.0 | v14_like_rows=9;missing_margin_rows=9;missing_public_share_rows=18 | 9 | 9 | final_public_offer_shares,margin_subscription_multiple,pool_public_offer_shares | 34.80 | 0.00 | 0 |
| 02493 | 2026-04-28 | 180.0 | v14_like_rows=12;missing_margin_rows=12 | 12 | 12 | margin_subscription_multiple | 480.70 | 0.00 | 130272848 |
| 02715 | 2026-03-09 | 180.0 | v14_like_rows=12;missing_margin_rows=12 | 12 | 12 | margin_subscription_multiple | 18.70 | 0.00 | 148654080 |

## Warnings

- high_tier margin_subscription_multiple coverage 0.6%
- high_tier final_public_offer_shares coverage 65.9%
- high_tier pool_public_offer_shares coverage 65.9%
- v14_like margin_subscription_multiple coverage 0.3%
- v14_like final_public_offer_shares coverage 60.2%
- v14_like pool_public_offer_shares coverage 60.2%
- top_contributor margin_subscription_multiple coverage 0.0%
