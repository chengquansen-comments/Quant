# HKIPO Allocation Alpha Optimization Plan

## 目标

构建下一代港股打新中签预测 challenger，重点优化甲尾以上档位，不直接替换 current A champion，不自动 promotion。

当前真实 baseline：`current_allocation_champion:A46:allocation_b_curve_expert`。

## 业务目标

- 甲尾以上档位预测不再只看中签率，而是预测获配手数区间与人均手数。
- 改善高档位获配手数、金额误差、必中档位与档位排序。
- 只在 current A champion 有系统性误差的区域启用 alpha。
- 默认回退 current A champion，避免全局重写。

## 关键约束：结果档位必须向申购档位对齐

- 配发结果公告里的档位行不能无条件等同于未来待选页面可申购档位。
- 结果档位和申购档位的关系允许是 `1:1`，也允许是 `1:N` 或区间映射。
- 记录结果时必须以申购档位为主轴，把结果档位对齐到申购档位后再保存中签率/获配率。
- 不能用结果表行号、结果表档位密度或结果表样例档位直接覆盖 live 申购菜单。
- `allocation_ladder_results.tsv` 中的 `application_lots` 只能作为历史结果观测点，用于拟合/评估“给定申请金额附近的获配曲线”。
- 从结果表导出的 `result_ladder_sample_lots` 只用于人工定位公告行，不作为 live feature，也不作为档位推荐规则。
- 任何从结果表求和反推公开发售股数的做法都降级为诊断参考；可入库回填的 stock-level 字段必须来自 HKEX 公告原文字段或其他可复核来源。
- 待选页面接入时必须增加映射层：`live subscription tier -> aligned allotment result observation(s)`，不能直接按结果表档位一一 lookup。

## 端到端流程

1. 数据加载

- 读取 `data/hkipo/allocation_ladder_results.tsv`。
- 清洗无效 stock_code、listing_date、offer_price、lot_size、application_lots、application_amount_hkd。
- 按 listing_date 严格排序。

2. Current Champion Baseline

- 从 Postgres `gene_records` 读取当前 allocation champion。
- 条件：`strategy_id=hkipo-subscription`, `model_type=allocation`, `role=champion`。
- 解码 `param_pack` 得到 `AllocationProductionModel` 与 `AllocationPrimaryMetric`。
- walk-forward 时只注入上市日前历史 allocation samples。

3. 高档位定义

- 核心高档位：甲尾及以上。
- 甲尾：`application_lots * offer_price * lot_size <= 5,000,000` 的最大档位。
- 高档位：`application_lots >= a_tail_lots`。
- 缺少完整档位时 fallback：`application_amount_hkd >= 4,000,000`。
- 注意：这里的 `application_lots` 是历史结果表观测档位，不代表 live 申购菜单。

4. Alpha 搜索

研究阶段不用正式 Axx 命名，使用 `exp_*` key。

当前第一轮候选：

- `exp_sparse_high_tier_boundary_alpha_v1`
- `exp_demand_divergence_curve_v1`
- `exp_same_batch_capital_pressure_v1`
- `exp_sparse_high_tier_alpha_combo_v1`

候选结构：

```text
base = current A champion expected allocated lots
if high_tier_or_boundary:
    correction = gated alpha correction
else:
    correction = 0
final_lots = clip(base + correction, 0, applied_lots)
final_rate = final_lots / applied_lots
```

5. Walk-forward 评估

- 每个 listing_date 只使用此前上市样本。
- 同一 stock_code 不参与自身训练统计。
- 不使用上市后字段作为 live 特征。
- 不硬编码 stock_code / 公司名。

6. 核心指标

整体指标：

- lots_mae
- amount_error_hkd
- allocation_rate_mae
- under_prediction_rate
- severe_under_prediction_rate
- over_prediction_rate
- one_lot_accuracy

高档位指标：

- high_tier_lots_mae
- high_tier_amount_error_hkd
- high_tier_under_prediction_rate
- high_tier_one_lot_accuracy

边界指标：

- a_tail_lots_mae
- b_head_lots_mae
- boundary_lots_mae

防过拟合：

- active_ratio <= 40%
- high_tier_active_ratio <= 70%
- single_stock_contribution <= 20%
- top5_stock_contribution <= 50%

7. Promotion Guard

进入正式 promotion round 前必须同时满足：

- high_tier_lots_mae 改善 >= 8%
- high_tier_amount_error_hkd 改善 >= 8%
- high_tier_one_lot_accuracy 不下降
- overall lots_mae 不恶化超过 2%
- overall amount_error_hkd 不恶化超过 2%
- overfit_guard_pass=true
- leakage_guard_pass=true

8. 写入 gene_records

只有 promotion guard 通过后才写 challenger：

- `strategy_id=hkipo-subscription`
- `model_type=allocation`
- `role=challenger`
- `param_pack` 存模型参数
- `window_scores` 存完整 walk-forward 报告
- `source_models` 标明 baseline 与实验来源

不自动设置 champion。

9. Runtime 接入

正式 challenger 必须进入 runtime：

- `internal/strategies/hkipo/allocation_evaluation.go`
- `internal/strategies/hkipo/allocation_calibration.go`
- `internal/strategies/hkipo/allocation_model.go`
- `internal/strategies/hkipo/params.go`

要求：

- `EstimateAllocation()` 可由 `AllocationProductionModel` 切换。
- live/backtest 共用同一 `Step()` 路径。
- strategy 代码不做 DB/file/network I/O。

10. 前端待选页面

进入前端前必须具备：

- challenger 已写入 `gene_records`。
- runtime 支持对应 `AllocationProductionModel`。
- model-components 能展示 challenger。
- 前端只展示，不自动切 champion。

## 本轮执行结果

输出：

- `data/hkipo/allocation_alpha_summary.json`
- `data/hkipo/allocation_alpha_report.md`

最佳实验：`exp_demand_divergence_curve_v1`。

结果：

