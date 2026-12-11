# TIME-0 固定证据索引

**AW-NG-TIME@1.0.0 · 独立决策时钟诊断**

[独立 HTML 报告](index.html) · [目标](objective.md) · [冻结协议](protocol.json) · [结果摘要](diagnostic_summary.json) · [工件 SHA256](manifest.sha256.json)

- [既有研究查重](prior_research_inventory.csv) · [冻结基线复现](baseline_reproduction.json) · [配置决策矩阵](decision_clock_matrix.csv) · [逐日决策与成交时钟](observation_clock.csv) · [前缀验证](prefix_validation.json)
- [原信号逐日状态](signal_state_diagnostics.csv) · [状态翻转与持续事件](signal_spells.csv) · [有效期分布](signal_persistence.csv) · [样本计数](signal_event_counts.csv)
- [月内目标偏差](intramonth_target_deviation.csv) · [偏差持续区间](target_deviation_spells.csv) · [局部同日冲突](module_conflict_diagnostics.csv) · [抵消聚合](module_conflict_summary.csv) · [月末目标冲突](month_end_target_conflicts.csv)
- [实际换手](turnover_diagnostics.csv) · [冻结成交校验](frozen_execution_audit.csv) · [快照反向变化](snapshot_direction_reversals.csv)
- [机制结论](mechanism_evidence.md) · [假设登记](hypothesis_registry.md) · [候选裁决](candidate_selection.md) · [失败记录](rejected_hypotheses.md) · [TIME-1 预注册](next_experiment_protocol.md)

[Stage 1R 固定证据](https://github.com/chengquansen-comments/Quant/blob/e56aee0e01f7821ebf1567b5612b653063c6a7a7/reports/research/all-weather-next-generation/stage1-recovery/stage1r_index.md) · [BASE-0 固定证据](https://github.com/chengquansen-comments/Quant/blob/74c87553eb82c3f0ee76da07819216d2618554c5/reports/research/all-weather-base-architecture/evidence_index.md) · [ROLL-0 已关闭](https://github.com/chengquansen-comments/Quant/blob/888e83cae897e2bb8efe148959afad45898294e7/research_hub/projects/ai-all-weather/chains/all-weather-commodity-roll/status.json)

## 运行

在原 QuantSaaS 工作区用 Python 3.11 和 Stage 1R 冻结环境。数据重算使用冻结面板及原始本地档案，报告也可直接从已发布 CSV 与 JSON 渲染。

    python -B -m tools.market.all_weather_time0
    python -B -m tools.market.all_weather_time0_report

第一条只重放冻结基线并计算局部快照，无新候选收益或持仓。第二条只构建 HTML 和校验清单。

[只读诊断源码](../../../tools/market/all_weather_time0.py) · [报告生成源码](../../../tools/market/all_weather_time0_report.py)
