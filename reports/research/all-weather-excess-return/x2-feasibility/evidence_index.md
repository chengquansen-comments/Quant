# AW-X X2 固定证据

冻结基线 `ERC100-M4375@1.2.0`。本次为已见历史的可行性诊断。

[X1 正式裁决](https://github.com/chengquansen-comments/Quant/blob/5114a6c6d08dda83057b94020c15190035582c5c/research_hub/projects/ai-all-weather/chains/all-weather-excess-return/planning_review_x1_qqq_20261211.md) · [Planning](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658)

## 复现

解压独立包，安装包内 requirements-x2.txt，从解压目录运行。

```sh
python -m tools.market.all_weather_awx2
```

- [离线复现包](reproduce-x2-feasibility.zip)
- [SHA256 清单](manifest.sha256.json)
- [asset_risk_efficiency.csv](asset_risk_efficiency.csv)
- [baseline_reproduction.json](baseline_reproduction.json)
- [bootstrap_uncertainty.csv](bootstrap_uncertainty.csv)
- [cash_matched_controls.csv](cash_matched_controls.csv)
- [daily_return_bridge.csv.gz](daily_return_bridge.csv.gz)
- [data_manifest.json](data_manifest.json)
- [equal_risk_frontier.csv](equal_risk_frontier.csv)
- [equity_participation.csv](equity_participation.csv)
- [equity_participation_events.csv](equity_participation_events.csv)
- [executable_frontier.csv](executable_frontier.csv)
- [feasibility_verdict.json](feasibility_verdict.json)
- [frontier_periods.csv](frontier_periods.csv)
- [hypothesis_verdicts.md](hypothesis_verdicts.md)
- [independent_recheck.json](independent_recheck.json)
- [index.html](index.html)
- [joint_risk_events.csv](joint_risk_events.csv)
- [marginal_asset_contribution.csv](marginal_asset_contribution.csv)
- [next_experiment_protocol.md](next_experiment_protocol.md)
- [objective.md](objective.md)
- [oracle_decisions.csv](oracle_decisions.csv)
- [oracle_frontier.csv](oracle_frontier.csv)
- [prior_research_inventory.csv](prior_research_inventory.csv)
- [protocol.json](protocol.json)
- [reproduction_validation.json](reproduction_validation.json)
- [research_priority_matrix.csv](research_priority_matrix.csv)
- [return_gap_attribution.csv](return_gap_attribution.csv)
- [risk_estimation_lag.csv](risk_estimation_lag.csv)
- [risk_estimation_lag_daily.csv.gz](risk_estimation_lag_daily.csv.gz)

## 源码

- [all_weather_awx2.py](../../../../tools/market/all_weather_awx2.py)
- [all_weather_awx2_analysis.py](../../../../tools/market/all_weather_awx2_analysis.py)
- [all_weather_awx2_report.py](../../../../tools/market/all_weather_awx2_report.py)
