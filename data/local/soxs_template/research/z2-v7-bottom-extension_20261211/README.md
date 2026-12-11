# Z2 底部试仓延伸至 2026-12-10

延伸 `z2-v7-bottom-entry@0.1.0` 的四个已冻结候选。最新组合估值为美国交易日 2026-12-10 的纽约常规收盘，即北京时间 12 月 11 日 05:00。加密日线为同日 UTC 20:00，即北京时间 04:00。组合自 2021-10-06 起，新增区间以 2026-11-25 的原窗口收盘为起点。数据全属已见历史。

## 结果和复算

- [回测报告](report.md) · [逐日账本](ledger.json)
- [冻结协议及输入摘要](protocol.json) · [结构化结果](results.json)
- [V7 双成本历史续接](v7_extension.json) · [HYPE 新增公开行情](hype_extension.json)
- [延伸回放入口](../../../../../tools/soxs_template/z2_bottom_entry_through_latest.py) · [输入复算入口](../../../../../tools/soxs_template/z2_bottom_entry_refresh_inputs.py)
- [HTML 回测原件](../../backtest_catalog/z2-v7-bottom-extension_20261211/backtest.html) · [绑定记录](../../backtest_catalog/z2-v7-bottom-extension_20261211/backtest_record.json)
- [原 11 月 25 日窗口和逐段依据](../z2-v7-bottom-entry-reproduced_20261211/README.md)

在已有 QuantSaaS 原冻结快照及母本代码的工作区，从根目录执行 `python -X utf8 -m tools.soxs_template.z2_bottom_entry_through_latest`。原窗口的完整组合及加密日净值必须逐日对账，两成本 V7 原始账本也必须通过前缀检查。日线以资产的冻结时钟生成决策，盘中记录用于原仿真引擎估值、成本与成交核算。
