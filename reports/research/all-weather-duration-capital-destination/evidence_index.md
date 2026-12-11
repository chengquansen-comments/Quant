# DEST-0 证据索引

**AW-NG-DEST@1.0.0 · 两组合格历史锚，D2、D3 待评审**

[独立 HTML](index.html) · [目标](objective.md) · [冻结协议](protocol.json) · [裁决](candidate_selection.md) · [结果摘要](diagnostic_summary.json) · [SHA256](manifest.sha256.json)

- [既有研究清单](prior_research_inventory.csv) · [四组及旧路径登记](existing_comparator_registry.csv) · [基线与旧路径复现](baseline_reproduction.json) · [四组可比性](comparator_compatibility.csv)
- [原转移节点至成交权重](transfer_path_audit.csv) · [月末成交与费用](monthly_execution_reconciliation.csv) · [10bp 旧路径逐日账本](existing_daily_paths_10bp.csv.gz) · [实际敞口与风险贡献](actual_exposure_comparison.csv)
- [存档路径统一收益风险](existing_return_risk_comparison.csv) · [归因及复利桥接](return_risk_attribution.csv) · [冻结窗口与宏观分组](regime_attribution.csv) · [沿用 Stage 0 不确定性](inherited_stage0_uncertainty.csv) · [DEST-1 条件协议](next_experiment_protocol.md)

[此前 TIME-0 正式归档](https://github.com/chengquansen-comments/Quant/blob/f586971d78b0876d0180384b59f6dd19f4d52b93/research_hub/projects/ai-all-weather/chains/all-weather-decision-timescale/status.json) · [Stage 1 原证据](https://github.com/chengquansen-comments/Quant/blob/23c615af40a6d3562d9a0ab378cb73d95a206f73/reports/research/all-weather-next-generation/stage1/stage1_index.md) · [Stage 1R 固定证据](https://github.com/chengquansen-comments/Quant/blob/e56aee0e01f7821ebf1567b5612b653063c6a7a7/reports/research/all-weather-next-generation/stage1-recovery/stage1r_index.md)

## 重算

从证据提交的仓库根目录、使用原 QuantSaaS Python 3.11 研究环境运行。Stage 1R 复现包可提供冻结归一化输入与原始账本工作资料。历史研究清单中本地资料可选，缺失不影响冻结策略复现。

    python -B -m tools.market.all_weather_dest0
    python -B -m tools.market.all_weather_dest0_report

第一条重放六条已存档路径及三档成本。第二条渲染报告。D2、D3 的策略、目标路径或收益没有实例化。

[原档案复现源码](../../../tools/market/all_weather_dest0.py) · [报告源码](../../../tools/market/all_weather_dest0_report.py)
