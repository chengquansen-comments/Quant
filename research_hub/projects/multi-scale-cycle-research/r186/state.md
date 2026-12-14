# R186 · 评级收益率快照

Moody’s 经 FRED 的 [Baa](https://fred.stlouisfed.org/series/DBAA)、[Aaa](https://fred.stlouisfed.org/series/DAAA) 为长期公司债收益率，不等同于同期限固定评级组合 OAS。ALFRED 第一次全历史查询超时，缩小为各年 1 至 4 月后，2018、2020、2024、2025 年 4 月末版本两条序列各有 326 条匹配观察，和下载版本值相同。2008-04-30 的 Aaa 接口返回 2026 版表头、Baa 未返回，均拒绝。DGS2 旧档 2,507 个首版重合值一致。不能由少数日期证明完整首版可用。

评级差与两年期变动的 63 期相关，早窗 −0.311，后窗 −0.064。宏观研究必须分开排序和时点。原始数值不上传，ALFRED 快照用 ALFRED 的 alfredgraph.csv 的 id、vintage_date、cosd、coed 参数获取，保存在 .local/系列名YYYY-04-30.csv，按 snapshots.csv 核对。
