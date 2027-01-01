# MS213A 与 MS231J 同窗复核

固定 75,000 U 执行，净指数复合，左主成本、右压力成本。2021-05-03 至 2026-12-10，前 109 期代理单列。两轮正式 MS185EM 的 1,410 个共同收盘净值逐点相同。2021-10-06 交接收盘归一至期末共 1,300 个收益期，其中 982 期无 HYPE，2025-09-05 起 318 期有 HYPE。所有历史均已见。只复用和核对冻结证据，不新增策略、调参或委托。

| 主窗原倍率 1.075 | 年化 | 日历最大回撤 | 较低共同收盘 Calmar | 20% 回撤次数 | 20% 回撤天数 | 年换手 |
|---|---:|---:|---:|---:|---:|---:|
| Z8.MS185EM@0.1.0 |431.98%／390.48%|22.08%／23.71%|16.470|3／3|4／9|41.72／41.52|
| Z8.MS213A@0.1.0 |430.23%／388.06%|22.04%／23.68%|16.388|3／3|4／9|41.44／41.26|
| Z8.MS231J@0.1.1 |444.72%／400.94%|20.54%／22.23%|18.033|2／3|2／5|40.76／40.52|

MS231J 的主窗终值比 MS213A 高 14.98%／14.44%。无 HYPE 时领先 17.61%／16.65%。入篮后 MS213A 反超 2.29%／1.93%，两版差额按各自区间净值倍数相除。两种百分比基准不同，不直接加减。按固定本金逐日净现金，入篮后 MS213A 相对 MS231J 的加密仓少 345／484 U，半导体多 972／905 U，第三仓多 1,229／1,153 U。分仓差额包含后续资金和成交反馈。

| 有 HYPE 段 | 原倍率终值对正式 | 原倍率最大回撤 | 原倍率 Calmar | 本轮等风险终值对正式 |
|---|---:|---:|---:|---:|
| MS185EM | 基准 |19.00%／19.06%|46.461／42.506| 基准 |
| MS213A |+0.69%／+0.73%|18.85%／18.90%|46.677／42.711|+0.69%／+0.73%|
| MS231J |−1.56%／−1.18%|18.91%／18.99%|45.765／42.032|−3.14%／−2.60%|

## 同风险口径

沿用 MS229–232 方案的校准规则。以正式版去代理前 813 期净收益波动为标尺，年化 63.587%／63.854%，固定半导体基础倍率 1.075。MS213A 原倍率的开发波动为 63.467%／63.748%，相对差约 −0.19%／−0.17%，均小于停止调节线 0.24%，直接保留原倍率。因此没有沿用其旧报告同步缩放两仓的配平列。MS231J 仅加密调到 1.013843／1.014380。没有按后段重新拟合。

配平主窗 MS213A 终值比 MS231J 高 2.81%／2.81%，但较低 Calmar 16.388 低于 17.509，也低于正式版。八情景原倍率 1.3 倍综合冲击峰值，MS213A 为 99.87%／99.99%，MS231J 为 110.54%／110.61%。1.5 倍固定冲击下均有资金预警。200% 为研究上限，压力模拟不能推算实盘强平概率。

**结论**　MS213A 的入篮后表现和资金压力更好。MS231J 的长窗风险调整收益更好。两者均有未通过项目，保留正式 MS185EM。

## 复核资料

- [原倍率与等风险明细](comparison.csv) 与 [压力对照](stress.csv)。终值差 relative 相对正式版，非年化。
- [复核程序](compare.py) 使用 Python 标准库，下载整个目录后执行 python -B compare.py。校验所用协议、结果、数据文件与同一正式净值，按共同净值重算年化和 Calmar。日历回撤、分仓现金和压力读取原核验表。
- [MS213A 原始报告](https://github.com/chengquansen-comments/Quant/blob/4b3687e9576a1c880f4b33516687696bf8e029c7/research/z8-ms211-20270101/data/local/soxs_template/research/z8-ms211-214_20270101/report.md) 和 [MS231J 原始报告](https://github.com/chengquansen-comments/Quant/blob/e1a7f2e30a46cfa2ba82435e1fc17cd8d2006d95/research/z8-ms229-20270101/data/local/soxs_template/research/z8-ms229-232-core_20270101/report.md)。

## 输入索引

- [a/backtest_record.json](a/backtest_record.json)
- [a/metrics.csv](a/metrics.csv)
- [a/nav.csv](a/nav.csv)
- [a/protocol.json](a/protocol.json)
- [a/results.json](a/results.json)
- [compare.py](compare.py)
- [comparison.csv](comparison.csv)
- [j/backtest_record.json](j/backtest_record.json)
- [j/metrics.csv](j/metrics.csv)
- [j/nav.csv](j/nav.csv)
- [j/protocol.json](j/protocol.json)
- [j/results.json](j/results.json)
- [pressureA/backtest_record.json](pressureA/backtest_record.json)
- [pressureA/protocol.json](pressureA/protocol.json)
- [pressureA/results.json](pressureA/results.json)
- [pressureA/union.csv](pressureA/union.csv)
- [pressureJ/backtest_record.json](pressureJ/backtest_record.json)
- [pressureJ/protocol.json](pressureJ/protocol.json)
- [pressureJ/results.json](pressureJ/results.json)
- [pressureJ/union.csv](pressureJ/union.csv)
- [stress.csv](stress.csv)
