# POLICY-REAL-RATE-AUDIT 1.0 · 复核同日利率分解对未来资金价格的预测

来源是 R1463 的主部件。保留原拒绝与支持不足，独立审计 3 和 6 个完整经济月累计有效联邦基金利率变动，不是下一次定期会议动作。历史样本，无未见标签。可读 design1455.md、clock1459.md、design1460.md。独立程序只读 r1455/registry.csv 和 .local/curve1455 对应原件、r289/clock.csv、r690/actions.csv、r1190/inputs.csv 及 r1191/outcomes.csv。不得读取 R1456–78 结果或实现，不读取主代码函数。

用真实纽约会议日期 t，取 r289 中 2005-10-12 以后 Unscheduled 为零的日期。每个 CSV 日期列为 series_YYYYMMDD，核对 SHA256。四序列都可见的共同日期才可计算。会前截面 t−1 最后共同报价距 t 最多 10 天且至少 22 条，取最后减倒数第 22 条的 DGS5、DGS10 变动。会后截面 t+8，必须有会议日，且上一共同报价日相隔最多 5 天，四个会议日变动为 t 减前一共同报价；后续名义变动为该截面最后可见共同报价减 t。报价变化全部乘 100 取基点并四舍五入到小数后 8 位；补偿为同期限名义减实际。政策 delta 是 t 当日若有动作则取 delta×100，否则零，current 为截至 t 含当日最近一次决议的中点百分数，prior93 为严格早于 t 的最后政策中点减 t−93 日或更早最后政策中点乘 100。

origin 为 t+8 的自然月。按 origin 与 r1190、r1191 合并，仅 target=M，h=3 或 6。实际值 y、等长历史 hold 与成熟月份沿用 outcomes.csv。S 用 M、Mprior、delta、DGS5、DGS10（日变动）。C 再按 I、P、C、slope、spread、current、prior93、DGS5_prior、DGS10_prior、DGS5_follow、DGS10_follow。附加项 Sx 和 Cx 分别加两条 DFII5、DFII10 会议日实际利率变动，替代表示加两条相同期限的补偿变化。删除任何模型输入或 y、hold 缺失。按 all、published 两种（后者先筛 history=published）独立扩窗，至少 48 条严格 mature<origin 的历史训练，训练均值与总体标准差，小于 1e−12 置一，岭 4、截距不罚。历史均值 U，零变化为 0。

输出 r1479/independent.csv，列 h,sample,form,meeting,origin,mature,last,n_train,y,hold,U,S,C,Sx,Cx。日期 YYYY-MM-DD，月份 YYYY-MM，form=real、comp，sample=all、published。仅 all 且 real 逐个期限按时间顺序做对照减加项的平方误差差值，Sx 对 S、Cx 对 C、Sx 和 Cx 分别对 U、hold、zero 共八对。按 4、8 个原点循环块，各自重置 numpy default_rng(20261216)，99999 行，每行 ceil(n/块长) 个 [0,n) 整数起点，拼接后截尾至 n，p=(1+重抽均值至少原均值两倍的次数)/100000。独立输出 r1479/independent_tests.csv 列 h,model,ref,block,n,p。校正乘数 28 项×2 坐标×8 对手×2 块长=896，所有调整 p≤0.05，要求保留 R1463 标准，包括均方及绝对误差、跨时钟及发布档非重叠支持。绝对误差与删除检验由主程序核实。独立复核只针对上述两组。
