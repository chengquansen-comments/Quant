# BRENT-CLOCK 1.1 · 远端油价预期独立复核

R1608 第三季季均、季末和 252 日出现对报价不变的历史 MSE、MAE 同向改善。保持样本门槛，冻结已见历史。独立程序只用 .local/crude1583 下由 r1601/archive.csv 标出且 SHA256 吻合的 ALFRED CSV，R1522 来源摘要与 .local/spf1522/SPF_microdata_by_variable.zip 里的 0_Round_dates.csv、6_Assumptions.csv（ASSU_OILUSD、Q_QUARTER_3_AHEAD，AGG 与纯数字 ID 中位数）。不用主程序或其他结果。只读 ZIP 相对路径，严禁提取或公开个体回答。

按版本日升序，每列忽略空值，第一版携带过往历史不进报价时钟。随后每版中日期晚于上一版最后非空报价且以前从未出现的价格按报价日排队，记录该版本为可见日，回填旧空格不入队。保留其初始价格，不事后改价删日。选交卷和公布日前均已有至少一版的调查。用严格晚于公布日的第一条和第二条报价分别作起点，delay=0、1。avg 和 end 为目标季度均价和最后观察，均从第一次出现目标季末以后新报价的完整版本中选，至少 55 条正值，mature 为该版本日期，end 为该季末最后日历日。fixed 为测量起点以后第 252 个新报价，mature 为该报价可见日，end 为报价日。三个目标分别需要真正成熟。不得依赖后续修订。

r1609/independent.csv 列 period,measure,delay,day,origin,seen,end,mature,truth,agg,median,hold,stale,recent。day=调查公布日；origin=测量起点价格日期；seen=该价首次可见版本日；日期均为 ISO。数值全部是 100×ln(水平/起点价)，truth 为真实目标价，agg、median 为调查假设，hold 为零，stale 与 recent 分别为严格早于 day 的最后版本的最后价及最后 21 条算术均值。起点价格仅作测量，不是调查原点可用报价。

agg 分别对 hold、stale、recent、median 进行目标 end 日历年聚类的平方误差检验。按年差额（对手损失减调查损失）之和与个数，逐个比较、逐块长度重置 numpy default_rng(20261216)，生成 99999 行 ceil(年数/块长) 列起点在 [0,年数) 之间的整数，扩为长度 1 或 2 的连续循环年序列截至原年数，重抽差额总和除以重抽总点数。p=(1+重抽均值至少原均值两倍的次数)/100000。r1609/independent_tests.csv 列 measure,delay,ref,block,n,p。两时点×12 种目标×4 对照×2 块长=192 倍校正。季度联合结论沿用 R1608 门槛，固定 252 日只作诊断。
