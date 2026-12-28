[交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/JLR.html) · [116 版结构与结果](data/local/soxs_template/research/z8-jlr-audit_20261228/screen.csv) · [双基线与时期](data/local/soxs_template/research/z8-jlr-audit_20261228/metrics.csv) · [风险缺口](data/local/soxs_template/research/z8-jlr-audit_20261228/breaches.csv) · [验收](data/local/soxs_template/research/z8-jlr-report_20261228/gates.csv) · [JLR96 配平](data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/matches.csv) · [逐段撤回](data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/omit.csv) · [配置](data/local/soxs_template/research/z8-jlr-report_20261228/variants.json) · [研究状态](data/local/soxs_template/research/z8-jlr-report_20261228/state.json) · [上轮](../z8-jpl-20261228/README.md)

# JPL37 重构 ｜ 20 组、32 项的代价

JLR96 在已见全窗同时守住了 JYP06 和 JPL37 两档年化与最大回撤。按原风险预留口径，JLR80 也达到四项数值门槛，但两档常态审批各有两个超线日。JLR96 在异常成交、分段、等敞口与撤回关键行情后均有明显反证。没有可靠晋升版本。正式 JYP06、并列 Z3 与默认仓位检阅保持原样。

## 一　同一账本的结果

|策略|结构／信号|年化|最大回撤|15%次数|20%次数|15%天数|年换手|
|---|---:|---:|---:|---:|---:|---:|---:|
|JYP06|40／71|351.87%／314.76%|22.69%／24.31%|8／9|1／2|101／131|41.05／40.80|
|JPL37|38／65|358.82%／320.49%|22.40%／24.02%|8／10|1／2|100／132|40.99／40.74|
|JLR34|36／62|359.85%／321.48%|22.40%／24.02%|8／10|1／2|100／132|40.80／40.57|
|JLR54|20／32|360.42%／319.81%|21.85%／23.74%|8／9|4／4|123／149|43.64／43.27|
|JLR65|20／32|357.95%／318.73%|22.07%／24.16%|8／9|4／4|132／171|43.95／43.62|
|JLR80|20／32|362.87%／322.28%|21.90%／23.74%|8／9|4／4|125／148|43.48／43.09|
|JLR90|20／32|362.12%／321.53%|21.90%／24.14%|8／9|4／4|131／165|43.64／43.27|
|JLR95|20／32|359.84%／319.30%|21.85%／23.74%|8／9|4／4|126／156|43.63／43.26|
|JLR96|20／32|362.72%／322.13%|21.90%／23.74%|8／9|4／4|126／152|43.48／43.09|

116 个登记版本含 JPL37 原样复算和各项拆解，其中 89 个达到规模要求，2 个全窗同时达到两基线的双成本收益与最大回撤要求。没有精简版在无 HYPE 与有 HYPE 两段分别做到这一点。JLR34 只换加密正常趋势控制，在两段均保住双基线，但仍有 36 组、62 项，且去掉末端上限只改变了入篮前 3 个目标日，保留为小样本对照。

全窗为 2021-10-06 至 2026-12-10，共 1,300 个纽约共同收益期。表内双数依次为主成本和压力成本。按固定 75,000 U 还原执行规模，以逐期净收益指数复合并按实际日期年化，另列现金盈亏。最大回撤按日历净值至高水位计算，恢复前高后才计新事件。Calmar、Sharpe、Sortino 及最差 5% 平均损失按共同收盘。沿用两档 10／30 基点、原资金费、调拨、库存和部分成交。UTC20 已完成日线结合美股共同收盘，北京 08 时首挂，分钟仅模拟成交。

压力成本下，JLR96 全期额外净现金较 JPL37 多约 4,406 U。加密少 1,596 U，V7 多 6,529 U，第三仓少 527 U。主成本相应为少 1,679、多 6,969、多 893 U。改善主要来自半导体。以共同市场 21／63 期周期归因，主成本修复和扩张阶段相对 JPL37 各少 3.49、3.72 个净对数点，转弱与收缩阶段各多 5.25、6.34 个。阶段归因受持仓延续影响。

## 二　从三仓到统一风险评估

|决策范围|正式 JYP06 组／项|母版 JPL37 组／项|JLR96 组／项|
|---|---:|---:|---:|
|加密正常趋势状态|10／14|8／11|6／8|
|半导体|13／25|13／22|10／17|
|第三仓与资金归还|12／24|12／24|1／2|
|组合风险与执行附加项|5／8|5／8|3／5|
|合计|40／71|38／65|20／32|

