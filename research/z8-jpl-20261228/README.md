[交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/JPL.html) · [计数清单](data/local/soxs_template/research/z8-jpl-delivery_20261228/inventory.csv) · [89 版总表](data/local/soxs_template/research/z8-jpl-review_20261228/screen.csv) · [分期与压力对照](data/local/soxs_template/research/z8-jpl-review_20261228/metrics.csv) · [稳健性](data/local/soxs_template/research/z8-jpl-delivery_20261228/gates.csv) · [配置](data/local/soxs_template/research/z8-jpl-delivery_20261228/candidates.json) · [研究状态](data/local/soxs_template/research/z8-jpl-delivery_20261228/state.json) · [正式版](../z8-j01-20261225/Z8-JYP06-official.md)

# JYP06 精简实验 · 结构和信号能否同时减半

没有找到同时满足两项减半、两档年化不降和两档最大回撤不加深的版本。89 个版本中有 31 个达到两项减半，8 个同时守住两档最大回撤，却都损失收益。21 个版本守住了两档年化和最大回撤，其中包含一条母版同轨控制。JPL87 删减最多，JPL37 表现更稳定，JPL48 适合观察进一步删减资金流转。正式 JYP06 保持不变。

## 一　范围与计法

在有冻结上游数据支持的决策层，按 40 个可独立删除或替代的功能组、71 项独立决策规则计数。结构不超过 20 组，信号不超过 35 项才算减半。门槛对主、压成本分别使用原始净年化和日历最大回撤，浮点误差上限 1e−10。相同经济路径不重复作为支持。规则数与实际发单数分开。

| 计数范围 | 母版组／项 | JPL37 | JPL48 | JPL87 | JPL62 |
|---|---|---|---|---|---|
| 加密正常趋势档 | 10／14 | 8／11 | 8／11 | 8／11 | 7／7 |
| 半导体决策 | 13／25 | 13／22 | 13／22 | 13／22 | 9／12 |
| 第三仓与让位 | 12／24 | 12／24 | 8／18 | 4／7 | 1／2 |
| 组合风险与追价 | 5／8 | 5／8 | 5／8 | 5／8 | 3／5 |
| 合计 | 40／71 | 38／65 | 34／59 | 30／48 | 20／26 |

原三仓、半导体三分账和持仓核对不合并。共同冻结的 BTC 周期、非正常档、HYPE 独立打分、上游保护时钟、资本份额、314、355、345 基础报价、保证金及撮合底座未计入分母。部分版本沿用 directM 的底部简化，也不为此额外加删减分。因而减半只对上表清单成立，不能宣称整套系统代码、全部输入或交易次数减半。功能是按经济决策划分，账本持续保留未成交库存，内部指标、报价辅助计算和固定常数不单独计票。细目见 inventory.csv、screen.csv 与冻结协议。

## 二　同一组合账本

|版本|结构组|信号项|指数年化|最大回撤|≥15% 次数|≥15% 天数|
|---|---:|---:|---:|---:|---:|---:|
|JYP06|40|71|351.87%／314.76%|22.69%／24.31%|8／9|101／131|
|JPL00|39|68|351.87%／314.76%|22.69%／24.31%|8／9|101／131|
|JPL37|38|65|358.82%／320.49%|22.40%／24.02%|8／10|100／132|
|JPL48|34|59|356.76%／318.54%|22.42%／24.04%|8／10|107／133|
|JPL49|33|55|353.10%／315.61%|22.39%／24.01%|8／10|103／132|
|JPL79|31|51|357.34%／318.94%|22.49%／24.16%|8／10|112／138|
|JPL87|30|48|352.21%／314.81%|22.47%／24.14%|8／10|112／139|
|JPL24|20|26|307.74%／277.71%|20.95%／23.01%|10／10|106／139|
|JPL62|20|26|314.24%／283.82%|21.41%／23.57%|10／10|115／143|
|JPL64|20|26|327.89%／294.59%|25.38%／26.52%|9／9|128／165|

以下双数均按主成本／压力成本。2021-10-06 至 2026-12-10 共 1,300 个共同收益期。固定执行名义 75,000 U，按逐期净收益指数复合和实际日数年化，日历最大回撤按高水位计，恢复前高后另计一次。现金差分开累计。原主压单边成本 10／30 基点，计资金费、调拨与部分成交。共同日线决策，已完成的加密 UTC20 日线、北京 08 时首挂，分钟只判成交。V7 以各候选独立仓开收与净收益，按冻结上游时点和许可传导。第三仓沿用次开代理。所有历史已经研究使用。

