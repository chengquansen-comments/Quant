# 港股打新招股书特征工程线索（5 份样本）

## 样本

本次从已缓存的 HKEX 繁中原始文件中选取 5 只有招股章程与配发结果的样本，覆盖高热度、低热度、正收益、破发、不同行业与不同发行规模。

| 股票 | 中文名 | 行业 | 招股章程 | 配发结果 | 首日收益 | 公开倍数 | 一手率 | 发行规模 |
|---|---|---|---|---|---:|---:|---:|---:|
| 02589 | 滬上阿姨 | 非酒精饮料 | `2025042800056_c.pdf` | `2025050702205_c.pdf` | 40.03% | 3615.8x | 10.0% | 6.27 亿 |
| 09606 | 映恩生物-B | 生物科技制药 | `2025040700010_c.pdf` | `2025041401385_c.pdf` | 116.70% | 114.1x | 80.0% | 37.71 亿 |
| 01333 | 博雷頓 | 工业机械 | `2025042500056_c.pdf` | `2025050602876_c.pdf` | 38.33% | 197.7x | 2.0% | 4.68 亿 |
| 06831 | 綠茶集團 | 餐饮 | `2025050800014_c.pdf` | `2025051501490_c.pdf` | -12.52% | 316.5x | 40.0% | 24.21 亿 |
| 02565 | 派格生物醫藥-B | 生物科技制药 | `2025051900014_c.pdf` | `2025052601320_c.pdf` | -25.90% | 742.8x | 8.0% | 6.02 亿 |

源文件目录：`data/hkipo/hkex_documents/<stock_code>/`

## 共同可提取指标

5 份招股书的共同结构稳定，最适合优先做自动化抽取的是以下几类：

| 指标组 | 招股书位置 | 建议字段 | 模型价值 |
|---|---|---|---|
| 发售结构 | 全球发售、股本、发售统计 | `initial_public_offer_pct`、`international_offer_pct`、`offer_shares`、`post_listing_share_count`、`public_float_pct` | 衡量稀缺性、流通盘压力、公开回拨前的初始供需结构 |
| 估值锚 | 概要、财务资料、估值/市值段落 | `implied_market_cap_hkd`、`price_to_sales`、`price_to_earnings`、`ev_to_sales` | 区分“热但贵”和“热且仍有估值弹性” |
| 经营质量 | 财务资料、概要、业务 | `revenue_cagr_2y`、`latest_revenue_growth`、`gross_margin`、`net_margin`、`adjusted_net_margin`、`operating_cash_flow_margin` | 当前代码已有质量评分入口，但这些字段目前几乎全空 |
| 资本用途 | 未来计划及所得款项用途 | `proceeds_rd_pct`、`proceeds_capacity_pct`、`proceeds_sales_pct`、`proceeds_debt_pct`、`proceeds_working_capital_pct` | 区分成长投入、还债补血、渠道扩张，影响中短期估值叙事 |
| 基石与锁定 | 基石投资者、禁售承诺 | `cornerstone_pct`、`cornerstone_count`、`top_cornerstone_pct`、`lockup_months_weighted` | 既可能背书，也会减少流通；应和最终公开发售比例交互 |
| 旧股/超额配售 | 全球发售、股本、包销 | `old_share_pct`、`over_allotment_pct`、`stabilization_flag` | 旧股出售偏供给压力；超额配售和稳定价格机制影响首周路径 |
| 业务规模指标 | 业务章节 | 行业专用字段，如 `store_count_cagr`、`pipeline_stage_score`、`customer_concentration_pct`、`capacity_utilization`、`backlog_growth` | 通用财务之外的行业 alpha；适合按行业模板抽取 |
| 风险结构 | 风险因素 | `top_customer_risk_flag`、`profitability_risk_flag`、`regulatory_risk_flag`、`clinical_stage_flag`、`going_concern_flag` | 对破发尾部风险更有帮助，尤其是 B 股、生物医药、餐饮连锁 |

## 当前数据缺口

对 `return_model_training_dataset.csv` 的 163 条样本扫描结果：

| 字段 | 非零覆盖 |
|---|---:|
| `offer_size_hkd` | 98.8% |
| `market_cap_hkd` / `offer_to_market_cap_pct` | 44.8% |
| `cornerstone_pct` | 0.0% |
| `old_share_pct` | 0.0% |
| `price_to_sales` / `price_to_earnings` | 0.0% |
| `revenue_growth` / `gross_margin` / `net_margin` / `operating_cash_flow_margin` | 0.0% |
| `h_a_premium_pct` | 0.0% |

这说明模型里已有不少“招股书质量/估值”字段，但当前实际训练主要依赖需求、发行规模、近期市场和保荐人历史。优化空间不在新增模型结构，而在把招股书字段补实。

## 从 5 份样本得到的线索

1. 公开倍数不是单调解释首日收益。  
   02565 公开倍数 742.8x 但首日 -25.90%；09606 只有 114.1x 却首日 +116.70%。因此应引入“需求 × 质量/估值/叙事”的交互，而不是继续单独加大公开倍数权重。

