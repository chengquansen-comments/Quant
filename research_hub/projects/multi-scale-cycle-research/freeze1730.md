# HICP-BEFORE-FLASH 1.1 · 月中与快报前的能源信息，独立验证

R1726 第 25 日两种能源等待口径过 L1，第 15 日主口径也有增量。冻结同一历史，主目标 HICP 首次快报同比，非最终值和交易收益。独立仅读 r1637/earlier.csv（至 2017-07 含）、r1631/published.csv（其后）、r1652/production.csv、r1696/long.csv、r1601/archive.csv 及 .local/crude1583 原始文件、R1215 的 ECB 汇率 ZIP 和 r1215/inputs.json（可读 get1215.py 定位 ZIP）。不读本次主程序、预测、检验、前瞻点值和 r1611 衍生数据。用项目 Python。仅写 review1730.py、r1730/independent.csv、r1730/independent_tests.csv、r1730/independent_forward.csv。

以 2012-07 至 2026-11 月为目标，删 2026-01、02、03 全部训练评估。cut=15 和 25，对应当月该日日末 origin，wait=0、7 代表能源档信息额外滞后。按当天或更早欧洲最新一条总通胀披露为 latest（即有时为上月 FLS，有时是上月 FIN）。参考月为其实际对应经济月份，distance 为目标月份序号减参考月序号，pending 为该条是否快报。trend=latest 减参考月往前 3 个月的最新已公布同月同比，inverse=目标月前一年的同比减参考月前一年的同比后取负，两项差值保留 5 位。mature 为实际快报日，truth 为目标快报同比减原点 latest。工业取截至 origin 最后一期首报 rate 及最近三次月率 100×log1p(rate/100) 合计，货币数量取最新 day 的 M1 与 M3 current。三项可见月报状态用实际日期，不得拿当时未公布的数据。

按日期截取严格早于 origin 减 wait 个自然日的最后 ALFRED 布伦特版本，另一个端点是严格早于这个截止日期前一年的最近版本。对每一版本，取该档最后非空价及其报价日减 28 天或更早的最后价格。每个价格除以当日或以前最近 ECB USD 参考定盘（欧元兑美元），得欧元价格，再算 100×ln(近价/远价)。change 为新档与旧年档上述变化之差。绝不能以当日事后版本替代。两档的 vintage 分别为 oil_day、old_day。

按 cut、wait 各自从至少 36 个真实成熟日严格早于 origin 的历史原点起评分。S 用 latest、trend、pending、distance，C 再加工业月率、工业三月累计、M1、M3、inverse。Sx 和 Cx 分别增添 change。训练集总体标准差标准化，标准差 <1e−12 置一，岭 4、不罚截距。U 为训练 truth 均值，zero=0。输出 r1730/independent.csv，列 target,cut,wait,origin,mature,oil_day,old_day,n_train,change,truth,zero,U,inverse,S,C,Sx,Cx，target 为 YYYY-MM，日期 ISO，所有预测是对最新可见年率的增量。另以 2026-12 为目标只算 cut=15 的两种 wait，使用截至 12 月 15 日资料。输出 r1730/independent_forward.csv 列 target,cut,wait,latest,S,C,Sx,Cx，预测为绝对同比（加回 latest），不涉及当前结果。该原点已经单独冻结。

按经济目标年份（不是 mature 年份）聚类平方误差差额，Sx 对 S、Cx 对 C、Sx 对 zero、Cx 对 zero、Cx 对 U、Cx 对 inverse、Cx 对 Sx 七对。每对每个块长重新 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点在 [0,年数) 的整数，按 1、2 年连续循环块扩张逐行截至原组数，样本均值按抽中年度差额之和（对手减扩展）除以抽中总点数。p=(1+重抽均值至少原差额均值两倍的次数)/100000。r1730/independent_tests.csv 列 cut,wait,model,ref,block,n,p。4 个时点×2 等待方式×7 对手×2 块长=112 倍。所有对手都要核验，原支持、删年、分离和基准要求不变。校正过线才可称为确认；如数值较好但严格条件不成立，仍保留拒绝。
