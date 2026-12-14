# R236–237 · OPTION-SHARE 1.0 · 半导体 ETF 的相对期权活动

[Pan 与 Poteshman](https://www.nber.org/papers/w10925)用买入开仓方向。OCC [示例接口](https://www.theocc.com/specialpages/batch-processing-changes)查询 SMH 2025-01-03 日档与月档返回 403，[Cboe 的公开下载](https://www.cboe.com/us/options/market_statistics/historical_data/) SMH 试读只有合约总量。该方向不可识别。另据 [Johnson 与 So](https://www.sciencedirect.com/science/article/abs/pii/S0304405X12000797) 尝试期权相对现货成交量。原研究的股票横截面和本项 ETF 时间序列、成交覆盖不同，不假定原结论成立。

R236 使用 R229 同一档案含未拆股日成交股数的 SOXX 与 QQQ，限 2016-10-13 至 2026-10-14。Cboe、BATS、C2、EDGX 按 underlying 单标的合并每日交易合约张数，缺全部场所或任一标的当天总数无效不填补。检查场所数、原件 SHA、交易会话一致性和拆股。逐日计算五会话合约总量除以同期成交股数之和取对数，减此前 60 会话同量对数，另保留现货日均股数同期相对变化。整个 65 日输入跨 SOXX 拆股时排除，不用将来公告或现有倍数回算历史。按两个完整交易会话缓冲，用 t−2 截止的量预报 t 收盘后路径。无历史上传凭据，限代理。先查年度两侧阳性数与分离支持、场所漂移。只用连续值。

R237 以 R06 的 5% 借券、3.6bp 回补、五会话真实 SOXS 高点 15% 原标签作目标。沿用 screen.fit，S=Down、C=B 均用 SOXS 倒数，另各加上述两个 ETF 的现货变化和 QQQ 期权相对现货变化，检验再加 SOXX 期权相对现货变化。另比原 S、C、U、T。日频逐季扩窗，季初前至少 500 个严格成熟训练样本，发现期标签截至 2022 年底。两个主要对手 Brier 均改善 ≥1%，复杂扩展胜所有原对手，至少三年、过半年正、留一年剔除及删除最强两个 28 原点块仍正。至少 100 个分离窗口、30 个分离阳性。若支持薄弱但改善可信也须及时冻结另核。不得将任何数量认作买卖符号或可执行交易。
