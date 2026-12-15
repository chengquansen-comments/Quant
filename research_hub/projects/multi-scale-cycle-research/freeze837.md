# US-RETAIL-FUEL 1.1 · R837 当月总体 CPI 的独立历史核查

R825 的扩展组和汽油单列均通过 L1，立即冻结。复核按初次评分前提交 58440f62dfb651db94ad58efd248dc505349abed 中的 confirm-fuel.md 和 design823.md。不得使用 r824、r825 派生数据或主实现。可读 r823/registry.csv 的每版 URL 和哈希，r776/first.csv 的原始发布读数及 r437/months.csv 与 r485/inputs.json 的原件登记。原点 t 是 2009-09 至 2026-11 的自然月末，标签为当月美国总体 CPI 的首次发布月变化，成熟 t+1 月末，不晚于 2026-11。

汽油用 .local/gas823/YYYY-MM.csv 的周一 GASREGW 列，在每版内部比较 t 月与 t−1 月所见价格的各自算术均值，再取 100 ln(本月均值/上月均值)。各月至少三条有效报价。2018 年 5 与 6 月跨抽样变化硬排除。CPI 用 .local/spf426/pcpiMvMd.xlsx 和 pcpixMvMd.xlsx 的 t 版本列，单月取 100 ln[t−1 经济月水平/t−2 水平]。总体三月均速为 100/3 ln[t−1 水平/t−4 水平]，四个连续月不许有缺失。标签为 pcpi_first_second_third.xlsx 的 DATA 表 First 字段，按 100/12 ln(1+First/100) 转为对数月变化。费城联储季调原始月报支付和收取价格 PPC、PRC 来自 r776/first.csv 对应 t，本月原版。OILPRICEx 来自 .local/spf426/ 内的两个 FRED-MD 历史压缩包和 2026 年逐月文件，按 r437/months.csv 的 known=t 且 vintage=t−1 的 sha256 读当时已见的 100 ln[t−2 经济月值/t−5 值]，缺档不填。t−1 文件名对应数据库版本，不是价格观察月份。

S 仅总体上月变化，C 依次为上月总体变化、总体三月均速、上月核心变化、油价三月变化、sin(2π月号/12)、cos(2π月号/12)、PPC、PRC。分别加汽油变动为 Sx、Cx。solo 只有汽油列。hold 为 S 唯一输入原值，zero 固定零，U 为当时训练标签均值。所有模型共用完整行，按日期扩窗，至少 60 个 mature < t 的训练月，训练总体标准差缩放，小于 1e−12 设 1，岭 4，截距不罚。不得将调查或 CPI 当季重估值倒填。

共 15 对，Sx 对 S/U/hold/zero/solo，Cx 对 C/U/hold/zero/solo，solo 对 S/C/U/hold/zero。键写作 Sx-S、Cx-U、solo-zero 等。对各组独立给出 skill、mae_gain、wins（原点年净改善大于零）、drop（删最优两项）、blocks（删联合贡献最大两个互不重叠且各自十二个月连续的区段）、year（最差删年）、ex（去 2020–21）、later（2018-07 起）。删年和去疫情均删除从原点至成熟月之间有相交的样本。所有删除指标为 MSE 相对改善。p6、p12、adj6、adj12 按 confirm-fuel.md 固定口径，原点序列有缺月，循环检验明确按行。两组各自须通过全部对照，资格至多为历史受限。尚未评估未来公布后的金融市场收益或概率校准，不得作为仓位信号。
