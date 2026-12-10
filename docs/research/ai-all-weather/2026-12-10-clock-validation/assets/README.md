# P1 ETF、指数血缘与持仓可比性

本轮收益样本是 30 只不同代码的美国上市 ETF，SPY、QQQ 和 SOXX 可直接用作真实行情参照。指数名称和转轨用于解释基金暴露，ETF 含分配日线限定在本身的可验证上市历史，半导体基金 SMH 从当前基金沿革起算。

| 机制 | 本轮审计的资产 |
| --- | --- |
| AI 生产 | SOXX、SMH、GRID、XLU、VPU、XLI、DTCR |
| AI 应用 | IGV、SKYY、CLOU、QQQ |
| AI 价值 | ROBO、BOTZ、XLV、IHI、SPY |
| AI 治理 | CIBR、HACK、BUG |
| 非 AI 存量经济 | XLP、XLU、XLV、VTV、USMV |
| 金融对冲 | IEF、TLT、GLD、DBC、DBMF、KMLM、SGOV、BIL |

XLU 与 XLV 分别能描述多个机制，资产资金与日日收益仍以代码唯一登记。P3 机制级诊断采用冻结代表袖套，芯片与网络安全的同类 ETF 主要用于替代对照。指数方法覆盖见 [资产血缘及可用性](universe.csv)。

## 审计中的重要边界

- 证券持仓重叠按同标识可比净资产权重的较小值之和计算，附两边快照日期与匹配净资产比例。不同快照日期会带来误差。部分快照晚于回报截止日，仅用于此处的基金口径与重叠审计。完整可比项不足的资金池保留缺口。 [重叠矩阵](holdings-overlap.csv)
- DBC、DBMF、KMLM 的主要敞口来自期货、管理期货或抵押品，普通证券持仓交集缺乏可比性。VTV 的完整位置快照未取到，基金基准与 2013 年迁移已用发行人资料核验。 [Vanguard 说明](https://fund-docs.vanguard.com/F0966.pdf)
- USMV 是一组受流动性、行业等约束的低波动股票。XLI 与 XLP 分别覆盖符合行业资格的工业和必需消费公司，上市实际收益同时受到行业组成变化影响。 [iShares USMV 招募概要](https://www.ishares.com/us/literature/summary-prospectus/sp-ishares-edge-msci-min-vol-usa-etf-7-31.pdf) · [State Street 行业 ETF](https://www.ssga.com/us/en/individual/capabilities/equities/sector-investing/sector-and-industry-etfs)
- 回报沿用公开市场含分配复权日线。历史流动性列给出截至观察窗最近 21 个交易日的复权价格乘成交量中位数，作为量级代理。交易费敏感性使用单边 10／30 bp，成交价差和持仓穿透有各自的数据边界。 [逐 ETF 覆盖](universe.csv) · [行情来源与上市截点](price-lineage.json)

资产对独立 AI 环境的敏感度以回报矩阵和事件资格为准。基金行业标签只用于经济曝险假说。 [理论映射差异](../evidence/mapping-difference.csv) · [真实 ETF 局部事件收益](../evidence/event-metrics.csv)
