# ECB-BLS-NEXT 1.1 · 银行需求前瞻独立确认

冻结欧元区企业贷款需求预期这一项，R1495 已有探索增量；供给未过保持原判。只对公开问卷数值的后续变化，历史无新样本。独立复核不得使用 r1487/values.csv、r1488–96 计算表或主代码、预提取文本或主版 PDF 解析缓存。可以使用 r1486/registry.csv、r1487/annexes.csv，以及 .local/eur1485 内相应 PDF 和一份原始 HTML，逐份核验 sha256。可使用系统 python.exe 的 pdfplumber、numpy、pandas 或自选读法。首要保证独立数值与时序对账。数据缺口时明确阻塞。

对 2003Q2–2026Q4 共 95 个公布季，报告名对应上一个经济季。早期 PDF 直接取报告，后期 HTML 对应的附录 PDF 取名 economic-annex.pdf。独立读取企业整体列的回顾与预期两组标准净收紧和需求净增强整数。通常是附表 Net percentage，十个数表示五个类别各前后两轮，第一类为 Overall。2003Q1、Q2 经济期报告的第一列为当次，按表头从经济期 2003Q3 起第二列为当次。核对总体四个题目先实际标准、实际需求、预期标准、预期需求。2022Q4-annex.pdf 与 2023Q1-annex.pdf 完全同源的错误附件，必须从 2022Q4.html 正文企业整体段上取得 2023 年 1 月 31 日发布的实际与预期数值。不要读同名后来档里的上一期重述来替换。输出 r1497/independent_inputs.csv，列 period,supplyB3,demandB3,supplyF3,demandF3，period 为公布季度 YYYYQn。

每个公布季 q 用本季 demandF3 预测下一公布季 demandB3，目标季度截止 2026Q3，不以 2026Q4 未结束季为主结果。输入至少连续四季，以便计算最近四次实际需求中位数。当前估计日是 q 末，仅以过往案例的成熟季（原点后一季）严格早于 q 者训练，至少 24 条；最后评分原点 2026Q2。季度号完整不跳过。H 即 hold 是本期实际需求，forecast 为本期预期，median 为本期及前三期实际需求中位数，U 为训练目标均值，zero 为 0，adjusted 为 forecast 加训练 y 减对应历史 forecast 的平均值。blend 定为 (hold+adjusted)/2。S 用实际需求本期及上一期；C 再加实际标准本期和上一期、上期需求预期。Sx、Cx 各加入本期需求预期。训练均值、总体标准差标准化（小于 1e-12 置一），岭 4，截距不罚。独立输出 r1497/independent.csv 列 origin,mature,last,n_train,y,hold,forecast,median,U,zero,adjusted,blend,S,C,Sx,Cx，last 表示最后训练成熟季。

平方误差和绝对误差须各平均优于对手；并保留旧筛选的所有条件、仅从 2015 年起评分、剔除 2020–21、删除最有利两非重叠原点和按连续四季整体删除后均正。独立对照 Sx:S，Cx:C，另 Sx 和 Cx 各对七个对手 hold,forecast,median,U,zero,adjusted,blend，共 16 对。对照减加项的平方误差差，按 4、8 个原点循环块，各组重置 numpy default_rng(20261216)，99999 行，每行 ceil(n/块长) 个 [0,n) 整数起点，拼接截尾至 n。p=(1+重抽均值至少原均值两倍次数)/100000。输出 r1497/independent_tests.csv 列 model,ref,block,n,p。校正乘 64（需求与标准×16 对手×两块长），所有校正 p≤0.05。补充删项由主程序计算。L2 仅历史可复核，报表日不完整时不能称作日内时点信号。