JPL00 只用 SV42 历史同轨三删，对 JYP06 两档逐期核对了核心目标、资金、压力、净值与日历回撤。低频恢复、衰退复核在现有历史无影响，不能据此确认未来也无用。JPL37 采用 JMS10-simpleM，取消 SOL 单腿独立退档和 BTC 轮换的最低名义、绝对涨幅限制，合并相对弱势与放量破位的上限。底部沿用 directM 的共用保底、当日跌压。V7 采用 SV37-restore，取消两项专用恢复和深跌时 252 日回撤二次复核，保留模型预警。

JPL48 在 JPL37 上改为 JX93 核心回收与盈利扩张，保留首次限价，超过原缓冲且未承诺的预留直接归还。取消 V7 单独增量回流、多周期修复优先及单独的需求释放时钟。JPL49 进一步取消浮盈扩张。JPL79 只留 195、盈利与速度增强和退闲置，JPL87 只留 195 与退闲置，二者均取消首开限价，连续仓龄中心改成 14 期。这两项是看到先前损失后的对照。JPL87 的压力年化仅高约 0.05 个百分点，≥20% 回撤从 1／2 增至 3／4 次。

JPL62 为同时保住两档回撤的减半组中年化最高者。加密用 JMS19-dualM，V7 用 SV37-half，第三仓只在四个长历史品种中按月选正分最强并按强度定额，不再执行过热、单独退款或增强。替换投票为两核均分增强，去掉 WXC15，保留 80%／90% 限额。相对 JYP06 主成本固定现金少约 33,039 U，其中加密、V7、第三仓各少 6,967、18,990、7,082 U，主要损失来自 V7。JPL64 属于另一种失败，额外提高进攻后，压力回撤扩大且出现审批压力缺口。

## 三　市场阶段与交易负担

|版本|无 HYPE|有 HYPE|原生 94 期|加密请求数|年换手|
|---|---:|---:|---:|---:|---:|
|JYP06|0.00%／0.00%|0.00%／0.00%|0.00%／0.00%|1869／1871|41.05／40.80|
|JPL37|7.43%／6.57%|0.74%／0.75%|1.54%／1.55%|1877／1879|40.99／40.74|
|JPL48|5.60%／4.66%|0.12%／0.15%|1.56%／1.57%|1875／1879|41.00／40.76|
|JPL49|2.16%／1.63%|-0.73%／-0.56%|1.58%／1.59%|1875／1879|40.61／40.38|
|JPL79|5.90%／5.50%|0.50%／-0.16%|5.86%／5.73%|1871／1871|41.77／41.45|
|JPL87|3.16%／3.38%|-2.69%／-3.21%|3.38%／3.24%|1870／1873|41.58／41.29|
|JPL24|-33.76%／-30.82%|-11.32%／-10.95%|0.44%／0.36%|1876／1871|40.68／40.43|
|JPL62|-29.74%／-26.65%|-9.26%／-8.74%|0.83%／0.79%|1873／1869|40.68／40.41|

阶段收益为相对同窗正式版的累计终值差。以 2025-09-05 收盘为分界，982／318 期。后段可分的 126／252 期完整窗口为 2／1，证据不足。不能将时间差全部解释为 HYPE。原生 94 期为 2026-07-29 至 12-10 另行开账的合约成交模拟，与长窗重叠。移除首开限价的四条原生路径单独修正了旧适配器的默认开关，原始错误结果一并保留，仅用 native 目录的修订值。

主成本 JPL37 相对正式版净现金多 6,350 U，约 4,866 U 来自加密，1,383 U 来自 V7，101 U 来自第三仓。JPL87 加密和 V7 增加的现金被第三仓少赚约 6,199 U 抵消一部分。订单数只统计加密下单请求，不能解释为整个账户的真实成交笔数。相同预留现金对照逐期保持双核成交和调拨成本，以第三仓交易损益换现金，不假设资金再投。

## 四　执行和反证