沿用上轮独立功能组与规则计数，不按代码行或原始特征数计。加密的 BTC 周期、非正常档、HYPE 独立打分、底部防守、314／355、基础 345、上游保护和成交底座不在分母。原三仓和半导体三本分账都保留。20 组相对正式版减半，相对 38 组母版精简 47.37%。

**木与火，统一趋势状态。** ETH、SOL 正常档共用相同的状态规则。突破两倍标准差且带宽扩张后进攻，守住中线就续持。普通弱势或放量破位共用低额度，背离进入更严格的暂停与解除。保留原共同止险和 BTC 相对强度分位轮换。移除正常档两套影子尾损和高位 RSI 限制。把普通退档和完全暂停合为单一冷却的 JLR01 反而损失大量上涨。保留两种动作的 JLR34 与母版目标只差三个日子，现有历史不足以证明被删的低频保险无用。

**火与金，重建深跌恢复。** 两个短模块保留周度、急震、天气、相对弱势和模型保护，SMH 方向保留顶部及泡沫约束。长均线下回撤不足 15% 时等待。保留原牛市 20%、熊市 40% 深跌分界，普通恢复需回到 20 日线上方并满足弱势、斜率和等待限制。从防守首次进入普通反弹按方向分账 33%、66%、99% 推进。原深跌进攻资格仍保留，JLR49 另测深跌也分步。上调普通进攻至原先研究过的 1.4 倍、在日线破位时降至 0.5 倍，进攻需原许可和 95% 总名义触发。该杠杆变化单独计入归因。HYPE 入篮后低于长线且回撤达到 15% 的行情仅一个连续区间。

**水，第三仓只做月度选择和定额。** 使用 LLY、GLD、SLV、BNO 四个长期有数据的品种，月度在原 195 正分中选强，无合格对象留现。不再给短历史 SPCX、ANT 独立试仓。限额为原评分强度乘 1.5 倍可用额度并受硬上限约束，原成交及小步推进保留。取消单独的热度、盈利追加、条件退款、多周期让位和首次限价。没有主动提前释放被动预留，因而第三仓平均实际名义由主成本 10.73% 升至 15.32%。这不是等风险替换。

**土与金，共用承载口径。** 保留 12 期压力加权均龄、双核投票、1.075 倍基础请求。去掉 WXC15 和对加密原始目标的独立折扣，按同一组合压力限制新申请。第三仓及加密沿用 80% 约束。V7 的 95% 线来自既有 85／90／95 反证上界，容许连带缩减留存申请。原申请仍在资金预留中，跨日风险只扣明确被拒的 V7 新增，未成交卖单、仓龄预留、已持义务不提前释放。若无法核实拒绝，按原申请上界诊断。JLR80 计原请求，JLR90 保留资金预留但只计获准目标和实持，JLR96 只去掉被拒的 V7 部分。此差别是事后修订。

## 三　市场分段与执行压力

|方案|无 HYPE 对 JYP06|无 HYPE 对 JPL37|有 HYPE 对 JYP06|有 HYPE 对 JPL37|原生对 JPL37|
|---|---:|---:|---:|---:|---:|
|JLR34|8.61%／7.80%|1.10%／1.16%|0.81%／0.81%|0.07%／0.07%|0.00%／0.00%|
|JLR54|-0.02%／-2.14%|-6.94%／-8.17%|10.21%／8.79%|9.40%／7.99%|7.82%／7.72%|
|JLR65|-2.68%／-3.95%|-9.41%／-9.87%|10.11%／9.38%|9.30%／8.57%|7.82%／7.72%|
|JLR80|1.02%／-0.77%|-5.96%／-6.88%|12.11%／10.61%|11.29%／9.79%|7.82%／7.72%|
|JLR90|0.26%／-1.56%|-6.68%／-7.63%|12.03%／10.47%|11.21%／9.65%|7.82%／7.72%|
|JLR96|0.85%／-0.95%|-6.12%／-7.05%|12.11%／10.61%|11.29%／9.79%|7.82%／7.72%|

以上均为累计终值差。2025-09-05 共同收盘分界，前 982、后 318 期。两个时间段同时包含市场环境变化，不能单独归因给 HYPE。入篮后 JLR96 最大回撤 21.90%／22.25%，同期 JPL37 为 19.75%／19.96%。入篮前最大回撤 21.66%／23.74%。全窗最大回撤较小掩盖了后段回撤恶化。原生 94 期为 2026-07-29 至 12-10 合约独立开账模拟，和长窗重叠。

