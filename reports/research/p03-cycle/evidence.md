# 研究索引与独立复算

[主报告](README.md) · [回撤档位比较](tiers.csv) · [文件摘要](manifest.json)

| 实验 | 冻结记录 | 账本与指标 | 半导体回测目录 |
|---|---|---|---|
| P03 永续 | [协议](research/crypto_r2/protocol.json) · [结果](research/crypto_r2/results.json) | [全部指标](research/crypto_r2/metrics.csv) · [账户账本](research/crypto_r2/ledger.jsonl.gz) | 独立合约研究 |
| P04 永续 | [协议](research/p04_crypto/protocol.json) · [结果](research/p04_crypto/results.json) | [全部指标](research/p04_crypto/metrics.csv) · [账户账本](research/p04_crypto/ledger.jsonl.gz) | 独立合约研究 |
| P03 美股 | [协议](research/p03_equity_20261226_r2/protocol.json) · [结果](research/p03_equity_20261226_r2/results.json) | [全部指标](research/p03_equity_20261226_r2/metrics.csv) · [账户账本](research/p03_equity_20261226_r2/ledger.jsonl.gz) | [目录报告](backtest_catalog/p03_equity_20261226_r2/backtest.html) · [绑定](backtest_catalog/p03_equity_20261226_r2/backtest_record.json) |
| P04 美股 | [协议](research/p04_equity_20261226/protocol.json) · [结果](research/p04_equity_20261226/results.json) | [全部指标](research/p04_equity_20261226/metrics.csv) · [账户账本](research/p04_equity_20261226/ledger.jsonl.gz) | [目录报告](backtest_catalog/p04_equity_20261226/backtest.html) · [绑定](backtest_catalog/p04_equity_20261226/backtest_record.json) |

每个完整版本 ID 见协议的 configurations 或 variants，以及指标表 id 列。D20、D35、D50 表示回撤预算。V15、V30、V50 表示日波动目标 1.5%、3%、5%。L1、L2、L3 为最高名义杠杆 1、2、3 倍。match 前缀表示对照使用原模型同日绝对敞口，换用 20 日强势排序。P03 的 raw 按预测分数选择、固定一倍，confirm 增加原趋势同向条件。P04 的 leader 仅看 20 日正趋势，long 要求 20 与 60 日同向向上，short 只做两个周期均向下的合约，two 允许两向，filter 再加入 P03 预测方向的一倍期望对数变化为正的条件。各轮结果全部保留。

**P03 市场输入与预测**

- 加密有 [归一化合约行情与信号](inputs/crypto.json.gz)、[来源摘要](inputs/crypto-inputs.json)、[年度模型](research/crypto_r2/fits.json)、[逐日预测](research/crypto_r2/forecasts.csv.gz)、[涨跌分项](research/crypto_r2/direction.csv)、[事后机会诊断](research/crypto_r2/hindsight.csv)。
- 美股有 [归一化 ETF 行情与信号](inputs/equity.json.gz)、[来源摘要](inputs/equity-inputs.json)、[年度模型](research/p03_equity_20261226_r2/fits.json)、[逐日预测](research/p03_equity_20261226_r2/forecasts.csv.gz)、[涨跌分项](research/p03_equity_20261226_r2/direction.csv)、[事后机会诊断](research/p03_equity_20261226_r2/hindsight.csv)。
- 本次不使用私有对账数据。公开复算从冻结衍生面板起步，小时原始行情、供应商修订和真实成交队列不能靠衍生面板独立证明。导出行中 x 对应上一已完成交易日的信息，报价、压力和资金字段仅由成交与结算模块使用。最后一行执行统一退出。

**实现与校验**

- P03 有 [冻结设计](../../../tools/return_distribution/p03/design.json)、[输入转换](../../../tools/return_distribution/p03/prepare.py)、[训练与校准](../../../tools/return_distribution/p03/predict.py)、[研究入口](../../../tools/return_distribution/p03/run.py)、[调用适配器](../../../tools/return_distribution/p03/cmd/main.go)、[决策](../../../internal/saas/p03lab/step.go)、[共同账本](../../../internal/saas/p03lab/replay.go) 和 [测试](../../../internal/saas/p03lab/step_test.go)。
- P04 有 [第二轮入口](../../../tools/return_distribution/p04/run.py)、[调用适配器](../../../tools/return_distribution/p04/cmd/main.go)、[波动定仓及方向](../../../internal/saas/p04lab/cycle.go)、[测试](../../../internal/saas/p04lab/cycle_test.go)。P04 使用 P03 共同账本并校验父版协议、预测模型和结果摘要。
- [独立账本复核](../../../tools/return_distribution/cycle_audit.py) 从归一化头寸重新计算每笔交易额、费用、资金费、压力权益和终值。另复核每个匹配对照的每日绝对敞口、冻结前缀的信号、父记录和目录摘要。600 条路径，合计 817,060 个逐期记录。这里包括基线、失败方向、成本情景和匹配对照，不能当成独立试验数。
- 留存 [加密首轮协议](attempts/crypto_r1-protocol.json)、[加密写出错误](attempts/crypto_r1-failed_run.json) 和 [美股摘要录入错误](attempts/p03_equity_20261226_r1-failed_run.json)。前者将纯现金情形产生的 NumPy 整数改为浮点后重跑，两个压缩账本 SHA-256 相同。后者在冻结前被阻断，纠正了协议里粘贴出错的摘要。Go 全量测试首次长时间无输出，重试遇到工作区缓存目录在扫描时消失。改用外部临时目录后全量检查通过。

以下命令从本提交根目录执行。运行环境为 Python 3.11.4、NumPy 2.4.6 和 Go 1.26.4。原始研究在 Lab 使用共享原子写入器及本地回测目录。外部重演使用新目录，避免改动冻结证据。

```sh
python -B -m tools.return_distribution.cycle_audit
go test ./internal/saas/p03lab ./internal/saas/p04lab
python -B -m tools.return_distribution.p03.run crypto --inputs reports/research/p03-cycle/inputs --replay data/local/replay-p03-bn
python -B -m tools.return_distribution.p04.run crypto --inputs reports/research/p03-cycle/inputs --parent data/local/replay-p03-bn --replay data/local/replay-p04-bn
python -B -m tools.return_distribution.p03.run equity --inputs reports/research/p03-cycle/inputs --replay data/local/replay-p03-etf
python -B -m tools.return_distribution.p04.run equity --inputs reports/research/p03-cycle/inputs --parent data/local/replay-p03-etf --replay data/local/replay-p04-etf
```