|版本|等平均名义|延迟一期|换仓阻塞|第三仓半量|撤最佳|撤前三|
|---|---:|---:|---:|---:|---:|---:|
|JPL37|6.08%／5.27%|5.41%／5.50%|9.34%／8.78%|7.91%／7.26%|4.57%／4.00%|-0.26%／-0.90%|
|JPL48|2.92%／1.14%|2.52%／2.66%|6.80%／6.14%|5.34%／4.56%|1.84%／1.22%|-2.88%／-3.54%|
|JPL49|1.99%／2.55%|3.12%／3.43%|2.40%／2.33%|4.16%／3.57%|-2.25%／-2.39%|-6.37%／-6.61%|
|JPL79|-23.71%／-21.37%|11.82%／14.43%|8.27%／0.79%|-0.60%／-0.37%|-1.92%／-2.72%|-7.75%／-8.12%|
|JPL87|-17.72%／-15.51%|10.58%／13.29%|2.04%／-4.79%|-1.16%／-1.32%|未测／未测|未测／未测|
|JPL24|-41.26%／-38.39%|-31.80%／-28.04%|-38.64%／-33.81%|-33.92%／-31.16%|未测／未测|未测／未测|
|JPL62|-43.83%／-39.78%|-26.66%／-22.44%|-34.11%／-28.74%|-27.92%／-24.77%|未测／未测|未测／未测|

各列为相对同情景正式版的累计终值差。等名义按实际平均总名义降低较高侧的双核申请，重算全部库存和费用，允许误差 0.10 个百分点。额外延迟一期、加密卖量减半、第三仓半量、旧仓阻塞和去布油均分列。撤回按原 13 个阶段，在贡献最大的一段或前三段切回原规则后从头重算，双成本排序不同时交叉撤回并列最弱值。双核上游独立预热轨迹固定，持仓、成交和资金在同一账户中延续。全开和全关路径都与对应账本核对。

JPL37 与 JPL48 保留等敞口和撤最佳段优势，撤前三段后均落后。JPL79、JPL87 的等名义终值均明显落后，不能把名义差解释为择时收益。半量场景中部分版本仍有收盘决策压力达到 100% 的日期，审批后和成交后口径分列。即使零缺口也不能推断真实强平概率为零。

|版本|126 首|126 尾|252 首|252 尾|最大正段|前三正段|
|---|---:|---:|---:|---:|---:|---:|
|JPL37|80.00%／60.00%|60.00%／60.00%|80.00%／80.00%|80.00%／80.00%|30.71%／28.16%|78.71%／78.42%|
|JPL48|60.00%／50.00%|40.00%／50.00%|40.00%／40.00%|80.00%／80.00%|38.62%／35.68%|93.73%／92.99%|
|JPL49|60.00%／50.00%|40.00%／50.00%|40.00%／20.00%|40.00%／40.00%|41.35%／38.83%|96.12%／96.24%|
|JPL79|50.00%／50.00%|60.00%／60.00%|60.00%／60.00%|40.00%／40.00%|38.88%／40.89%|68.36%／69.24%|
|JPL87|50.00%／50.00%|50.00%／50.00%|40.00%／60.00%|40.00%／40.00%|34.86%／35.71%|68.98%／68.78%|
|JPL24|10.00%／20.00%|10.00%／10.00%|0.00%／0.00%|0.00%／0.00%|70.64%／53.66%|100.00%／100.00%|
|JPL62|10.00%／20.00%|10.00%／10.00%|0.00%／0.00%|0.00%／0.00%|71.50%／50.70%|100.00%／88.96%|

各项为相对正式 JYP06 的不重叠 Calmar 窗口胜率与正对数增量份额。按相同历史经济路径扣重，新族 88 条路径八块 PBO 为 35.71%，叠加可重建历史族后 179 条为 70.00%。上限为 20%。此前其他分支不能全部重建，按局部诊断处理。DSR 只衡量单条收益。504 期后隔离一期、每 126 期重选的严格减半组，后段终值比正式版低 32.92%／31.15%。拼接不含跨模型换仓成本。首轮参数与第二轮候选均在各轮回测前单独编号冻结，后轮已见前轮结果。缺邻域、独立前瞻和未完成反证均保留不足。没有候选通过验收，未改实盘和检阅。

## 五　复现

首次汇总遗漏 V7 诊断列，随后删除周期信号时未初始化启用状态，均在 screen-r2 修复，保留失败记录。JPL00 至 02 的已成路径由原归档续接。复现时从空的本轮输出目录直接运行修订版即可。完整历史重放依赖原 Quant 冻结输入和上游模块。