|情景|日线决策后峰值|订单审批后峰值|收盘峰值|不扣被拒申请时的峰值|审批后缺口天数|
|---|---:|---:|---:|---:|---:|
|原时钟|97.28%／97.27%|97.65%／97.03%|95.41%／95.37%|102.85%／103.04%|0／0|
|延迟一期|99.45%／100.07%|98.97%／100.03%|96.40%／96.28%|103.55%／103.77%|0／1|
|换仓阻塞|97.28%／96.71%|97.71%／96.58%|95.78%／94.50%|102.48%／102.63%|0／0|
|加密卖量减半|101.99%／101.99%|100.54%／100.54%|96.73%／96.57%|104.70%／105.09%|1／1|
|第三仓半量|96.99%／96.98%|96.57%／96.56%|94.80%／94.79%|102.48%／102.88%|0／0|
|去布油|97.28%／97.27%|97.65%／97.03%|95.41%／95.37%|102.85%／103.04%|0／0|

决策后、订单审批后及收盘后按不同可见库存估算。按既有极端向量 1.3 倍、逐工具分档维持保证金、第三仓下跌 45% 和剩余名义 15% 保证金计价。峰值达到 100% 只表示压力缺口，不能换算为实际强平概率。不扣拒绝量一列是在当前路径上保留原申请的保守反证，不是可执行订单总额。JLR96 的加密半量场景在 2024-02-29 两档审批均超线，额外延迟一期的压力成本于 2025-09-12 再超线。JLR90 六情景审批和收盘均没有缺口，但压力回撤 24.14% 高于母版。

|方案|对 JYP06 配平|对 JPL37 配平|延迟一期|换仓阻塞|加密半量|第三仓半量|撤布油|
|---|---:|---:|---:|---:|---:|---:|---:|
|JLR34|6.75%／6.16%|1.17%／1.23%|4.00%／4.29%|-0.97%／0.78%|0.51%／0.52%|1.15%／1.19%|1.17%／1.23%|
|JLR54|-35.53%／-32.85%|-37.99%／-35.66%|11.07%／14.45%|4.86%／-3.92%|9.75%／7.79%|-3.74%／-3.76%|10.06%／7.42%|
|JLR65|-37.72%／-35.29%|-40.48%／-38.10%|10.77%／15.19%|0.96%／-9.14%|6.94%／5.50%|-5.49%／-5.49%|8.34%／7.39%|
|JLR80|-35.00%／-32.40%|-37.65%／-35.23%|16.46%／19.74%|7.63%／-0.08%|12.93%／10.99%|-2.81%／-2.70%|13.13%／10.74%|
|JLR90|-36.97%／-34.30%|-39.40%／-37.17%|17.54%／19.64%|6.25%／8.16%|12.75%／10.70%|-3.87%／-4.07%|12.19%／9.72%|
|JLR96|-35.03%／-32.46%|-37.68%／-35.28%|16.32%／19.17%|7.45%／-0.26%|12.83%／10.89%|-2.99%／-2.90%|12.94%／10.54%|

前两列是等平均名义重做三仓订单后的相对终值。其余列均对同情景 JPL37。配平只按名义误差调整高侧双核基础申请，最多四次，容差 0.10 个百分点。保持上游时钟和资金约束，释放的额度也会影响第三仓。另以不改变成交路径、按平均总名义配入无息现金的整体归因复核，JLR96 对 JPL37 终值仍低 24.69%／24.76%。同预留现金对照保留双核调拨和成交，只把第三仓交易收益换为零。调拨费用归 V7。所有模型使用同一冻结历史，不能用于收益承诺。

## 四　过拟合与反证

