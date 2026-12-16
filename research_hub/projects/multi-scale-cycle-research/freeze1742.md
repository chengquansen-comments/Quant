# EA-YIELD-CLOCK 1.1 · 半年波动独立对账

R1740 发现相对两种原模型均改善至少 1%、绝对误差同时改善、扩展复杂模型平方误差胜过均值和近期延续且有样本支持的两个问题，立即冻结：通胀快报 P 对 AAA 两年收益率，货币数量 Q 对全部评级减 AAA 的十年收益率差。均为未来 126 笔日变动波动。原 L1 判决不变。独立仅允许 r1735/sources.json 所列 .local/curve1735 中的 CSV 原件（文件名去掉开头 YC. 加 .csv）、r1672/information.csv 和 r1701/inputs.csv 的 delay=0 两张旧信息快照。P 用前表 source=P，Q 用后表 source=Q。只用截至 2025 年 10 月底已知的发布日期。禁止读取当次主程序和输出。

宏观日为信息表 origin，输出名 publication。ECB A1、A2、A5、A10 分别为 G_N_A 在 1、2、5、10 年的 OBS_VALUE 乘 100；B2、B10 为 G_N_C 同口径。curve=short 用 A2，curve=gap 用 B10−A10。所有日按 TIME_PERIOD 排序。wait=3 或 7 时，控制截至 publication 减 wait 个自然日当天或之前的最后一笔。delay=0 取严格晚于 publication 的第一笔报价为 origin，delay=1 再晚一笔。终点 end 为 origin 后第 126 笔，mature 取 end+7 日，必须严格早于 2026-12-16。风险 truth 为 ln(未来 126 个日差的均方根)，日差单位基点。

每组独立扩窗，至少 36 个 mature 严格早于 publication 的标签。S 是控制日的本曲线水平、过去 21 个报价变动总和、该 21 日差的均方根取自然对数。C 再加 5、63 个报价日同类变动与风险、A1、A5−A1、B2−A2，宏观 im,iq,py,pq,pending,provisional,rate,net,bank,demand。Q 时仅 C 额外控制 old_M1,old_M3,restated_M1,restated_M3。两种增量 Sx 和 Cx 分别只加本次 news（P）、或 current_change_M1,current_change_M3（Q）。训练段总体标准差标准化，极小置一，截距不罚，岭 4。U 为训练段目标均值，hold 为 21 日风险。输出 r1742/independent.csv 列 source,curve,wait,delay,publication,control,origin,end,mature,n_train,truth,U,hold,S,C,Sx,Cx，日期 ISO。

按 publication 年份聚类平方误差差额（对手减扩展），Sx 对 S、Cx 对 C、Cx 对 hold、Cx 对 U、Cx 对 Sx。每组每对每块重新 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点在 [0,年数) 的整数，按 1、2 年连续循环块展开逐行截至原年数，均值按重抽差额总和除以抽中总点数。p=(1+重抽均值至少原均值两倍的次数)/100000。r1742/independent_tests.csv 列 source,curve,wait,delay,model,ref,block,n,p。220 个问题×4 时钟×5 对手×2 块长共 8800 倍校正。严格分离用下一 publication 晚于上一次 mature。全部稳定性条件沿用原要求。
