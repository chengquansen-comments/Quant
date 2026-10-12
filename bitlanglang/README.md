# Bit浪浪行情采集
独立于Quant既有策略的只读采集器。每天00:00 UTC（北京时间08:00）运行，也可手动 workflow_dispatch。
来源：Binance Spot USDT涨幅前十及BTC/ETH，故障时切换OKX Spot USDT。
每币保存至少90根已收盘日K及50根已收盘5分钟K，全部保存原始OHLCV和时间戳。
结果位于Actions运行附件 bitlanglang-market-evidence/evidence.json。
失败时输出 SOURCE_UNAVAILABLE，不得视为成功行情或交易信号。
此版本仅解决数据采集，不提供策略买卖建议，也未建立ChatGPT附件自动传输。
