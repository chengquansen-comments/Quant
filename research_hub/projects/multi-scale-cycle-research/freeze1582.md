# ECB-SPF-DIRECT 1.1 · 第三季汇率远端核验

第三季复杂模型出现明显样本内历史增量但未胜不变基准，直接调查对不变基准有小幅平方误差改善。冻结第三季季均、季末，另保留 252 日定盘错配诊断，不把它升级为问卷正式目标。仅限已见历史。独立程序只用 R1522 来源摘要及 .local/spf1522/SPF_microdata_by_variable.zip 中 0_Round_dates.csv 的 publication_date 和 end_date、6_Assumptions.csv 的 ASSU_USDEUR，Q_QUARTER_3_AHEAD（2002Q1 起 AGG 与数字 id 的 value 中位数）。R1215 原始 ECB 欧元历史参考价 ZIP 的 USD，路径见 get1215.py，sha256 见 r1215/inputs.json。勿读取主程序或已有结果。只发布汇总和滚动路径。

主口径固定公布日期后严格第一笔 EURUSD 参考价为 origin，当天信息至该报价，交卷日及之前最后一笔参考价为旧水平。目标 avg 为问卷 target_period 内全部 USD 名义定盘价算术均值，end 为最后报价，两种 end 日期都记目标季最后日历日，季末再过七日成熟。fixed 为 origin 后第 252 报价日（origin 不计入），结束再过三天成熟。成熟日严格早于 2026-12-16。各自只用同口径、成熟日严格早于本次 origin 的历史同目标跨度数据，至少 24 个已成熟训练值。truth、agg、median、recent 均为相对 origin 的 100×自然对数比，recent 是包括原点的 21 个名义水平算术均值，hold 是零。

S 用到原点的 21 个日变动之和以及日变动均方根的自然对数，日变动=100×自然对数比；C 再加入 5、63 个日变动的同类特征，从交卷当日或以前的最后定盘至原点的累计变化、从交卷至调查公布日之间的自然日天数。Sx、Cx 对各自基准加入 agg 一列。按各期已成熟训练特征总体标准差标准化岭 4，截距不罚。r1582/independent.csv 列 period,measure,origin,end,n_train,truth,agg,median,recent,hold,S,C,Sx,Cx，日期 ISO。

检验 agg 对 hold、median、recent，median 对 hold，Sx 对 S、hold，Cx 对 C、hold。按 end 的日历年聚类，比较平方误差（对手减候选）。循环块长度 1、2，按年度顺序聚合误差差额和与行数。每对每块重置 numpy default_rng(20261216) 生成 99999 行 ceil(年数/块长) 列起点，范围 [0,年数)，扩张为连续循环年截至原年数。重抽差额总和除以抽中行数。p=(1+重抽均值至少原均值两倍的次数)/100000。r1582/independent_tests.csv 列 measure,model,ref,block,n,p。三种期限下的两种季度目标加六固定日数，共 12×8 对×2 块长×4 种时钟=768 倍校正。保留原有稳定性条件、基准和支持门槛。未满 20 段独立区间仍 BLOCKED。
