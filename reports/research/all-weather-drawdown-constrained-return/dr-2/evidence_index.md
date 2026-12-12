# AW-DR DR-2 Evidence Index

研究协议 1.0.1，母本 RB40，唯一确认性主检验 DOWN10。

[当前 Planning](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1bf2f2-1f44-83e8-ba44-d601172efd19) · [离线复现包](reproduce-awdr-dr2.zip) · [SHA-256 清单](manifest.sha256.json)

解压后安装 requirements-dr2.txt，从包根目录运行 `python -m tools.market.all_weather_awdr2`。

- [baseline_reproduction.json](baseline_reproduction.json)
- [bootstrap.csv](bootstrap.csv)
- [control_clarification.json](control_clarification.json)
- [daily_nav_holdings_10bp.csv.gz](daily_nav_holdings_10bp.csv.gz)
- [daily_nav_holdings_20bp.csv.gz](daily_nav_holdings_20bp.csv.gz)
- [daily_nav_holdings_5bp.csv.gz](daily_nav_holdings_5bp.csv.gz)
- [equal_vol_comparison.csv](equal_vol_comparison.csv)
- [executions_asym_10bp.csv](executions_asym_10bp.csv)
- [executions_corr_10bp.csv](executions_corr_10bp.csv)
- [executions_down10_10bp.csv](executions_down10_10bp.csv)
- [executions_down11_10bp.csv](executions_down11_10bp.csv)
- [executions_down9_10bp.csv](executions_down9_10bp.csv)
- [executions_shock_10bp.csv](executions_shock_10bp.csv)
- [executions_trend_10bp.csv](executions_trend_10bp.csv)
- [executions_tv10_10bp.csv](executions_tv10_10bp.csv)
- [failure_evidence.md](failure_evidence.md)
- [historical_frontier.csv](historical_frontier.csv)
- [independent_recheck.json](independent_recheck.json)
- [index.html](index.html)
- [leaveout.csv](leaveout.csv)
- [ledger_checks.csv](ledger_checks.csv)
- [planning-decision.json](planning-decision.json)
- [prefix_checks.csv](prefix_checks.csv)
- [protection_event_attribution.csv](protection_event_attribution.csv)
- [protocol.json](protocol.json)
- [reproduction_validation.json](reproduction_validation.json)
- [risk_state_daily.csv](risk_state_daily.csv)
- [static_matching.csv](static_matching.csv)
- [strategy_comparison.csv](strategy_comparison.csv)
- [verdict.json](verdict.json)

## 源码

- [all_weather_awdr2.py](../../../../tools/market/all_weather_awdr2.py)
- [all_weather_awdr2_report.py](../../../../tools/market/all_weather_awdr2_report.py)
