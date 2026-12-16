# EMPLOYMENT-NOWCAST 1.0 · 同月工业产出未公布值的独立复核

R1057 同统计月工业产出在训练内缩尾后有增量，现独立冻结核验实际发布顺序。只用于尚未公布的同月工业月率估计。不能外推为未来经济变化、市场方向或部署资格。样本为已见历史。主试验固定 1% 和 99% 训练缩尾，原值结果保留作为异常敏感性。不得以主程序和主路径为独立复核输入。

## 固定输入

- [就业数据](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ)原表在 .local/spf426，employMvMd.xlsx、employ_level_first_second_third.xlsx 及 Release_-Dates-Employment_Situation-BLS.xls，指纹见 R1034。可仅在内存忽略 docProps/core.xml 以解决 openpyxl 对日期格式的报错。1966-01 至 2009-12 用 xls 行 4:48（零基）列 1–12，两条星号日期按原值。2010-01 至 2016-11 用 bls1034.csv，之后至 2026-09 用 r156/releases.csv 中 jobs 且 verified。构造连续经济月索引。统计月 u 的首报须在 t=u+1 正常发布，且首报变化表 First 与 t 版的 u 减 u−1 月人数相同。2025-09、10 未通过。输入要求从 u−3 到 u 全部连续合格。日历从 1966 年才开始，1966 年前三个月不能评分。只允许 G.17 该期原件日严格晚于就业公布日，g17dates1060.csv 按 t 匹配美联储[日期表](https://www.federalreserve.gov/releases/g17/release_dates.htm)，同日原点不进训练和评分，但就业数据仍可作为下月已知历史。
- 定义 G(t,u)=10000×ln(EMPLOY_t[u]/EMPLOY_t[u−1])。以过去三次各自的首报 G 求中位数 center 与总体标准差 dispersion，last 为上次首报。v1=本期首报 G(t,u)−center。v2=本版中 u−1、u−2 的 G 之和减去 t−1 版的这两个月之和。X 仅 v1 和 v2 每个原点分别以训练集 1% 及 99% 分位（线性插值）约束训练与待预测值。其余列不缩尾。
- 工业产出 .local/spf426/iptMvMd.xlsx 见 r485/inputs.json。设 L(v,i)=100 ln(工业产出第 v 版 i 月水平)。目标 y=L(t,u)−L(t,u−1)。上一版 v=t−1，e=t−2，S 依次为 L(v,e)−L(v,e−1)、L(v,e)−L(v,e−3)、L(v,e−3)−L(v,e−6)。C 再加 last、center、dispersion。Sx、Cx 另加 X。U 历史已熟均值，hold=S 第一列。y 在 t+1 月末才可训练，即严格 t_train+1<t_current。至少 60 训练。总体标准差标准化，低于 1e−12 用 1，岭系数 4，常数不惩罚，居中回归。无符号限制。

## 门槛与泄漏防护

所有主路径逐行对账。按 MSE、MAE 对 S 和 C 均改善，前者至少 1%，各自都须优于 U 和 hold。删任一年（从公布月至成熟月有交集者删）、2020–21 同规则、两条对各自最有利的月、1990 年前（成熟年 <1990）、1990–2009（公布年 ≥1990 且成熟年 <2010）、2010 后（公布年 ≥2010）各自两项损失对 S 与 C 也须保持正增量。R1057 原口径不替换。按 Sx 对 S、Cx 对 C 及各自对 U 与 hold，平方误差对手减加项作 6 与 12 行循环分块，numpy default_rng(20261216) 每对各块重置，499999 次，每次 ceil(n/L) 个起始行拼接截到 n，p=(1+重抽均值至少原均值两倍的次数)/500000。按原 3 目标×6 期限×4 处理×6 对手×2 块长即 864 校正，要求均 ≤0.05。至少 60 次、八年、正负各十次。所有项均通过也仅为特定实时估计的历史 L2，不构成市场信号。
