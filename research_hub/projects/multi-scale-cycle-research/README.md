# 多尺度周期与资产定价研究

**2026-12-14 研究快照**　完成 R01–R204。历史预测信号 2 个版本 4 卡，前瞻确认 0，应用候选 0。研究使用本地冻结历史，前置记录 1 批，已评分 0。仅持久化派生证据、研究说明和代码。未改历史策略、生产服务、采集或订单。

[分主题比较](research-evidence.html) · [全部证据与脚本索引](INDEX.md) · [恢复状态与队列](state.json) · [继承审计](audit.md) · [机制与因子库](mechanisms.md) · [逐项实验账本](ledger.json) · [反证库](knowledge/) · [研究卡与应用状态](application.json)

## 公告时刻与已经发生的市场变化

[R156 新闻时刻](r156/releases.csv) · [R157 公告日更新](r157/conditional.csv) · [R158 同钟比较](r158/scores.csv)。美国 CPI 或就业发布日的盘前状态更新改善较大，但在同一时钟已知的位移与星期之外，发布指示本身没有增量。

## 成分、集中度与缺失

[R152 成分贡献](r152/parts.csv) · [R153 份额集中度](r153/concentration.csv) · [R154 风险上下界](r154/coverage.csv) · [R155 预测](r155/scores.csv)

剔除 BTC 和 ETH 后，2025 年每日合格交易对中位数为 394，按成交金额份额平方和的倒数折算仅 14.25。等权统计、固定原点成员并保留退市缺失的不确定性，主动交易方向仍未改善复杂模型。

## 流量与参与度

[R148 美国产品](r148/coverage.csv) · [R149 流量预测](r149/scores.csv) · [R150 成交核对](r150/sources.json) · [R151 扩散](r151/scores.csv)

ETF 代理输入的测试期过短。607 个历史交易对中，BTC、ETH 以外的交易笔数相对份额没有带来方向或篮子风险优势。成员数与报价成交集中度变化见[覆盖表](r150/coverage.csv)。

## 输入边界与成交活动

[R139 支持](r139/support.csv) · [R140 截断](r140/test.csv) · [R141 赔率变化](r141/phases.csv) · [R142 重叠反证](r142/state.md)

[R143 交易方向](r143/support.csv) · [R144 条件检验](r144/scores.csv) · [R145 活跃度](r145/activity.csv) · [R146 笔数](r146/scores.csv) · [R147 独立复核](r147/state.md)。ETH 成交额改善 1.60%，但校正后证据不足，且多退一日只剩 0.18%。

## 延长记录的风险警示

[SOXS 后段](r137/extension.csv)新增 15 个预测原点，DG 平均报 36.69%，实际 12 个触及，集中在 [5 天、2 组](r138/dates.csv)。[原始价核对](r138/audit.json)未发现与拆股日线的差异。样本不能支持调仓或简单上移概率。

[R133 显式时钟](r133/clocks.csv) · [R134 折间边界](r134/boundaries.csv) · [R135 外部追踪](r135/state.md) · [R136 跨档案](r136/checks.json)。52 份原文件未记录训练终点，已在离线重跑期间独立记录其拟合切片，保留前后哈希核验。不能将本检查解释为历史逐笔数据及时到达的证明。

## SOXS · 存续空头与盘前位置

[存续一日更新卡](cards/ORIGINAL-PRE-SOXS.md) · [R121 早盘覆盖](r121/timing.csv) · [R122 按组](r122/clusters.csv) · [R123 反证](r123/coverage.csv) · [R124 时钟](r124/coverage.csv) · [R125 筛查](r125/scores.csv) · [R126 独立复核](r126/independent.json) · [R127 等价性](r127/controls.csv)

在第一个常规会话没有触线的前提下，下一次开盘前加已发生的位移，误差比前夜低约 12%，却略高于同一时刻直接按最新价格重算风险线距离的对手。保持原始锚与更新信息都重要，不能当作额外市场预测优势。

## SOXS · 盘前状态更新

