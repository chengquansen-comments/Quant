# 美国宏观周期观察 · 2026 年 12 月 15 日美东截点

**实际增长和国内产出价格都在加速，银行贷款需求却在走弱。** 增长和价格观察截至三季度，贷款调查主要覆盖三季度，政策动作更新至十二月。三条时间线必须分别标记。季度资料无法判定十二月加息的实际传导效果。

|观察量|此前|最新可见|证据|
|---|---:|---:|---|
|实际 GDP 半年折年增长|1.34%|2.79%|[逐版计算](r414/quarterly.csv)|
|产出价格半年折年涨幅|3.30%|4.17%|[版本与口径](r414/state.md)|
|大中型企业贷款需求净增强比例|+16.1%|−11.7%|[7 月调查](r411/clocks.csv) · [10 月调查](r411/latest.json)|
|同口径净收紧比例|0%|+1.7%|[原始调查](https://www.federalreserve.gov/data/sloos/sloos-202610.htm)|
|联邦基金目标区间|3.75%–4.00%|4.00%–4.25%|[12 月决议](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm)|

## 怎样判断拐点

用 [费城联储实际产出](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/routput) 和 [价格指数](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/p) 同版计算两段半年速度。2026 年二季度在旧版中为增长减速，新版已改为增长加速。[分解](r417/state.md)将这个修订和移入新季度分开。241 个历史季度中 [99 次分类被重写](r415/state.md)。当时判为双加速的 45 个季度里，只有 [10 次下一期延续](r416/state.md)。不能据此断言衰退或给出交易方向。

## 信用与政策

[贷款条件与利率](r411/state.md)可以背离。把企业贷款调查的季度标记提前到被调查期，会错误地提前使用数据。保留调查发布时点做预测，另用覆盖期对照描述。按 [GDP 首报](r412/state.md)做逐季检验，贷款标准未改善[两个基线](r413/state.md)。保留负结果，不将净收紧比例当作独立信贷供给冲击。

[信用与政策方案](design411.md) · [逐季预测](r413/predictions.csv) · [稳健性](r413/comparison.csv) · [增长与价格方案](design414.md) · [数据版本](r414/inputs.json) · [政策及贷款输入](r411/inputs.json) · [信用代码](macro413.py) · [阶段代码](cycle416.py) · [独立代码自审](audit417.py) · [全部证据](INDEX.md)