- 高档位 lots MAE 从 `67.2574` 改善到 `64.3276`，改善约 `4.36%`。
- 高档位 amount error 从 `344878.12` 改善到 `323546.05`，改善约 `6.19%`。
- 未达到 promotion guard 的 8% 门槛。
- high_tier_one_lot_accuracy 从 `84.84%` 降至 `83.55%`。
- high_tier_active_ratio = `99.93%`，过宽。
- 单票贡献和 Top5 贡献过高，存在过拟合风险。

结论：

- demand divergence 有真实 alpha 信号。
- 当前 gate 太宽，不能上线。
- 下一轮应把 demand divergence 改成 selected-risk/sparse gate，只作用在甲尾/乙头边界和 public-margin 强背离样本。

## 下一步

优先做：`exp_sparse_boundary_demand_veto_v2`。

约束：

- active_ratio <= 25%
- high_tier_active_ratio <= 45%
- 只作用于甲尾、乙头、边界 K±2、public/margin 极端背离。
- 不牺牲 one_lot_accuracy。
- 不允许单票贡献超过 20%。

## 第二轮执行结果：Sparse Demand Veto

新增候选：

- `exp_sparse_boundary_demand_veto_v2`
- `exp_sparse_low_mid_demand_veto_v3`
- `exp_sparse_low_mid_demand_veto_v4`
- `exp_sparse_low_mid_demand_veto_v5`

本轮结论：

- v2 证明边界 veto 本身不是主要突破点，boundary segment 反而变差。
- v3/v4/v5 证明 low/mid demand + public 强于 margin 的高档位 veto 有稳定方向性。
- v4 是当前 guard-aware 最优：active 600 行，高档位 active 600/1392，one-lot accuracy 不下降。
- v5 是力度上限测试：高档位 MAE 和金额误差改善更大，但单票/Top5 贡献集中度变差。

Guard-aware best：`exp_sparse_low_mid_demand_veto_v4`。

v4 相对 A46：

- high_tier_lots_mae: `67.2574 -> 65.9379`，改善约 `1.96%`。
- high_tier_amount_error_hkd: `344878.12 -> 331035.57`，改善约 `4.01%`。
- high_tier_one_lot_accuracy: `84.84% -> 84.84%`，不下降。
- active_ratio: `12.14%`。
- high_tier_active_ratio: `43.10%`。

未通过 promotion：

- high_tier_lots_mae 未达到 8% 改善。
- high_tier_amount_error_hkd 未达到 8% 改善。
- single_stock_contribution 略高于 20%。
- top5_stock_contribution 高于 50%。

下一步不应继续加大 demand veto 力度。v5 已显示力度增加会带来更强样本集中度，存在过拟合风险。

下一条更值得尝试的突破方向：

- 从 veto 转向“高档位低估补偿 alpha”。
- 重点打 A46 的系统性 under-prediction：尤其 low/mid demand 下甲尾以上真实均值远高于 baseline 的样本。
- 需要新增 live-only 的 under-allocation risk score：结构性 shares/pool ratio、clawback、public_final_pct、有效 B 头位置、same-batch 冷门错杀。
- correction 方向应允许 uplift，但必须避免放大高热票过估。

## 第三轮执行结果：High-tier Under-allocation Uplift

新增候选：

- `exp_sparse_high_tier_under_alloc_uplift_v6`
- `exp_sparse_high_tier_under_alloc_uplift_v7`
- `exp_sparse_high_tier_under_alloc_combo_v8`
- `exp_low_mid_high_tier_surface_uplift_v9`
- `exp_low_mid_high_tier_surface_uplift_v10`

结论：

- structural-gap uplift 触发过窄，v6/v7 只触发 1-2 行，说明当前 live structural curve 不能覆盖 A46 的低估面。
- 直接 low/mid high-tier surface uplift 明确失败，v9/v10 只触发 30 行但显著恶化 high-tier MAE。
- uplift 方向不能用简单 bucket multiplier 继续推进，否则会快速变成少数票驱动的过拟合。
- 当前 guard-aware best 仍是 `exp_sparse_low_mid_demand_veto_v4`。

当前 best v4：

- active_rows: `600 / 4942`
- high_tier_active_rows: `600 / 1392`
- high_tier_lots_mae: `67.2574 -> 65.9379`
- high_tier_amount_error_hkd: `344878.12 -> 331035.57`
- high_tier_one_lot_accuracy: 不下降
- 未通过 promotion guard

下一步建议：

- 不继续做单一方向的加分或降分。
- 下一轮应先做 oracle-style error decomposition：按 live 特征找 A46 大幅低估/高估的可分离区域。
- 重点寻找可以同时满足样本分散和高改善的 gate，而不是继续调权重。
- 候选方向：`exp_high_tier_error_cluster_gate_v1`，先输出 cluster diagnostics，再决定是否建 challenger。

## 第四轮执行结果：Error Cluster Gate

新增内容：

- `error_clusters` 诊断输出。
- markdown 报告增加 Error Clusters 表。
- 新增候选：
  - `exp_cluster_low_mid_public_margin_uplift_v11`
  - `exp_cluster_low_mid_uncrowded_uplift_v12`

关键诊断：

- `low_mid_public_gt_margin` 样本 687 行，A46 均值层面明显低估，error_share 约 96%。
- `high_tier_low_demand` 样本 366 行，MAE 很高，error_share 约 74%。
- `low_mid_uncrowded` 样本 404 行，均值层面也低估。

但候选验证失败：

- v11 对 `low_mid_public_gt_margin` 做 uplift 后，high_tier_lots_mae 恶化到 `76.4180`。
- v12 对 `low_mid_uncrowded` 做 uplift 后，high_tier_lots_mae 恶化到 `67.9271`。

结论：

- cluster 均值低估不等于可上线 alpha。
- 这些 cluster 内部误差高度异质，同时存在大量 over-prediction 样本。
- 继续使用粗粒度 live bucket 加权会过拟合或恶化。
- 当前最稳仍是 `exp_sparse_low_mid_demand_veto_v4`，但不够 promotion。

下一步如果继续 allocation alpha，应进入更细粒度的 cluster split：

- 在 `low_mid_public_gt_margin` 内继续按 applied_lots rank、B-position、actual ladder tier position proxy、baseline_lots bucket、same_batch_pressure、offer size proxy 分裂。
- 目标不是均值 uplift，而是找能分离 over/under 的二级 gate。
- 如果二级 gate 仍不能稳定分离，应停止 allocation alpha 研究，回到数据质量/特征补全，例如 valid_applications、real B-position、public final pct。

