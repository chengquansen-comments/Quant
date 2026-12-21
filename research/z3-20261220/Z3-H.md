# Z3.H　HYPE 强势与波动率配额研究

研究截至纽约 2026-12-21 共同收盘。正式 Z3.73-20 及 Z3.84 影子保持不变。先看 [离线交互报告](data/local/soxs_template/backtest_catalog/z3-hype-strength_20261222.html)（下载后打开）和 [单币撤销诊断](data/local/soxs_template/research/z3-hype-episodes_20261222/report.md)。

## 为什么基础配额最低但目标已排第二

12月1日月检使用60日波动，ETH、SOL、HYPE 的日波动分别为2.73%、2.97%、3.98%。HYPE月度系数26.52%，经底层目标和防守后占三币28.19%，经原有趋势配额等处理占32.60%，占账户16.78%。这些均为模型目标。12月21日过去21天HYPE涨1.44%，同期ETH和SOL跌8.90%和18.66%。HYPE仍在60日下跌区间。当前三币方差贡献中HYPE占31.71%。

## 方法和结论

- 2021-10-06 至 2026-12-21，7.5万 USDT 固定执行，10／30基点，原日级时钟和08点模拟挂法，分钟穿价估算加密成交，V7沿用冻结日收益代理。复利、影子挂法、延迟、其他本金、仅入篮后启用作对照。保持总名义、BTC、V7和零仓状态。风险暴露分布会变化。
- 第一轮是正式目标之上的配比修正，不重训底层。月初60日倒波动系数作为参照，未入篮阶段仅检验两币泛化。第二轮从实际入篮日2025-09-05起只改HYPE，ETH、SOL同比转配。第一轮22个、第二轮27个新配置，力度和周期在各轮开始前冻结，均属已见历史。
- H01 单币版减轻月度倒波动惩罚，当前假设目标18.33%，较正式版多1.54个百分点。固定执行净现金仅增加231／196 U。仅把 HYPE 调高不是无成本的，其他腿和交易成本抵消大部分收益。按实际信号相距五期以内合并并撤销前三个正段，增量为−99／−96 U。
- H07 在HYPE绝对和相对表现均正且低于等权时分步补缺。仅6段仓位变化，增量179／154 U，撤销最大段后为−16／−13 U。H05 直接奖励强势反而亏损。暂不新增固定币种下限或二次追涨规则。
- 入篮后只有319个共同收益，两个半年窗、一个年度窗，且冻结危机分组只有4段。整体窗口前段含大量相同目标，平局不计胜。27档入篮后八块PBO 45.71%，合并可恢复402条历史路径八块为20%，历史族不完整，独立前瞻缺失。不得据此升级。
- [离线验证](verify_hype.py) 仅需标准库。完整底层回测需原数据底座和本机缓存。先复算Z3.80输入，再执行 feed、inputs、strength、strength_audit、hype_isolation、hype_isolation_audit、hype_episodes、strength_report。已发布净值和目标，不含私有账户和原始行情缓存。

## 文件目录


- strength · [ledger.json](data/local/soxs_template/research/z3-strength_20261222/ledger.json) · [protocol.json](data/local/soxs_template/research/z3-strength_20261222/protocol.json) · [report.md](data/local/soxs_template/research/z3-strength_20261222/report.md) · [results.json](data/local/soxs_template/research/z3-strength_20261222/results.json) · [target.json](data/local/soxs_template/research/z3-strength_20261222/target.json) · [weights.json](data/local/soxs_template/research/z3-strength_20261222/weights.json)
- hype-isolation · [ledger.json](data/local/soxs_template/research/z3-hype-isolation_20261222/ledger.json) · [protocol.json](data/local/soxs_template/research/z3-hype-isolation_20261222/protocol.json) · [report.md](data/local/soxs_template/research/z3-hype-isolation_20261222/report.md) · [results.json](data/local/soxs_template/research/z3-hype-isolation_20261222/results.json) · [target.json](data/local/soxs_template/research/z3-hype-isolation_20261222/target.json) · [weights.json](data/local/soxs_template/research/z3-hype-isolation_20261222/weights.json)
- hype-episodes · [daily.csv](data/local/soxs_template/research/z3-hype-episodes_20261222/daily.csv) · [ledger.json](data/local/soxs_template/research/z3-hype-episodes_20261222/ledger.json) · [protocol.json](data/local/soxs_template/research/z3-hype-episodes_20261222/protocol.json) · [report.md](data/local/soxs_template/research/z3-hype-episodes_20261222/report.md) · [results.json](data/local/soxs_template/research/z3-hype-episodes_20261222/results.json)

### 代码与输入摘要

- [z3_strength.py](tools/soxs_template/z3_strength.py)
- [z3_strength_audit.py](tools/soxs_template/z3_strength_audit.py)
- [z3_strength_feed.py](tools/soxs_template/z3_strength_feed.py)
- [z3_strength_inputs.py](tools/soxs_template/z3_strength_inputs.py)
- [z3_strength_report.py](tools/soxs_template/z3_strength_report.py)
- [z3_hype_episodes.py](tools/soxs_template/z3_hype_episodes.py)
- [z3_hype_isolation.py](tools/soxs_template/z3_hype_isolation.py)
- [z3_hype_isolation_audit.py](tools/soxs_template/z3_hype_isolation_audit.py)
- [receipts.json](data/local/soxs_template/research/z3-strength-inputs_20261222/receipts.json)