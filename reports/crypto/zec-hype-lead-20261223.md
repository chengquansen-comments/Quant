# ZEC、HYPE 先涨能否交易 BTC、ETH、SOL 的补涨

北京时间 2026-12-23 06:00 · ZHlead@0.1.0 · ZHfollow@0.1.0

**今天的强弱顺序成立，没有验证出稳定的 35 分钟补涨交易。** 03:53 五币同一分钟上涨，04:25 再次共同加速。03:55 到 04:25 期间，ZEC 和 HYPE 分别上涨 6.96% 和 1.04%，三币等权反而下跌 0.087%。接下来的 5 分钟，三币上涨 2.06%。分钟线不能判定同一分钟内的秒级先后。

![五币走势](../../data/local/lead_zh_20261223/study/morning.svg)

以币安 USDT 永续计，2026-10-24 至 12-22 共 60 个自然日，今天只作案例。放宽至 ZEC 五分钟涨 1%、HYPE 涨 0.5% 且双双跑赢三币均值，共 95 次，分布在 39 天。信号完成再等一分钟，三币等名义持有 35 分钟，平均毛变动 −0.088%，上涨比例 43.2%。单边 10 基点并计资金费后为 −0.288%。88 次可配对事件相对控制组均值低 0.064 个百分点，按日期重采样的 95% 区间为 −0.315 至 +0.203 个百分点。

追加的突破确认也没有覆盖成本。滚动五分钟达到 ZEC 5% 和 HYPE 1% 的历史信号仅两例，不能从中推断极端行情的稳定表现。更长的 35 分钟双币强势组有 17 次，去掉最佳日后净均值从 +0.147% 降至 −0.014%，仅供观察。没有启用交易、提醒或调整 Z3。

## 报告与数据

- [完整研究](../../data/local/lead_zh_20261223/study/report.md) · [可拖动时间的离线 HTML](../../data/local/lead_zh_20261223/study/viewer.html) · [分时图](../../data/local/lead_zh_20261223/study/morning.svg) · [当日分钟记录](../../data/local/lead_zh_20261223/study/case.json)
- [主检验协议](../../data/local/lead_zh_20261223/study/protocol.json) · [统计结果](../../data/local/lead_zh_20261223/study/results.json) · [事件 CSV](../../data/local/lead_zh_20261223/study/events.csv) · [事件和控制组](../../data/local/lead_zh_20261223/study/events.json)
- [追加协议](../../data/local/lead_zh_20261223/study/follow_protocol.json) · [追加检验](../../data/local/lead_zh_20261223/study/follow_results.json) · [确认明细](../../data/local/lead_zh_20261223/study/follow_events.json) · [校验记录](../../data/local/lead_zh_20261223/study/binding.json)

CSV 的事件时间为信号已经完成的北京时间。涨跌和费用按小数记录。不同事件定义之间允许重复，不能汇总成一条投资净值曲线。reverse 对应反向观察两币，CSV 不报告该组费用。

## 复核入口

[行情请求](../../tools/market/lead_zh_fetch.py) · [历史归档补齐](../../tools/market/lead_zh_archive.py) · [资金费](../../tools/market/lead_zh_aux.py) · [主检验](../../tools/market/lead_zh_study.py) · [追加检验](../../tools/market/lead_zh_follow.py) · [离线验证和报告](../../tools/market/lead_zh_report.py)

从本提交根目录运行 `python -B tools/market/lead_zh_report.py --verify`，用标准库验证报告、事件收益、匹配差值、两档费用与文件摘要。完整重放另需 Quant 研究依赖及历史行情。原数据由 [币安合约 K 线](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Kline-Candlestick-Data)、[币安历史归档](https://data.binance.vision/?prefix=data/futures/um/daily/klines/)和[资金费率](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History)提供。研究使用 UTC+8 日界，原始缓存摘要在协议内，未重发整套交易所原始数据。历史归档补齐与接口直接请求的编码可能不同，复验时按时间与数值逐行核对。
