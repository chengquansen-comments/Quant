# EA-PIPELINE 1.1 · 工业价格传到快报的期限核验

R1791 对照发现当月和三月两个较强探索增量，同时保留 1、6 月作为对照。12 月基数对手不可得按原方案不验证。独立只读 r1785/ppi.csv 的 rate、day（quarter 与 previous 自行重算），r1637/earlier.csv（含 2017-07 以前）与 r1631/published.csv（之后），r1652/production.csv 的 rate、day，r1696/long.csv、r1500/policy.csv、r1499/information.csv 与 r1517/calendar.csv、r1611/states.csv 的 span=4 及 R1215 原始汇率 ZIP（get1215.py 定位）与 r1215/inputs.json。不读主代码或本次结果。只写 review1794.py 和 r1794/independent.csv、r1794/independent_tests.csv，用项目 Python。仅在较早时点将快报价格转成当前可见的估计，不视作预见已发生月份。

origin 为 PPI 正式公布日 t（不是生产者价格的观察月份），2007-07-01 至 2025-10-30，剔除 2014-01-01 至 2014-04-30。目标 month=t 所在月+h 个月，h=0、1、3、6。使用该目标月首次 HICP FLS 的 value，mature 为 FLS 当日，目标为 2026-01、2026-02 则剔除。news=当期 PPI 首报月率。delay=0、1 的其他信息截止日 u=t−delay 日。PPI 以外的当前锚为截至 u 最新一条完整或快报，记 level，记其经济月 b。pending=该条为快报，distance=目标月减 b 的月份数。trend=level 减 b−3 月正式同比。inverse=当年 b−12 月的正式值减目标月−12 月正式值（即 b 与目标月各向前 12 个月，不是上一年度年平均）；缺少这些历史则不参与训练或评价。水平差均保留五位小数。目标相对 u 的 level 为 truth。训练后对所有预测含 zero、inverse、truth 统一加上 u 最新同比减 t 最新同比，转成相对 t 已知位置的变化。原始模型训练前不要移动。

S 特征为 level、trend、pending、distance、PPI 本次公开严格以前的三份首报月率 100×log1p(rate/100) 累计。C 再加截至 u 最新工业生产三月累计及当期月率，最新公布的 M1、M3 当前同比，截止日已宣布政策 rate 与左开右闭最近 93 日 net 累计，供给和需求用非空 decision 截至 u 最近一份 supplyB3、demandB3。两种模型加入原点新 PPI 月率，分别为 Sx、Cx。energy=0 全期，energy=1 只用从 2012-07-01 起原点，S 和 C 各另加能源比较项：r1611 4 周 signal 减去它 end 和 start 日期各自当日或以前的 ECB USD 参考价 100 倍对数比。取严格早于 u 的最近 day，减去严格早于 u 减一日历年的最近 day 的上述值。EURUSD 只从核对过的官方压缩档提取。

每个 h、delay、energy 独立扩窗，先有 36 个严格成熟记录 mature<origin，训练总体标准差标准化、极小置一、岭 4、截距不罚。zero 固定为零，U 为训练目标均值。输出 r1794/independent.csv 列 h,delay,energy,origin,month,mature,n_train,news,truth,zero,U,inverse,S,C,Sx,Cx。日期 ISO，month 为 YYYY-MM。

对 Sx 对 S、Cx 对 C、Cx 对 zero、Cx 对 U、Cx 对 inverse、Cx 对 Sx、Sx 对 zero 的平方误差差额（对手减扩展）做按 month 年份聚类对照。每对每块长重置 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点范围 [0,年数)，连续循环 1、2 年展开，逐行截为原年数。平均按重抽年组差额之和除以抽中总条数。p=(1+重抽均值至少原差额均值两倍次数)/100000。r1794/independent_tests.csv 列 h,delay,energy,model,ref,block,n,p。5 期限×4 条件×7 对照×2 块=280 倍校正。原支持与去冲击条件均有效。
