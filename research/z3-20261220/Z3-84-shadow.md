# Z3.84 正式影子候选 · 2026-12-20

用户已指定 Z3.84-risk-50@0.1.0 为正式影子候选，执行主线仍为 Z3.73-20@0.1.0 和原挂法。只读、无委托权，不自动晋升。

- [影子指针](data/local/soxs_template/research_champions/active_z3_shadow.json) · [冻结登记及未通过门槛](data/local/soxs_template/research_champions/Z3.84-risk-50-v0.1.0.json) · [正式仓位](data/local/soxs_template/research_champions/active_z3.json)
- [离线交互报告](data/local/soxs_template/backtest_catalog/z3-shadow84_20261220.html) · [检阅手册](runbooks/z3-shadow84.md) · [双报价入口](tools/soxs_template/z3_shadow84.py) · [只读跟踪与差额记录](tools/soxs_template/z3_shadow84_watch.py)
- [低频保险诊断](data/local/soxs_template/research/z3-insurance-91_20261220/report.md) · [冻结协议](data/local/soxs_template/research/z3-insurance-91_20261220/protocol.json) · [结果及原窗口检验](data/local/soxs_template/research/z3-insurance-91_20261220/results.json) · [计算代码](tools/soxs_template/z3_insurance91.py)
- [真实成交校准汇总](data/local/soxs_template/research/z3-execution-calibration-93_20261220/report.md) · [校准协议](data/local/soxs_template/research/z3-execution-calibration-93_20261220/protocol.json) · [汇总数据](data/local/soxs_template/research/z3-execution-calibration-93_20261220/results.json) · [校准代码](tools/soxs_template/z3_calibration93.py)
- [报告生成](tools/soxs_template/z3_shadow84_report.py) · [测试](tools/soxs_template/test_z3_shadow84.py) · [离线校验](verify_shadow84.py)

## 运行状态

原检阅对话每天北京时间05:20检阅。同一净数量并列原挂法和影子报价，目标权重下降时卖价向卖一靠近25%，归零时50%，其余保持。盘前仅预估。另在设备本地启用07:58首挂观察、21:28与22:28按实际纽约开盘择一观察、08:05上一轮到期归档。取价仅限有效时点首分钟，错过则记录缺口。设备任务不会随仓库克隆而复制。无活跃设备、交易所行情缺失或未核对原单时无法取得完整前瞻。当前正式与影子价格均不得自动下单。私有日志、订单号、原始回执、自动化标识与账户信息不外发。

## 研究结论与下一步

5%跌幅分组下，6组已见危机均改善。两档危机尾损相对下降40.82%和38.94%。仅剔除2022年11月危机重新统计其余尾部样本，降幅缩到16.19%和18.70%。该诊断不改变集中度和邻档失败项。只有单独验证整仓清仓保险时才能考察低频例外，Z3.84整体仍按普通口径验收。

历史 Z2 的27张真实加密GTX订单，首小时全成21张，同限价与数量的分钟模拟判全成15／14张。13张卖单中实际全成8张，两档均预测7张。BTC没有样本。这些数据不计Z3.84前瞻。下一步按真实时点、盘口、订单身份与执行偏差核验配对覆盖。缺口单列，实际与代理不可混用。原始行情、账户和设备任务仅在用户本地，研究快照只提供聚合结果和离线验证。