|方案|126 首|126 尾|252 首|252 尾|最大正段|前三正段|扣前三段|
|---|---:|---:|---:|---:|---:|---:|---:|
|JLR34|30.00%／20.00%|30.00%／20.00%|40.00%／40.00%|40.00%／40.00%|57.70%／55.34%|100.00%／100.00%|-0.00%／-0.00%|
|JLR54|30.00%／30.00%|50.00%／50.00%|60.00%／40.00%|40.00%／40.00%|36.01%／35.53%|82.28%／78.26%|-14.51%／-15.81%|
|JLR65|20.00%／30.00%|50.00%／40.00%|40.00%／40.00%|20.00%／20.00%|39.55%／34.92%|85.97%／77.22%|-18.04%／-18.29%|
|JLR80|40.00%／30.00%|70.00%／60.00%|60.00%／40.00%|40.00%／40.00%|35.00%／34.00%|80.41%／75.97%|-12.21%／-13.41%|
|JLR90|40.00%／30.00%|60.00%／40.00%|40.00%／40.00%|20.00%／20.00%|35.63%／33.47%|82.73%／75.32%|-13.10%／-14.31%|
|JLR96|40.00%／30.00%|70.00%／60.00%|60.00%／40.00%|40.00%／40.00%|35.00%／34.00%|80.41%／75.97%|-12.36%／-13.57%|

相对 JPL37 的不重叠窗口按两端对齐，扣前三仅剥离同步对数差额。另从原始状态完整重放，最大正贡献来自 2026-07-09 起的末段，撤该段后相对 JPL37 为 −3.14%／−5.19%，撤前三为 −13.48%／−14.55%。对正式 JYP06 撤最佳段后为 +2.11%／−0.85%，撤前三为 −7.74%／−10.74%。仓内信号各自预热、账户按当时持仓和余量连续回放。全开和全关对照均已核对原账。

本轮含两对照去重后 116 条经济路径，八块 PBO 27.14%。合并历史去重 293 条为 67.14%，高于 20% 上限。历史搜索族不完整，均为局部诊断。第 504 期起每 126 期按已实现双成本中较低的 Calmar 扩窗重选，隔离一期。后段拼接 Calmar 26.98／23.94，低于母版 30.26／26.89。只看固定 JLR96 为 28.47／24.94。DSR 反映自身收益，无法单独验证相对价值。无独立前瞻，不改变登记。

## 五　证据边界

半导体日级代理与第三仓次开代理沿用原冻结口径。首次行业重建部分日期新工具没有原持仓，无法通过目标比值恢复许可。原始缺失未填零。补算先复现 Z3 全部 1,301 个当日目标，按前一收盘的许可、已有重合与限制因子核算新工具。补算仅当日使用，后续上游状态继续冻结。首轮结果属条件反事实。最终 JLR96 所用 guarded 行业路径两档均无缺失工具，未依赖补算。许可校验两次失败及跨日原申请日志两次失败均保留，修订后复算。所有版本只在独立研究目录。

## 版本和组件索引

