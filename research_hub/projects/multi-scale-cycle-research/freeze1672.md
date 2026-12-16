# EA-NEWS-MATRIX 1.1 · 通胀快报对工业和信用的增量

在四轴全部组合中，按相对 S 和 C 的完整 MSE 同时下降至少 1%、MAE 同时下降且两时间口径一致来固定两个探索增量。原有零基线、支持不足等失败不撤销。只作历史独立复核。独立实现 review1672.py，只读 r1637/earlier.csv、r1631/published.csv 的总通胀公告，r1652/production.csv 的 month rate（列 rate）、r1517/calendar.csv 的 decision、r1499/information.csv 的 supplyB3 与 demandB3、r1500/policy.csv 的 decision、net、rate。不读主计算与 R1665–71 结果。不得修改旧材料。

总通胀 2017-07 以前含当月取 earlier.csv，之后取 published.csv，按每期快报公布当日 t 为原点，2007-07-01 至 2025-10-30 含起止，删 2014-01-01 至 2014-04-30。每次冲量 news 为本次快报减上月正式同比保留 3 位。物价输入固定截至 t−1 日，最后完整同比 py、其对三月前正式同比的变化 pq（3 位），另有最新快报在最后完整报告后的标志 pending、待定时最新快报减最后正式同比 provisional，否则这两列均为 0。其他三轴分别按 t 或 t−1（delay=0、1）取当日或以前最新已公开状态。I 为 im 头条环比百分点、iq 最近三个单月首报各自 log1p(rate/100) 之和乘 100。C 为最近 decision 非空的银行 supplyB3 和 demandB3。M 为最新已宣布 DFR 水平以及 (信息截止日期−93个自然日, 截止日期] net 之和。均按实际日期，日期 ISO。

目标 I：t 所在月之后的第一个完整月环比首报 100×log1p(rate/100)，成熟为该目标报告的 day，carry=iq/3。目标 C：t 所在自然季度加 4 个季度，按 economic 匹配银行回顾 supplyB3，成熟为 decision，缺日期不评分，carry 为已知供给。相同目标有多次预报均保留。模型按 target、delay 分别扩窗严格成熟 mature<origin 至少 24 次，用训练总体标准差标准化（极小列除以一）岭 4 截距不罚。S 只用目标轴和 P 既有输入。C 用 I、P、M、C 全部历史输入。Sx 与 Cx 各仅新增 news。zero 为零、mean 为已成熟目标均值。r1672/independent.csv 列 target,delay,origin,mature,n_train,news,truth,carry,zero,mean,S,C,Sx,Cx。

平方误差差值检验按目标的成熟日所在年份聚类，比较 Sx 对 S，Cx 对 C、zero、mean、carry。差额为对手减新增模型。逐比较逐块长重置 numpy default_rng(20261216)，生成 99999 行 ceil(组数/块长) 列起点在 [0,组数) 的整数，按 1、2 年连续循环块展开，截至原组数，按差额组和除以实际抽样点总数。p=(1+重抽均值至少原均值两倍的次数)/100000。r1672/independent_tests.csv 列 target,delay,model,ref,block,n,p。45 问题×2 时钟×5 对×2 块长=900 倍校正，继续保持全部支持要求。