**纽约时间 09:20，加入 09:15 前已经发生的价格变化，两个模型对原五日风险的 Brier 分别降低 8.83% 和 8.66%。** 仅是从上一日收盘推进到开盘前的信息更新。2026 年已评分部分仍低估约 6.40 个百分点。未取得历史实收时间，不形成交易条件。

[状态更新卡](cards/PRE-UPDATE-SOXS.md) · [R99 覆盖](r99/quality.csv) · [R100 发现](r100/risk.csv) · [R101 振幅拒绝](r101/scores.csv) · [R102 独立结果](r102/independent.json) · [R103 归因](r103/contribution.csv)

[R95 计价审计](r95/gaps.csv) · [R96 风险](r96/scores.csv) · [R97 半小时分量](r97/targets.csv) · [R98 VXN](r98/scores.csv)。跨平台报价和滞后期权信号均未胜强对手。

[R104 延迟情景](r104/delay.csv) · [R105 VWAP](r105/scores.csv) · [R106 时钟](r106/coverage.csv) · [R107 亚洲信息](r107/scores.csv)。948 个共同日期在三个截止时点均改善，低笔数组缺可比样本。盘前柱成交重心与台湾三股相对表现均未提供独立增量。

## 严重度与信息重复

[R117 最大损失](r117/severity.csv) · [R118 预测对比](r118/comparison.csv) · [R119 复核](r119/state.md) · [R120 排序](r120/rank.csv)。未越线的窗口仍占正部最大损失之和的 43.59%。盘前触及概率和严重度估计的排序相关 0.99934，不能作为两条独立信息。

[R115 公告日期与核对](r115/sources.csv) · [R116 行业相对定价](r116/diagnosis.csv)。151 个已知公告日期、144 个金额与日期同时合格的月份。美股评分只余 46 个分离窗口，营收变化没有胜过零回报假设。

## 校准与对手的限制

[R108 校准](r108/calibration.csv) · [R109 季度校正](r109/gains.csv) · [R110 跨链时点](r110/networks.csv) · [R111 存量检验](r111/scores.csv) · [R112 训练窗口](r112/intervals.csv) · [R113 误差归因](r113/components.csv) · [R114 基线核对](r114/comparison.csv)

重新估计概率刻度缩小了 2026 年的均值偏差，却增加全窗误差。对 BTC/ETH 方向，三组不同训练历史即使在相同日期评分，常数率最大相差 4.25 个百分点。冻结的三项输入都没有稳定胜过各自历史率。

## 杠杆资金与报告日期

[R128 共同空头路径](r128/overlap.json) · [R129 CFTC](r129/sources.csv) · [R130 筛查](r130/scores.csv) · [R131 隔离修正](r131/state.md) · [R132 支持](r132/support.csv)

ETH 杠杆持仓对复杂价格对手有改善，但 2026 年只有 39 个周度原点和 8 个阳性，仍不如历史率和趋势模型。独立实现发现并纠正了隔离期末的 18 行训练差异。

## 尚未评分的事前记录

