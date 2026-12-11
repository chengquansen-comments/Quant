# BASE-0 固定证据索引

**AW-NG-BASE@1.0.0 · BASE-0 诊断已完成 · 建议暂停 BASE-1**

[独立 HTML](index.html) · [研究目标](objective.md) · [冻结执行协议](protocol.json) · [结构化摘要](diagnostic_summary.json) · [证据 SHA256](manifest.sha256.json)

- [基线复现](baseline_reproduction.json) · [既有研究查重](prior_research_inventory.csv) · [旧档案比较](reference/frozen_50_50_comparison.csv) · [旧档案协议](reference/frozen_50_50_protocol.json)
- [A–H 权重](allocation_pipeline.csv) · [风险预算归因](risk_budget_attribution.csv) · [协方差局部反事实](covariance_sensitivity.csv)
- [逐月股票权重、波动与标签](stock_weight_diagnostics.csv) · [关联与反例](stock_weight_summary.csv)
- [危机恢复事件库](crisis_recovery_events.csv) · [事件覆盖和截断](crisis_coverage.csv) · [恢复权重路径](recovery_weight_lag.csv)
- [机会成本拆分](opportunity_cost_attribution.csv) · [强基准全期](existing_strong_baselines.csv) · [强基准在事件内](existing_event_baseline_comparison.csv)
- [假设登记](hypothesis_registry.md) · [失败判定](rejected_hypotheses.md) · [候选裁决](candidate_selection.md) · [后续协议草案](next_experiment_protocol.md)

原研究链已归档。Stage 1R 基线、数据、模型与全部已拒绝机制按固定证据复用。 [Stage 1R 固定索引](https://github.com/chengquansen-comments/Quant/blob/e56aee0e01f7821ebf1567b5612b653063c6a7a7/reports/research/all-weather-next-generation/stage1-recovery/stage1r_index.md) · [原关闭回执](https://github.com/chengquansen-comments/Quant/blob/f4628230e6bda2be2085d40ee468b433b18320ea/research_hub/projects/ai-all-weather/operations.json)

## 复现

从本证据提交的仓库根目录运行，或解压 Stage 1R 复现包并补齐本阶段两个源文件、已登记的参考资料与既有研究清单。Python 3.11 原依赖锁定在 Stage 1R 复现包。

    python -m tools.market.all_weather_base0 --out <结果目录>
    python -m tools.market.all_weather_base0_report --out <结果目录>

使用可选 --root 指向本地历史报告。可复现 50/50 基准输入来自 reference 子目录。运行前把该目录和 prior_research_inventory.csv 放入结果目录，可离线核对预先锁定的历史研究清单。报告引用的所有区间为已见历史。

[结构诊断源码](../../../tools/market/all_weather_base0.py) · [报告源码](../../../tools/market/all_weather_base0_report.py)
