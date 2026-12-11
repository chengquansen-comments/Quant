# AW-X X1-QQQ 固定证据

[Planning 对话](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658) · [冻结输入与旧策略源码](https://github.com/chengquansen-comments/Quant/commit/d16b1de86f664205d8efbaa2387141f277ffab94)

解压独立复现包、安装其中列明的 Python 依赖，在解压目录执行以下命令。

```sh
python -m tools.market.all_weather_awx1
```

## 工件

- [独立复现包](reproduce-x1-qqq.zip)
- [SHA256 清单](manifest.sha256.json)
- [ante_risk_signal.csv](ante_risk_signal.csv)
- [baseline_reproduction.json](baseline_reproduction.json)
- [bootstrap_uncertainty.csv](bootstrap_uncertainty.csv)
- [candidate_verdicts.md](candidate_verdicts.md)
- [cost_delay_sensitivity.csv](cost_delay_sensitivity.csv)
- [daily_ledger_10bp.csv.gz](daily_ledger_10bp.csv.gz)
- [daily_return_bridge_10bp.csv.gz](daily_return_bridge_10bp.csv.gz)
- [daily_risk_ledger_10bp.csv.gz](daily_risk_ledger_10bp.csv.gz)
- [data_manifest.json](data_manifest.json)
- [drawdown_attribution.csv](drawdown_attribution.csv)
- [effective_frontier.csv](effective_frontier.csv)
- [equity_exposure_audit.csv](equity_exposure_audit.csv)
- [equity_matching.csv](equity_matching.csv)
- [executions.csv.gz](executions.csv.gz)
- [full_comparison.csv](full_comparison.csv)
- [growth_stress_diagnostic.csv](growth_stress_diagnostic.csv)
- [hierarchical_allocation_audit.csv](hierarchical_allocation_audit.csv)
- [independent_recheck.json](independent_recheck.json)
- [index.html](index.html)
- [ledger_checks.csv](ledger_checks.csv)
- [next_experiment_protocol.md](next_experiment_protocol.md)
- [objective.md](objective.md)
- [period_influence.csv](period_influence.csv)
- [prefix_checks.csv](prefix_checks.csv)
- [prior_research_inventory.csv](prior_research_inventory.csv)
- [protocol.json](protocol.json)
- [qqq_corporate_actions.csv](qqq_corporate_actions.csv)
- [qqq_normalized_panel.csv.gz](qqq_normalized_panel.csv.gz)
- [regime_comparison.csv](regime_comparison.csv)
- [reproduction_validation.json](reproduction_validation.json)
- [return_attribution.csv](return_attribution.csv)
- [risk_contribution.csv](risk_contribution.csv)
- [risk_matching.csv](risk_matching.csv)
- [rv10_eligibility_comparison.csv](rv10_eligibility_comparison.csv)
- [stock_style_regression.csv](stock_style_regression.csv)
- [strategy_matrix.csv](strategy_matrix.csv)
- [target_matching_audit.csv](target_matching_audit.csv)
- [verdicts.json](verdicts.json)

## 源码

- [all_weather_awx1.py](../../../../tools/market/all_weather_awx1.py)
- [all_weather_awx1_analysis.py](../../../../tools/market/all_weather_awx1_analysis.py)
- [all_weather_awx1_report.py](../../../../tools/market/all_weather_awx1_report.py)
