# I0 证据索引

**AW-NG-INSTRUMENT@1.0.0 · 无主候选，建议暂停 I1**

[独立 HTML 报告](index.html) · [目标](objective.md) · [审计协议](protocol.json) · [结果摘要](diagnostic_summary.json) · [SHA256 核验清单](manifest.sha256.json)

- [既有研究查重](prior_research_inventory.csv) · [资产档案](instrument_registry.csv) · [公开来源时点](public_source_timeline.csv)
- [数据覆盖与流动性](data_coverage.csv) · [可见性审计](data_visibility_audit.csv) · [公司行动记录](corporate_action_audit.csv) · [本地期货目录核对](risk_source_catalog_audit.csv)
- [经济机制](economic_mechanism_comparison.csv) · [配平要求](risk_exposure_requirements.csv) · [候选裁决](candidate_selection.md) · [失败证据](rejected_hypotheses.md) · [预注册草案](next_experiment_protocol.md)
- [冻结公开事实输入](reference/instrument_facts.csv) · [机制比对输入](reference/mechanism_requirements.csv) · [只读审计源码](../../../tools/market/all_weather_instrument_i0.py) · [HTML 构建源码](../../../tools/market/all_weather_instrument_i0_report.py)

[Stage 1R 冻结证据](https://github.com/chengquansen-comments/Quant/blob/e56aee0e01f7821ebf1567b5612b653063c6a7a7/reports/research/all-weather-next-generation/stage1-recovery/stage1r_index.md) · [BASE-0 冻结证据](https://github.com/chengquansen-comments/Quant/blob/74c87553eb82c3f0ee76da07819216d2618554c5/reports/research/all-weather-base-architecture/evidence_index.md) · [BASE-0 已关闭](https://github.com/chengquansen-comments/Quant/blob/87167475e8519c28dfeca9ba2bbf2b75ffde6fe1/research_hub/projects/ai-all-weather/chains/all-weather-base-architecture/status.json)

## 重算

在已装 pandas、NumPy、DuckDB、exchange-calendars 和 matplotlib 的 QuantSaaS 研究环境从仓库根执行。

    python -B -m tools.market.all_weather_instrument_i0
    python -B -m tools.market.all_weather_instrument_i0_report

第一条命令读取既有本地归档和只读 DuckDB 目录，原始行情不随 GitHub 发布。由交付的结构化 CSV 和公开事实输入可以直接重建 HTML。两条命令不采集新行情或执行策略。
