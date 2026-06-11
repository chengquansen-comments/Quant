# 招股书特征补全报告

- 输出：`data/hkipo/prospectus_feature_backfill.tsv`
- 样本数：163
- 5 份人工样本：5

## 覆盖率

| 字段 | 非空行数 | 覆盖率 |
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
| `market_cap_hkd` | 73 | 44.8% |
| `offer_to_market_cap_pct` | 73 | 44.8% |
| `public_offer_pct` | 163 | 100.0% |
| `estimated_final_public_offer_pct` | 163 | 100.0% |
| `estimated_final_public_offer_hkd` | 161 | 98.8% |
| `public_subscription_multiple` | 159 | 97.5% |
| `one_lot_success_rate` | 157 | 96.3% |
| `actual_day1_return_pct` | 156 | 95.7% |
| `cornerstone_pct` | 0 | 0.0% |
| `old_share_pct` | 0 | 0.0% |
| `price_to_sales` | 0 | 0.0% |
| `price_to_earnings` | 0 | 0.0% |
| `revenue_growth` | 0 | 0.0% |
| `gross_margin` | 0 | 0.0% |
| `net_margin` | 0 | 0.0% |
| `operating_cash_flow_margin` | 0 | 0.0% |
| `scarcity_score` | 159 | 97.5% |
| `float_pressure` | 73 | 44.8% |
| `scarcity_adjusted_float` | 73 | 44.8% |
| `old_share_pressure` | 0 | 0.0% |
| `use_of_proceeds_growth_pct` | 0 | 0.0% |
| `quality_x_demand` | 0 | 0.0% |
| `sample_label` | 5 | 3.1% |
| `confidence` | 163 | 100.0% |

## 结论

- v1 已稳定输出文件来源、需求/配发字段、最终公开发售比例和三个组合特征。
- 招股书财务、基石、旧股和行业字段仍保留空值，等待 OCR/表格解析或人工校验后填充。
- 当前表可直接用于诊断 coverage，也可作为后续回填到 `hkipo_recent_events.json` 的中间表。
