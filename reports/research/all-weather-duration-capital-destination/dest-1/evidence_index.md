# DEST-1 复现与证据

研究版本 `AW-NG-DEST@1.0.0`。独立复算通过后，以本提交的工件哈希核验。

[Planning 对话](https://chatgpt.com/g/g-p-6aceef88c06081918f4630a75803e77a-quant/c/6b1b607d-ba9c-83ee-8092-4167131f4658) · [DEST-0 固定证据](https://github.com/chengquansen-comments/Quant/commit/98fa872b115d2b80f2402c5a2538a03aba5bea04) · [Planning 授权](https://github.com/chengquansen-comments/Quant/commit/13161dc498afecb0ea65dcc3147cf2f3c089c004)

## 运行方法

使用 Python 3.11、NumPy、pandas、matplotlib 和 exchange-calendars。仓库根目录执行以下命令。沿用随证据提交可提取的冻结市场面板与旧策略账本。

```sh
python -m tools.market.all_weather_dest1
python -m tools.market.all_weather_dest1_verify
```

## 固定工件

- [dest1_protocol.json](dest1_protocol.json) · 方案、风险匹配、执行时钟与筛选门槛
- [common_transfer_schedule.csv](common_transfer_schedule.csv) · 共同剂量及其原始约束逐月登记
- [baseline_reproduction.json](baseline_reproduction.json) · D0/D1 对冻结存档的复现
- [four_route_comparison.csv](four_route_comparison.csv) · 全期、逐年、三分段和八个压力窗口的指标
- [daily_nav_and_holdings.csv.gz](daily_nav_and_holdings.csv.gz) · 三档成本、三套成交时钟以及原始与事前限额的逐日净值及六资产实际仓位
- [transfer_execution_audit.csv](transfer_execution_audit.csv) · 逐单原始目标、增量份额、成交权重及收盘漂移
- [node_quantities_audit.csv](node_quantities_audit.csv) · 全部 223 个决策日的六腿转移前后及 RV10、DBC 后权重，包括右端无后续成交的账本边界
- [exposure_matching.csv](exposure_matching.csv) · 六资产实际权重、等波动指示权重和暴露残差
- [risk_matching.csv](risk_matching.csv) · 统一实现波动、配平系数、实际敞口与残差
- [ante8_risk_schedule.csv](ante8_risk_schedule.csv) · 逐月此前可见训练长度、实现波动与缩放额度
- [cost_and_delay_sensitivity.csv](cost_and_delay_sensitivity.csv) · 三档成本及两类一日延迟
- [attribution.csv](attribution.csv) · 逐腿收益、额度、开盘成交、费用及复利分解
- [daily_accounting_bridge_10bp.csv.gz](daily_accounting_bridge_10bp.csv.gz) · 主成本逐日逐组件归因
- [regime_comparison.csv](regime_comparison.csv) · 冻结压力窗、阶段和事后利率标签
- [bootstrap_uncertainty.csv](bootstrap_uncertainty.csv) · 配对区块63/21/126交易日、固定种子、每项2,000次
- [period_influence.csv](period_influence.csv) · 逐年、逐冻结事件贡献剔除
- [recession_diagnostic.csv](recession_diagnostic.csv) · 两个预先冻结的衰退情景及区间证据强度
- [prefix_checks.csv](prefix_checks.csv) · 删去未来数据后的逐日净值及信号完整性
- [ledger_checks.csv](ledger_checks.csv) · 费用、资金守恒及订单日期复核
- [independent_recheck.json](independent_recheck.json) · 使用不同的复算脚本从交付账本核对关键统计
- [candidate_verdicts.md](candidate_verdicts.md) · 候选裁决、留存建议及限制
- [verdicts.json](verdicts.json) · 机器可读裁决及门槛
- [index.html](index.html) · 独立HTML报告
- [manifest.sha256.json](manifest.sha256.json) · 工件及源码 SHA256

## 源码

- [all_weather_dest1.py](../../../../tools/market/all_weather_dest1.py)
- [all_weather_dest1_analysis.py](../../../../tools/market/all_weather_dest1_analysis.py)
- [all_weather_dest1_report.py](../../../../tools/market/all_weather_dest1_report.py)
- [all_weather_dest1_verify.py](../../../../tools/market/all_weather_dest1_verify.py)

历史交易和价格路径由代码读取既有档案。本次路径未追加行情。共享现金列代表 BIL 收益及相应的交易费用。
