# R148 · 流量时点审计

Farside 官网直接下载受限，经公开表按日期逐行抽取。复现时将 [BTC](https://farside.co.uk/bitcoin-etf-flow-all-data/) 与 [ETH](https://farside.co.uk/ethereum-etf-flow-all-data/) 逐行形成 .local/BTC148.csv 与 .local/ETH148.csv，字段为 day（如 11 Jan 2024）、items（非短横线分项数）、sum（分项合计）、total（原表合计）。括号表示流出，单位百万美元。按日键排序、截止 2026-10-21 后以哈希锁定。原始数据不上传。

BTC 713 行中 16 行非美股会话，余下 697 行均通过，ETH 575 行中非会话 10，565 行通过。两完整会话缓冲与成交历史要求后，首个可用日分别为 2024-02-21、2024-08-29。缺逐次首发记录，不声明当时可见。