## 第五轮执行结果：Low/Mid Public>Margin 二级 Split 与 Offer Proxy Router

新增内容：

- `error_splits` 诊断输出，专门拆 `low_mid_public_gt_margin`。
- 新增候选：
  - `exp_cluster_offer_proxy_router_v13`
  - `exp_cluster_offer_proxy_router_v14`
  - `exp_cluster_offer_proxy_router_capped_v15`
  - `exp_cluster_offer_proxy_router_capped_v16`

关键 split 发现：

- `lm_pub_gt_margin_offer_proxy_small`：411 行，A46 明显低估，bias `-133.02`。
- `lm_pub_gt_margin_offer_proxy_mid`：208 行，A46 明显高估，bias `+19.48`。
- `lm_pub_gt_margin_offer_proxy_large`：68 行，A46 明显高估，bias `+165.68`。

这说明 `low_mid_public_gt_margin` 内部不是统一 uplift，而是发行规模维度上的方向反转：

- small offer proxy：应 uplift。
- mid/large offer proxy：应 veto/shrink。

候选结果：

- v14 首次通过基础 promotion 指标：
  - high_tier_lots_mae: `67.2574 -> 61.3166`
  - high_tier_amount_error_hkd: `344878.12 -> 312733.77`
  - high_tier_one_lot_accuracy: 不下降
  - active_rows: `415`
- 但 v14 贡献过度集中：
  - top1 contribution: `61.47%`
  - top5 contribution: `87.45%`
- capped v15/v16 显著降低 top1，但 high_tier 改善回落到 1-2%，不达 promotion。

结论：

- Offer proxy router 是目前最强 alpha 方向，首次打过 high-tier MAE/amount 的基础门槛。
- 但未通过防过拟合，不建议 promotion。
- 下一步不应继续简单 cap，而应在 v14 的收益来源内做 leave-one-stock / year-window 稳定性诊断，确认是不是单只极端票贡献。
- 如果 v14 的主要贡献来自少数极端票，必须继续拆分或放弃；如果是某一可解释机制，则需要设计非 stock-code 的稳定 gate。

## 第六轮执行结果：V14 稳定性诊断

新增内容：

- 每个 candidate 输出 `stability_diagnostics`。
- 新增稳定性 guard：
  - drop top1 后 high-tier MAE 至少改善 5%。
  - drop top5 后 high-tier MAE 至少改善 3%。
  - 年度窗口改善不能只集中在少数年份。

V14 诊断：

- raw high_tier_lots_mae: `67.2574 -> 61.3166`。
- raw high_tier_amount_error_hkd: `344878.12 -> 312733.77`。
- top1 contribution: `61.47%`。
- top5 contribution: `87.45%`。
- drop top1 后 high-tier MAE 改善只剩 `1.63%`。
- drop top5 后 high-tier MAE 反而恶化 `-1.95%`。
- 2025 年 high-tier MAE 只改善 `0.74%`。
- 2026 年 high-tier MAE 改善 `50.13%`。

结论：

- v14 的 raw alpha 不稳定，主要来自 2026 和少数 top contributor。
- 稳定性 guard 明确失败，不能进入 promotion。
- capped v15/v16 降低集中度后，基础指标不再达标。

研发判断：

- Offer proxy router 是真实有信号的方向，但当前样本下没有达到可上线稳定性。
- 如果继续推进，需要扩展样本或补充更直接的 live 特征来解释 top contributor 机制。
- 在现有数据字段下，不建议继续用规则权重堆 alpha。

下一步建议：

1. 暂停 allocation alpha promotion。
2. 补齐/校验高档位核心特征：真实 B-position、valid_applications、public_final_pct、pool_public_offer_shares、最终回拨后公开发售股数。
3. 对 v14 top contributor 做人工机制复盘，但不能硬编码 stock_code。
4. 若补特征后再开新一轮，应先做 feature completeness audit，再重跑 error split。

## 第七轮执行结果：Feature Completeness Audit

新增内容：

- `feature_audit` 诊断输出。
- markdown 报告增加 Feature Audit 和 V14 Top Contributors 表。

关键覆盖率：

- high_tier:
  - final_public_offer_shares coverage: `67.5%`
  - pool_public_offer_shares coverage: `67.5%`
  - margin_subscription_multiple coverage: `0.6%`
  - b_position coverage: `92.2%`
- low_mid_public_gt_margin:
  - final_public_offer_shares coverage: `62.4%`
  - pool_public_offer_shares coverage: `62.4%`
  - margin_subscription_multiple coverage: `0.3%`
- v14_active:
  - final/pool public shares coverage: `100%`
  - b_position coverage: `95.2%`
  - margin_subscription_multiple coverage: `0.0%`
- v14_top5_stock_rows:
  - b_position coverage: `31.9%`
  - margin_subscription_multiple coverage: `0.0%`

Top contributor 机制画像：

- v14 最大贡献来自 `02714`，贡献占比 `61.47%`，listing year `2026`。
- 该票 public_subscription_multiple = `4.9`，margin_subscription_multiple = `0`。
- baseline high-tier MAE `799.62`，v14 high-tier MAE `224.55`。
- 由于 margin field 为 0，无法判断这是“真实弱孖展”还是“缺失孖展数据”。

结论：

- 当前 v14 的关键 alpha 依赖 public/margin divergence，但 margin_subscription_multiple 在关键样本中基本缺失。
- 因此 v14 不能 promotion，即使 raw 指标打过 A46。
- 继续在当前字段上调权重会把“缺失值模式”当成 alpha，过拟合风险极高。

下一步硬门槛：

1. 补齐 margin_subscription_multiple，至少覆盖 high_tier 和 v14-like 样本。
2. 补齐 final_public_offer_shares / pool_public_offer_shares 至 high_tier 覆盖率 >= 90%。
3. 校验 top contributor 的 B-position 覆盖，尤其非高档位行导致的 top5 stock rows 低覆盖问题。
4. 补完后重跑 `evaluate_allocation_alpha`，优先看 v14 是否仍然有效。

