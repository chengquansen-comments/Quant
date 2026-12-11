# 商品展期 ROLL-0 证据索引

**AW-NG-ROLL@1.0.0 · 数据可行性 BLOCKED · 主品种为空**

[独立 HTML 报告](index.html) · [目标](objective.md) · [冻结协议](protocol.json) · [结构化摘要](diagnostic_summary.json) · [SHA256 索引](manifest.sha256.json)

- [I0 查重](prior_evidence_inventory.csv) · [三套规则](roll_methodology_registry.csv) · [方法迁移](methodology_version_timeline.csv)
- [期货来源](futures_data_source_registry.csv) · [访问及费用](data_access_feasibility.csv) · [18 项字段及缺口](contract_field_coverage.csv) · [历史样本可见性](historical_coverage.csv)
- [点时审计](point_in_time_audit.csv) · [本地合约查询](local_catalog_findings.csv) · [本地连续价定位](local_continuous_archive.csv) · [WTI 一日公开字段摘录及来源](reference/wti_20200420_public_sample.csv)
- [五个品种](instrument_selection.csv) · [账本协议](roll_accounting_protocol.md) · [人工样例回执](synthetic_accounting_tests.json)
- [候选裁决](candidate_selection.md) · [失败与阻塞](rejected_hypotheses.md) · [ROLL-1 预注册草案](next_experiment_protocol.md) · [最小数据需求与价格](minimum_data_request.md)

[已关闭 I0 状态](https://github.com/chengquansen-comments/Quant/blob/6a679ffa3ff44dd427a583e36f86016b4bb1c5ba/research_hub/projects/ai-all-weather/chains/all-weather-instrument-selection/status.json) · [I0 原工件](https://github.com/chengquansen-comments/Quant/blob/2c2e2e46ecda5581205ee1f0048167856803c4f7/reports/research/all-weather-instrument-selection/evidence_index.md)

## 可复现审计

在原 QuantSaaS 本地研究环境，使用 Python 3.11 与 DuckDB、pandas 和 matplotlib。

    python -B -m tools.market.all_weather_roll0
    python -B -m tools.market.all_weather_roll0_report

第一条命令仅访问本地已有 I0 固定证据、行情目录和旧连续价回执。公开规则与访问事实锁定在 reference 文件。第二条命令将表格与人工算例渲染为 HTML。不依赖付费取得的真实合约历史。

[数据审计和人工账本源文件](../../../tools/market/all_weather_roll0.py) · [报告源文件](../../../tools/market/all_weather_roll0_report.py)