Z8.JYP06@0.1.0、Z8.JPL37@0.1.0、Z8.JLR01@0.1.0、Z8.JLR02@0.1.0、Z8.JLR03@0.1.0、Z8.JLR04@0.1.0、Z8.JLR05@0.1.0、Z8.JLR06@0.1.0、Z8.JLR07@0.1.0、Z8.JLR08@0.1.0、Z8.JLR09@0.1.0、Z8.JLR10@0.1.0、Z8.JLR11@0.1.0、Z8.JLR12@0.1.0、Z8.JLR01-Z15@0.1.0、Z8.JLR01-Z25@0.1.0、Z8.JLR01-D10@0.1.0、Z8.JLR01-D20@0.1.0、Z8.JLR01-C1@0.1.0、Z8.JLR01-C5@0.1.0、Z8.JLR01-V1@0.1.0、Z8.JLR01-V3@0.1.0、Z8.JLR00@0.1.0、Z8.JLR-C@0.1.0、Z8.JLR-V@0.1.0、Z8.JLR-T@0.1.0、Z8.JLR-R@0.1.0、Z8.JLR-CV@0.1.0、Z8.JLR-CT@0.1.0、Z8.JLR-VT@0.1.0、Z8.JLR13@0.1.0、Z8.JLR14@0.1.0、Z8.JLR15@0.1.0、Z8.JLR16@0.1.0、Z8.JLR17@0.1.0、Z8.JLR18@0.1.0、Z8.JLR19@0.1.0、Z8.JLR20@0.1.0、Z8.JLR21@0.1.0、Z8.JLR22@0.1.0、Z8.JLR23@0.1.0、Z8.JLR24@0.1.0、Z8.JLR25@0.1.0、Z8.JLR26@0.1.0、Z8.JLR27@0.1.0、Z8.JLR28@0.1.0、Z8.JLR29@0.1.0、Z8.JLR30@0.1.0、Z8.JLR31@0.1.0、Z8.JLR32@0.1.0、Z8.JLR33@0.1.0、Z8.JLR34@0.1.0、Z8.JLR35@0.1.0、Z8.JLR36@0.1.0、Z8.JLR37@0.1.0、Z8.JLR38@0.1.0、Z8.JLR39@0.1.0、Z8.JLR40@0.1.0、Z8.JLR41@0.1.0、Z8.JLR42@0.1.0、Z8.JLR43@0.1.0、Z8.JLR44@0.1.0、Z8.JLR45@0.1.0、Z8.JLR46@0.1.0、Z8.JLR47@0.1.0、Z8.JLR48@0.1.0、Z8.JLR49@0.1.0、Z8.JLR50@0.1.0、Z8.JLR51@0.1.0、Z8.JLR52@0.1.0、Z8.JLR53@0.1.0、Z8.JLR54@0.1.0、Z8.JLR55@0.1.0、Z8.JLR56@0.1.0、Z8.JLR57@0.1.0、Z8.JLR58@0.1.0、Z8.JLR59@0.1.0、Z8.JLR60@0.1.0、Z8.JLR61@0.1.0、Z8.JLR62@0.1.0、Z8.JLR63@0.1.0、Z8.JLR64@0.1.0、Z8.JLR65@0.1.0、Z8.JLR66@0.1.0、Z8.JLR67@0.1.0、Z8.JLR68@0.1.0、Z8.JLR69@0.1.0、Z8.JLR70@0.1.0、Z8.JLR71@0.1.0、Z8.JLR72@0.1.0、Z8.JLR73@0.1.0、Z8.JLR74@0.1.0、Z8.JLR75@0.1.0、Z8.JLR76@0.1.0、Z8.JLR77@0.1.0、Z8.JLR78@0.1.0、Z8.JLR79@0.1.0、Z8.JLR80@0.1.0、Z8.JLR81@0.1.0、Z8.JLR82@0.1.0、Z8.JLR83@0.1.0、Z8.JLR84@0.1.0、Z8.JLR85@0.1.0、Z8.JLR86@0.1.0、Z8.JLR87@0.1.0、Z8.JLR88@0.1.0、Z8.JLR89@0.1.0、Z8.JLR90@0.1.0、Z8.JLR91@0.1.0、Z8.JLR92@0.1.0、Z8.JLR93@0.1.0、Z8.JLR94@0.1.0、Z8.JLR95@0.1.0、Z8.JLR96@0.1.0、Z8.JLR97@0.1.0、Z8.JLR98@0.1.0、Z8.JLR99@0.1.0、Z8.JLR100@0.1.0、Z8.JLR-V-bare@0.1.0、Z8.JLR-V-confirm@0.1.0、Z8.JLR-V-cycle@0.1.0、Z8.JLR-V-early@0.1.0、Z8.JLR-V-hi@0.1.0、Z8.JLR-V-lo@0.1.0、Z8.JLR-V-rebound@0.1.0、Z8.JLR-V-simple@0.1.0、Z8.JLR-V-slope@0.1.0、Z8.JLR-V-slow@0.1.0、Z8.JLR-C-clear@0.1.0、Z8.JLR-C-div@0.1.0、Z8.JLR-C-fast@0.1.0、Z8.JLR-C-five@0.1.0、Z8.JLR-C-link@0.1.0、Z8.JLR-C-price@0.1.0、Z8.JLR-C-pulse@0.1.0、Z8.JLR-C-risk@0.1.0、Z8.JLR-C-simple@0.1.0、Z8.JLR-C-slow@0.1.0、Z8.JLR-C-tail@0.1.0、Z8.JLR-quota@0.1.0、Z8.JLR-V-deeper@0.1.0、Z8.JLR-V-light@0.1.0、Z8.JLR-V-lower@0.1.0、Z8.JLR-V-proxy@0.1.0、Z8.JLR-V-stay@0.1.0、Z8.JLR-V2-base@0.1.0、Z8.JLR-V2-deep@0.1.0、Z8.JLR-V2-focus@0.1.0、Z8.JLR-V2-fresh@0.1.0、Z8.JLR-V2-gas@0.1.0、Z8.JLR-V2-patient@0.1.0、Z8.JLR-V2-plain@0.1.0、Z8.JLR-V2-quick@0.1.0、Z8.JLR-V2-raw@0.1.0、Z8.JLR-C2-nobtc@0.1.0、Z8.JLR-C2-pin@0.1.0、Z8.JLR-C2-short@0.1.0、Z8.JLR-C2-two@0.1.0、Z8.JLR-C2-union@0.1.0、Z8.JLR-C2-weak@0.1.0、Z8.JLR-V3-defend@0.1.0、Z8.JLR-V3-firm@0.1.0、Z8.JLR-V3-guarded@0.1.0、Z8.JLR-V3-macro@0.1.0、Z8.JLR-V3-retake@0.1.0、Z8.JLR-V3-unchanged@0.1.0