## 版本索引

Z8.JYP06@0.1.0、Z8.JPL00@0.1.0、Z8.JPL01@0.1.0、Z8.JPL02@0.1.0、Z8.JPL03@0.1.0、Z8.JPL04@0.1.0、Z8.JPL05@0.1.0、Z8.JPL06@0.1.0、Z8.JPL07@0.1.0、Z8.JPL08@0.1.0、Z8.JPL09@0.1.0、Z8.JPL10@0.1.0、Z8.JPL11@0.1.0、Z8.JPL12@0.1.0、Z8.JPL13@0.1.0、Z8.JPL14@0.1.0、Z8.JPL15@0.1.0、Z8.JPL16@0.1.0、Z8.JPL17@0.1.0、Z8.JPL18@0.1.0、Z8.JPL19@0.1.0、Z8.JPL20@0.1.0、Z8.JPL21@0.1.0、Z8.JPL22@0.1.0、Z8.JPL23@0.1.0、Z8.JPL24@0.1.0、Z8.JPL25@0.1.0、Z8.JPL26@0.1.0、Z8.JPL27@0.1.0、Z8.JPL28@0.1.0、Z8.JPL29@0.1.0、Z8.JPL30@0.1.0、Z8.JPL31@0.1.0、Z8.JPL32@0.1.0、Z8.JPL33@0.1.0、Z8.JPL34@0.1.0、Z8.JPL35@0.1.0、Z8.JPL36@0.1.0、Z8.JPL37@0.1.0、Z8.JPL38@0.1.0、Z8.JPL39@0.1.0、Z8.JPL40@0.1.0、Z8.JPL41@0.1.0、Z8.JPL42@0.1.0、Z8.JPL43@0.1.0、Z8.JPL44@0.1.0、Z8.JPL45@0.1.0、Z8.JPL46@0.1.0、Z8.JPL47@0.1.0、Z8.JPL48@0.1.0、Z8.JPL49@0.1.0、Z8.JPL50@0.1.0、Z8.JPL51@0.1.0、Z8.JPL52@0.1.0、Z8.JPL53@0.1.0、Z8.JPL54@0.1.0、Z8.JPL55@0.1.0、Z8.JPL56@0.1.0、Z8.JPL57@0.1.0、Z8.JPL58@0.1.0、Z8.JPL59@0.1.0、Z8.JPL60@0.1.0、Z8.JPL61@0.1.0、Z8.JPL62@0.1.0、Z8.JPL63@0.1.0、Z8.JPL64@0.1.0、Z8.JPL65@0.1.0、Z8.JPL66@0.1.0、Z8.JPL67@0.1.0、Z8.JPL68@0.1.0、Z8.JPL69@0.1.0、Z8.JPL70@0.1.0、Z8.JPL71@0.1.0、Z8.JPL72@0.1.0、Z8.JPL73@0.1.0、Z8.JPL74@0.1.0、Z8.JPL75@0.1.0、Z8.JPL76@0.1.0、Z8.JPL77@0.1.0、Z8.JPL78@0.1.0、Z8.JPL79@0.1.0、Z8.JPL80@0.1.0、Z8.JPL81@0.1.0、Z8.JPL82@0.1.0、Z8.JPL83@0.1.0、Z8.JPL84@0.1.0、Z8.JPL85@0.1.0、Z8.JPL86@0.1.0、Z8.JPL87@0.1.0、Z8.JPL88@0.1.0

Z8.JPL-screen-r2@0.1.0、Z8.JPL-z8-jpl-half@0.1.0、Z8.JPL-z8-jpl-middle@0.1.0、Z8.JPL-third@0.1.0、Z8.JPL-flat@0.1.0、Z8.JPL-budget@0.1.0、Z8.JPL-native@0.1.0、Z8.JPL-check-JPL37@0.1.0、Z8.JPL-check-JPL48@0.1.0、Z8.JPL-check-JPL49@0.1.0、Z8.JPL-check-JPL79@0.1.0、Z8.JPL-check-JPL87@0.1.0、Z8.JPL-check-JPL24@0.1.0、Z8.JPL-check-JPL62@0.1.0、Z8.JPL-drop-JPL37@0.1.0、Z8.JPL-drop-JPL48@0.1.0、Z8.JPL-drop-JPL49@0.1.0、Z8.JPL-drop-JPL79@0.1.0、Z8.JPL-bridge@0.1.0、Z8.JPL-review@0.1.0、Z8.JPL-delivery@0.1.0