## 第八轮执行结果：Feature Backfill Manifest

新增工具：

- `tools/hkipo/audit_allocation_feature_backfill`

新增产物：

- `data/hkipo/allocation_feature_backfill_manifest.json`
- `data/hkipo/allocation_feature_backfill_manifest.md`

目标：

- 把第七轮的 feature audit 转成可执行回填清单。
- 按 stock 聚合 high-tier / v14-like / top contributor 缺失字段。
- 给出优先级排序和 sample application lots。

整体缺口：

- parsed_rows: `5149`
- total_stocks: `135`
- high_tier_rows: `1436`
- v14_like_rows: `724`

覆盖率：

- high_tier margin_subscription_multiple coverage: `0.6%`
- high_tier final_public_offer_shares coverage: `65.9%`
- high_tier pool_public_offer_shares coverage: `65.9%`
- v14_like margin_subscription_multiple coverage: `0.3%`
- v14_like final_public_offer_shares coverage: `60.2%`
- top_contributor margin_subscription_multiple coverage: `0.0%`

最高优先级回填股票：

1. `02714`，v14 top contributor share `61.47%`，缺 `margin_subscription_multiple`。
2. `00501`，v14 top contributor share `9.43%`，缺 `margin_subscription_multiple`。
3. `02259`，v14 top contributor share `5.21%`，缺 `margin_subscription_multiple`。
4. `07618`，v14 top contributor share `4.94%`，缺 `margin_subscription_multiple`。
5. `03881`，v14 top contributor share `6.41%`，缺 `margin_subscription_multiple`。
6. `06031`，缺 `margin_subscription_multiple`、`final_public_offer_shares`、`pool_public_offer_shares`。

结论：

- 当前 allocation alpha 最大 blocker 是数据缺失，不是模型形式。
- 必须先回填 margin_subscription_multiple，否则 public/margin divergence 不能作为 live alpha 使用。
- high-tier final/pool public shares 覆盖率不足 90%，会影响 offer proxy router 的泛化判断。

执行建议：

1. 先回填 top contributor 5 只股票的 margin_subscription_multiple。
2. 再回填 `v14_like` 中缺 final/pool public shares 的股票。
3. 回填后先跑 `audit_allocation_feature_backfill`，确认 coverage 提升。
4. 再跑 `evaluate_allocation_alpha`，重点观察 v14 是否仍打过 A46 且稳定性是否改善。

## 第九轮执行结果：Feature Backfill Apply Preview

新增工具：

- `tools/hkipo/apply_allocation_feature_backfill`

新增产物：

- `data/hkipo/allocation_feature_backfill_template.tsv`
- `data/hkipo/allocation_feature_backfill_apply_preview.json`
- `data/hkipo/allocation_feature_backfill_apply_preview.md`

修正：

- B-position 缺失只在 `AllocationPool == B` 或申请金额大于 `5,000,000` 的行中计入。
- A 尾以上高档位行不再被错误计入 B-position 缺失。
- 因此当前 top contributor 的主要 blocker 是 `margin_subscription_multiple`，不是 B-position。

Apply preview 结果：

- apply: `false`
- rows_read: `5149`
- rows_changed: `0`
- stocks_changed: `0`
- warnings: `0`

结论：

- 当前模板的 fill 列仍为空，因此没有任何自动改动。
- 本地数据里没有可安全自动推断的孖展倍数字段；不能把 0 当成真实弱孖展，也不能凭模型反推填值。
- 下一步必须从招股结果公告/可靠源人工或半自动抽取 `margin_subscription_multiple`，填入模板后再 apply。

安全回填流程：

1. 在 `data/hkipo/allocation_feature_backfill_template.tsv` 填写 `fill_margin_subscription_multiple`、必要时填写 `fill_final_public_offer_shares`、`fill_pool_public_offer_shares`、`fill_public_final_pct`。
2. 预览：

```bash
go run ./tools/hkipo/apply_allocation_feature_backfill
```

3. 确认 `data/hkipo/allocation_feature_backfill_apply_preview.md` 无异常 warning。
4. 写出候选 TSV：

```bash
go run ./tools/hkipo/apply_allocation_feature_backfill --apply
```

5. 用候选 TSV 重跑覆盖率审计：

```bash
go run ./tools/hkipo/audit_allocation_feature_backfill \
  --input data/hkipo/allocation_ladder_results.backfilled.tsv
```

6. 用候选 TSV 重跑 alpha 评估：

```bash
go run ./tools/hkipo/evaluate_allocation_alpha \
  --input data/hkipo/allocation_ladder_results.backfilled.tsv
```

下一步判断标准：

- high_tier `margin_subscription_multiple` coverage 明显提升。
- v14_like `margin_subscription_multiple` coverage 明显提升。
- `exp_cluster_offer_proxy_router_v14` 在补齐后仍能保持 high-tier lots MAE / amount error 改善。
- top contributor 占比下降，不能继续依赖单一股票贡献。
- 分年份改善必须更均衡，不能只靠 2026 样本。

## 第十轮执行结果：结果档位映射约束与 HKEX 字段抽取

新增约束：

- 配发结果公告里的档位行不是 live 申购档位菜单。
- 结果表档位只能作为历史曲线观测点，不能直接一一映射到待选页面申购档位。
- 模板中的样例档位列已改为 `result_ladder_sample_lots_not_live_menu`，只用于人工定位公告行。
- 禁止用结果表行求和来回填 stock-level 字段；可入库字段必须来自 HKEX 公告原文或其他可复核来源。

新增工具：

- `tools/hkipo/extract_allocation_hkex_sources/main.py`

新增产物：

- `data/hkipo/allocation_hkex_source_extraction.json`
- `data/hkipo/allocation_hkex_source_extraction.md`
- `data/hkipo/allocation_feature_backfill_hkex_suggestions.tsv`
- `data/hkipo/allocation_feature_backfill_hkex_apply.json`
- `data/hkipo/allocation_feature_backfill_hkex_apply.md`
- `data/hkipo/allocation_ladder_results.hkex_backfilled.tsv`
- `data/hkipo/allocation_feature_backfill_hkex_manifest.json`
- `data/hkipo/allocation_feature_backfill_hkex_manifest.md`
- `data/hkipo/allocation_alpha_hkex_backfilled_summary.json`
- `data/hkipo/allocation_alpha_hkex_backfilled_report.md`

