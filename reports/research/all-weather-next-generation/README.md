# 全天候下一代增强策略研究

**Stage 0 证据索引 · stage0@1.0.0 · 2026-12-11**

[独立 HTML 研究报告](index.html) · [冻结基线精确复现和机制图](baseline.md) · [研究进度](progress.md) · [每轮评审交接](review_handoff.md)

| 交付 | 工件 |
|---|---|
| 研究目标与既有研究 | [目标](objective.md) · [历史实验清单](research_history.md) |
| 七条路线与三项优先实验 | [可行性矩阵](research_plan.md) · [Stage 1 正式协议](next_experiment_protocol.md) |
| 假设、实验、证伪和晋级 | [假设登记](hypothesis_registry.md) · [实验版本登记](experiment_registry.csv) · [候选登记](candidate_registry.md) · [失败及待验证假设](rejected_hypotheses.md) |
| 当前收益风险前沿 | [主成本前沿](stage0/strategy_frontier.csv) · [全部窗口与三档成本](stage0/comparison.csv) · [配对区块区间](stage0/bootstrap.csv) · [移除最大贡献年诊断](stage0/period_influence.csv) |
| 逐日账本与月末目标 | [基线逐日持仓、权重、资金、费用和净值](stage0/baseline_daily_ledger.csv.gz) · [全组逐日净值](stage0/all_variants_daily_nav.csv.gz) · [月末目标](stage0/monthly_targets.csv) · [成交和目标股数审计](stage0/orders_fills.csv) |
| 归因与机制诊断 | [回撤窗口](stage0/drawdown_episodes.csv) · [资产回撤贡献](stage0/drawdown_attribution.csv) · [SPY 机会成本](stage0/opportunity.csv) · [两层动量交互](stage0/momentum_rv_interaction.csv) |
| 状态与触发证据 | [资产保护均值](stage0/regime_protection.csv) · [历史状态标签](stage0/regimes_daily.csv) · [动量资格](stage0/trigger_panel.csv) · [保护与恢复分段](stage0/guard_episodes.csv) · [门槛两侧与间隔归并](stage0/signal_support.csv) |
| 复现 | [协议及行情、源码摘要](stage0/protocol.json) · [冻结目标参考](stage0/frozen_monthly_target_reference.csv) · [归一化行情输入](stage0/normalized_total_return_panel.csv.gz) · [复现包](reproduce-stage0.zip) · [报告生成器](build_report.py) |

## 复算

从仓库根目录使用既有冻结市场归档。归档比较值来自 `data/local/market_research/classic_all_weather/p0_rv10_dynamic_neighbours_v1_2_0/`。原始研究版的市场面板、现金代理和策略模块通过原有入口加载。

    python -m tools.market.all_weather_stage0
    python reports/research/all-weather-next-generation/build_report.py

公开复算可以解压 `reproduce-stage0.zip` 后在其根目录安装 `requirements-stage0.txt`。包内包含原策略逻辑与归一化的六 ETF 开收盘总回报序列、冻结目标和结果摘要。资产初始价格标准化为一，保留资金占比、交易美元额和收益。股数的计价单位随基期变化。

    python -m pip install -r requirements-stage0.txt
    python -m tools.market.all_weather_stage0 --panel stage0-input/normalized_total_return_panel.csv.gz --out replay-output

时间以 NYSE 常规时段为准。收益、最大回撤和捕获率基于相同交易日。历史分段用于复验，进入前瞻验证的候选及正式门槛见下一阶段协议。
