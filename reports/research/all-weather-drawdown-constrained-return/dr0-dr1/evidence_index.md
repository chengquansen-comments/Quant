# AW-DR DR-0 / DR-1 固定证据

[Planning](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658) · 冻结基线 `ERC100-M4375@1.2.0`。

[独立离线复现包](reproduce-aw-dr.zip) · [SHA256 清单](manifest.sha256.json)

解压后安装 requirements-dr.txt，执行 `python -m tools.market.all_weather_awdr`。

- [attribution_matrix.csv](attribution_matrix.csv)
- [baseline_reproduction.json](baseline_reproduction.json)
- [bootstrap_uncertainty.csv](bootstrap_uncertainty.csv)
- [contribution_leaveouts.csv](contribution_leaveouts.csv)
- [daily_attribution_bridge.csv.gz](daily_attribution_bridge.csv.gz)
- [daily_nav_all.csv.gz](daily_nav_all.csv.gz)
- [daily_positions_10bp.csv.gz](daily_positions_10bp.csv.gz)
- [data_manifest.json](data_manifest.json)
- [equal_vol_comparison.csv](equal_vol_comparison.csv)
- [failure_evidence.md](failure_evidence.md)
- [historical_frontier.csv](historical_frontier.csv)
- [independent_recheck.json](independent_recheck.json)
- [index.html](index.html)
- [ledger_checks.csv](ledger_checks.csv)
- [matched_static_controls.csv](matched_static_controls.csv)
- [next_stage_priority.csv](next_stage_priority.csv)
- [objective.md](objective.md)
- [oracle_frontier_reused.csv](oracle_frontier_reused.csv)
- [prefix_checks.csv](prefix_checks.csv)
- [preregister_dr-2.md](preregister_dr-2.md)
- [preregister_dr-3.md](preregister_dr-3.md)
- [preregister_dr-4.md](preregister_dr-4.md)
- [preregister_dr-5.md](preregister_dr-5.md)
- [prior_research_inventory.csv](prior_research_inventory.csv)
- [protocol.json](protocol.json)
- [reproduction_validation.json](reproduction_validation.json)
- [strategy_comparison.csv](strategy_comparison.csv)
- [verdict.json](verdict.json)
- [walk_forward_frontier.csv](walk_forward_frontier.csv)
- [walk_forward_selection.csv](walk_forward_selection.csv)

## 源码

- [all_weather_awdr.py](../../../../tools/market/all_weather_awdr.py)
- [all_weather_awdr_analysis.py](../../../../tools/market/all_weather_awdr_analysis.py)
- [all_weather_awdr_report.py](../../../../tools/market/all_weather_awdr_report.py)
