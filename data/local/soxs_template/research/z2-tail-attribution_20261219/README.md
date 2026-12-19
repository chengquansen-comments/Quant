# Z2 尾部归因与分步防守复核

2021-10-06 至 2026-12-10 的 1300 个纽约共同收盘收益。每侧按前收资本份额乘该仓扣除内部费用后的独立净值收益，单列调拨费用。两仓贡献减调拨费用逐日对上正式 Z2 v1.3.0。主成本最差 65 天中有 43 天两仓同跌，39 天 V7 损失更大。最差 13 天有 10 天同跌，V7 贡献约六成损失。共同收盘可能跨周末。早期含代理，均为已见历史。

gross 使用两仓总名义。cov 使用当前资本比例与当前总名义相对于过去 60 日均方根名义的比值缩放两仓历史收益，计算合成标准差。joint 用同样权重乘以两仓负收益乘积的 60 日均值。V7 前收有符号名义按合约分列，风险指标使用两仓收益代理。首 252 个共同收盘积累比较历史，此后以此前 252 个得分的经验分位判断。下一共同收盘减 10%，连续两次最高减 20%，每日恢复最多 10 个百分点。额外换手按当时总名义扣费。

同跌 80 分位的双成本 Calmar 略有改善，但年化降至 222.05%／198.88%。去掉 2026-09-08 起的信号段后降至 9.026／7.730，均低于正式版。相邻 75 和 85 分位均未超过正式版。保留现行 Z2。

## 原始证据

- [首轮全表](report.md) · [逐日尾部归因与信号](results.json) · [协议](protocol.json) · [代码](../../../../../tools/soxs_template/z2_tail_attribution.py) · [HTML](../../backtest_catalog/z2-tail-attribution_20261219/backtest.html) · [归档](../../backtest_catalog/z2-tail-attribution_20261219/backtest_record.json)
- [邻档与逐段撤销](../z2-tail-episode-check_20261219/report.md) · [逐段明细](../z2-tail-episode-check_20261219/results.json) · [协议](../z2-tail-episode-check_20261219/protocol.json) · [代码](../../../../../tools/soxs_template/z2_tail_episode_check.py) · [HTML](../../backtest_catalog/z2-tail-episode-check_20261219/backtest.html) · [归档](../../backtest_catalog/z2-tail-episode-check_20261219/backtest_record.json)

在具备冻结输入的 Quant 工作区依次运行 `python -X utf8 -m tools.soxs_template.z2_tail_attribution` 和 `python -X utf8 -m tools.soxs_template.z2_tail_episode_check`。
