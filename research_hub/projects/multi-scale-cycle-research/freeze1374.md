# PRE-RELEASE-CREDIT 1.1 · 独立复核两项看起来较强的增量

沿 R1366 冻结方案 design1366.md。固定 CPI 到 SOXX 相对 SPY 的 63 交易日风险、CPI 到 BTCUSDT 现货 365 自然日价格变化。前者两基线初始改善为正但已有稳健性反证，后者不足 20 个非重叠区间。原 L1 标记冻结，复核是排查口径与独立性，不允许复活。无真实新样本。不得读取 R1366–73 主路径与实现，不用 R953 价格窗口。可用 r949/events.csv 的 US_CPI chosen 日期、first、v1、v2 两项首报偏差，以及 R1331 注册的 ALFRED 原件或经过核对的 r1334/inputs.csv，允许使用 assets425.data() 的上游价格对数。独立建立自己的日历和预测，不能使用主回归函数。

信用相位由每份周报信用 13 周变化计算，连续两份非零同向才更新相位。经济周五若不连续则不能与上周共同确认，零值保留原相位并清除连续状态。信用背景使用纽约公告日期 t 严格之前最后一次报告；lag 使用严格早于 t−7 个自然日的版本。信用与风险各使用该版末周水平与本版 13 周变化。主时钟 main，延迟一收盘 late，旧版信用 lag，US_CPI 全部有时分，无须重复 exact。对每个目标和时钟单独扩窗计算。

SOXX_SPY 为 100 乘两者价格自然对数差，日收为 XNYS 真实收盘；BTCUSDT 为 100 乘 log 价，UTC 收盘 23:59:59.999。公告时刻后首个收盘 i 作为原点，late 仅将标签起点改为 i+1，所有价格控制仍截至 i。prior21、prior5、prior63 为 i−1 收盘减去前 21、5、63 日收盘，risk21、risk5 为相同区间的日变动均方根（不取对数），reaction 为 i 收盘减 i−1 收盘。所有相关区间必须完整，缺价不填。末价可见截至 2026-10-21，末端 UTC 日期零点加 3 天严格早于上海 2026-12-16 00:00 才成熟。风险目标为未来 63 个日价格差均方根取自然对数，延续 hold=log(risk21)。BTC 为 365 个完整自然日后的价格差，hold=0。训练严格 mature<origin，至少 30 个。

S 输入 prior21,risk21,v1,v2,phase。C 再加 prior5,prior63,risk5,reaction,credit,risk,credit13,risk13。Sx 和 Cx 各加 v1×phase。仅训练范围标准化，总体标准差小于 1e−12 置一，岭 4、截距不罚，U 是训练均值。独立输出 r1374/independent.csv 列 asset,scenario,period,version,phase,origin,end,mature,last,n_train,truth,hold,U,S,C,Sx,Cx。asset=SOXX_SPY 或 BTC_spot，scenario=main,late,lag，period 为 CPI 经济月 YYYY-MM，version 为信用报告日 YYYY-MM-DD。origin、end、mature、last 为 UTC ISO 日期时间，last 是训练最后成熟日。

每个目标仅 main 按原点顺序，对 Sx 与 S、Cx 与 C、Sx 与 U、Cx 与 U、Sx 与 hold、Cx 与 hold 的平方误差差（对照减附加），分别取 3 和 12 个原点的循环块，重置 numpy default_rng(20261216)，每次 99999 行，每行 ceil(n/块长) 个 [0,n) 随机整数起点，拼接截到 n。p=(1+重抽均值至少原均值两倍的次数)/100000。独立输出 r1374/independent_tests.csv 列 asset,model,ref,block,n,p。家族乘数 308×6×2=3696。原支持与全部删项和时钟要求仍然适用，主程序另核。请报告相对 S、C、U、hold，是否具备独立支持。
