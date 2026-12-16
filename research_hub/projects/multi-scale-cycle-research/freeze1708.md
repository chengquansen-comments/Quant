# EA-QUANTITY-RESTATE 1.0 · 仅前月重述与后续政策

R1706 对照分析发现前月同比重述在半年和一年政策期限的 S、C 方向同时改善，虽不及简单对手仍立即冻结。只查重述，不改变新变化原判。独立允许原料为 R1696 long.csv、r1652/production.csv、r1637/earlier.csv、r1631/published.csv、r1499/information.csv 及 r1517/calendar.csv、r1500/policy.csv。不读取 R1701–07 和主程序。系统用户要求独立审查，review1708.py 用项目研究 Python 运行。前面各源数字是已锁定的公开提取表，不声称这次从原始 PDF 独立解析。

主时钟为 2007-07-01 至 2025-10-30 之间实际货币月报 day，排除 2014-01-01 至 2014-04-30，按日期记 origin。M1 与 M3 取严格前一份报告各自 current，重述为当期 prior 减前一份 current，保留五位小数。先取上一份再删共同原点。未来 180、365 个自然日，mature=origin+h，限不迟于 2025-10-30。truth 为 r1500/policy.csv 中 (origin,mature] 的净变动之和，单位百分点。每种目标按 delay=0 取其他宏观轴截至 origin 当日，delay=1 截至前一天，不会更改货币报告的公布信息或目标。

状态 M 包括按信息截止日最新已宣布的 DFR rate 及 (截止日−93日, 截止日] 的 net 总和。C 为按非空 decision 最近已读的贷款 supplyB3 和 demandB3。I 为最近工业月率 rate 及最近三份首发月率 100×log1p(rate/100) 加和。P 总通胀数据至 2017-07 用 earlier.csv，之后取 published.csv；最新正式同比、其三个月变化、最近快报是否在最近完整之后（0/1）、若是则为快报减最新正式同比否则 0，差值三位小数。S 为 M 与前一份 M1、M3 两增速，C 复杂模型为 I、P、M、信贷、前一份两增速。Sr 与 Cr 分别只加入 M1、M3 的两项重述。U 为已成熟训练响应均值，zero 固定零，carry 为 M 的 93 日净变化。每个 h、delay 独立扩窗，至少 24 个严格成熟（mature<origin）标签，训练总体标准差标准化岭 4，截距不罚，小于 1e−12 用 1。r1708/independent.csv 列 h,delay,origin,mature,n_train,rev1,rev3,truth,zero,U,carry,S,C,Sr,Cr，日期 ISO。

按 mature 年份聚类比较 Sr 对 S，Cr 对 C、U、zero、carry。以各年度对手减候选的平方误差差额总和及个数为组，按年份顺序重抽连续循环块 1、2 年。每对每块重新 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点，范围 [0,年数)，逐行展开后截至原年数，样本均值为重抽差额合计除以抽中总行数。p=(1+重抽均值至少原均值两倍的次数)/100000。r1708/independent_tests.csv 列 h,delay,model,ref,block,n,p。15 个目标期限×4 组信息×2 时钟×5 个对手×2 块长，1200 倍校正。保留原方案的删除和支持要求，增量正负支持看重述本身，不能用新变化支持替代。
