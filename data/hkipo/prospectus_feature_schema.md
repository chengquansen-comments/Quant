# 港股 IPO 招股书特征字段字典

本文档定义从 HKEX 繁中招股章程、上市公告及配发结果中抽取的结构化字段。字段只作为 `CandidateSnapshot` 输入数据；策略层不得自行读取文件或网络。

## 字段分层

| 层级 | 字段 | 类型 | 单位/尺度 | 主要来源 | 缺失规则 |
|---|---|---|---|---|---|
| 基础 | `stock_code` | string | 5 位代码 | 文件路径/manifest | 必填 |
| 基础 | `name_zh` | string | 繁中名 | HKEX 活跃股票清单/公告标题 | 可空 |
| 基础 | `listing_date` | date | YYYY-MM-DD | 上市公告/manifest | 必填 |
| 发行结构 | `offer_price_hkd` | number | HKD/股 | 招股章程、配发结果 | 缺失为 0 |
| 发行结构 | `offer_shares` | number | 股数 | 招股章程“全球发售” | 缺失为 0 |
| 发行结构 | `offer_size_hkd` | number | HKD | `offer_price_hkd * offer_shares` 或 NLR | 缺失为 0 |
| 发行结构 | `post_listing_share_count` | number | 股数 | 招股章程“股本” | 缺失为 0 |
| 发行结构 | `implied_market_cap_hkd` | number | HKD | `offer_price_hkd * post_listing_share_count` | 缺失为 0 |
| 发行结构 | `initial_public_offer_pct` | number | 0-1 | 招股章程“香港公开发售” | 缺失为 0 |
| 发行结构 | `international_offer_pct` | number | 0-1 | 招股章程“国际发售” | 缺失为 0 |
| 发行结构 | `estimated_final_public_offer_pct` | number | 0-1 | 配发结果回拨后公开比例 | 缺失为 0 |
| 发行结构 | `old_share_pct` | number | 0-1 | 招股章程“销售股份/旧股” | 缺失为 0 |
| 发行结构 | `over_allotment_pct` | number | 0-1 | 超额配股权 | 缺失为 0 |
| 发行结构 | `stabilization_flag` | bool | 0/1 | 稳定价格行动披露 | 缺失为 false |
| 基石 | `cornerstone_pct` | number | 0-1，占发售/市值口径需记录 | 基石投资者章节 | 缺失为 0 |
| 基石 | `cornerstone_count` | number | 个数 | 基石投资者章节 | 缺失为 0 |
| 基石 | `top_cornerstone_pct` | number | 0-1 | 基石投资者章节 | 缺失为 0 |
| 估值 | `price_to_sales` | number | 倍 | 财务资料 + 市值 | 缺失为 0 |
| 估值 | `price_to_earnings` | number | 倍 | 财务资料 + 市值 | 盈利为负或缺失为 0，并用 flag 标注 |
| 财务 | `revenue_growth` | number | 0-1 | 财务资料最近一期同比/两年 CAGR | 缺失为 0 |
| 财务 | `gross_margin` | number | 0-1 | 财务资料 | 缺失为 0 |
| 财务 | `net_margin` | number | 0-1 | 财务资料 | 缺失为 0 |
| 财务 | `operating_cash_flow_margin` | number | 0-1 | 现金流量表 | 缺失为 0 |
| 用途 | `proceeds_rd_pct` | number | 0-1 | 所得款项用途 | 缺失为 0 |
| 用途 | `proceeds_capacity_pct` | number | 0-1 | 所得款项用途 | 缺失为 0 |
| 用途 | `proceeds_sales_pct` | number | 0-1 | 所得款项用途 | 缺失为 0 |
| 用途 | `proceeds_debt_pct` | number | 0-1 | 所得款项用途 | 缺失为 0 |
| 用途 | `proceeds_working_capital_pct` | number | 0-1 | 所得款项用途 | 缺失为 0 |
| 行业 | `clinical_stage_score` | number | 0-1 | 生物科技业务/管线章节 | 非生物医药为 0 |
| 行业 | `pipeline_count` | number | 个数 | 生物科技业务/管线章节 | 非生物医药为 0 |
| 行业 | `cash_runway_months` | number | 月 | 财务 + 研发开支 | 缺失为 0 |
| 行业 | `store_count_growth` | number | 0-1 | 消费/餐饮业务章节 | 非消费门店业为 0 |
| 行业 | `franchise_ratio` | number | 0-1 | 消费/餐饮业务章节 | 非消费门店业为 0 |
| 风险 | `customer_concentration_risk` | bool | 0/1 | 风险因素/业务 | 缺失为 false |
| 风险 | `profitability_risk` | bool | 0/1 | 风险因素/财务 | 缺失为 false |
| 风险 | `regulatory_risk` | bool | 0/1 | 风险因素 | 缺失为 false |

## 派生组合特征

| 字段 | 公式 | 说明 |
|---|---|---|
| `scarcity_score` | `log1p(public_subscription_multiple) - log(one_lot_success_rate + 0.01)` | 公开需求与一手稀缺度的组合 |
| `float_pressure` | `offer_size_hkd * estimated_final_public_offer_pct / market_cap_hkd` | 公开盘对市值的供给压力 |
| `scarcity_adjusted_float` | `float_pressure / log1p(public_subscription_multiple)` | 需求调整后的供给压力 |
| `quality_x_demand` | `quality_score * log1p(public_subscription_multiple)` | 基本面质量与需求交互 |
| `old_share_pressure` | `old_share_pct * offer_size_hkd / market_cap_hkd` | 旧股出售压力 |
| `use_of_proceeds_growth_pct` | `proceeds_rd_pct + proceeds_capacity_pct + proceeds_sales_pct` | 成长用途占比 |

## 置信度

| 置信度 | 含义 |
|---|---|
| `1.0` | 来自结构化配发结果/事件字段，或手工校验 |
| `0.8` | 来自招股章程明确数字模式，字段和单位可自动校验 |
| `0.5` | 来自 PDF 文本/表格弱匹配，需要人工复核 |
| `0.0` | 未抽取 |
