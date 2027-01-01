# MS215-R1 · 七版收益口径核对

MS195WF 原倍率年化最高，MS188D 的等风险年化和两档中较低的 Calmar 最高。MS189R 的较低 Calmar 只比 MS188D 少 0.005。上轮 MS215 对压力相关名单作复评，三位重点对象的排名不能代表全部历史版本。

[全部 180 组指标](comparison.csv) · [42 组分仓归因](attribution.csv) · [复算程序](verify.py) · [冻结来源哈希](provenance.json) · [原 MS215 压力复评](https://github.com/chengquansen-comments/Quant/tree/c6c85b13f151972914bdf557247d27c4f650c95f/research/z8-ms215-20270101)

固定执行 75,000 U。主成本／压力成本，净指数复合。排序采用共同收盘 Calmar 的两档较低值，表中回撤为日历最大回撤。2021-05-03 至 2026-12-10 共 1,409 个共同收益期。主窗从 2021-10-06 交接收盘开始计 1,300 期。前 109 期单列。日级申请、成分、执行和成本均沿用原版，没有新拟合和新交易。

## 原倍率

| 版本 | 倍率 | 含代理年化 | 主窗年化 | 主窗回撤 | 较低 Calmar | 有 HYPE 相对终值 |
|---|---:|---:|---:|---:|---:|---:|
| MS185EM | 1.0750／1.0750 | 415.00%／374.29% | 431.98%／390.48% | 22.08%／23.71% | 16.470 | +0.00%／+0.00% |
| MS188D | 1.0750／1.0750 | 423.66%／380.52% | 429.78%／386.45% | 20.64%／22.39% | 17.261 | -4.94%／-4.83% |
| MS189R | 1.0750／1.0750 | 421.93%／379.95% | 428.10%／386.01% | 20.60%／22.28% | 17.324 | -5.05%／-4.48% |
| MS195WF | 1.0750／1.0750 | 424.69%／382.37% | 442.83%／399.53% | 21.58%／23.17% | 17.242 | +0.48%／+0.97% |
| MS210L | 1.0750／1.0750 | 424.15%／382.16% | 442.22%／399.30% | 21.95%／23.54% | 16.964 | +1.10%／+1.44% |
| MS210S | 1.0750／1.0750 | 424.17%／382.22% | 442.24%／399.36% | 22.00%／23.64% | 16.893 | +1.14%／+1.52% |
| MS212O | 1.0750／1.0750 | 422.64%／380.56% | 440.53%／397.51% | 22.00%／23.64% | 16.814 | +0.70%／+1.16% |

## 当前等风险

| 版本 | 倍率 | 含代理年化 | 主窗年化 | 主窗回撤 | 较低 Calmar | 有 HYPE 相对终值 |
|---|---:|---:|---:|---:|---:|---:|
| MS185EM | 1.0235／1.0243 | 385.82%／347.95% | 402.06%／363.50% | 20.80%／22.37% | 16.248 | +0.00%／+0.00% |
| MS188D | 1.0458／1.0458 | 408.25%／367.43% | 414.93%／373.87% | 20.08%／21.69% | 17.241 | +1.57%／+1.46% |
| MS189R | 1.0449／1.0445 | 406.41%／365.68% | 413.18%／372.21% | 20.02%／21.59% | 17.236 | +1.28%／+0.58% |
| MS195WF | 0.9721／0.9755 | 368.21%／331.96% | 386.05%／348.61% | 19.98%／20.85% | 16.721 | -10.13%／-9.80% |
| MS210L | 0.9891／0.9911 | 378.97%／341.90% | 396.90%／358.97% | 19.98%／21.43% | 16.751 | -5.58%／-5.71% |
| MS210S | 0.9889／0.9908 | 378.97%／341.90% | 396.91%／358.99% | 19.98%／21.53% | 16.674 | -5.55%／-5.66% |
| MS212O | 0.9908／0.9923 | 378.24%／341.13% | 395.97%／358.08% | 20.06%／21.56% | 16.608 | -5.32%／-5.50% |

## 旧版等风险

| 版本 | 倍率 | 含代理年化 | 主窗年化 | 主窗回撤 | 较低 Calmar | 有 HYPE 相对终值 |
|---|---:|---:|---:|---:|---:|---:|
| MS185EM | 1.0497／1.0514 | 401.43%／362.99% | 418.17%／378.94% | 21.41%／23.07% | 16.423 | +0.00%／+0.00% |
| MS188D | 1.0750／1.0750 | 423.66%／380.52% | 429.78%／386.45% | 20.64%／22.39% | 17.261 | +0.23%／-0.28% |
| MS189R | 1.0750／1.0750 | 421.93%／379.95% | 428.10%／386.01% | 20.60%／22.28% | 17.324 | +0.12%／+0.09% |
| MS195WF | 0.9988／1.0014 | 382.21%／344.05% | 399.91%／360.83% | 20.76%／21.46% | 16.817 | -11.36%／-11.86% |


## 为什么排名变化

1. **倍率不同。** 原倍率为 1.075。按开发段 813 期组合波动配平时，双核心的基础申请倍率一起缩小，第三仓的承接、在途、成交与三仓损益也随账本变化。MS195WF 主成本开发波动 65.87%，MS188D 仅 62.52%，缩放幅度不同。MS195WF 主窗原倍率与当前配平的主成本固定规模净现金差额按加密、半导体、第三仓拆分为约 24,189、30,717、−527 U。金额是两条完整路径的差异，不等于资产独立择时收益。
2. **历史配平的标尺不同。** 旧 MS194–197 的目标波动 62.50%／62.78%，由 MS189R 决定。MS199 以后加入等额对照，目标降至 61.28%／61.55%。同一 MS195WF 旧配平年化 399.91%／360.83%，当前配平为 386.05%／348.61%。这是目标波动降低后重走账本的结果。三版在 200% 评估线变更前后没有改变收益路径。
3. **窗口和验收不同。** MS188D 和 MS189R 原倍率在前 109 期相对正式的终值优势约 12%，去掉后两者原倍率终值都落后。等风险则反超，但有 HYPE 期的回撤与 Calmar 落后。MS195WF 原倍率通过有 HYPE 段，当前配平终值落后 10.13%／9.80%。不能只按全期年化晋升。

上次表格里 MS179X 无 HYPE 期的等风险终值差应为 −0.08%／+0.68%，现有 MS215 的 06-walk 原始记录正确，已在对话更正。

## 复核方式

完整下载本目录，使用 Python 3.11 和 NumPy 1.26 执行 `python -B verify.py`。程序按旧、现两档封存倍率与原倍率校验来源、逐条复算收益和回撤，并核对分仓净现金及相对对数净值。raw 为原倍率，legacy 为旧标尺，risk 为统一标尺。actual 是去代理主窗，dual 和 post 分别是其中 982 期和 318 期，late 是后 487 期，full 含代理。收益列存小数，relative 对应各口径同窗正式版。MS195WF 原倍率按 MS215 已核对路径读取，旧版源文件的哈希及原始登记另留。均为已见历史模拟，未改变正式检阅、策略或委托。

## 文件清单

- [attribution.csv](attribution.csv)
- [comparison.csv](comparison.csv)
- [provenance.json](provenance.json)
- [verify.py](verify.py)
- [z8-ms188-189_20270101/01b-raw/main-185EM-normal.npz](z8-ms188-189_20270101/01b-raw/main-185EM-normal.npz)
- [z8-ms188-189_20270101/01b-raw/main-D06-normal.npz](z8-ms188-189_20270101/01b-raw/main-D06-normal.npz)
- [z8-ms188-189_20270101/01b-raw/main-R010-normal.npz](z8-ms188-189_20270101/01b-raw/main-R010-normal.npz)
- [z8-ms188-189_20270101/01b-raw/protocol.json](z8-ms188-189_20270101/01b-raw/protocol.json)
- [z8-ms188-189_20270101/01b-raw/results.json](z8-ms188-189_20270101/01b-raw/results.json)
- [z8-ms188-189_20270101/01b-raw/stress-185EM-normal.npz](z8-ms188-189_20270101/01b-raw/stress-185EM-normal.npz)
- [z8-ms188-189_20270101/01b-raw/stress-D06-normal.npz](z8-ms188-189_20270101/01b-raw/stress-D06-normal.npz)
- [z8-ms188-189_20270101/01b-raw/stress-R010-normal.npz](z8-ms188-189_20270101/01b-raw/stress-R010-normal.npz)
- [z8-ms194-197_20270101/02-fire/protocol.json](z8-ms194-197_20270101/02-fire/protocol.json)
- [z8-ms194-197_20270101/02-fire/results.json](z8-ms194-197_20270101/02-fire/results.json)
- [z8-ms194-197_20270101/05-match/fit.csv](z8-ms194-197_20270101/05-match/fit.csv)
- [z8-ms194-197_20270101/05-match/main-185EM-normal.npz](z8-ms194-197_20270101/05-match/main-185EM-normal.npz)
- [z8-ms194-197_20270101/05-match/main-195WF-normal.npz](z8-ms194-197_20270101/05-match/main-195WF-normal.npz)
- [z8-ms194-197_20270101/05-match/protocol.json](z8-ms194-197_20270101/05-match/protocol.json)
- [z8-ms194-197_20270101/05-match/results.json](z8-ms194-197_20270101/05-match/results.json)
- [z8-ms194-197_20270101/05-match/stress-185EM-normal.npz](z8-ms194-197_20270101/05-match/stress-185EM-normal.npz)
- [z8-ms194-197_20270101/05-match/stress-195WF-normal.npz](z8-ms194-197_20270101/05-match/stress-195WF-normal.npz)
- [z8-ms194-197_20270101/08-metrics/metrics.csv](z8-ms194-197_20270101/08-metrics/metrics.csv)
- [z8-ms194-197_20270101/08-metrics/protocol.json](z8-ms194-197_20270101/08-metrics/protocol.json)
- [z8-ms194-197_20270101/08-metrics/results.json](z8-ms194-197_20270101/08-metrics/results.json)
- [z8-ms199-202_20270101/05-match/fit.csv](z8-ms199-202_20270101/05-match/fit.csv)
- [z8-ms199-202_20270101/05-match/protocol.json](z8-ms199-202_20270101/05-match/protocol.json)
- [z8-ms199-202_20270101/05-match/results.json](z8-ms199-202_20270101/05-match/results.json)
- [z8-ms207-210_20270101/04-lean/main-210L-normal.npz](z8-ms207-210_20270101/04-lean/main-210L-normal.npz)
- [z8-ms207-210_20270101/04-lean/main-210S-normal.npz](z8-ms207-210_20270101/04-lean/main-210S-normal.npz)
- [z8-ms207-210_20270101/04-lean/protocol.json](z8-ms207-210_20270101/04-lean/protocol.json)
- [z8-ms207-210_20270101/04-lean/results.json](z8-ms207-210_20270101/04-lean/results.json)
- [z8-ms207-210_20270101/04-lean/stress-210L-normal.npz](z8-ms207-210_20270101/04-lean/stress-210L-normal.npz)
- [z8-ms207-210_20270101/04-lean/stress-210S-normal.npz](z8-ms207-210_20270101/04-lean/stress-210S-normal.npz)
- [z8-ms207-210_20270101/05-match/fit.csv](z8-ms207-210_20270101/05-match/fit.csv)
- [z8-ms207-210_20270101/05-match/main-210L-normal.npz](z8-ms207-210_20270101/05-match/main-210L-normal.npz)
- [z8-ms207-210_20270101/05-match/main-210S-normal.npz](z8-ms207-210_20270101/05-match/main-210S-normal.npz)
- [z8-ms207-210_20270101/05-match/main-D06-normal.npz](z8-ms207-210_20270101/05-match/main-D06-normal.npz)
- [z8-ms207-210_20270101/05-match/main-R010-normal.npz](z8-ms207-210_20270101/05-match/main-R010-normal.npz)
- [z8-ms207-210_20270101/05-match/protocol.json](z8-ms207-210_20270101/05-match/protocol.json)
- [z8-ms207-210_20270101/05-match/results.json](z8-ms207-210_20270101/05-match/results.json)
- [z8-ms207-210_20270101/05-match/stress-210L-normal.npz](z8-ms207-210_20270101/05-match/stress-210L-normal.npz)
- [z8-ms207-210_20270101/05-match/stress-210S-normal.npz](z8-ms207-210_20270101/05-match/stress-210S-normal.npz)
- [z8-ms207-210_20270101/05-match/stress-D06-normal.npz](z8-ms207-210_20270101/05-match/stress-D06-normal.npz)
- [z8-ms207-210_20270101/05-match/stress-R010-normal.npz](z8-ms207-210_20270101/05-match/stress-R010-normal.npz)
- [z8-ms207-210_20270101/08-metrics/metrics.csv](z8-ms207-210_20270101/08-metrics/metrics.csv)
- [z8-ms207-210_20270101/08-metrics/protocol.json](z8-ms207-210_20270101/08-metrics/protocol.json)
- [z8-ms207-210_20270101/08-metrics/results.json](z8-ms207-210_20270101/08-metrics/results.json)
- [z8-ms211-214_20270101/02-queue/main-212O-normal.npz](z8-ms211-214_20270101/02-queue/main-212O-normal.npz)
- [z8-ms211-214_20270101/02-queue/protocol.json](z8-ms211-214_20270101/02-queue/protocol.json)
- [z8-ms211-214_20270101/02-queue/results.json](z8-ms211-214_20270101/02-queue/results.json)
- [z8-ms211-214_20270101/02-queue/stress-212O-normal.npz](z8-ms211-214_20270101/02-queue/stress-212O-normal.npz)
- [z8-ms211-214_20270101/05-match/fit.csv](z8-ms211-214_20270101/05-match/fit.csv)
- [z8-ms211-214_20270101/05-match/main-185EM-normal.npz](z8-ms211-214_20270101/05-match/main-185EM-normal.npz)
- [z8-ms211-214_20270101/05-match/main-212O-normal.npz](z8-ms211-214_20270101/05-match/main-212O-normal.npz)
- [z8-ms211-214_20270101/05-match/protocol.json](z8-ms211-214_20270101/05-match/protocol.json)
- [z8-ms211-214_20270101/05-match/results.json](z8-ms211-214_20270101/05-match/results.json)
- [z8-ms211-214_20270101/05-match/stress-185EM-normal.npz](z8-ms211-214_20270101/05-match/stress-185EM-normal.npz)
- [z8-ms211-214_20270101/05-match/stress-212O-normal.npz](z8-ms211-214_20270101/05-match/stress-212O-normal.npz)
- [z8-ms215-200_20270101/02-robust/metrics.csv](z8-ms215-200_20270101/02-robust/metrics.csv)
- [z8-ms215-200_20270101/02-robust/protocol.json](z8-ms215-200_20270101/02-robust/protocol.json)
- [z8-ms215-200_20270101/02-robust/results.json](z8-ms215-200_20270101/02-robust/results.json)
- [z8-ms215-200_20270101/03-history/inventory.csv](z8-ms215-200_20270101/03-history/inventory.csv)
- [z8-ms215-200_20270101/03-history/protocol.json](z8-ms215-200_20270101/03-history/protocol.json)
- [z8-ms215-200_20270101/03-history/results.json](z8-ms215-200_20270101/03-history/results.json)
- [z8-ms215-200_20270101/06-walk/main-195WF-raw.npz](z8-ms215-200_20270101/06-walk/main-195WF-raw.npz)
- [z8-ms215-200_20270101/06-walk/main-195WF-risk.npz](z8-ms215-200_20270101/06-walk/main-195WF-risk.npz)
- [z8-ms215-200_20270101/06-walk/metrics.csv](z8-ms215-200_20270101/06-walk/metrics.csv)
- [z8-ms215-200_20270101/06-walk/protocol.json](z8-ms215-200_20270101/06-walk/protocol.json)
- [z8-ms215-200_20270101/06-walk/results.json](z8-ms215-200_20270101/06-walk/results.json)
- [z8-ms215-200_20270101/06-walk/stress-195WF-raw.npz](z8-ms215-200_20270101/06-walk/stress-195WF-raw.npz)
- [z8-ms215-200_20270101/06-walk/stress-195WF-risk.npz](z8-ms215-200_20270101/06-walk/stress-195WF-risk.npz)
- [z8-ms215-200_20270101/09-finalpool/catalog.csv](z8-ms215-200_20270101/09-finalpool/catalog.csv)
- [z8-ms215-200_20270101/09-finalpool/protocol.json](z8-ms215-200_20270101/09-finalpool/protocol.json)
- [z8-ms215-200_20270101/09-finalpool/results.json](z8-ms215-200_20270101/09-finalpool/results.json)
- [manifest.json](manifest.json)