[WEEK-DIRECT 1.0](r75/state.md) · [首次提交](https://github.com/chengquansen-comments/Quant/blob/63f6a74649f7a49d82e0ee7188e80407ea7be880/research_hub/projects/multi-scale-cycle-research/r75/predictions.csv) · [冻结](freeze75.md) · [校验](forward75.py)

四个资产共同使用 12 月 12 日收盘状态，预测 2026-12-15 至 21 各 UTC 日的对数振幅。七个期限、一个信息原点，不能视为 28 个独立事件。没有调度或自动采集。

[R76 成熟边界](r76/state.md) · [R77 原提交重算](r77/checks.csv) · [R78 同期限历史参照](r78/comparison.csv) · [分位](r78/quantiles.csv) · [协议](design77.md) · [计算](weeks78.py)

152 个历史周只用于说明同期限误差分布。完整星期相对周末二分的改善，BTC 与 ETH 分别为 3.55%、1.75%，SOL 与 BNB 为 0.04%、−0.60%。不能算新增独立验证。

## SOXS 的真实盘中风险

[R72 原线核算](r72/reset.csv) · [R73 状态对照](r73/scores.csv) · [R74 独立复核](r74/state.md) · [设计](design72.md) · [计算](barrier73.py) · [复核](review74.py)

在第 4 个会话结束仍未触及的 2,051 个窗口中，有 69 个最后一天触及原始线。重置为当次收盘的 15% 线会漏掉 55 个并错计 29 个。加入距原始线的距离降低误差，但这是已知状态。按波动率标准化的进一步增量未通过。

**231/515 个首次触及窗口在纽约时间 10:00 前就已越线。** 同日多窗口合并后，按 288 个不同触及日等权，平均比例为 42.74%。其中 70 个早触及窗口同时被 SOXS 日收和 SOXX 收盘代理遗漏。日线风险原点共 2,514 个，后续五会话均有完整 15 分钟数据的 2,291 个进入归因。以日线原点计价，不能把柱内触及当作成交。末柱收与日收不可互换。

[R66 来源](r66/checks.json) · [R67 时段](r67/state.md) · [R68 对账](r68/checks.json) · [R69 筛查](r69/scores.csv) · [R70 独立复核](r70/state.md) · [R71 日期聚类](r71/state.md) · [代理漏报](r71/sessions.csv)

当日 15 分钟实现波动对五日风险的改善从 1.07% 降到 0.53%，未胜简单对手。复算按 [sip67](sip67.py)、[anchor69](anchor69.py)、[validate70](validate70.py)、[review70](review70.py)、[cluster71](cluster71.py)。独立复核使用下方 SciPy 环境。

[R64 同申报资本支出](r64/coverage.csv) · [R65 相对回报](r65/diagnosis.csv) · [设计](design64.md) · [申报核对](spend64.py) · [估计](relative65.py)。七公司 178 个评分原点，资本支出增量未能改善行业相对回报预测。

## 首日与五日风险的区别

[R178 风险集](r178/training.csv) · [R179 累积曲线](r179/curves.csv) · [R180 独立复核](r180/state.md) · [R181 排序](r181/discrimination.csv)

按各日条件概率构造五日累计风险没有稳定改善。后段首日的 43 个事件仅 19 组。按事件日仅保留各自最早预测原点，第一次盘前更新对 AUROC 的改善从约 0.072 降至 0.015。

## 不同时区的盘中信息

[R171 时钟](r171/coverage.csv) · [R172 科技期权](r172/scores.csv) · [R173 分钟完整性](r173/quality.csv) · [R174 连续分量](r174/variation.csv) · [R175 评分](r175/scores.csv) · [R176 隔夜覆盖](r176/coverage.csv) · [R177 同钟增量](r177/scores.csv)

核对了 164 份交易所分钟压缩档。两币隔夜收益和 SOXS 盘前位移相关，但在 SOXS 已知位移上并未稳定改善五日风险或开盘半小时剩余波动。

## 数据制度与选样影响

[R164 误差分解](r164/sides.csv) · [R165 交易费用边界](r165/contrasts.csv) · [R166 分段](r166/decomposition.csv) · [R167 SKEW](r167/coverage.csv) · [R168 两种时钟](r168/scores.csv)

BTC 零费率前后，交易笔数及成交额相对 ETH 发生明显变化，不能把全部成交变化解释为资金需求。加入 SKEW 后，前收和盘前两类风险估计均未改善。

## 跨交易所的历史优势与衰减

[R159 数据核对](r159/labels.csv) · [R160 独立确认](r160/independent.json) · [R161 近期压力](r161/stress.csv)

保持 Binance 的预测不变，改用 Bitstamp USD 的同日标签，BTC 和 ETH 的原历史误差仍改善 20.67%、11.64%。但新增 52 日的反证也能在 Kraken 复现，不能将高度联动的市场视作独立成功。

[R162 上侧切片](r162/slices.csv) · [R163 分位损失](r163/pinball.csv) · [定义](design162.md)。用季度前已成熟的外推误差估计 90% 振幅上界，新增 52 天内四币的两套日历模型都未改善分位损失。原有典型振幅证据不支持下调极端风险预警。

## 近期反证优先

**四张卡均不进入应用。** [新增 52 天](r56/extension.csv)沿用第四季度开始时的参数，目标日 2026-10-22 至 12-12，全部发生在信号冻结之前。正值表示相对各自对手的对数振幅均方误差改善。

|卡片与对手|原复核 1,024 日|新增 52 日|去最佳周|去最差单日|
|---|---:|---:|---:|---:|
|[BTC](cards/WEEK-RANGE-BTC.md) 对无日历|+20.27%|−2.27%|−12.06%|+1.80%|
|[ETH](cards/WEEK-RANGE-ETH.md) 对无日历|+11.61%|−1.27%|−8.05%|+1.62%|
|[SOL](cards/DOW-TRANSFER-SOL.md) 对周末|+4.10%|+0.90%|−1.85%|+2.93%|
|[BNB](cards/DOW-TRANSFER-BNB.md) 对周末|+2.84%|+0.27%|−2.37%|+1.28%|

共同最差目标为 11 月 14 日。BTC 和 ETH 周末残差中位数均显示低估。删日与删周只检验敏感性，不能择优。原历史通过状态与近期不稳定同时保留。

[规则](design55.md) · [R55 数据核验](r55/checks.csv) · [R57 归因](r57/state.md) · [归档下载](archives55.py) · [外延复算](extend56.py) · [分段核算](drift57.py)

## 季度交割和链上支付压力

[R90 换约空档](r90/roll.csv) · [R91 风险](r91/scores.csv) · [R92 相对方向](r92/scores.csv) · [R93 链上断档](r93/gaps.csv) · [R94 费用](r94/scores.csv)

真实交割数据有 143 个计划日未取得相应日线，不以永续价格填补。七日手续费强度和定期价差均未达标。复算按[交割协议](design90.md)、[下载](delivery90.py)、[基差](basis92.py)、[链上协议](design93.md)、[费用](blockspace94.py)。

## 归因、内部结构与状态覆盖

[R79 日期加权](r79/weights.csv) · [R80 利息披露](r80/coverage.csv) · [R81 相对风险](r81/diagnosis.csv) · [R82 动态成分](r82/coverage.csv) · [R83 相关筛查](r83/scores.csv) · [R84 账本审计](r84/state.md)

[R85 路径频率](r85/scores.csv) · [R86 独立复核](r86/state.md) · [R87 误差归因](r87/error.csv) · [R88 状态覆盖](r88/coverage.csv) · [R89 条件偏差](r89/bias.csv)

按长期训练波动上四分位划组，BTC 1,018 个预测原点只选入 52 个。最近一年参照选入 307 个，但归属变化组内分离阳性不足。复算依次用 [日期](weight79.py)、[利息](coverage81.py)、[相关](common83.py)、[账本](audit84.py)、[路径](shape85.py)、[确认](validate86.py)、[独立复核](review86.py)、[归因](error87.py)、[覆盖](state89.py)。

## 交叉核对、货币市场与期权

[R58 跨交易所](r58/venues.csv) · [R59 隔夜价格](r59/coverage.csv) · [R60 风险筛选](r60/scores.csv) · [R61 上线日期](r61/state.md) · [R62 DVOL](r62/scores.csv) · [R63 独立复核](r63/state.md)

11 月四币共 120 条日线均可用小时行情复现，Kraken 的 USD 对照相关均超过 0.98。隔夜利差没有通过筛选，ETH DVOL 在复杂对手上未确认。复算顺序见 [R58](venues58.py)、[R59–60](money60.py)、[R61](options61.py)、[R62](options62.py)、[R63](validate63.py)、[复核](review63.py)。

## DOW-TRANSFER 1.0 · 相对周末二分的增量

[SOL 信号卡](cards/DOW-TRANSFER-SOL.md) · [BNB 信号卡](cards/DOW-TRANSFER-BNB.md) · [R31 延迟和完整星期](r31/lag.csv) · [R32 尾部限制](r32/state.md) · [R33 冻结](freeze33.md) · [独立复核](r33/state.md)

完整星期对已含周末的复杂模型，SOL、BNB 次日对数振幅均方误差再下降 **4.10%、2.84%**。BNB 2026 部分原点只剩 0.92%。四张卡共享日历机制，不能当作独立的四个信息源。BTC、ETH 的周末高振幅事件只有 3、6 个。无证据支持放宽风险约束。

## WEEK-RANGE 1.0 · 历史预测信号

[BTC 信号卡](cards/WEEK-RANGE-BTC.md) · [ETH 信号卡](cards/WEEK-RANGE-ETH.md) · [R28 发现](r28/scores.csv) · [R30 独立复核](r30/state.md)

同一组价格状态下，模型预测周末典型振幅较低。对 2024 年至 2026 年 10 月各 1,024 日，加入周末项让次日对数振幅均方误差相对复杂模型分别降低 **20.27%、11.61%**。未证明方向、极端风险或交易收益。两币不能当作两项独立机制。

[R29 开盘越线](r29/touch.csv) · [解释](r29/state.md)　SOXS 主情景 532 个触及窗口中 116 个首次触及日开盘已越线。

## 冻结篮子与成交活动

[R51 UTC 20 时](r51/scores.csv) · [R52 拆股量精度](r52/quality.csv) · [R53 参与度](r53/scores.csv) · [R54 独立复核](r54/state.md)

三腿篮子阶段仅两个年份，周末项未达到历史确认条件。SOXS 拆股量 421 行为零，SOXL 成交活动对直接风险的改善不到 1%。[设计](design51.md) · [周末冻结](freeze54.md) · [篮子](clock51.py) · [活动](activity53.py) · [迁移](validate54.py) · [复核](review54.py)

## 日历与隐含压力的反证

[R46 周历错位](r46/shifts.csv) · [R47 VXSMH 覆盖](r47/coverage.csv) · [R48 行业压力](r48/phases.csv) · [R49 预排休市](r49/dates.csv) · [R50 全窗评分](r50/scores.csv)

在七个连续两天分组中，周末解释力最强。美国预排休市项只有子集改善较大，未过全窗门槛。VXSMH 相对 VXN 的信号窗口不足一年。复算见[设计](design46.md)、[核算](specific48.py)、[休市设计](design49.md)、[计算](closure50.py)。

## 杠杆、信用和条件分位

- [R39 文件覆盖](r39/files.csv) · [R40 残差](r40/residuals.csv) · [支持限制](r40/state.md)。BTC 未平仓数量变化和意外下跌方向有弱关联，分方向事件不足。按 [协议](design39.md) 使用 [oi39.py](oi39.py) 读取币安公开归档，再用 [residual40.py](residual40.py) 核对哈希并复算。
- [R41 方向计数](r41/cells.csv) · [R42 分解](r42/residual.csv) · [R43 删块](r43/stress.csv)。两年期变化不等同于政策冲击，信用残差分方向事件不足。按 [设计](design41.md) 和[删除规则](design43.md)，依次运行 [separate42.py](separate42.py)、[block43.py](block43.py)。
- [R44 超限计数](r44/support.csv) · [R45 分位损失](r45/scores.csv)。缩短校准历史没有稳定改善。按[设计](design44.md)运行 [quantile45.py](quantile45.py)。

## 银行信贷与分钟数据的覆盖

[R198 早期调查](r198/sources.csv) · [R199 供求](r199/direction.csv) · [R200 分段](r200/contributions.csv) · [R201 末段占比](r201/scores.csv) · [R202 复核](r202/independent.json) · [R203 日档冲突](r203/comparison.csv) · [R204 传播](r204/omission.csv)

融资标准并非短端收益率的替代。2007Q3 至 2009Q2，5 个两年期利率下降季度均有银行标准净收紧。把日内实现波动分成三段，在 BTC 和 ETH 复核期未通过。

## 信用版本与数据修订

[R186 历史截面](r186/snapshots.csv) · [R187 评级差](r187/comparison.csv) · [R188 季度来源](r188/vintages.csv) · [R189 行业损失](r189/diagnosis.csv) · [R190 货币修订](r190/revisions.csv) · [R191 波动](r191/diagnostic.csv) · [R192 贡献拆分](r192/attribution.csv) · [R193 无效版本](r193/state.md)

银行供给、需求和短端共同可核对 66 季，尚无稳定增量。误用 M2 末版会使 ETH 误差与价格对手的相对关系反转。

[R194 延伸核对](r194/checks.csv) · [R195 时间分解](r195/difference.csv) · [R196 共同异常日](r196/shock.csv) · [R197 集中度](r197/state.md)。12 月 5 日是新增周末方差最大日，日历项相对对手失误最大日则是 11 月 14 日。

[离线复算](REPLAY.md) · [缓存复算记录](replay-audit.json)核验 R18–187 版本的 858 个项目跟踪文件。

## 校正范围与最低改善

[R182 检验清单](r182/p_values.csv) · [R183 重抽](r183/simulation.csv) · [R184 幅度](r184/margins.csv) · [R185 模拟误差](r185/detail.json)

将原始检验的校正范围临时扩展到 107 项存档比较，BNB 与第一次盘前更新的稳健性减弱。原有家族口径不变。这里未覆盖所有探索决策，不是整个研究项目的显著性校正。

## 证据重用

[R169 冻结谱系](r169/lineage.csv) · [R170 去重](r170/labels.csv) · [交叉表](r170/reuse.csv)。截至 R168 的 29 个 L2 判决共用 18 份冻结规则。25,925 行评分合并同币同目标日期的场所后只剩 14,714 个资产、目标和起止日期组合，仍有重叠。SOXS 8 项触及比较的 7,034 行来自 950 个原始窗口。

## 独立实现逐行核对

[R23、R30、R33、R36、R54、R63、R70、R74、R86、R102、R119、R126、R131、R147、R160、R180、R202 对账](reconciliation.json)共 23,239 行，按币种和目标分别比对，原点一致，R119 与 R202 的连续标签有浮点差异，见[高精度核对](r119/precision.json)。重复历史、关联资产不能把这些行当作相互独立。可在完成独立复算后运行 [reconcile.py](reconcile.py)。

## 跨市场风险

[R34 原始日程](r34/tentative.csv) · [R35 评分](r35/scores.csv) · [R36 独立复核](r36/state.md) · [R37 日期审计](r37/coverage.csv) · [R38 开盘前结果](r38/scores.csv)

预排会议日和 BTC 前一完整日收益均未能稳定改善 SOXS 的预测。最早的预告日期取当年之前公布的暂定日历，不以事后结果回写。开盘前的跨市场更新与前收盘时的预警需区别记录。

## 新证据与复现

|轮次|独立问题与结论|
|---|---|
|[18 公告](r18/state.md) · [配对](r18/pairs.csv) · [24 评分](r24/scores.csv)|90 对销售与产出，发现期 36 个可评分发布原点只有一次行业相对风险事件。|
|[19 预登记](r19/state.md) · [偏差分解](r19/drift.csv)|SOXX 组占比标准化后仍低估，分组稀疏。2027 尚无前瞻。|
|[20 版本](r20/state.md) · [修订](r20/revisions.csv)|六份美联储报告能验证修订，无法代替逐月首发。|
|[21 期权](r21/scores.csv) · [22 费率](r22/scores.csv) · [设计](design21.md)|六项均未通过，ETH 相对费率未胜 EWMA。|
|[23 冻结](freeze23.md) · [主计算](r23/results.json) · [独立 Agent](r23/independent.json) · [结论](r23/state.md)|ETH 费率差在三种对手上均恶化，拒绝。|
|[25 广度](r25/scores.csv) · [覆盖](r25/coverage.csv) · [产业与广度设计](design24.md)|动态参与度未改善 BTC、ETH 或相对方向，篮子不足。|
|[26 申报](r26/coverage.csv) · [评分](r26/scores.csv) · [27 位置](r27/positions.csv) · [反证](r27/state.md)|库存的季首正值未跨期维持。|

在下方原始归档复现后，按顺序用同一 $calc 运行 [industry18](industry18.py)、[drift19](drift19.py)、[revision20](revision20.py)、[signals21](signals21.py)、[conditional23](conditional23.py)、[participation24](participation24.py)、[phase27](phase27.py)。[输入](source18.py)锁定数据中心清单。R18 使用 [SIA 公告转录](r18/sia.csv)。R20 按[报告索引](r20/sources.csv)转录每表末 48 月到本地，列名见脚本。R21 首次运行读取 Cboe 公开 CSV，仅对研究窗内的输入核验哈希。R23 在下方 SciPy 环境另跑 [review23](review23.py)，最后执行 [update](update.py) 和 [verify](verify.py)。[完整代码目录](./)

第二阶段复算按 [design28](design28.md)、[design29](design29.md)、[freeze30](freeze30.md)、[design31](design31.md)、[freeze33](freeze33.md)、[design34](design34.md)、[freeze36](freeze36.md)、[design37](design37.md) 的测试族分开。

```powershell
foreach ($file in 'calendar28','opening29','validate30','stress31','transfer33','policy35','validate36','preopen38') {
    & $calc "$file.py"
    if ($LASTEXITCODE) { throw $file }
}
foreach ($file in 'review30','review33','review36') {
    & $calc "$file.py"
    if ($LASTEXITCODE) { throw $file }
}
python knowledge_v2.py
python catalog.py
python verify.py
```

## R01–17 的三个发现

1. **做空 SOXS 要直接测盘中损失。** 在真实拆股日线的 2,514 个重叠五日窗口，按 5% 年化借券与 3.6bp 回补费，初始单位空头损失触及 15% 的窗口为 532 个。若以 SOXX 同期收盘跌 5% 代替，会漏掉 162 个，另错计 5 个。仅用 SOXS 收盘也漏掉 150 个。五个分离相位各漏 27.78%–33.33%。这是风险口径比较，不能解读为提前量、成交损失或原账户表现。[核算与敏感性](r06/labels.json)
2. **对照强弱随时期变化。** 在近期三组历史复核里，单一不利方向波动率 Down 比五变量模型 B 的 Brier 低 1.67%–1.97%。但早期 SOXX 复核反向。2026 年至 10 月 14 日，Down 对 SOXX 平均报 18.84%，触及事件的原点占 28.43%。五个分离相位都低估。继续保留两个对手，不把较低的平均误差等同于概率可靠。[逐年误差](r09/attribution.csv) · [校准](r17/calibration.csv)
3. **宏观版本的选择会改变方向。** NFCI 四周变化在同一首发日重建与最终归档之间有 97/520 周严格反号。共同版本相对首版拼接能降低 SOXX 误差，但仍不如 B。HY 与 IG 同源首版历史较短，另一份长 HY 档仅能作代理。WSTS 的 486 个月回补资料只有四个历史存档时点。[版本](r11/vintages.csv) · [信用](r13/coverage.json) · [销售](r15/wsts.csv)

## 确认性历史复核与归档卡

改善为 1−候选 Brier/B 的 Brier，正值更好。每一项都在对应测试前提交规则。R04 与 R08 来自 25 项探索中的 3 个初筛入围项，R10 单独检验事后发现的基线排序。调整后 p 按各冻结检验族计算，不能解释为全项目搜索校正。

|研究卡|原点 / 分离标签|相对 B|调整后 p|决定|
|---|---:|---:|---:|---|
|[SOXX 五日振幅](cards/RANGE5-SOXX.md)|699 / 140|+0.883%|0.578|拒绝，未达 1%，依赖 2025 年|
|[SMH 五日振幅](cards/RANGE5-SMH.md)|699 / 140|−0.164%|0.578|拒绝，邻域同样不稳|
|[SOXS 冲高回落](cards/SOXS-EXCURSION.md)|949 / 190|−0.384%|1.000|拒绝，成本情景均负|
|[SOXX 下行波动迁移](cards/SOXX-DOWN30.md)|3,213 / 643|−0.154%|1.000|拒绝，早期 13 年仅 4 年正|

上述四个复核采用同一执行上下文的独立代码自审。第二实现用逐行标签、SciPy BFGS 和显式重抽区块检查主模型，共 5,560 条标签，预测概率偏差最大低于 6×10⁻⁹。没有第三方背书。相关 ETF 和重叠窗口不能当作独立观察。

## 每轮证据

|轮次|问题及结果|
|---|---|
|[01](r01/scores.csv) · [02](r02/scores.csv)|加密、利率、美元、股债相关、产业产出与金融条件。资金费率平均改善 3.14%，去最佳年后 −0.23%|
|[03](r03/scores.csv) · [04](r04/results.json)|振幅通过初筛后按[冻结规则](freeze04.md)复核失败|
|[05](r05/scores.csv)|Z2 1.3.0 原生篮子 1,921 日。三项均失败，BTC 相对方向去最佳年反向。[组成与换篮](design05.md)|
|[06](r06/labels.json) · [07](r07/scores.csv) · [08](r08/results.json)|真实 SOXS 标签、直接风险快筛与[确认规则](freeze08.md)|
|[09](r09/attribution.csv) · [10](r10/results.json)|基线归因及[不重叠早期迁移](freeze10.md)|
|[11](r11/vintages.csv) · [12](r12/scores.csv)|NFCI 首版、同版和末版的区别。禁止末版进入预测|
|[13](r13/coverage.json) · [14](r14/scores.csv) · [15](r15/wsts.csv)|长 HY 归档、信用与趋势背离均未过筛，WSTS 历史时点不足|
|[16](r16/state.md) · [17](r17/calibration.csv)|EBP 发布版本未核实，分离相位校准诊断|

## 复算

在本目录运行，需完整 Git 历史及本机原始研究档案。历史数据和交易资料不上传。采集快照变化会触发哈希拒绝，换源必须另建版本。主栈 Python 3.11、NumPy 2.4.6、pandas 3.0.6、DuckDB 1.5.6，复核另用 SciPy 1.17.1。裸仓库可用 Hub 的 jsonschema 环境做账本校验。basket_extract 需本机原生 Z2/JM8 及对应缓存，只离线运行。

```powershell
$repo = 'H:/Quant'
$local = "$repo/data/local"
$calc = "$local/data_center/.venv/Scripts/python.exe"
$old = "$local/ai_all_weather/market/raw/SOXX.json.gz"
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONUTF8 = '1'
& $calc extract.py "$local/data_center"
& $calc screen.py
& $calc macro.py
& $calc ranges.py "$local/data_center"
& $calc confirm.py
& $calc -B basket_extract.py $repo
& $calc basket.py
& $calc soxs.py "$local/data_center"
& $calc direct.py
& $calc validate_short.py
& $calc diagnostic.py
& $calc transfer.py $old
& $calc common.py
& $calc archive.py $local
& $calc calibration.py
& $calc catalog.py
$env:PYTHONPATH = "$local/ai_all_weather/.deps"
python review.py
python review_short.py
python review_transfer.py $old
python verify.py
```

每轮 rNN/state.md 记录当时结论和下一步，最新状态优先。首次筛选和对照定义见 [audit](audit.md)。源文件中 BTC20USDT、Z2ALTUSDT、RATIOUSDT 为内部序列名，分别指 UTC 20 时 BTC、冻结篮子和二者比值。记录级原点、模型预测和本地数据仅放在忽略的 .local 目录。本项目没有定时器、唤醒、外部消息或生产入口。