HKEX 抽取结果：

- 优先 6 只样本中，HKEX 可安全抽取 final/pool public offer shares 的样本数：`5`。
- 能生成实际回填建议的样本数：`1`，即 `06031`。
- `margin_subscription_multiple` 建议数：`0`。
- 原因：HKEX 配发结果公告不提供券商孖展倍数，不能从公告中自动回填。

HKEX 候选回填：

- 写出候选 TSV：`data/hkipo/allocation_ladder_results.hkex_backfilled.tsv`。
- 只补 `06031` 的 `final_public_offer_shares=58042600`、`pool_public_offer_shares=29021300`。
- 改动行数：`47`。
- 原始 `allocation_ladder_results.tsv` 未替换。

覆盖率变化：

- high_tier final/pool public shares coverage: `65.9% -> 67.3%`。
- v14_like final/pool public shares coverage: `60.2% -> 63.0%`。
- high_tier margin coverage: `0.6% -> 0.6%`，无改善。
- v14_like margin coverage: `0.3% -> 0.3%`，无改善。

HKEX backfilled alpha 评估：

- baseline high_tier lots_mae: `67.2574`。
- best candidate: `exp_cluster_offer_proxy_router_v14`。
- best high_tier lots_mae: `60.5000`。
- best high_tier amount_error_hkd: `309254.81`。
- promotion_candidate: `false`。
- failure reason: `stability_guard_failed` + `overfit_guard_failed`。
- single_stock_contribution_max: `54.32%`。
- top5_stock_contribution: `84.55%`。

结论：

- HKEX stock-level shares 补齐方向是必要的数据卫生工作，但不是当前突破 alpha 的主瓶颈。
- 当前 A 模型突破仍卡在 `margin_subscription_multiple` 数据源，而不是模型结构。
- 若继续在 margin 缺失状态下优化 public/margin divergence，仍会把缺失模式当 alpha，过拟合风险不可接受。

下一步只做一件事：

- 接入或人工补齐可复核的券商孖展倍数源；先覆盖 top contributor 与 v14_like 样本，再重新评估，不继续调 alpha 权重。

## 第十一轮执行结果：结果档位向申购档位对齐

修正原则：

- 申购档位是主轴，结果档位是观测。
- 如果结果档位和申购档位一致，则记录为 `1:1`。
- 如果多个结果档位落到同一个申购档位附近，则记录为 `1:N`，当前实现取获配率均值。
- 如果申购档位不存在，才保留结果档位作为 fallback，不覆盖候选的 `ApplicationLotTiers`。

代码修正：

- `rowsToBatchesWithActualAllocationRates` 不再用配发结果档位覆盖 `candidate.ApplicationLotTiers`。
- 新增 `alignActualAllocationRatesToApplicationTiers`：
  - 输入：配发结果档位获配率、候选申购档位、申购档位来源。
  - 输出：以申购档位为 key 的 `ActualAllocationRatesByLots`。
  - 多个结果档位映射到同一申购档位时，对获配率求平均。
- 新增测试覆盖：
  - 申购档位 `[10,20,40]`。
  - 结果档位 `{9:0.30, 11:0.20, 40:0.05}`。
  - 输出记录为 `{10:0.25, 40:0.05}`，不会保存结果档位 `9/11` 为申购档位。

新增诊断：

- `evaluate_allocation_alpha` 报告增加 `ladder_mapping_diagnostics`。
- 用于提示结果表是历史观测，不是无条件 live 申购菜单。
- 标记宽档位间隔、边界间隔、平坦获配区域，提示哪些股票必须用区间映射或邻近档位聚合。

本轮重跑诊断：

- total_stocks: `135`。
- result_rows: `5149`。
- stocks_with_sparse_ladder: `5`。
- stocks_with_wide_amount_gap: `94`。
- stocks_with_flat_outcome_regions: `130`。
- stocks_with_boundary_gap: `54`。
- max_adjacent_lots_ratio: `200`。
- max_adjacent_amount_gap_hkd: `417206400`。
- 这说明大量样本存在 `1:N` 或区间映射风险，不能用结果档位精确 lookup 替代申购档位。

后续建模口径：

- 训练样本应逐步迁移为 `application_tier_lots -> aligned_result_metrics`。
- 待选页面只消费申购档位主轴预测。
- 结果表只能作为对齐后的监督信号，不再直接作为候选申购档位来源。

## 第十二轮执行结果：申购档位主轴对齐产物

新增工具：

- `tools/hkipo/audit_allocation_tier_alignment`

新增产物：

- `data/hkipo/allocation_tier_alignment_summary.json`
- `data/hkipo/allocation_tier_alignment_report.md`
- `data/hkipo/allocation_tier_alignment_records.tsv`

目标：

- 从 Postgres `HKIPOEvent.ApplicationLotTiersJSON` 读取真实申购档位。
- 从 `allocation_ladder_results.tsv` 读取配发结果档位。
- 输出 `application_tier_lots -> result_tier_lots[]` 的对齐记录。
- 后续训练/回测优先消费这个对齐层，而不是直接消费 raw result ladder key。

对齐规则：

- `1:1_exact`：结果档位和申购档位完全一致。
- `1:1_nearest`：一个结果档位对齐到最近申购档位。
- `1:N_aligned`：多个结果档位聚合到同一个申购档位，当前记录平均获配率。
- `fallback_result_tier`：没有申购档位时才保留结果档位作为 fallback。

本轮结果：

- total_stocks: `135`。
- stocks_with_application_tiers: `135`。
- stocks_without_application_tiers: `0`。
- application_tier_count: `6261`。
- alignment_record_count: `4490`。
- exact_1_to_1_records: `3839`。
- nearest_1_to_1_records: `126`。
- one_to_many_records: `525`。
- fallback_result_records: `0`。
- max_result_tiers_per_application_tier: `6`。

关键结论：

