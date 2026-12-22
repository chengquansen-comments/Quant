# HYPE 入篮后，虚拟双币与正式三币

[逐项结果](data/local/soxs_template/research/z3-two-coin_20261223/report.md) · [交互报告](data/local/soxs_template/backtest_catalog/z3-two-coin_20261223.html) · [前轮分段](Z3-baskets.md)

2025-09-05 纽约共同收盘至 2026-12-22，共 326 期。双币 Z3.79-three-20 保留 ETH、SOL 与原 BTC 轮换，延续原 JM8，独立重算广度、周线保护、资金比例、趋势和风险预算。对照为 Z3.73-20。两者均含 V7 日收益代理，沿用 20% 额外预算上限。日级决策，北京时间 08:00 被动模拟，分钟仅判成交。

- 7.5 万 U 固定执行规模，双币现金净赚 189857.85 U，三币 192722.28 U。双币净收益指数累计 833.35%，三币 870.98%。指数按逐日收益连乘，现金损益按固定规模累加。
- 从 2021 年起滚动复利放大执行规模，同窗双币累计 740.35%，三币 724.62%。双币在两种口径下逐日最大回撤均更大。
- 共同收盘 Calmar 与逐日回撤分列。仅 2 个 126 期和 1 个 252 期窗口。本次仅复核原版本历史，不作晋级。

在原工作区和上期冻结行情环境中，先运行 `python -m tools.soxs_template.z3_two_coin_inputs`，再运行 `python -m tools.soxs_template.z3_two_coin`。交接包保存两条目标路径及账本，不含大体积分钟行情与原始本地快照。[校验清单](manifest.json)

- [data/local/soxs_template/backtest_catalog/z3-two-coin_20261223.binding.json](data/local/soxs_template/backtest_catalog/z3-two-coin_20261223.binding.json)
- [data/local/soxs_template/backtest_catalog/z3-two-coin_20261223.html](data/local/soxs_template/backtest_catalog/z3-two-coin_20261223.html)
- [data/local/soxs_template/research/z3-two-coin_20261223/ledger.json](data/local/soxs_template/research/z3-two-coin_20261223/ledger.json)
- [data/local/soxs_template/research/z3-two-coin_20261223/plans.json](data/local/soxs_template/research/z3-two-coin_20261223/plans.json)
- [data/local/soxs_template/research/z3-two-coin_20261223/protocol.json](data/local/soxs_template/research/z3-two-coin_20261223/protocol.json)
- [data/local/soxs_template/research/z3-two-coin_20261223/report.md](data/local/soxs_template/research/z3-two-coin_20261223/report.md)
- [data/local/soxs_template/research/z3-two-coin_20261223/results.json](data/local/soxs_template/research/z3-two-coin_20261223/results.json)
- [tools/soxs_template/z3_two_coin.py](tools/soxs_template/z3_two_coin.py)
- [tools/soxs_template/z3_two_coin_inputs.py](tools/soxs_template/z3_two_coin_inputs.py)