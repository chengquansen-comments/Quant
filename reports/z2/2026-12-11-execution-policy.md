# Z2 仓位检阅 · 北京时间 08:00 挂单方案

2026 年 12 月 11 日登记三日振幅放大 1.5 倍为 Z2 v1.3.0 的活动报价规则，研究版本 `z2-short-vol-3d-range-amp@0.1.0`。每日 05:20 的「Z2 每日仓位检阅」在首屏列出 08:00 的建议挂单。

| 子仓 | 三个完成交易时段 | 波动乘数 | 偏离范围 | 计划期限 |
| --- | --- | ---: | ---: | --- |
| 加密 | UTC 20:00 日切 | 0.18 | 0.10%–0.60% | 次日北京时间 08:00 |
| 晴雨 V7 | 纽约实际常规盘 | 0.30 | 0.25%–1.00% | 下一纽约常规收盘 |

用每个时段的最高、最低成交价估计日方差，再取三日平均方差的平方根。采用信号收盘时的合约标记价为锚，买价按步长向下、卖价按步长向上取整。08:00 后按原限价保留至期限。到期撤销未成交部分，下一有效日线再按实际持仓和在途量核算。仍需开盘确认的 V7 条件意图单列。

检阅使用已经核对的净数量逐笔报价，给出方向、数量、价格、Post Only、首挂时间、期限与余量处理。合约行情或规格缺失时列出原因。提交仍以另行确认和当刻盘口为准。

## 工作区复核

在具备冻结行情和 QuantSaaS 依赖的工作区使用 `python -X utf8 -m tools.soxs_template.z2_review_orders --orders-json <本次检阅净差额.json>`。输入由仓位检阅从已确认的日线目标、实仓及在途余量推导，`as_of` 为带时区的检阅时点，`orders` 每笔包含 `symbol`、`signal_date`、`side`、正数 `quantity` 及 `reduce_only`。`signal_date` 对应加密 UTC 日期或 V7 纽约交易日。待确认条件只进入检阅的条件区。

- [活动报价登记](../../data/local/soxs_template/research_champions/active_z2_review_execution.json) · [对应的 Z2 仓位登记](../../data/local/soxs_template/research_champions/Z2-v1.3.0.json)
- [工作区只读报价入口](../../tools/soxs_template/z2_review_orders.py) · [策略数学规格](../../docs/策略数学引擎.md)
- [三日振幅双成本回测与代码](../../data/local/soxs_template/research/z2-short-vol-offset_20261211/README.md)