- 所有 135 只股票都有已保存申购档位，可以完全避免 fallback 到结果档位。
- `525` 个申购档位存在 `1:N` 结果映射，说明结果档位和申购档位确实不能简单一一等同。
- 训练新 A 模型时应先把 raw ladder 转为 alignment records，再计算高档位获配手数、平均获配率、必中档位。

下一步优化方向：

- 将 `evaluate_allocation_alpha` 和后续新模型训练输入切换到 `allocation_tier_alignment_records.tsv`。
- 对 `1:N_aligned` 不只取均值，增加区间特征：min/max result lots、rate dispersion、allocated lots dispersion。
- 在待选页面上按申购档位展示预测，不展示结果档位。

## 第十三轮执行结果：Aligned Alpha 初版评估

新增工具：

- `tools/hkipo/evaluate_allocation_aligned_alpha`

新增产物：

- `data/hkipo/allocation_aligned_alpha_summary.json`
- `data/hkipo/allocation_aligned_alpha_report.md`

评估口径：

- 输入标签为 `allocation_tier_alignment_records.tsv`。
- 样本主键为 `application_tier_lots`，不是 raw result tier。
- walk-forward 使用历史样本，默认每个日期最多使用最近 `1200` 条 raw ladder calibration rows，避免评估工具不可用。
- challenger 只在研究工具中评估，不写入 `gene_records`，不替换 champion。

Current A champion aligned baseline：

- rows: `4490`。
- high_tier_rows: `989`。
- one_to_many_rows: `525`。
- high_tier lots_mae: `86.6997`。
- high_tier amount_error_hkd: `443603.96`。
- high_tier under_prediction_rate: `63.70%`。
- high_tier predicted_mean_lots: `91.50`。
- high_tier actual_mean_lots: `140.06`。

分段诊断：

- `high_amount_5_20m`：count `457`，lots_mae `28.9118`，bias `-22.46`，under `74.18%`。
- `high_amount_gte20m`：count `448`，lots_mae `159.2200`，bias `-81.75`，under `48.88%`，over `50.22%`。
- `high_demand_mid`：count `103`，lots_mae `228.4994`，bias `-197.15`。
- `high_demand_high`：count `142`，lots_mae `173.7462`，bias `-148.40`。
- `high_demand_extreme`：count `636`，lots_mae `3.9351`，bias `-0.71`。

Challenger 搜索结果：

- best: `exp_aligned_5_20m_micro_uplift_v5`。
- active_rows: `144`。
- high_tier lots_mae: `86.5453`，仅小幅优于 baseline。
- high_tier amount_error_hkd: `443806.62`，略差于 baseline。
- promotion_candidate: `false`。
- promotion_reason: `high_tier_lots_mae_not_improved_5pct;high_tier_amount_error_not_improved_5pct`。

结论：

- 申购档位对齐后，current A champion 的高档位保守问题更清楚：平均预测 `91.50` 手，实际 `140.06` 手。
- 但简单 uplift 不足以成为 alpha：会把 over/under 混合的 `>=20m` 大额段搞坏。
- `extreme demand` 段表现已很好，不应继续加 alpha。
- 下一步真正突破点不是全局加分，而是单独建 `5-20m 非 extreme` 与 `mid/high demand` 的稀疏 uplift，并对 `>=20m` 做 veto/分流。

## 第十四轮执行结果：完整计划一次性推进到止损点

执行范围：

- 固化 `allocation_tier_alignment_records.tsv` 为 aligned label 主输入。
- 增加 `1:N` 区间离散度字段：
  - `allocation_rate_stddev`
  - `actual_allocated_lots_stddev`
- 新增 guarded combo challenger：
  - `exp_aligned_combo_guarded_v7`
- 执行完整 aligned alpha walk-forward 评估。
- 未写入 `gene_records`。
- 未迁入 runtime。
- 未改 champion。

Guarded combo 逻辑：

- `>=20m` 大额段默认回退 baseline。
- `extreme demand` 默认回退 baseline。
- `1:N_aligned` 做 shrink。
- 结果区间离散度过高直接回退 baseline。
- `5-20m` 非 extreme 小幅 uplift。
- `mid/high demand` 小幅 uplift。

最新评估结果：

- baseline high_tier lots_mae: `86.6997`。
- baseline high_tier amount_error_hkd: `443603.96`。
- best candidate: `exp_aligned_combo_guarded_v7`。
- best high_tier lots_mae: `86.5272`。
- best high_tier amount_error_hkd: `443710.80`。
- active_rows: `161`。
- high_tier_active_rows: `161`。
- high_tier under_prediction_rate: `63.70% -> 61.98%`。
- high_tier over_prediction_rate: `35.09% -> 36.80%`。
- promotion_candidate: `false`。
- promotion_reason: `high_tier_lots_mae_not_improved_5pct;high_tier_amount_error_not_improved_5pct`。

结论：

- aligned label 主轴已经打通，可以作为后续 A 模型正式训练入口。
- guarded combo 能轻微降低高档位 lots MAE 和 under-prediction，但改善幅度太小，且 amount error 没改善。
- 当前不满足 promotion guard，不应迁 runtime，不应写 challenger gene。
- 继续靠规则 uplift 的 alpha 空间已经很小，下一轮突破点应转向“高档位结构模型”：
  - 直接建模 `expected_allocated_lots / application_tier_lots` 曲线。
  - 对 `5-20m`、`>=20m`、`mid/high demand` 分别建分段曲面。
  - 引入 `margin_subscription_multiple` 后再重做 demand divergence。
  - 对 `1:N_aligned` 使用区间目标，而不是均值点目标。

落地状态：

- 数据层：完成。
- 评估层：完成。
- 研究 challenger：完成但不达标。
- runtime 迁移：未执行，原因是 promotion guard 未通过。
- challenger gene 写入：未执行，原因是 promotion guard 未通过。

## 第十五轮执行结果：高档位结构模型评估

执行范围：

- 新增结构模型候选：
  - `exp_structural_pool_share_v1`
  - `exp_tier_curve_residual_v2`
  - `exp_large_amount_router_v3`
  - `exp_mapping_confidence_interval_v4`
  - `exp_structural_curve_combo_v5`
