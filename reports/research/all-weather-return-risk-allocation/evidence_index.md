# AW-RR@1.1.0 RR-0 / RR-1 固定证据

[Planning](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658) · [预注册](https://github.com/chengquansen-comments/Quant/commit/89b80201a712f501c66d8a1d5444264d6d503b9f) · [AW-X数据源](https://github.com/chengquansen-comments/Quant/commit/cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be)

## 离线复算

解压 reproduce-aw-rr.zip，使用 Python 3.11 与包内依赖清单，在解压目录运行：

    python -m tools.market.all_weather_rr
    python -m tools.market.all_weather_rr --phase report
    python -m tools.market.all_weather_rr_verify

## 工件

- [annual_training_folds.csv](annual_training_folds.csv)
- [asset_return_risk_evaluation.csv](asset_return_risk_evaluation.csv)
- [baseline_reproduction.json](baseline_reproduction.json)
- [black_litterman_research_note.md](black_litterman_research_note.md)
- [bootstrap_uncertainty.csv](bootstrap_uncertainty.csv)
- [candidate_selection.md](candidate_selection.md)
- [data_manifest.json](data_manifest.json)
- [e4_training_state_support.csv](e4_training_state_support.csv)
- [equity_group_correlation_beta.csv](equity_group_correlation_beta.csv)
- [equity_group_return_risk.csv](equity_group_return_risk.csv)
- [equity_internal_transfer_diagnostics.csv](equity_internal_transfer_diagnostics.csv)
- [equity_relative_forecast.csv](equity_relative_forecast.csv)
- [equity_signal_overlap_audit.csv](equity_signal_overlap_audit.csv)
- [evaluation_anchor_registry.csv](evaluation_anchor_registry.csv)
- [forecast_annual_influence.csv](forecast_annual_influence.csv)
- [forecast_comparison.csv](forecast_comparison.csv)
- [group_level_forecast.csv](group_level_forecast.csv)
- [hierarchical_marginal_efficiency.csv](hierarchical_marginal_efficiency.csv)
- [hierarchical_risk_budget_protocol.md](hierarchical_risk_budget_protocol.md)
- [incremental_information.csv](incremental_information.csv)
- [independent_recheck.json](independent_recheck.json)
- [independent_sample_support.csv](independent_sample_support.csv)
- [index.html](index.html)
- [local_transfer_diagnostics.csv](local_transfer_diagnostics.csv)
- [local_transfer_stress_diagnostics.csv](local_transfer_stress_diagnostics.csv)
- [marginal_efficiency_forecast.csv](marginal_efficiency_forecast.csv)
- [marginal_efficiency_label_ledger.csv.gz](marginal_efficiency_label_ledger.csv.gz)
- [marginal_efficiency_uncertainty.csv](marginal_efficiency_uncertainty.csv)
- [marginal_return_contribution.csv](marginal_return_contribution.csv)
- [marginal_risk_contribution.csv](marginal_risk_contribution.csv)
- [marginal_sharpe_evaluation.csv](marginal_sharpe_evaluation.csv)
- [metric_definitions.md](metric_definitions.md)
- [next_experiment_protocol.md](next_experiment_protocol.md)
- [objective.md](objective.md)
- [prediction_verdict.json](prediction_verdict.json)
- [prior_inventory_receipt.json](prior_inventory_receipt.json)
- [prior_research_inventory.csv](prior_research_inventory.csv)
- [protocol.json](protocol.json)
- [quality_rank_stability.csv](quality_rank_stability.csv)
- [rank_ic_date_ledger.csv](rank_ic_date_ledger.csv)
- [rank_ic_diagnostics.csv](rank_ic_diagnostics.csv)
- [rejected_hypotheses.md](rejected_hypotheses.md)
- [reproduce-aw-rr.zip](reproduce-aw-rr.zip)
- [reproduction_validation.json](reproduction_validation.json)
- [return_forecast_registry.csv](return_forecast_registry.csv)
- [rolling_quality_scores.csv](rolling_quality_scores.csv)
- [signal_overlap_audit.csv](signal_overlap_audit.csv)
- [spy_qqq_relative_efficiency.csv](spy_qqq_relative_efficiency.csv)
- [walk_forward_predictions.csv](walk_forward_predictions.csv)
- [manifest.sha256.json](manifest.sha256.json)

## 源码

- [all_weather_rr.py](../../../tools/market/all_weather_rr.py)
- [all_weather_rr_forecast.py](../../../tools/market/all_weather_rr_forecast.py)
- [all_weather_rr_marginal.py](../../../tools/market/all_weather_rr_marginal.py)
- [all_weather_rr_report.py](../../../tools/market/all_weather_rr_report.py)
- [all_weather_rr_verify.py](../../../tools/market/all_weather_rr_verify.py)
