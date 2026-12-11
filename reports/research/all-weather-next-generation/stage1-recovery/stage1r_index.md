# 全天候增强 Stage 1R 证据索引

**AW-NG-stage1R@1.0.0 · QuantSaaS Lab**

[综合研究 HTML](index.html) · [Markdown 裁决](report.md) · [可复现包](reproduce-stage1r.zip) · [SHA256](manifest.sha256.json)

## Stage 1R-A 前置复核

[Stage 1 固定证据索引](https://github.com/chengquansen-comments/Quant/blob/23c615af40a6d3562d9a0ab378cb73d95a206f73/reports/research/all-weather-next-generation/stage1/stage1_index.md) · [基线复现](baseline_reproduction.json) · [固定输入哈希](frozen_input_receipt.json) · [捕获率](capture_definition_audit.md) · [延迟成交及风险配平](execution_delay_audit.md)

## R2-RECOVERY@1.0.0

[预注册参数](recovery_protocol.json) · [保留裁决](recovery_candidate_verdicts.md) · [失败机制](recovery_rejected_hypotheses.md) · [逐层判定](recovery_summary.json)

[现金匹配](recovery_cash_matching.csv) · [原始与事前等险比较](recovery_comparison.csv) · [统一事后波动](recovery_common_volatility.csv) · [区块区间](recovery_bootstrap.csv) · [留一贡献](recovery_period_influence.csv)

[理想恢复机会](recovery_counterfactual_upper_bound.csv) · [执行阶段](recovery_state_transitions.csv) · [完整及截断周期](recovery_complete_cycles.csv) · [固定历史窗口](recovery_anchored_cycles.csv) · [分段收益](recovery_event_attribution.csv) · [延迟分解与二次下跌](recovery_delay_decomposition.csv) · [资格观察及归并](recovery_event_qualification.csv)

[逐日持仓与损益](recovery_daily_ledger.csv.gz) · [三成本净值](recovery_daily_nav.csv.gz) · [逐笔交易](recovery_orders.csv.gz) · [逐日三态](recovery_daily_states.csv.gz)

## R8-DURATION-DIAG@1.0.0

[预测协议](../duration-diagnostic/duration_prediction_protocol.json) · [裁决](../duration-diagnostic/duration_candidate_verdicts.md) · [结构化结果](../duration-diagnostic/duration_summary.json) · [下一步配置预登记](../duration-diagnostic/duration_next_experiment_protocol.md)

[首发时间审计](../duration-diagnostic/duration_data_visibility.csv) · [条件收益](../duration-diagnostic/duration_conditional_returns.csv) · [股债双跌及对冲](../duration-diagnostic/duration_hedge_performance.csv) · [逐日预测](../duration-diagnostic/duration_walkforward_predictions.csv) · [训练及标签成熟](../duration-diagnostic/duration_training_coverage.csv) · [模型对照](../duration-diagnostic/duration_incremental_information.csv) · [预测分组与尾部风险](../duration-diagnostic/duration_prediction_groups.csv)

[恢复事件](../duration-diagnostic/duration_recovery_support.csv) · [事件覆盖](../duration-diagnostic/duration_event_support.csv) · [事件召回](../duration-diagnostic/duration_event_scores.csv) · [信息延迟](../duration-diagnostic/duration_delay_sensitivity.csv) · [区块置信区间](../duration-diagnostic/duration_bootstrap.csv) · [逐年逐事件留一](../duration-diagnostic/duration_period_influence.csv)

## 历史诊断与前瞻

[H1–H4 核对](hedge_diagnostic_status.md) · [H3 未来标签配对](hedge_future_label_audit.csv) · [宏观冻结回执](../macro-forward/macro_forward_freeze_receipt.json) · [冻结预警](../macro-forward/macro_forward_alert_protocol.json) · [训练阈值](../macro-forward/macro_forward_frozen_thresholds.csv) · [可追加前瞻账本](../macro-forward/macro_forward_prediction_ledger.csv) · [重启门槛](../macro-forward/macro_reopen_gate.md)

## 复现

解压复现包后，在根目录执行下列命令。Python 3.11 可复现。回执时间使用原冻结 JSON 中的 UTC 值。ZIP 包含冻结输入、源码、协议和回执，可以重算新工件。大型逐日账本、逐笔成交及预测明细由本索引单独提供固定提交入口。

    python -m pip install -r requirements-stage0.txt
    python -m tools.market.all_weather_stage1r --bundle
    python -m tools.market.all_weather_stage1r_recovery
    python -m tools.market.all_weather_stage1r_duration
    python -m tools.market.all_weather_stage1r_forward --at 2026-12-11T03:54:49.789471800+00:00
    python -m tools.market.all_weather_stage1r_report

[基线审计](../../../../tools/market/all_weather_stage1r.py) · [恢复源码](../../../../tools/market/all_weather_stage1r_recovery.py) · [久期诊断源码](../../../../tools/market/all_weather_stage1r_duration.py) · [前瞻冻结源码](../../../../tools/market/all_weather_stage1r_forward.py) · [报告生成源码](../../../../tools/market/all_weather_stage1r_report.py)

报告区间全部属于历史复验。研究与生产策略隔离。GitHub 固定提交为正式证据入口。
