# R1311 · 银行股和贷款两种观察时间

[设计](../design1311.md) · [时钟](clocks.csv) · [方向支持](distribution.csv)。fast 读当月收盘，aligned 读贷款已知末月收盘，slow 对价格留出 93 日，both 还将贷款和其他宏观指标一同回退至价格经济月。使用 [French 市值加权行业档](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_49_ind_port.html)和市场档，回顾组合无法证明当时已有同一版本。末月对齐时，贷款三个月下降有 96 个观察，仅 11 段。
