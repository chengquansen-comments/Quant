# QuantSaaS

QuantSaaS 是一个本地研究/回测/预测系统。当前重点模块包括 SaaS 后端、策略引擎、前端研究页面，以及港股打新研究/预测系统。

本仓库中的策略研究只用于研究接口、模型评估、回测和页面展示；不生成真实交易指令，不接券商下单接口。

## 快速入口

| 入口 | 位置 |
| --- | --- |
| 项目协作规则 | [AGENTS.md](./AGENTS.md) |
| 系统总体设计 | [docs/系统总体拓扑结构.md](./docs/系统总体拓扑结构.md) |
| 策略数学引擎 | [docs/策略数学引擎.md](./docs/策略数学引擎.md) |
| 进化计算引擎 | [docs/进化计算引擎.md](./docs/进化计算引擎.md) |
| SaaS 后端 | [internal/saas](./internal/saas) |
| 港股打新策略包 | [internal/strategies/hkipo](./internal/strategies/hkipo) |
| 港股打新研究 API | [internal/saas/api/handler_hkipo_research.go](./internal/saas/api/handler_hkipo_research.go) |
| 前端研究页面 | [web-frontend/src/features/research](./web-frontend/src/features/research) |
| 港股打新数据与报告 | [data/hkipo](./data/hkipo) |

## 本地运行

```bash
docker compose up -d --build saas
```

服务默认入口：

```text
http://localhost:8080
```

常用验证：

```bash
go test ./internal/strategies/hkipo/...
go test ./internal/saas/api
npm --prefix web-frontend run build
```

完整 Go 验证：

```bash
go list ./...
go test ./...
```

## 港股打新页面

| 页面 | URL |
| --- | --- |
| 历史研究 / 回测 | `/research/hkipo` |
| 未上市打新预测 | `/research/hkipo/live` |
| 模型库 | `/research/hkipo/models` |

模型库页面用于查看和切换：

- 中签/获配模型：`allocation`
- 涨幅模型：`return`
- 决策模型：`decision`

## 港股打新核心链路

```text
候选 IPO 数据
  -> 候选特征补全
  -> EstimateAllocation 获配率预测
  -> 首日涨幅 / 亏损概率预测
  -> 每个有效申购阶梯 EV 计算
  -> 决策模型选择申购/跳过/档位
  -> baseline 固定规则对照
  -> API / 前端展示方案比较与明细
```

核心边界：

- baseline 保持固定规则，不改成 optimizer。
- optimizer 只服务机器学习/EV 方案。
- 融资规则：

```text
cash_required_hkd = application_amount_hkd / 10 + 100
fixed_fee_hkd = 100
financing_cost_hkd = 0
```

## 港股打新模型命名

详细规则见：

- [data/hkipo/港股打新模型命名规则.md](./data/hkipo/港股打新模型命名规则.md)

简要约定：

| 类型 | 展示 ID | 示例 |
| --- | --- | --- |
| 中签/获配模型 | `A<ID>` | `A46` |
| 涨幅模型 | `R<ID>` | `R39` |
| 决策模型 | `D<ID>` 或 `D<ID>-A<allocation_id>R<return_id>` | `D19-A38R39` |
| baseline | `baseline` | `baseline` |

`#N` 只代表 `gene_records.id = N`，不表达模型类型。讨论时优先使用 `A46`、`R39`、`D19-A38R39`，避免裸用 `#20`。

模型参数主存储在 Postgres 表：

```text
gene_records
```

关键字段：

- `strategy_id = hkipo-subscription`
- `model_type = allocation / return / decision`
- `role = champion / challenger / retired`
- `param_pack`
- `window_scores`
- `source_models`

## 港股打新文档索引

### 模型口径

| 文档 | 内容 |
| --- | --- |
| [港股打新模型命名规则.md](./data/hkipo/港股打新模型命名规则.md) | 模型 ID、role、参数包、报告文件命名规则 |
| [港股打新模型优化记录.md](./data/hkipo/港股打新模型优化记录.md) | allocation / return / decision 模型优化总记录 |
| [港股打新模型启用退役标准.md](./data/hkipo/港股打新模型启用退役标准.md) | champion / challenger / retired 的启用退役标准 |
| [港股打新中签率研究落地.md](./data/hkipo/港股打新中签率研究落地.md) | 中签率研究、数据来源、规则落地说明 |

