# AW-RR-LOOP-002 小额再平衡过滤执行结果

已见历史 2008-06-02 至 2026-11-30。两条路径各以 100,000 美元复利，使用美股常规开盘成交、原 DBC 保护与 BIL 储备。

| 单边成本 | 路径 | 净年化 | 最大回撤 | 日 ES95 | 年化换手 | 累计费用（美元） |
|---|---|---:|---:|---:|---:|---:|
| 10bp | S95-RB40@1.0.0 | 8.3525% | 15.2133% | 1.2206% | 2.6022 | 10,206.33 |
| 10bp | S95-RB40-SKIP10@0.1.0 | 8.3786% | 14.9966% | 1.2172% | 2.5283 | 9,863.59 |
| 20bp | S95-RB40@1.0.0 | 8.0616% | 15.3042% | 1.2216% | 2.6021 | 19,794.79 |
| 20bp | S95-RB40-SKIP10@0.1.0 | 8.0956% | 15.0685% | 1.2182% | 2.5282 | 19,147.57 |

## 裁决

主口径净年化增量为 +0.0261 个百分点，冻结门槛为 +0.05 个百分点。年化换手下降 2.843%，冻结门槛为 10%。实际节省费用 342.74 美元，解释净对数财富增量的 30.69%，门槛为 50%。

10bp 候选实际跳过 28 个月末。母本前置检查有 27 个合格小额月末。过滤改变后续实仓，两个次数分别保留。

20bp 净年化增量为 +0.0340 个百分点，实际节省费用 647.22 美元。两档均核对同档 A0 尾损门槛及最大回撤上限。

执行裁决为 **REJECTED**。逐项布尔判据和最大贡献剔除见 [结果记录](result.json)。

[冻结研究单](../002_plan.md) · [样本支持](support_gate.json) · [基线复现](baseline_reproduction.json) · [逐项对比](comparison.csv) · [分段](segments.csv) · [费用量级](fee_opportunity.md) · [影响度](period_influence.csv)

## 复现

使用 RR-2C 冻结行情、其固定比例 S95-RB40 目标/净值/订单、RB40 目标、总指标及其原始 SHA-256 清单。Python 3.11 和依赖版本见 RR-2C 离线复现包。在项目根目录依次运行：

```text
python -m tools.market.all_weather_awrr_skip_support
python -m tools.market.all_weather_awrr_skip10 baseline
python -m tools.market.all_weather_awrr_skip10 candidate
python reports/research/all-weather-return-risk-allocation/codex-loops/002/fee_opportunity.py
python reports/research/all-weather-return-risk-allocation/codex-loops/002/summarize.py
```