- 结构模型只在 `tools/hkipo/evaluate_allocation_aligned_alpha` 中评估。
- 未迁 runtime。
- 未写 `gene_records`。
- 未改 champion。

结构模型设计：

- `structural_pool_share_v1`：使用 `application_shares / effective_demand` 的结构估计，与 A champion baseline blend。
- `tier_curve_residual_v2`：在结构估计上叠加历史 demand/high-tier residual。
- `large_amount_router_v3`：`>=20m` 和 `extreme demand` 回退 baseline，只在非 extreme 高档位使用结构估计。
- `mapping_confidence_interval_v4`：对 `1:N` 和高离散标签 shrink。
- `structural_curve_combo_v5`：组合 amount bucket、demand bucket、mapping confidence 和结构估计。

最新结果：

- baseline high_tier lots_mae: `86.6997`。
- baseline high_tier amount_error_hkd: `443603.96`。
- best candidate: `exp_large_amount_router_v3`。
- best high_tier lots_mae: `85.7370`。
- best high_tier amount_error_hkd: `438711.16`。
- active_rows: `171`。
- high_tier_active_rows: `171`。
- high_tier under_prediction_rate: `63.70% -> 61.38%`。
- high_tier severe_under_prediction_rate: `25.18% -> 23.36%`。
- high_tier over_prediction_rate: `35.09% -> 37.41%`。
- promotion_candidate: `false`。
- promotion_reason: `high_tier_lots_mae_not_improved_5pct;high_tier_amount_error_not_improved_5pct`。

候选排序观察：

- `exp_large_amount_router_v3` 是当前最强，说明 `>=20m` 与 `extreme demand` 回退 baseline 是正确方向。
- `exp_structural_curve_combo_v5` 接近最强，但略弱于 router。
- 纯结构模型 `exp_structural_pool_share_v1` 改善 lots MAE 很小且金额误差变差。
- 带 residual 的 `exp_tier_curve_residual_v2` 明显过激，over-prediction 升高，不可用。

结论：

- 高档位结构模型方向优于规则 uplift，但当前仍不到 promotion 级别。
- 已经找到可保留的模型范式：`large_amount_router + 非 extreme 结构估计 + >=20m 回退`。
- 下一轮若要继续提升，核心不应再调全局权重，而应：
  - 对 `5-20m` 内部继续按 pool_position 分层。
  - 对 `mid/high demand` 引入真实 `margin_subscription_multiple` 后重新建 effective demand。
  - 对 `1:N_aligned` 用区间 loss，而不是均值 label。
  - 加 drop-top1/drop-top5/year stability guard 后再考虑 challenger gene。

落地判断：

- 数据层可落地。
- 评估层可落地。
- 当前结构 challenger 不建议 promotion。
- 不进入 runtime。
- 不写 challenger gene。

## 第十六轮执行结果：live-safe 与抗过拟合诊断

执行范围：

- 在 aligned alpha 工具中增加候选 `exp_live_safe_segment_residual_v8`。
- 增加候选级 `live_safe` 标记，区分可上线特征和标签侧诊断实验。
- 增加稳定性诊断：drop-top1、drop-top5、年份分段、mapping type 分段、top stock contribution。
- 重新跑完整 aligned walk-forward。
- 未迁 runtime。
- 未写 `gene_records`。
- 未改 champion。

重要防过拟合结论：

- 早期部分实验候选使用了 `1:N` mapping、对齐标签离散度等结果标签侧信息，只能作为诊断，不应作为 live 模型 alpha。
- 当前可视为 live-safe 的候选包括：
  - `exp_structural_pool_share_v1`
  - `exp_tier_curve_residual_v2`
  - `exp_large_amount_router_v3`
  - `exp_structural_curve_combo_v5`
  - `exp_live_safe_segment_residual_v8`
- 最强候选 `exp_large_amount_router_v3` 是 live-safe，但改善幅度仍不足。

最新结果：

- baseline high_tier lots_mae: `86.6997`。
- baseline high_tier amount_error_hkd: `443603.96`。
- best candidate: `exp_large_amount_router_v3`。
- best high_tier lots_mae: `85.7370`。
- best high_tier amount_error_hkd: `438711.16`。
- best active_rows: `171`。
- best high_tier_active_rows: `171`。
- best high_tier under_prediction_rate: `63.70% -> 61.38%`。
- best high_tier severe_under_prediction_rate: `25.18% -> 23.36%`。
- best high_tier over_prediction_rate: `35.09% -> 37.41%`。
- promotion_candidate: `false`。
- promotion_reason: `high_tier_lots_mae_not_improved_5pct;high_tier_amount_error_not_improved_5pct`。

`exp_live_safe_segment_residual_v8` 结果：

- high_tier lots_mae: `86.6472`。
- high_tier amount_error_hkd: `443345.89`。
- active_rows: `248`。
- high_tier_active_rows: `248`。
- high_tier under_prediction_rate: `62.29%`。
- high_tier over_prediction_rate: `36.30%`。
- drop_top5 improvement 几乎为 `0`，说明分段残差没有形成稳定 alpha。

稳定性观察：

- `exp_large_amount_router_v3` 的 top stock contribution 第一名占比约 `38.55%`，仍有单票贡献偏高风险。
- drop-top5 后 `exp_large_amount_router_v3` 的改善约为 `-0.04%`，说明整体 alpha 不稳定，不能靠 best headline 指标推进。
- `exp_structural_pool_share_v1` 改善 2025 段，但损伤 2026 段；`exp_large_amount_router_v3` 则主要改善 2026 段，跨年份稳定性不足。

结论：

- 第十六轮没有找到可进入 promotion 的 allocation alpha。
- 当前 high-tier baseline 的主要问题仍是系统性低估，但可上线 live-safe 修正只改善约 `1.11%` lots MAE，未达到 `5%` guard。
- 不建议迁 runtime，不建议写 challenger gene，不建议前端展示新 A 模型。

下一步最值得做：

