# 宏观数据来源

第一阶段只采用四项已冻结的官方日频序列。名义和实际利率的单位是百分比，变化乘以 100 转换成基点。盈亏平衡通胀率含风险与流动性成分。美元为联储广义名义指数的原定义及基期，没有与 DXY 或旧商品贸易指数拼接。

- [FRED 实际国债收益率 DFII10](https://fred.stlouisfed.org/series/DFII10) · [名义国债收益率 DGS10](https://fred.stlouisfed.org/series/DGS10)
- [FRED 10 年盈亏平衡通胀率 T10YIE](https://fred.stlouisfed.org/series/T10YIE)
- [FRED 联储广义美元指数 DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS) · [联储对美元指数修订和历史重构的说明](https://www.federalreserve.gov/econres/notes/feds-notes/revisions-to-the-federal-reserve-dollar-indexes-20190115.html)
- [FRED/ALFRED 历史版本与首发查询文档](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)

查询通过 QuantSaaS 既有只读 FRED/ALFRED 数据规范，保存脱敏回执和 SHA256。真实发布时间仅具日历日精度，使用严格晚于该日的首个 XNYS 常规收盘作为保守共同可见时点。影响 2008 等早期事件的现行官方历史快照明确单列为解释背景。每批回执、可见起止和缺失均可追溯。 [数据登记](macro_data_registry.csv) · [首发回执](first_print_receipts.csv.gz) · [逐日可见性](macro_visibility_audit.csv)
