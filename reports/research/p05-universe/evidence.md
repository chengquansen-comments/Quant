# P05 / P06 证据与复算

[研究结论](README.md) · [三档结果](tiers.csv) · [逐年和撤回](annual.csv) · [交付摘要](manifest.json)

## 历史池与执行假设

1. 从币安现货历史归档中选取 USDT 报价、质量通过且成交额为正的日线，排除已登记的稳定币和法币代码。对每月 1 日 D，取 D−31 至 D−2 的 30 个完整自然日，以报价成交额中位数降序排列，按代码打破平局。每月 10 个席位，不因缺失递补。这样可以在月初前完成名单。XRP 本地历史过短，补入币安官方现货月档并与 2025 年 10 月的重叠记录核对。
2. 48 个月中共有 554 种代码至少一次具备排名条件。60 种进入过前十，52 种至少一次满足日级资格。先冻结月度名单，再按信号日检查 90 天完整现货输入和上一个自然日全部 24 个合约小时成交。三种核心币使用已冻结且连续的 P03 数据。共 787 个席位日因现货预热不足跳过，另 7 个因前一日的合约交易无法确认而跳过。使用历史文件可见的归档池，缺乏所有合约逐时点上市、分类和修订记录，不能声称消除了幸存者偏差。
3. 扩池使用 Binance USDⓈ-M 月度成交、标记和资金费归档。1,393 个候选月档中 3 个不存在，涉及旧 LUNA 后续月和 HOOK 上市前月。另取 34 个 REST 响应交叉核验不完整月档，重叠价量一致后补足 648 根成交小时和 456 根标记小时。档案计算了本地 SHA-256，ZIP 另有完整性检查。SHIB、PEPE、BONK、FLOKI、LUNC 按千单位映射，NEIRO 使用 NEIROUSDT。[Binance 公共数据说明](https://github.com/binance/binance-public-data) · [NEIRO 合约公告](https://www.binance.com/en/support/announcement/detail/7fc53c11624b4d788fa97521a3480cda)
4. 现货日线在 UTC 日末后 15 分钟取研究截止，下一次 UTC 01 时按合约成交开盘价模拟，标记价估值。净值复利，起始 100,000 USDT，单风险腿。主成本每边 10 基点、压力 30 基点。延迟为信号晚一日，部分成交为每次只成交目标差额一半，旧仓未平时不先开新仓，后续仍须退出时先清余量，最后统一平仓。两种执行压力都用 30 基点。资金费取历史费率，新币种的结算标记用对应小时开盘代理。未模拟队列、最小手数、冲击容量、抵押物折价或逐账户保证金分档。最高标记名义的 3% 只作为压力代理，不能证明实盘不会强平。
5. 调仓点净值回撤与期间压力回撤分列，后者以已记录的调仓净值高点对比每期最差小时标记权益并按时序计资金费。未包含所有盘中新峰。2021 年 12 月 31 日仅作延迟信号预热。2022 至 2025 年连续记账，终点为 2025 年 12 月 31 日开盘。
6. P05 每组用三个日波动目标、四个方向规则、四套执行环境。core 复用原三币，four 仅增补满足名单要求的 BNB，ten 为前十普通排名，scaled 用波动归一化排名。leader 持有正向 20 日最强者，long 要求 60 日同向，short 与 two 分别做空和允许双方向，均要求长短周期同向。P06 仅用两个日波动目标，对 route、any、三种 breadth 阈值、short 和 two 作后续诊断。完整标识、参数和数据摘要见各自协议。

## 文件

| 内容 | P05 | P06 |
|---|---|---|
| 协议 | [冻结版本与输入](p05/protocol.json) | [父证据与版本](p06/protocol.json) |
| 全部结果 | [指标](p05/metrics.csv) · [摘要与哈希](p05/results.json) | [指标](p06/metrics.csv) · [摘要与哈希](p06/results.json) |
| 逐日路径 | [主试验与匹配账本](p05/ledger.jsonl.gz) | [三币账本](p06/ledger.jsonl.gz) |
| 计算 | [规划](../../../tools/return_distribution/p05/plan.json) · [运行](../../../tools/return_distribution/p05/run.py) · [Go 适配器](../../../tools/return_distribution/p05/cmd/main.go) | [运行](../../../tools/return_distribution/p06/run.py) · [Go 适配器](../../../tools/return_distribution/p06/cmd/main.go) · [决策](../../../internal/saas/p06lab/step.go) · [测试](../../../internal/saas/p06lab/step_test.go) |

- [月度前十和有效天数](inputs/membership.csv) · [全部月度排名](inputs/ranks.json.gz) · [输入审计](inputs/audit.json) · [归档与补充响应摘要](inputs/pages.json) · [冻结衍生面板](inputs/panel.json.gz)。
- [归档获取](../../../tools/return_distribution/p05/source.py) · [缺行补全](../../../tools/return_distribution/p05/complete.py) · [面板生成](../../../tools/return_distribution/p05/panel.py) · [公共仓位算法](../../../internal/saas/p04lab/cycle.go) · [复利账本](../../../internal/saas/p03lab/replay.go) · [独立复算](../../../tools/return_distribution/universe_audit.py)。
- P05 192 个策略情景和 40 条机械匹配对照共 232 条。30 条无法核实退出，另外 4 条匹配对照因父路径无效只保留原件。P06 有 56 条完整路径。原始表中的 matched 行须同时检查父记录，不能把无效父记录的对照作为独立候选。annual 表用原权益路径除去对应年度的收益倍数，再按剩余三年折算，属于事后敏感性诊断。

## 复算

Python 3.11、NumPy 2.4.6 和 Go 1.26.4。以下命令在本提交仓库根目录运行。第一项核对每日成交、手续费、资金费、压力权益、期末资金、36 条有效匹配轨迹、32 组 P04 旧对照和 P06 事前信号重建。两次回放分别使用新目录。公开重演从冻结面板开始，重建供应商输入还需要本地数据中心及官方归档。归档目录需先创建 data/local/return_distribution/p05，原档不是实时可见性凭证。

```sh
python -B -m tools.return_distribution.universe_audit
python -B -m tools.return_distribution.p05.run --input reports/research/p05-universe/inputs --out data/local/replay-p05
python -B -m tools.return_distribution.p06.run --input reports/research/p05-universe/inputs --prior data/local/replay-p05 --out data/local/replay-p06
go test ./internal/saas/p03lab ./internal/saas/p04lab ./internal/saas/p06lab
```
