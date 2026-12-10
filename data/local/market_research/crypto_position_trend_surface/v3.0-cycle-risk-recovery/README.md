# 加密市场周期风险与二维仓位响应面 · v3.0

研究窗口为 BTC 归档历史，真正前瞻观测为 0。

- [交互式 HTML 报告](report.html)
- [研究协议](research_protocol.md) · [研究账本](research_ledger.md) · [下一轮计划](next_stage.md)
- [Cowen 原文证据登记](cowen_evidence_registry.md) · [原文清单](sources/source_manifest.json)
- [数据清单](data_manifest.json) · [因果审计](artifacts/causality_audit.md) · [失败登记](failure_registry.md)
- [因子登记](factor_registry.json) · [假设登记](hypothesis_registry.json) · [基线](baseline_registry.json) · [实验](experiment_registry.json)

研究入口为 tools.market.cycle_risk_recovery.run，报告入口为 tools.market.cycle_risk_recovery.report。使用 NumPy、pandas、DuckDB、PyArrow 和 Matplotlib。新运行目录准备相同的 sources、四个区块记录及独立 allocation_protocol 后，通过 --run 选择该目录。原版 v2.0 快照及冻结 Git 提交为只读输入。

运行 Git HEAD d36c1264c6d0e87c37d8e04b5a1fe21e06476a3b，源码逐文件摘要见 results.json。结果 SHA-256 4b6325c1afd79fe08ee3bac0ef0cf7dedb0da9edae905e506c8c36e60b713b59。
