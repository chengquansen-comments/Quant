# 全天候增强研究 Stage 1 证据索引

**AW-NG-stage1@1.2.0 · QuantSaaS Lab · 2026-12-11**

对照前序冻结提交 [Stage 0](https://github.com/chengquansen-comments/Quant/tree/70292ed4c0d57d661928a8c76f2431316e005925/reports/research/all-weather-next-generation)。Stage 1A/1B 与 Stage 1M 分支分别出证据。冻结资产与历史期继续使用 2008-06-02 至 2026-11-30 的六只 ETF。全部历史属于已见研究。

## 分支 A 资产价格

- [独立 HTML 报告](index.html) · [候选裁决及版本](candidate_verdicts.md) · [本轮执行协议全文](execution_protocol_v1_2_0.md) · [回放冻结参数](protocol.json)
- [三成本、跨环境、延迟及强基准对照](comparison.csv) · [主候选各强对照的等波动增量](paired_comparison.csv) · [共同风险水平](common_risk_rank.csv) · [实际日均敞口与风险残差](match_residuals.csv)
- [收益不确定性](bootstrap.csv) · [逐年和逐事件留一](period_influence.csv)
- [成交审计压缩文件](orders_fills.csv.gz) · [关键策略逐日全账本](key_daily_ledger.csv.gz) · [全部策略逐日净值](all_daily_nav.csv.gz)
- [金债信号](gold_signals.csv) · [方向和实际成交](r1_gold_events.csv) · [窗口贡献](r1_gold_event_attribution.csv) · [有效事件支持](r1_gold_support.csv)
- [组合日级三态](guard_state.csv.gz) · [风险特征](guard_features.csv) · [事件完整度](guard_event_support.csv) · [减仓与恢复周期](guard_cycles.csv)
- [条件对冲及未来标签](hedge_diagnostic.csv) · [条件资产的确认资格](hedge_signal_support.csv)

## 分支 B 宏观诊断

- [独立 HTML 报告](../macro-risk/index.html) · [候选裁决](../macro-risk/macro_candidate_verdicts.md) · [失败证据](../macro-risk/macro_rejected_hypotheses.md) · [下一轮配置试验启门协议](../macro-risk/macro_next_experiment_protocol.md)
- [宏观数据来源](../macro-risk/macro_sources.md) · [数据登记](../macro-risk/macro_data_registry.csv) · [首发回执](../macro-risk/first_print_receipts.csv.gz) · [逐日可见性审计](../macro-risk/macro_visibility_audit.csv) · [覆盖](../macro-risk/macro_data_coverage.csv)
- [股债共同下跌事件库](../macro-risk/stock_bond_joint_drawdown_events.csv) · [事件逐资产归因](../macro-risk/macro_event_attribution.csv) · [恢复](../macro-risk/macro_recovery_paths.csv) · [宏观状态与标签](../macro-risk/macro_regime_daily.csv)
- [真实利率与美元四象限](../macro-risk/real_yield_usd_quadrants.csv) · [条件收益](../macro-risk/conditional_asset_returns.csv) · [条件对冲](../macro-risk/conditional_hedge_performance.csv)
- [滚动因子暴露](../macro-risk/macro_factor_exposure.csv) · [协方差风险与残差](../macro-risk/macro_factor_covariance_risk.csv) · [系数稳定性](../macro-risk/macro_factor_stability.csv)
- [预测冻结协议](../macro-risk/macro_prediction_protocol.json) · [滚动外推逐日](../macro-risk/macro_prediction_walkforward.csv) · [训练覆盖和标签成熟](../macro-risk/macro_training_coverage.csv) · [原模型及增量](../macro-risk/macro_incremental_information.csv) · [因子消融](../macro-risk/macro_factor_ablation.csv)
- [校准分箱](../macro-risk/macro_probability_calibration.csv) · [事件召回和覆盖](../macro-risk/macro_event_support.csv) · [事件簇区间](../macro-risk/macro_event_cluster_bootstrap.csv) · [影响及区块](../macro-risk/macro_period_influence.csv) · [移除 2022 后的重训](../macro-risk/macro_retrained_without_2022.csv)

## 复现

[完整复现包](reproduce-stage1.zip)内附最小源码、Stage 0 归一化面板、冻结基线核验资料、本轮离线 FRED 回执和依赖锁定。解压后进入目录。

    python -m pip install -r requirements-stage0.txt
    python -m tools.market.all_weather_stage1_evidence
    python -m tools.market.all_weather_macro_risk
    python reports/research/all-weather-next-generation/stage1/build_stage1_reports.py

原始行情决策采用美东常规盘收盘。模型先记录日级发布时间，等下一交易日才允许使用 ALFRED 数值，保守覆盖点列入审计。Stage 1A 前缀截断核对包括资产目标、影子组合触发指标、所有主要三态输入及对冲预警。宏观方以不同截断日复算首发对齐；年度模型只训练截止当时已成熟的标签。

### 口径和实施说明

- 统一成交延迟敏感性固定信号日目标份额，将成交推迟至再下一个常规开盘。原生风险规则保留依次确认和恢复。延迟诊断笼统保留该订单以隔离成交时点效应。
- 63 日股票与其余风险腿的平均相关性，上行门槛为此前 252 日的 75 分位，最少 126 个有效值。原生恢复取此前相同窗口的 50 分位。
- G-MATCH 按已成交日均 GLD 仓位拟合固定目标。G-MATCH-WF 用每年前的三个固定参考档和历史真实 GLD 权重插值形成目标。其他资产敞口及实现波动残差单列。
- R2-SYNC 先冻结价格影子净值作为独立触发输入。保护期间月末重置仍受原商品保护约束；同日变化合为一个目标。历史 D21 风险窗口以十日交易间隔归并，完整保护周期仅统计回到 100% 的实际成交。
- 事前匹配只用信号时已经可见的实现波动率，计算 8% 参考剂量。开始缺足够历史的账本保留原风险，匹配可用区间单列。事后共同风险档位零融资，以 BIL 余量缩放。
- R8 主模型的两侧事件以可比 D21 的前观测段和完整随访为基础。双资产恢复定义为事件结束后 21 个交易日 SPY 和 TLT 均为正收益。训练删除 2022 年观测及与之相交的标签后，按同一约束重估。

研究完成后将证据转入约定的 Planning 对话。阶段融合待评审。
