# R356–358 · DIFFICULTY-EPOCH 1.0 · 矿工调整的事件单位

[挖矿市场结构研究](https://www.nber.org/papers/w24242)提示区分价格反馈和矿工供给成本。按 [比特币开发文档](https://developer.bitcoin.org/devguide/block_chain.html) 的 2,016 区块周期，用 [Coin Metrics 公开档](https://github.com/coinmetrics/data) BTC 的日区块数累计定位调整日候选。确认起始日、空缺、块高锚点、日界，区块日计数不代表真实发生或接收的精确秒钟。用 [Blockchain.com 难度日表](https://www.blockchain.com/explorer/charts/difficulty) 独立核对。不能从日均难度跳变直接倒推出每个调整时刻，也不能从难度反推实际算力或矿工出售。

R356 固定原件 SHA。全日历必须连续。累计跨 2,016 整倍数的日期，检查调整日前两天以及后两天的日均值，在两侧分别相对差小于 1e-8 才作为两个稳定水平，取后一天和前一天的对数差。列出缺档、相邻一天变动与两侧不稳的记录，不插值。核对公开减半高度对应 UTC 日期，保留不一致。研究阶段仅用 BTC 价格起始之后的事件。

R357 观察钟取候选日加 7 个 UTC 自然日的日末。还要求 Coin Metrics 档案所含截至该候选日的 AssetEODCompletionTime 已过去，不把档案中缺失或过晚的戳事先使用。实际发布时钟和后续重算未知，只允许滞后代理。前 21 天 BTC 价格趋势与波动、同次调整距上次候选日的日历长度作机制对照。逐年、正负侧、分离窗口与尾部覆盖。先审计是否能可靠提取变更事件，再决定 R358 预测检验。BTC 与 ETH 下一周收盘路径、BTC/ETH 方向仍按 R01 和 R92，不能重开单一价格模型或稀疏阈值择时。
