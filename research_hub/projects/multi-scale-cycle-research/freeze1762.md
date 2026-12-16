# EA-BANK-PRICES 1.2 · 已宣布的政策调整是否足以解释滞后的企业定价

R1761 发现首个完整经济月的企业贷款价格回归有较大增量，同时存在分离段反证。两类成本共用相同政策历史，冻结首月共两项，不作因果和交易推断。独立仅可读 r1755/first.csv 两项首报综合利率及 day、r1750/rates.csv 的 firm、home、r1217/map.csv、r1500/policy.csv、r1517/calendar.csv 和 r1499/information.csv。无需下载原件。禁读该次研究程序和输出。使用本项目 Python，独立 review1762.py。

2013-07 到 2026-10，贷款成本单位均为年率百分比，先乘 100 并四舍五入 4 位至基点。价格原点 day 是该期综合利率报告公开日，选有相邻前月可用原始首发利率差的期次，至 2026-09-10，删 2014-01-01 至 2014-04-30 的日期。目标 month 为 day 所在自然月之后第一个完整月，按该 month 匹配当时真实发布的利率和发布日期 mature，truth 为该月首报利率减原报告利率。每个 target=firm、home 单独训练，不删除政策未变的原点。

取 r1217/map.csv 中按 effective 生效日的 DFR level。当前报告经济月末已生效价格与月末减 93 个自然日时已生效价格，各乘 100。net 为两者差。取 r1500/policy.csv 中截至原点 day 已知的最后一次 decision 的 rate×100，pending 为该值减当前报告经济月末已生效价格。银行调查取 r1517 非空 decision 最新且不晚于 day 的记录，用 period 关联 r1499 的 supplyB3 与 demandB3。S 用本次正式利率、该利率减上一月份首报、经济月末生效的 DFR。C 再加另一类借款的当期利率与相邻首报差、net、supplyB3、demandB3。Sx 和 Cx 只加 pending。训练按同一目标的 mature 严格早于 day 至少 36 个原点，标准化使用总体标准差，极小置一，岭 4，截距不罚。zero 为零，U 为已成熟目标均值，carry 为首报利率相邻月差。r1762/independent.csv 列 target,period,day,month,mature,n_train,truth,pending,zero,U,carry,S,C,Sx,Cx。

比较 Sx 对 S，Cx 对 C、zero、pending，pending 对 zero、U、carry。差额为对手减候选的平方误差，按目标成熟公告的年份聚类。如有多个目标原报告对应相同未来结果，均保留。每对每块重新 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点在 [0,年数)，块长 1、2 年连续循环展开后截至原年数。重抽年度差额总和除以实际抽中原点数，p=(1+重抽均值至少原均值两倍的次数)/100000。r1762/independent_tests.csv 列 target,model,ref,block,n,p。8 个问题×7 对手×2 块长共 112 倍校正。原有独立阶段和分离标准不变，简单对照表现较好也不能降低要求。
