# 五日急跌保护 · 12 月 30 日收盘模拟

**单档账户收盘权益 99,322.58 美元，12 月 30 日亏 344.53 美元，建仓以来净亏 677.42 美元。** 2026 年 12 月 1 日至 30 日共 21 个美股交易日，按纽约常规时段收盘估值。单边 10bp，初始 100,000 美元，整股、分配税前、无期末清仓，12 月 31 日未纳入。模拟账本与真实账户分离。

## 同窗对比

|账户与版本|30 日损益（美元）|收盘权益（美元）|累计净收益|收盘最大回撤|
|---|---:|---:|---:|---:|
|单档 SH5-S01@1.0.0|−344.53|99,322.58|−0.6774%|1.7924%|
|双档 PR10-06@1.0.0|−345.40|99,370.75|−0.6292%|1.6574%|
|未加急跌保护 GT15-02-any@1.0.0|−363.91|99,269.38|−0.7306%|2.0610%|
|ROOM，原 GT15-02-any-PAPER@1.0.0 对照|−480.19|99,005.04|−0.9950%|2.4252%|
|SPY，原 GT15-02-any-PAPER@1.0.0 对照|−899.10|99,418.29|−0.5817%|6.8055%|

单档比双档当天少亏 0.87 美元，恰为少持 3 股 DBC 的差额。月内仍落后双档 48.17 美元，优于母本 53.20 美元、ROOM 317.54 美元。相对 SPY 落后 95.71 美元，最大回撤浅 5.01 个百分点。五户最大收盘回撤均从 12 月 3 日高点至 15 日低点。该短窗口不足以确认长期优劣。

## 单档归因

|基金|股数|29 日收盘|30 日收盘|当日损益（美元）|累计净损益（美元）|
|---|---:|---:|---:|---:|---:|
|[SPY](https://stockanalysis.com/etf/spy/history/)|15|736.27|729.61|−99.90|−32.62|
|[QQQ](https://stockanalysis.com/etf/qqq/history/)|16|674.72|669.63|−81.44|+184.28|
|[TLT](https://stockanalysis.com/etf/tlt/history/)|53|79.45|79.17|−14.84|−55.68|
|[IEF](https://stockanalysis.com/etf/ief/history/)|92|90.51|90.54|+2.76|−15.49|
|[GLD](https://stockanalysis.com/etf/gld/history/)|13|324.24|322.23|−26.13|−181.18|
|[DBC](https://stockanalysis.com/etf/dbc/history/)|466|27.80|27.51|−135.14|−666.48|
|[BIL](https://stockanalysis.com/etf/bil/history/)|508|91.35|91.37|+10.16|+89.74|

股票两腿和商品当日合计亏 316.48 美元。月内 DBC 价差损失 1,055.37 美元，分配 402.7638 美元，费用 13.87503 美元，净亏 666.48123 美元。其他六只基金合计净亏 10.93775 美元。累计腿损益已包含交易费和分配，展示数四舍五入。

12 月 29 日独立影子账户五日净收益 −0.4006%，未触发急跌，商品均线连续处于半仓保护。30 日没有全组调仓或商品切换。七只 ETF 的 29 日和 30 日未复权收盘价均经 Stock Analysis 与 Yahoo Finance 对照，30 日无新增拆分、分配或到期应收。当日未收交易费，全期单档费用 122.05881 美元。证券市值 97,608.53 美元、现金 1,660.10371 美元、股票分配应收 53.94731 美元，合计 99,322.58102 美元。估值不计未发生的卖出费用。

## 复算证据

- [前一日冻结研究](https://github.com/chengquansen-comments/Quant/blob/493be6e0b47c462bbdb3c43eaa7cfb897a4e9ceb/reports/research/all-weather-return-risk-allocation/codex-loops/room-shock5-dec/README.md) · [既有成交](../room-shock5-dec/result/trades.csv) · [信号](../room-shock5-dec/result/signals.csv) · [原课程对照](../room-goal15-dec/result/holdings.csv)
- [版本和口径](protocol.json) · [收盘和分配信息来源](closes.csv) · [价格复核与公司行动回执](actions.json) · [分配日历](../room-goal15-dec/data/distributions.json)
- [五户总表](result/summary.csv) · [逐日账户](result/daily.csv) · [逐腿金额、权重和归因](result/legs.csv) · [程序](replay.py) · [SHA256 清单](manifest.sha256.json)

在固定提交中保留同级 room-shock5-dec、room-goal15-dec，进入本目录执行 `python -B replay.py --out replay`。仅需 Python 3.12 标准库。按既有成交、原始价格与除息日前库存独立重建五户，逐日对齐此前 100 个余额、现金和应收。30 日用每腿价差与完整持仓净值双算，核对 105 个账户日、35 条持仓归因。无新增规则或交易授权。
