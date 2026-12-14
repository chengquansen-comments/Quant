# R95–96 · VENUE-GAP 1.0 · 计价货币与跨平台价格

受 [Makarov 与 Schoar 的跨平台研究](https://mitsloan.mit.edu/cfi/trading-and-arbitrage-cryptocurrency-markets)启发。只研究市场分割压力，异步收盘不能代表同时成交或扣成本套利。公开 Bitstamp BTC/USD、ETH/USD、USDT/USD 日线分段下载，核对 UTC 时间、重叠一致、缺口、正成交，2026 年 10 月 21 日封顶；与对应 Binance 现货 USDT 日线匹配。按各自 1d 最后价。固定单币分割指标为 |log(Binance USDT 价 × Bitstamp USDT/USD 价 ÷ Bitstamp USD 价)|，控制为 |log(USDT/USD)|。单位均无量纲。相对方向以 ETH 有符号分割减 BTC 有符号分割，控制为交易所 BTC/ETH 对数比的当日变化。输入整体退一个完整 UTC 日；仅在三种美元报价都有真实成交时使用，不以前值填补。不接受下一段覆盖前段差异。

R95 计可用性、极值和横向差异，不能由汇总指标反推单一平台原因。R96 三个预测任务与 R91–92 相同，end < 2026。固定 R21、24 全套训练、删年、28 日和分离条件，方向胜 0.5，另删去特征绝对值最大的两个不重叠自然月（按输入绝对值月内均值，评分月）后仍须胜 B。训练不重估，按未知结果不择方向、日期、平台或限价。