- 暂停继续调规则权重。
- 优先补齐/校验 `margin_subscription_multiple` 与公开/孖展背离特征覆盖率。
- 将高档位目标从均值点预测升级为区间预测：对 `1:N_aligned` 保留区间上下界，评估 interval coverage、lower-bound guaranteed lots、upper-tail risk。
- 只有在区间模型或孖展背离 alpha 能把 high_tier lots_mae/amount_error 同时改善 `>=5%`，再进入 allocation promotion round。

## 第十七轮执行结果：区间标签与 live 特征覆盖诊断

执行范围：

- 在 `allocation_tier_alignment_records.tsv` 中补充真实中签手数区间字段：
  - `min_actual_allocated_lots`
  - `max_actual_allocated_lots`
- 在 aligned alpha summary/report 中新增 high-tier interval diagnostics：
  - coverage_rate
  - interval_distance_mae
  - average_interval_width
  - one_to_many_coverage_rate
  - one_to_many_interval_distance_mae
- 在 aligned alpha summary/report 中新增 live feature coverage：
  - public_subscription_multiple
  - margin_subscription_multiple
  - pool_public_offer_shares
  - high_tier margin/pool coverage
- 重新生成 alignment TSV、aligned alpha summary/report。
- 未迁 runtime。
- 未写 `gene_records`。
- 未改 champion。

区间诊断结果：

- baseline high-tier interval coverage: `3.74%`。
- best candidate high-tier interval coverage: `4.04%`。
- baseline interval_distance_mae: `84.5099` 手。
- best interval_distance_mae: `83.5436` 手。
- high-tier average_interval_width: `4.9126` 手。
- one-to-many baseline coverage: `12.77%`。
- one-to-many best coverage: `13.83%`。

解释：

- 实际结果区间很窄，模型点预测离区间很远。
- 当前误差不是 `1:N` 对齐均值造成的主要问题。
- 单纯把 loss 从均值点 MAE 改成 interval loss，不足以产生 breakthrough alpha。
- 主要矛盾仍是高档位结构性低估和 live demand 特征不足。

live 特征覆盖：

- public_subscription_multiple: `5149/5149`，覆盖率 `100.00%`。
- margin_subscription_multiple: `12/5149`，覆盖率 `0.23%`。
- pool_public_offer_shares: `3171/5149`，覆盖率 `61.58%`。
- high-tier margin coverage: `4/989`，覆盖率 `0.40%`。
- high-tier pool coverage: `665/989`，覆盖率 `67.24%`。

结论：

- demand divergence alpha 当前不能训练，原因是 `margin_subscription_multiple` 几乎缺失。
- pool/public offer shares 可以继续作为结构模型特征，但覆盖仍不足，需要缺失路由。
- 高档位区间目标可保留为评估诊断，但不能作为下一轮主要突破方向。
- 不建议 promotion，不迁 runtime，不写 challenger gene。

下一步排序：

1. 优先补齐 `margin_subscription_multiple` 数据源和回填链路。
2. 再重做 demand divergence alpha：公开认购强/孖展弱、孖展强/公开弱、极端超购但融资弱。
3. 如果 margin 覆盖补齐后仍不能改善 `>=5%` high-tier lots_mae 和 amount_error，再放弃 demand divergence，转向 pool shares 缺失路由和分层结构曲面。

## 第十八轮执行结果：无档位申购数据的 capacity curve alpha

执行范围：

- 新增 live-safe capacity curve 候选：
  - `exp_allocation_capacity_curve_router_v1`
  - `exp_allocation_capacity_curve_sparse_v2`
  - `exp_allocation_capacity_curve_hybrid_guard_v3`
- 只使用 live 可见字段：
  - application tier / applied amount
  - public_subscription_multiple
  - pool_public_offer_shares
  - tier_rank_pct
  - same-batch heat rank
  - same-batch capital rank
  - same-batch pool pressure
- 不使用档位申购人数。
- 不使用 `1:N` mapping 或结果离散度作为模型打分特征。
- 未迁 runtime。
- 未写 `gene_records`。
- 未改 champion。

结果：

- baseline high_tier lots_mae: `86.6997`。
- baseline high_tier amount_error_hkd: `443603.96`。
- 当前 best 仍是 `exp_large_amount_router_v3`：
  - high_tier lots_mae: `85.7370`
  - high_tier amount_error_hkd: `438711.16`
  - interval_distance_mae: `83.5436`
  - active_rows: `171`
- `exp_allocation_capacity_curve_router_v1`：
  - active_rows: `334`
  - high_tier lots_mae: `86.7463`
  - high_tier amount_error_hkd: `445074.45`
  - interval_distance_mae: `84.5555`
  - top1 contribution share: `14.86%`
  - drop_top5 improvement: `0.22%`
- `exp_allocation_capacity_curve_sparse_v2`：
  - active_rows: `89`
  - high_tier lots_mae: `86.8859`
  - high_tier amount_error_hkd: `445106.38`
  - interval_distance_mae: `84.7002`
  - top1 contribution share: `34.25%`
- `exp_allocation_capacity_curve_hybrid_guard_v3`：
  - active_rows: `171`
  - high_tier lots_mae: `86.5043`
  - high_tier amount_error_hkd: `443250.90`
  - interval_distance_mae: `84.3146`
  - top1 contribution share: `21.89%`

结论：

- capacity curve / same-batch competition 在稳定性上有一点价值，尤其 `router_v1` 的 top contribution 更分散。
- 但 headline 指标没有打过 `exp_large_amount_router_v3`，也没有接近 5% promotion guard。
- `hybrid_guard_v3` 比 baseline 略好，但弱于当前 best，不能迁 runtime。
- 在无法补齐档位申购数据、且 margin 覆盖极低的条件下，继续做规则型 A alpha 的边际收益很低。

止损判断：

- 不建议 promotion。
- 不建议迁 runtime。
- 不建议写 challenger gene。
- 不建议进入前端展示。

下一步如果继续 A 模型：

1. 优先解决数据问题，而不是继续调模型权重。
2. 最小数据目标不是档位申购人数，而是补齐以下 live 字段覆盖：
   - margin_subscription_multiple
   - final_public_offer_shares
   - pool_public_offer_shares
3. 如果数据不能补齐，A 模型下一步只适合做保守校准和解释诊断，不适合追求 promotion 级突破 alpha。
