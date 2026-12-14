# R143–144 · TAKER-FLOW 1.0 · 主动成交与承价

本机 data_center 的标准化表没有买方主动成交字段，但原始现货 K 线保留该值。[交易所列定义](https://github.com/binance/binance-public-data/blob/master/README.md)为 quote asset volume 和 taker buy quote asset volume。按 raw_ref 读取对应原件与哈希，再按 open_time 唯一匹配，核对 close、close_time、quote_volume 及币种，单日无效不跨越。R143 查成交笔数、覆盖、买卖侧支持、主动方向与同一日价格变化的关联。参考[订单事件价格影响](https://arxiv.org/abs/1011.6402)，但主动成交金额不等于限价簿订单流失衡，也不能识别交易者身份。

R144 单个固定输入为最近一个完整 UTC 日的 (2×主动买入报价金额/总报价金额−1)。BTC、ETH 风险用各自输入，七日 BTC/ETH 比值方向用 BTC 减 ETH 输入。为排除共同价格信息，强基线 C 为 R01 的 B 加同一输入日资产单日对数收益和 log(报价金额/此前 28 日中位数)，相对方向两者取币间差。S 为 Down 加相同两项。两个扩展模型只加主动方向。另比原 U、T、TD、TDV、Down、EWMA、B、B 加五日均方根。统一使用原点前一完整 UTC 日（与原点当日标签锚相差 1 日），原点价格基线按当时完整日可用。end < 2024，500 成熟行扩窗。三项同族，C 与 S 均须改善 ≥1%、过半年正、任意删年和去最强两个不重叠 28 原点段后仍正，C 扩展胜其余原模型，方向需胜 0.5。至少三年、100 分离、30 个分离阳性。