Z8.JLR-semis@0.1.0、Z8.JLR-trend@0.1.0、Z8.JLR-permission-r2@0.1.0、Z8.JLR-proxy@0.1.0、Z8.JLR-recovery@0.1.0、Z8.JLR-states@0.1.0、Z8.JLR-bear@0.1.0、Z8.JLR-combined-0@0.1.0、Z8.JLR-combined-1@0.1.0、Z8.JLR-joint-0@0.1.0、Z8.JLR-joint-1@0.1.0、Z8.JLR-shared-0@0.1.0、Z8.JLR-shared-1@0.1.0、Z8.JLR-origin@0.1.0、Z8.JLR-keep@0.1.0、Z8.JLR-separate@0.1.0、Z8.JLR-net@0.1.0、Z8.JLR-check-JLR34@0.1.0、Z8.JLR-check-JLR54@0.1.0、Z8.JLR-check-JLR65@0.1.0、Z8.JLR-check-JLR80@0.1.0、Z8.JLR-check-JLR90@0.1.0、Z8.JLR-check-JLR96@0.1.0、Z8.JLR-drop-JYP06@0.1.0、Z8.JLR-drop-JPL37@0.1.0、Z8.JLR-audit@0.1.0、Z8.JLR-report@0.1.0


## 复现

保存本目录 Git 原始字节，Python 和 NumPy 运行 [verify.py](verify.py) 核对全部账本与输入、双成本筛选、分段收益和撤回。上轮基线可使用 [JPL 校验](../z8-jpl-20261228/verify.py) 和 [JYP06 登记](../z8-j01-20261225/Z8-JYP06-official.md) 复核。本轮清单覆盖已完成的试验和失败记录，不包含私人账户或密钥。

完整历史重放需 Quant 冻结缓存、此前 JPL 与 SV37 模块，保留原目录关系。从本轮空的输出目录开始，模块前缀为 python -B -m tools.soxs_template.z8_jlr_，后续依次为下列模块名与参数。已失败的初版不用于汇总。

1. sector、trend、proxy、permit_r2、combined 0、combined 1。
2. recovery、states、joint 0、joint 1、bear、shared 0、shared 1。
3. exposure_r1 auth、exposure_r1 keep、separate、net。
4. extend 后分别指定 JLR34、JLR54、JLR65、JLR80、JLR90、JLR96。drop 后分别指定 JYP06、JPL37。
5. audit、report。风险条件、版本及各次冻结范围见下方各协议。

<details><summary>可复算代码、协议和逐项明细</summary>