## 离线核对与重放顺序

保留 Git 原字节，在本目录执行 [verify.py](verify.py)。Python 和 NumPy 可复核全部 318 份模拟账本及 8 份加密输入。新方案的正常路径 178 条，核对 89 组成本配对。JPL00 和历史等价路径单列。加密输入、成交、仓龄和逐日预留见 [数组清单](arrays.json)。已停止的两次导出仅保留协议与失败原因。

在历史 Quant 环境按原相对位置放入研究模块，数据和运行环境沿用 JYP06、JMS06—19、SV37—42 对应的冻结缓存。使用独立空输出目录，命令前缀为 python -B -m tools.soxs_template.z8_jpl_ 。

1. study_r2、budget、small half、small middle。
2. layer third、layer flat、bridge。
3. verify 分别带 JPL24、JPL37、JPL48、JPL49、JPL62。extra 分别带 JPL79、JPL87。
4. native，随后 withdraw 分别带 JPL37、JPL48、JPL49、JPL79。原生四个无首开限制版本使用修正输出。
5. audit、report。各次独立执行，冻结记录保留全部失败，不覆盖正式检阅。

<details><summary>研究模块和分项证据</summary>

- [data/local/soxs_template/backtest_catalog/z8-jpl-bridge_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-bridge_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-budget_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-budget_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl24_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl24_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl37_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl37_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl48_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl48_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl49_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl49_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl62_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl62_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl79_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl79_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl87_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-check-jpl87_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/JPL.binding.json](data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/JPL.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/JPL.html](data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/JPL.html)
- [data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-delivery_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl37_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl37_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl48_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl48_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl49_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl49_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl79_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-drop-jpl79_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-flat_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-flat_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-half_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-half_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-middle_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-middle_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-native_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-native_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-review_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-review_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-screen-r1_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-screen-r1_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-screen-r2_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-screen-r2_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-screen_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-screen_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jpl-third_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jpl-third_20261228/backtest_record.json)
- [data/local/soxs_template/research/z8-jpl-bridge_20261228/index.csv](data/local/soxs_template/research/z8-jpl-bridge_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-bridge_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-bridge_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-bridge_20261228/results.json](data/local/soxs_template/research/z8-jpl-bridge_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-budget_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-budget_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-budget_20261228/results.json](data/local/soxs_template/research/z8-jpl-budget_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl24_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl37_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl48_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl49_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl62_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl79_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/match.csv](data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/match.csv)
- [data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/results.json](data/local/soxs_template/research/z8-jpl-check-jpl87_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/candidates.json](data/local/soxs_template/research/z8-jpl-delivery_20261228/candidates.json)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/gates.csv](data/local/soxs_template/research/z8-jpl-delivery_20261228/gates.csv)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/inventory.csv](data/local/soxs_template/research/z8-jpl-delivery_20261228/inventory.csv)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-delivery_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/report.md](data/local/soxs_template/research/z8-jpl-delivery_20261228/report.md)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/results.json](data/local/soxs_template/research/z8-jpl-delivery_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-delivery_20261228/state.json](data/local/soxs_template/research/z8-jpl-delivery_20261228/state.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/results.csv](data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/results.csv)
- [data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/results.json](data/local/soxs_template/research/z8-jpl-drop-jpl37_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/results.csv](data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/results.csv)
- [data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/results.json](data/local/soxs_template/research/z8-jpl-drop-jpl48_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/results.csv](data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/results.csv)
- [data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/results.json](data/local/soxs_template/research/z8-jpl-drop-jpl49_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/results.csv](data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/results.csv)
- [data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/results.json](data/local/soxs_template/research/z8-jpl-drop-jpl79_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-flat_20261228/index.csv](data/local/soxs_template/research/z8-jpl-flat_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-flat_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-flat_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-flat_20261228/results.json](data/local/soxs_template/research/z8-jpl-flat_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-half_20261228/index.csv](data/local/soxs_template/research/z8-jpl-half_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-half_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-half_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-half_20261228/results.json](data/local/soxs_template/research/z8-jpl-half_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-middle_20261228/index.csv](data/local/soxs_template/research/z8-jpl-middle_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-middle_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-middle_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-middle_20261228/results.json](data/local/soxs_template/research/z8-jpl-middle_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-native_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-native_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-native_20261228/results.csv](data/local/soxs_template/research/z8-jpl-native_20261228/results.csv)
- [data/local/soxs_template/research/z8-jpl-native_20261228/results.json](data/local/soxs_template/research/z8-jpl-native_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-review_20261228/choices.csv](data/local/soxs_template/research/z8-jpl-review_20261228/choices.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/cycle.csv](data/local/soxs_template/research/z8-jpl-review_20261228/cycle.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/events.csv](data/local/soxs_template/research/z8-jpl-review_20261228/events.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/metrics.csv](data/local/soxs_template/research/z8-jpl-review_20261228/metrics.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/native.csv](data/local/soxs_template/research/z8-jpl-review_20261228/native.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/pbo.csv](data/local/soxs_template/research/z8-jpl-review_20261228/pbo.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-review_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-review_20261228/results.json](data/local/soxs_template/research/z8-jpl-review_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-review_20261228/robust.csv](data/local/soxs_template/research/z8-jpl-review_20261228/robust.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/screen.csv](data/local/soxs_template/research/z8-jpl-review_20261228/screen.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/walk.csv](data/local/soxs_template/research/z8-jpl-review_20261228/walk.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/windows.csv](data/local/soxs_template/research/z8-jpl-review_20261228/windows.csv)
- [data/local/soxs_template/research/z8-jpl-review_20261228/years.csv](data/local/soxs_template/research/z8-jpl-review_20261228/years.csv)
- [data/local/soxs_template/research/z8-jpl-screen-r1_20261228/failed_run.json](data/local/soxs_template/research/z8-jpl-screen-r1_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jpl-screen-r1_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-screen-r1_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-screen-r2_20261228/index.csv](data/local/soxs_template/research/z8-jpl-screen-r2_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-screen-r2_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-screen-r2_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-screen-r2_20261228/results.json](data/local/soxs_template/research/z8-jpl-screen-r2_20261228/results.json)
- [data/local/soxs_template/research/z8-jpl-screen_20261228/failed_run.json](data/local/soxs_template/research/z8-jpl-screen_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jpl-screen_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-screen_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-third_20261228/index.csv](data/local/soxs_template/research/z8-jpl-third_20261228/index.csv)
- [data/local/soxs_template/research/z8-jpl-third_20261228/protocol.json](data/local/soxs_template/research/z8-jpl-third_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jpl-third_20261228/results.json](data/local/soxs_template/research/z8-jpl-third_20261228/results.json)
- [research/z8-sv37-20261228/inventory.csv](research/z8-sv37-20261228/inventory.csv)
- [research/z8-sv37-20261228/versions.csv](research/z8-sv37-20261228/versions.csv)
- [tools/soxs_template/z8_jpl_audit.py](tools/soxs_template/z8_jpl_audit.py)
- [tools/soxs_template/z8_jpl_bridge.py](tools/soxs_template/z8_jpl_bridge.py)
- [tools/soxs_template/z8_jpl_budget.py](tools/soxs_template/z8_jpl_budget.py)
- [tools/soxs_template/z8_jpl_extra.py](tools/soxs_template/z8_jpl_extra.py)
- [tools/soxs_template/z8_jpl_layer.py](tools/soxs_template/z8_jpl_layer.py)
- [tools/soxs_template/z8_jpl_native.py](tools/soxs_template/z8_jpl_native.py)
- [tools/soxs_template/z8_jpl_report.py](tools/soxs_template/z8_jpl_report.py)
- [tools/soxs_template/z8_jpl_small.py](tools/soxs_template/z8_jpl_small.py)
- [tools/soxs_template/z8_jpl_study.py](tools/soxs_template/z8_jpl_study.py)
- [tools/soxs_template/z8_jpl_study_r1.py](tools/soxs_template/z8_jpl_study_r1.py)
- [tools/soxs_template/z8_jpl_study_r2.py](tools/soxs_template/z8_jpl_study_r2.py)
- [tools/soxs_template/z8_jpl_verify.py](tools/soxs_template/z8_jpl_verify.py)
- [tools/soxs_template/z8_jpl_withdraw.py](tools/soxs_template/z8_jpl_withdraw.py)
- [verify.py](verify.py)

</details>

[清单](manifest.json)