# ECB-ENERGY-RANK 1.1 · 两年增长误差的正秩相关

观察到两年期实际增长预测误差与欧元原油假设变化秩相关较强，而使用它调整预测的滚动误差没有改善。固定此次共变检验，只核对已见历史，绝不将相关性直接视作实时预测。独立程序可读 R1522 的摘要、.local/spf1522/SPF_microdata_by_variable.zip 中 0_Round_dates.csv、6_Assumptions.csv、3_RGDP.csv 与 R1517/calendar.csv（实际为 r1517/calendar.csv）中的 decision 列，不读主代码或其余结果文件。日期采用 publication_date。起点为当时已有首个银行信贷调查日期的调查（含同日，严格前一日作另一个时钟）。数据目标为 RGDP、Point、AGG、Q_YEAR_2_AHEAD 的 target_period；实际参考值为后来调查同一 target_period 的 ECB Q_REFERENCE，成熟日为该次调查公布日。误差为参考值减预测。每个原点计算历史上同一时钟的误差中严格早于本次 origin 成熟的条数，满 24 条进入核查。截止 2026-12-16 之前。

油价取 ASSU_OILUSD，汇率取 ASSU_USDEUR，Q_QUARTER_0_AHEAD、Q_QUARTER_3_AHEAD。每轮数字 ID 必须四个都非缺，用个人的 100×ln(第三季油价/当季油价) 减去个人的 100×ln(第三季汇率/当季汇率)，再求人的均值 paired。另用两项 AGG 的比率之差作 aggregate。r1590/independent.csv 输出 clock,period,origin,mature,target,year,n_train,error,paired,aggregate。clock 为 public、prior，year 是 target 的年份。日期 ISO。对误差先四舍五入至 5 位小数，两个指标至 9 位小数以消除浮点并列差；秩为平均秩。

r1590/independent_tests.csv 列 clock,version,sample,n,rho,groups,p。两个版本 paired、aggregate。全体 full、删除目标年 2020 至 2023 后 clean 两种样本。各自在该样本内计算 Spearman 相关，按目标年升序分组，保留组内季序，枚举所有循环移动（包括零次），只移动指标整年组，哪怕边缘年份不完整也原样移动，再与固定误差求秩相关。p 为不低于实际值减 1e-12 的比例。只算共变的保守时间错位诊断，不宣称时间可交换。计入两个宏观目标、两个跨度、三类分量、两时钟、两版本、两样本，乘 96 校正。原门槛 60 原点、20 个严格分离窗口及预测表现要求不变。R1590 为机制核对，未通过 R1589 的预测链不重启。
