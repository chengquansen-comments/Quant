# Bit浪浪｜Binance 官方历史数据可用性日报

已收盘UTC历史日期：2026-10-10
状态：**PASS_ARCHIVE_HISTORY_ONLY**

| 币种 | 数据 | ZIP校验+完整K线 | 根K数 | 失败类别 | 错误 |
|---|---|---|---:|---|---|
| BTCUSDT | spot | PASS | 1 | - | - |
| BTCUSDT | usdm | PASS | 288 | - | - |
| BTCUSDT | mark | PASS | 288 | - | - |
| ETHUSDT | spot | PASS | 1 | - | - |
| ETHUSDT | usdm | PASS | 288 | - | - |
| ETHUSDT | mark | PASS | 288 | - | - |

已校验的历史K线导出为 CSV.GZ，附每个导出文件的 SHA-256；仅供离线研究，禁止用于补录模拟交易。

**限定范围：历史档案；不含当前5分钟K线、实时报价、实时Mark或最新Funding。**
BTC/ETH文件通过也不代表全市场历史选币池完整。原 P2/P8 交易账户保持熔断，不允许用档案模拟当时未曾发生的实时下单。

每个ZIP必须通过其官方CHECKSUM和完整UTC间隔校验；缺失数据不补零、不插值、不使用别的交易所价格。
