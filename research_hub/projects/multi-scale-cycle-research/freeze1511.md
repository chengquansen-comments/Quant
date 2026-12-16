# ECB-BLS-FX 1.1 · 季末与发布日的反向结果

单独冻结 EURUSD 五个参考报价日的日度对数变化均方根取自然对数。季末口径在单一日历有表面增量，实际报告日口径尚无 60 个原点，原判不能解禁。只做独立确认，不复活同源链。可用 R1497 已独立复核的 r1497/independent_inputs.csv、r1486/calendar.csv、r1217/map.csv 及 R1215 指纹对应的欧元参考价官方 ZIP（可从 get1215 导入 path，仅路径），不读 R1499–1510 产物和主代码。

调查季度 period 即公布季度。clock 为 known（仅取 known 非空，严格用已复核日期）和 conservative（季末）。两者截至 2026-09-10。上一份标准和需求预期为连续上季度原始值，包括无法精确到日的上季度，但按其季末已知，不能跨缺口；最早一期缺前值排除。用 r1217 有效日前后顺序、按 decision 将当日 delta 净额合并，level 取 同日最后，净零不算动作。当次最新中点为已宣布的最新存款便利利率水平，prior 为 (判断日−93 日, 判断日] 净额。调查时分不明，一律用日结束。

欧元参考汇率按 ZIP 的 eurofxref-hist.csv 正序 USD，100 乘自然对数。以判断日 t 后第一个实际公布汇率日期 i 为 origin（delay=0），delay=1 再延后一个。控制始终用严格早于 t−3 个自然日的最后有效定盘 c，r21、r63 为 c 与 c−21、c−63 的差，v21、v63 为上述窗口日差均方根取 log，hold=v21。目标 truth 从 origin 之后数足 5 个有效定盘日至 end，5 个一日变化均方根取自然对数，mature=end 后 3 天，严格早于 2026-12-16 才评分。训练须严格 mature<origin，至少 24 条。S 依次为上季供给预期、上季需求预期、本次供给实际、本次需求实际、r21、v21；C 再有 r63、v63、最新存款利率、prior。分别加本次供给与需求预期得到 Sx、Cx。训练段总体标准差小于 1e−12 置一，标准化岭 4，截距不罚。U 历史均值。

输出 r1511/independent.csv，列 clock,delay,period,known,origin,end,mature,last,n_train,truth,U,hold,S,C,Sx,Cx，known 为判断日 t，period 为 YYYYQn，日期 YYYY-MM-DD。两个 clock 均在 delay=0 的评分原点按时间循环重抽 4 和 8 个季度原点，Sx 对 S、Cx 对 C、Sx 与 Cx 各对 U 和 hold。对照平方误差减附加平方误差，每对、每个块长重置 numpy default_rng(20261216)；99999 行，每行 ceil(n/L) 个 [0,n) 整数，拼接循环索引截尾至 n，p=(1+重抽均值至少原均值两倍次数)/100000。r1511/independent_tests.csv 列 clock,model,ref,block,n,p。按 33×2×6×2=792 项校正，每项≤0.05。仍须原 R1505 方案的全部支持与敏感性，日期口径不足不得降低门槛。
