# R214 · 卖空标记与设施核对

直接访问三个日文件返回 403。改用 FINRA 公共数据 API。初次多标的查询未筛选出对应标的，经检查拒绝，逐个用 compareFilters 查询并逐行核对标识。四个 ETF 各有 216 个交易日，每天 NCTRF、NQTRF、NYTRF 三个报告设施，无重复或数量约束冲突。直接按 shortParQuantity 合计，shortExemptParQuantity 不重复加。API 滚动窗口有限，复现需要保留本地快照。