- [data/local/soxs_template/backtest_catalog/z8-jlr-audit_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-audit_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-authorized-r1_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-authorized-r1_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-authorized_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-authorized_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-bear_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-bear_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr34_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr34_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr54_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr54_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr65_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr65_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr80_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr80_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr90_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr90_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr96_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-check-jlr96_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-funds_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-funds_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-joint_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-joint_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-main_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-main_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-net_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-net_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-other_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-other_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-paired-alt_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-paired-alt_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-paired_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-paired_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-permission-r1_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-permission-r1_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-permission-r2_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-permission-r2_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-permission_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-permission_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-proxy_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-proxy_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-recovery_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-recovery_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/JLR.binding.json](data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/JLR.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/JLR.html](data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/JLR.html)
- [data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-report_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-semis_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-semis_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-separate_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-separate_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-states_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-states_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-strict-r1_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-strict-r1_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-strict_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-strict_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-trend_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-trend_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-withdraw-jpl37_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-withdraw-jpl37_20261228/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jlr-withdraw-jyp06_20261228/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jlr-withdraw-jyp06_20261228/backtest_record.json)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/annual.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/annual.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/breaches.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/breaches.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/cash_match.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/cash_match.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/cycles.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/cycles.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/events.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/events.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/metrics.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/metrics.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/native.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/native.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/pbo.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/pbo.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-audit_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/results.json](data/local/soxs_template/research/z8-jlr-audit_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/robust.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/robust.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/screen.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/screen.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/splits.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/splits.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/walk.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/walk.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/wf.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/wf.csv)
- [data/local/soxs_template/research/z8-jlr-audit_20261228/windows.csv](data/local/soxs_template/research/z8-jlr-audit_20261228/windows.csv)
- [data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/index.csv](data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/results.json](data/local/soxs_template/research/z8-jlr-authorized-r1_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-authorized_20261228/failed_run.json](data/local/soxs_template/research/z8-jlr-authorized_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jlr-authorized_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-authorized_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-bear_20261228/index.csv](data/local/soxs_template/research/z8-jlr-bear_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-bear_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-bear_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-bear_20261228/results.json](data/local/soxs_template/research/z8-jlr-bear_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr34_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr54_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr65_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr80_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr90_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/matches.csv](data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/matches.csv)
- [data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/results.json](data/local/soxs_template/research/z8-jlr-check-jlr96_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-funds_20261228/index.csv](data/local/soxs_template/research/z8-jlr-funds_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-funds_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-funds_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-funds_20261228/results.json](data/local/soxs_template/research/z8-jlr-funds_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-joint_20261228/index.csv](data/local/soxs_template/research/z8-jlr-joint_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-joint_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-joint_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-joint_20261228/results.json](data/local/soxs_template/research/z8-jlr-joint_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-main_20261228/index.csv](data/local/soxs_template/research/z8-jlr-main_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-main_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-main_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-main_20261228/results.json](data/local/soxs_template/research/z8-jlr-main_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-net_20261228/index.csv](data/local/soxs_template/research/z8-jlr-net_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-net_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-net_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-net_20261228/results.json](data/local/soxs_template/research/z8-jlr-net_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-other_20261228/index.csv](data/local/soxs_template/research/z8-jlr-other_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-other_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-other_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-other_20261228/results.json](data/local/soxs_template/research/z8-jlr-other_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-paired-alt_20261228/index.csv](data/local/soxs_template/research/z8-jlr-paired-alt_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-paired-alt_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-paired-alt_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-paired-alt_20261228/results.json](data/local/soxs_template/research/z8-jlr-paired-alt_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-paired_20261228/index.csv](data/local/soxs_template/research/z8-jlr-paired_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-paired_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-paired_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-paired_20261228/results.json](data/local/soxs_template/research/z8-jlr-paired_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-permission-r1_20261228/failed_run.json](data/local/soxs_template/research/z8-jlr-permission-r1_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jlr-permission-r1_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-permission-r1_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-permission-r2_20261228/index.csv](data/local/soxs_template/research/z8-jlr-permission-r2_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-permission-r2_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-permission-r2_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-permission-r2_20261228/results.json](data/local/soxs_template/research/z8-jlr-permission-r2_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-permission_20261228/failed_run.json](data/local/soxs_template/research/z8-jlr-permission_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jlr-permission_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-permission_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-proxy_20261228/index.csv](data/local/soxs_template/research/z8-jlr-proxy_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-proxy_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-proxy_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-proxy_20261228/results.json](data/local/soxs_template/research/z8-jlr-proxy_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-recovery_20261228/index.csv](data/local/soxs_template/research/z8-jlr-recovery_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-recovery_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-recovery_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-recovery_20261228/results.json](data/local/soxs_template/research/z8-jlr-recovery_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-report_20261228/gates.csv](data/local/soxs_template/research/z8-jlr-report_20261228/gates.csv)
- [data/local/soxs_template/research/z8-jlr-report_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-report_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-report_20261228/report.md](data/local/soxs_template/research/z8-jlr-report_20261228/report.md)
- [data/local/soxs_template/research/z8-jlr-report_20261228/results.json](data/local/soxs_template/research/z8-jlr-report_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-report_20261228/state.json](data/local/soxs_template/research/z8-jlr-report_20261228/state.json)
- [data/local/soxs_template/research/z8-jlr-report_20261228/variants.json](data/local/soxs_template/research/z8-jlr-report_20261228/variants.json)
- [data/local/soxs_template/research/z8-jlr-semis_20261228/index.csv](data/local/soxs_template/research/z8-jlr-semis_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-semis_20261228/missing.csv](data/local/soxs_template/research/z8-jlr-semis_20261228/missing.csv)
- [data/local/soxs_template/research/z8-jlr-semis_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-semis_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-semis_20261228/results.json](data/local/soxs_template/research/z8-jlr-semis_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-semis_20261228/support.csv](data/local/soxs_template/research/z8-jlr-semis_20261228/support.csv)
- [data/local/soxs_template/research/z8-jlr-separate_20261228/index.csv](data/local/soxs_template/research/z8-jlr-separate_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-separate_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-separate_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-separate_20261228/results.json](data/local/soxs_template/research/z8-jlr-separate_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-states_20261228/diff.csv](data/local/soxs_template/research/z8-jlr-states_20261228/diff.csv)
- [data/local/soxs_template/research/z8-jlr-states_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-states_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-states_20261228/results.json](data/local/soxs_template/research/z8-jlr-states_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-strict-r1_20261228/index.csv](data/local/soxs_template/research/z8-jlr-strict-r1_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-strict-r1_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-strict-r1_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-strict-r1_20261228/results.json](data/local/soxs_template/research/z8-jlr-strict-r1_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-strict_20261228/failed_run.json](data/local/soxs_template/research/z8-jlr-strict_20261228/failed_run.json)
- [data/local/soxs_template/research/z8-jlr-strict_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-strict_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-trend_20261228/index.csv](data/local/soxs_template/research/z8-jlr-trend_20261228/index.csv)
- [data/local/soxs_template/research/z8-jlr-trend_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-trend_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-trend_20261228/results.json](data/local/soxs_template/research/z8-jlr-trend_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-trend_20261228/support.csv](data/local/soxs_template/research/z8-jlr-trend_20261228/support.csv)
- [data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/omit.csv](data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/omit.csv)
- [data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/results.json](data/local/soxs_template/research/z8-jlr-withdraw-jpl37_20261228/results.json)
- [data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/omit.csv](data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/omit.csv)
- [data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/protocol.json](data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/protocol.json)
- [data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/results.json](data/local/soxs_template/research/z8-jlr-withdraw-jyp06_20261228/results.json)
- [tools/soxs_template/z8_jlr_audit.py](tools/soxs_template/z8_jlr_audit.py)
- [tools/soxs_template/z8_jlr_bear.py](tools/soxs_template/z8_jlr_bear.py)
- [tools/soxs_template/z8_jlr_check.py](tools/soxs_template/z8_jlr_check.py)
- [tools/soxs_template/z8_jlr_combined.py](tools/soxs_template/z8_jlr_combined.py)
- [tools/soxs_template/z8_jlr_core.py](tools/soxs_template/z8_jlr_core.py)
- [tools/soxs_template/z8_jlr_drop.py](tools/soxs_template/z8_jlr_drop.py)
- [tools/soxs_template/z8_jlr_exposure.py](tools/soxs_template/z8_jlr_exposure.py)
- [tools/soxs_template/z8_jlr_exposure_r1.py](tools/soxs_template/z8_jlr_exposure_r1.py)
- [tools/soxs_template/z8_jlr_extend.py](tools/soxs_template/z8_jlr_extend.py)
- [tools/soxs_template/z8_jlr_joint.py](tools/soxs_template/z8_jlr_joint.py)
- [tools/soxs_template/z8_jlr_net.py](tools/soxs_template/z8_jlr_net.py)
- [tools/soxs_template/z8_jlr_permit.py](tools/soxs_template/z8_jlr_permit.py)
- [tools/soxs_template/z8_jlr_permit_r1.py](tools/soxs_template/z8_jlr_permit_r1.py)
- [tools/soxs_template/z8_jlr_permit_r2.py](tools/soxs_template/z8_jlr_permit_r2.py)
- [tools/soxs_template/z8_jlr_proxy.py](tools/soxs_template/z8_jlr_proxy.py)
- [tools/soxs_template/z8_jlr_recovery.py](tools/soxs_template/z8_jlr_recovery.py)
- [tools/soxs_template/z8_jlr_report.py](tools/soxs_template/z8_jlr_report.py)
- [tools/soxs_template/z8_jlr_sector.py](tools/soxs_template/z8_jlr_sector.py)
- [tools/soxs_template/z8_jlr_separate.py](tools/soxs_template/z8_jlr_separate.py)
- [tools/soxs_template/z8_jlr_shared.py](tools/soxs_template/z8_jlr_shared.py)
- [tools/soxs_template/z8_jlr_states.py](tools/soxs_template/z8_jlr_states.py)
- [tools/soxs_template/z8_jlr_trend.py](tools/soxs_template/z8_jlr_trend.py)
- [verify.py](verify.py)

</details>

[文件清单](manifest.json) · [账本清单](arrays.json)