### 中签/获配模型

| 文件 | 内容 |
| --- | --- |
| [allocation_ladder_results.tsv](./data/hkipo/allocation_ladder_results.tsv) | 官方/人工补录的分档获配基础数据 |
| [allocation_ladder_data_quality_report.md](./data/hkipo/allocation_ladder_data_quality_report.md) | 分档获配数据质量报告 |
| [allocation_ladder_data_quality_summary.json](./data/hkipo/allocation_ladder_data_quality_summary.json) | 分档获配数据质量摘要 |
| [allocation_calibration_evaluation_report.md](./data/hkipo/allocation_calibration_evaluation_report.md) | 获配率模型评估报告 |
| [allocation_calibration_evaluation_summary.json](./data/hkipo/allocation_calibration_evaluation_summary.json) | 获配率模型评估摘要 |

### 涨幅模型

| 文件 | 内容 |
| --- | --- |
| [return_model_evaluation_report.md](./data/hkipo/return_model_evaluation_report.md) | Return Model 总体评估报告 |
| [return_model_evaluation_summary.json](./data/hkipo/return_model_evaluation_summary.json) | Return Model 总体评估摘要 |
| [r39_return_analysis_report.md](./data/hkipo/r39_return_analysis_report.md) | R39 专项 alpha 分析报告 |
| [r39_return_analysis_summary.json](./data/hkipo/r39_return_analysis_summary.json) | R39 专项 alpha 分析摘要 |
| [return_model_champion_param_pack.json](./data/hkipo/return_model_champion_param_pack.json) | 文件化 Return champion 参数包导出 |

### 决策 / ROI Guard

| 文件 | 内容 |
| --- | --- |
| [roi_alpha_guard_20_report.md](./data/hkipo/roi_alpha_guard_20_report.md) | #20 / D20 ROI guard 报告 |
| [roi_alpha_guard_20_summary.json](./data/hkipo/roi_alpha_guard_20_summary.json) | #20 / D20 ROI guard 摘要 |
| [roi_alpha_guard_20_diagnostic_report.md](./data/hkipo/roi_alpha_guard_20_diagnostic_report.md) | #20 / D20 宽松诊断报告 |
| [roi_alpha_guard_20_diagnostic_summary.json](./data/hkipo/roi_alpha_guard_20_diagnostic_summary.json) | #20 / D20 宽松诊断摘要 |
| [roi_alpha_guard_evaluation_report.md](./data/hkipo/roi_alpha_guard_evaluation_report.md) | ROI guard 通用评估报告 |
| [roi_alpha_guard_evaluation_summary.json](./data/hkipo/roi_alpha_guard_evaluation_summary.json) | ROI guard 通用评估摘要 |

历史 guard 文件：

- [roi_alpha_guard_17_report.md](./data/hkipo/roi_alpha_guard_17_report.md)
- [roi_alpha_guard_18_report.md](./data/hkipo/roi_alpha_guard_18_report.md)
- [roi_alpha_guard_19_report.md](./data/hkipo/roi_alpha_guard_19_report.md)

### 额外信号模型

| 文件 | 内容 |
| --- | --- |
| [a_tail_advantage_model_report.md](./data/hkipo/a_tail_advantage_model_report.md) | 甲尾优于乙头/乙二信号模型报告 |
| [a_tail_advantage_model_summary.json](./data/hkipo/a_tail_advantage_model_summary.json) | 甲尾优势模型摘要 |
| [week1_continuation_model_report.md](./data/hkipo/week1_continuation_model_report.md) | 首周涨幅大于首日信号模型报告 |
| [week1_continuation_model_summary.json](./data/hkipo/week1_continuation_model_summary.json) | 首周延续模型摘要 |

## 港股打新工具索引

