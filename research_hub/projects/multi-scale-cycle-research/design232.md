# R232 · SIZE-COUNT 1.0 · 先查信息与覆盖

[BIS 研究](https://www.bis.org/publications/bulletin-69-crypto-shocks-and-retail-losses)记录冲击后不同规模参与者行为分歧。这里检验另一个问题。同一群体中，按仓位和按人数汇总的多空倾斜是否分离。仅使用 [Binance USDⓈ-M 公开归档](https://data.binance.vision/?prefix=data/futures/um/daily/metrics/)，沿用 R39 全部 252 个周三 23:55 UTC 及周五日末的两日缓冲。BTC 沿用原件，ETH 同日期同规则。无历史接收凭据，只能研究延迟代理。不得从账户分类推断身份或场外持仓，也不将联动解释成散户和机构的净交易。

只用同一时刻三列的自然对数。p 为 sum_toptrader_long_short_ratio，a 为 count_toptrader_long_short_ratio，g 为 count_long_short_ratio。主变量 w=p−a，控制 a−g 及 g，关注 BTC 减 ETH 的 w 差。保留非正、空值、重复、错位和异常停更记录，不填补。检查两侧分年分布及变化，先检查七日后相对方向两侧支持，再冻结预测规则。单币现货 UTC 研究，不作 Z2 信号。