2. 一手率/配发结构可能比公开倍数更能解释资金拥挤度。  
   01333 一手率 2.0%、公开倍数 197.7x、首日 +38.33%；06831 一手率 40.0%、公开倍数 316.5x、首日 -12.52%。建议新增 `scarcity_score = log(public_multiple) - log(one_lot_success_rate + eps)`，并和发行规模交互。

3. 生物医药-B 需要单独拆行业特征。  
   09606 与 02565 同属生物医药-B，但表现差异巨大。通用财务利润率对 B 股可能失效，应补 `clinical_stage_score`、`partner_license_flag`、`pipeline_count`、`cash_runway_months`、`rd_expense_ratio`。

4. 消费/餐饮不能只看品牌熟悉度和公开倍数。  
   02589 和 06831 都是消费场景，但一个大涨、一个破发。招股书里更关键的是门店/加盟结构、同店增速、单店收入、毛利率、净利率、供应链自营程度。建议给消费类单独抽 `store_count_growth`、`franchise_ratio`、`same_store_sales_growth`。

5. 发行规模与估值缺口要同时看。  
   09606 发行规模大且 `offer_to_market_cap_pct` 高，但表现极强；02589 发行规模较小且公开倍数极高，也强。单纯 `offer_size_hkd` 不够，建议引入 `float_pressure = offer_size_hkd * public_final_pct / market_cap_hkd`、`scarcity_adjusted_float = float_pressure / log1p(public_multiple)`。

## 优先落地顺序

1. 第一批：无 OCR 也容易稳定抽取/校验的字段  
   `implied_market_cap_hkd`、`offer_shares`、`post_listing_share_count`、`initial_public_offer_pct`、`international_offer_pct`、`old_share_pct`、`over_allotment_pct`。

2. 第二批：对模型最有价值、但需要表格解析的字段  
   `revenue_growth`、`gross_margin`、`net_margin`、`operating_cash_flow_margin`、`price_to_sales`、`price_to_earnings`。

3. 第三批：行业模板字段  
   生物医药-B：`clinical_stage_score`、`pipeline_count`、`cash_runway_months`、`rd_expense_ratio`。  
   消费/餐饮：`store_count_growth`、`franchise_ratio`、`same_store_sales_growth`。  
   工业/制造：`capacity_utilization`、`backlog_growth`、`top_customer_pct`。

4. 第四批：文本风险字段  
   先用规则/关键词做 flag，不直接把全文喂给模型：`customer_concentration_risk`、`profitability_risk`、`regulatory_risk`、`clinical_failure_risk`。

## 建议新增组合特征

| 特征 | 公式/定义 | 用途 |
|---|---|---|
| `scarcity_score` | `log1p(public_subscription_multiple) - log(one_lot_success_rate + 0.01)` | 衡量中签稀缺度 |
| `float_pressure` | `offer_size_hkd * public_final_pct / market_cap_hkd` | 衡量上市初期公开盘压力 |
| `scarcity_adjusted_float` | `float_pressure / log1p(public_subscription_multiple)` | 区分供给大但需求足、供给小但需求弱 |
| `quality_x_demand` | `quality_score * log1p(public_subscription_multiple)` | 避免把低质量高热度误判为高确定性 |
| `cornerstone_x_public_final_pct` | `cornerstone_pct * public_final_pct` | 已在文档中预留，需补数据 |
| `old_share_pressure` | `old_share_pct * offer_size_hkd / market_cap_hkd` | 旧股出售供给压力 |
| `use_of_proceeds_growth_pct` | R&D/产能/门店/销售用途合计占比 | 资金用途成长属性 |

## 结论

这 5 份招股书给出的核心方向是：不要继续只围绕公开倍数和一手率调参；下一轮有效提升应来自“招股书基本面 + 发行结构 + 需求拥挤度”的交互特征。当前代码和数据模型已经有 `cornerstone_pct`、`old_share_pct`、`price_to_sales`、`revenue_growth`、`gross_margin`、`net_margin` 等字段，最划算的工作是先写招股书解析器把这些字段补齐，然后重新训练 return/subscription 两个模型。

## 本轮执行状态

已落地以下文件：

- `data/hkipo/prospectus_feature_schema.md`：字段字典、缺失规则、置信度规则。
- `data/hkipo/prospectus_feature_sample_labels.tsv`：5 份样本的人工标注基线。
- `scripts/hkipo_extract_prospectus_features.py`：可复跑的 v1 补全脚本。
- `data/hkipo/prospectus_feature_backfill.tsv`：163 条样本的补全中间表。
- `data/hkipo/prospectus_feature_backfill_report.md`：覆盖率报告。

已接入 return ridge 训练集的安全组合特征：

- `feature_float_pressure`
- `feature_scarcity_adjusted_float`
- `feature_old_share_pressure`
- `feature_quality_x_demand`

`scarcity_score` 保留在研究补全表中，但未接入 return ridge 特征向量，因为它依赖真实一手中签率，属于配发结果后信息；在没有 live 可用的一手率预测字段前，不能作为首日 return live 特征。

本轮重导 `return_model_training_dataset.csv/md` 与 return 评估报告。Walk-forward 结果仍显示不满足晋升条件：`promotion_candidate=false`，原因是 `loss_ipo_avoidance_rate_below_current`；因此本轮只作为诊断/特征工程基础，不应晋升 champion。