| 工具 | 用途 |
| --- | --- |
| [tools/hkipo/evaluate_allocation_calibration](./tools/hkipo/evaluate_allocation_calibration) | 获配率模型评估 |
| [tools/hkipo/evaluate_return_model](./tools/hkipo/evaluate_return_model) | 涨幅模型评估 |
| [tools/hkipo/evaluate_roi_guard](./tools/hkipo/evaluate_roi_guard) | 决策阈值 / ROI guard 网格评估 |
| [tools/hkipo/evaluate_a_tail_advantage](./tools/hkipo/evaluate_a_tail_advantage) | 甲尾优势信号评估 |
| [tools/hkipo/evaluate_week1_continuation_model](./tools/hkipo/evaluate_week1_continuation_model) | 首周延续信号评估 |

常用命令：

```bash
go run ./tools/hkipo/evaluate_allocation_calibration --mode walk_forward
go run ./tools/hkipo/evaluate_return_model --mode walk_forward
go run ./tools/hkipo/evaluate_roi_guard --token "$HKIPO_GUARD_TOKEN"
go run ./tools/hkipo/evaluate_a_tail_advantage --mode walk_forward
go run ./tools/hkipo/evaluate_week1_continuation_model --mode walk_forward
```

## 代码入口索引

| 文件 | 内容 |
| --- | --- |
| [internal/strategies/hkipo/step.go](./internal/strategies/hkipo/step.go) | 港股打新 `Step()`，live/backtest 共用决策入口 |
| [internal/strategies/hkipo/model.go](./internal/strategies/hkipo/model.go) | EV、涨幅、亏损概率、阶梯选择核心逻辑 |
| [internal/strategies/hkipo/allocation_model.go](./internal/strategies/hkipo/allocation_model.go) | `EstimateAllocation` 获配率统一入口 |
| [internal/strategies/hkipo/allocation_calibration.go](./internal/strategies/hkipo/allocation_calibration.go) | 获配率历史校准、selector、residual surface |
| [internal/strategies/hkipo/features.go](./internal/strategies/hkipo/features.go) | 同批竞争、发行结构、保荐历史特征 |
| [internal/strategies/hkipo/params.go](./internal/strategies/hkipo/params.go) | 参数包、model kind、return version |
| [internal/strategies/hkipo/calibration.go](./internal/strategies/hkipo/calibration.go) | Return calibration / champion 参数生成 |
| [internal/strategies/hkipo/a_tail_advantage.go](./internal/strategies/hkipo/a_tail_advantage.go) | 甲尾优势信号 |
| [internal/strategies/hkipo/week1_continuation.go](./internal/strategies/hkipo/week1_continuation.go) | 首周延续信号 |
| [internal/saas/api/handler_hkipo_research.go](./internal/saas/api/handler_hkipo_research.go) | 港股打新研究 API、模型库、live comparison |
| [web-frontend/src/features/research/HKIPOResearchPage.tsx](./web-frontend/src/features/research/HKIPOResearchPage.tsx) | 历史研究 / 回测页面 |
| [web-frontend/src/features/research/HKIPOLiveComparisonPage.tsx](./web-frontend/src/features/research/HKIPOLiveComparisonPage.tsx) | 未上市打新预测页面 |
| [web-frontend/src/features/research/HKIPOModelsPage.tsx](./web-frontend/src/features/research/HKIPOModelsPage.tsx) | 模型库页面 |
| [web-frontend/src/shared/services/hkipoResearch.ts](./web-frontend/src/shared/services/hkipoResearch.ts) | 前端 HKIPO API 类型与请求 |

## CodeGraph

本项目配置了 CodeGraph MCP。结构化查询优先使用 CodeGraph：

- 查定义：`codegraph_search`
- 查调用链：`codegraph_callers` / `codegraph_callees`
- 查影响面：`codegraph_impact`
- 查任务上下文：`codegraph_context`

`.codegraph/` 是本地索引目录，不应提交。

## 注意事项

- 策略代码不做网络、数据库或文件 I/O。
- live 和 backtest 共享 `Step()`。
- 港股打新页面中的 baseline 是固定对照，不应改成 optimizer。
- 真实获配数据只能用于回测收益结算和历史校准，不能作为 live 未上市预测的未来字段。
- 讨论模型时优先带类型前缀：`A` / `R` / `D`。

