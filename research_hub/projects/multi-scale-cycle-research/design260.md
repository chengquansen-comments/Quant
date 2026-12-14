# R260–262 · DEALER-AWARD 1.0 · 财政供给与中介吸收

[美联储有关财政发行和交易商资产负债表的研究](https://www.federalreserve.gov/econres/notes/feds-notes/treasury-issuance-and-dealer-balance-sheets-20261030.html)提示区分拍卖获配、发行交割和中介最终持仓。[美国财政部拍卖档案](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data)中 primary_dealer_accepted / comp_accepted 为一级交易商在竞争获配中的比例，不是信用利差、政策冲击或实际库存。可能反映客户需求和利率预期。

R260 取 2010-01-01 至 2026-10-21 拍卖的名义固定利率 Note 与 Bond，剔除通胀和浮息，按原始期限 2、3、5、7、10、20、30 年。逐项查拍卖日期、发行日、record_date、三类竞争获配相加、覆盖、重复键与拍卖截止时刻。公开 API 目前的历史快照无逐份发布版本，仅作历史代理。为避免把发行日资料预用，在拍卖、发行、record_date 三者最晚日期后的第三个 SOXX 交易会话收盘生效，不能早用。

R261 每次相对同原始期限此前 12 次已可知结果的中位数去中心。同期招投标倍数取对数后同法处理。多次同日生效用竞争获配金额加权，记录共同效应日、方向支持、同日实际拍卖数、年度变化。控制 2 年期与 10 年期国债利率的 21 交易日变化，沿 R186 归档，均滞后两个完整美股会话。各标签只在实际可评分的新增信息日打分。先查可分离事件量、归因和缺失，再定可行的预测检验。不把交易商获配解读为货币政策或者银行信用收缩。
