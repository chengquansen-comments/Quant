# AW-DR DR-4 Evidence Index

研究协议 1.0.2。母本 RB40，正式 A0，唯一主检验 DEF-COND。

[AW-DR Planning](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1bf2f2-1f44-83e8-ba44-d601172efd19) · [独立离线复现包](reproduce-awdr-dr4.zip) · [SHA-256 清单](manifest.sha256.json)

解压后安装 requirements-dr4.txt，在包根目录运行 python -m tools.market.all_weather_awdr4 。

- [attribution_matrix.csv](attribution_matrix.csv)
- [aw_rr_evidence_mapping.csv](aw_rr_evidence_mapping.csv)
- [baseline_reproduction.json](baseline_reproduction.json)
- [bootstrap.csv](bootstrap.csv)
- [daily_attribution.csv.gz](daily_attribution.csv.gz)
- [daily_nav_holdings_10bp.csv.gz](daily_nav_holdings_10bp.csv.gz)
- [daily_nav_holdings_20bp.csv.gz](daily_nav_holdings_20bp.csv.gz)
- [daily_nav_holdings_5bp.csv.gz](daily_nav_holdings_5bp.csv.gz)
- [daily_signals.csv.gz](daily_signals.csv.gz)
- [defense_value_matrix.csv](defense_value_matrix.csv)
- [equal_vol_comparison.csv](equal_vol_comparison.csv)
- [events.csv](events.csv)
- [executions.csv.gz](executions.csv.gz)
- [failure_evidence.md](failure_evidence.md)
- [historical_frontier.csv](historical_frontier.csv)
- [independent_recheck.json](independent_recheck.json)
- [index.html](index.html)
- [information_diagnostics.csv](information_diagnostics.csv)
- [leaveouts.csv](leaveouts.csv)
- [ledger_checks.csv](ledger_checks.csv)
- [matching_residuals.csv](matching_residuals.csv)
- [mechanism_identification.md](mechanism_identification.md)
- [monthly_information.csv](monthly_information.csv)
- [planning-decision.json](planning-decision.json)
- [prefix_checks.csv](prefix_checks.csv)
- [protocol.json](protocol.json)
- [reallocation_protocol_draft.md](reallocation_protocol_draft.md)
- [reproduction_validation.json](reproduction_validation.json)
- [research_dependency.csv](research_dependency.csv)
- [research_dependency.md](research_dependency.md)
- [strategy_comparison.csv](strategy_comparison.csv)
- [verdict.json](verdict.json)

## 源码

- [all_weather_awdr4.py](../../../../tools/market/all_weather_awdr4.py)
- [all_weather_awdr4_analysis.py](../../../../tools/market/all_weather_awdr4_analysis.py)
- [all_weather_awdr4_report.py](../../../../tools/market/all_weather_awdr4_report.py)
