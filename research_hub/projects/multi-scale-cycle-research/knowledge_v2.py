"""Versioned findings reference only commits at which evidence already exists."""
from update import put
def store(key,sha,claim,assets,dates,refs,conditions,exceptions,category="historical_description",agent=False):
    base="https://github.com/chengquansen-comments/Quant/blob/"+sha+"/research_hub/projects/multi-scale-cycle-research/"
    put_dir="knowledge/"+key
    from pathlib import Path
    Path(put_dir).mkdir(exist_ok=True)
    put(put_dir+"/v1.json",dict(protocol_version="1.0.0",project_id="multi-scale-cycle-research",knowledge_version="v1",
        knowledge_id=key,assets=assets,claim=claim,sources=[base+x for x in refs],category=category,
        evidence_grade="真实前置普通日，独立 Agent 复核" if key=="first-ordinary" else "已见历史，独立 Agent 复核" if agent else "已见历史，自审",conditions=conditions,
        counterexamples=exceptions,experiment_version="v1.0.0",data_window=dates,dependency=[]))

a="16f183fd69fa907b1154c2116cfd9204c79b154d"
b="4370d615099dc4bfb584dcfbbcafe8efa8fab1aa"
c="cc828f24e901e58b26a74fd8afc066e83beaa539"
d="fdea7591b424152ae2f3008628eeaca794693a9e"
store("fee-conditional",a,"相对费率在 ETH 发现期改善 B，后段未改善任何一个主要对手。",["ETHUSDT","BTCUSDT"],
    "2024-01-01..2026-10-14",["freeze23.md","r23/results.json","r23/independent.json"],
    ["七日任一收盘相对原点跌至少 7%","前一完整周的 ETH 减 BTC 结算费率"],["发现期 B +1.396%，但不如 EWMA"],
    "falsified_hypothesis",True)
store("calibration-composition",a,"按训练波动组占比重加权后，SOXX 的 Down 仍低估约 7.60 个百分点。",["SOXX","SOXS"],
    "2026-01-01..2026-10-14",["r19/state.md","r19/drift.csv"],["季度内两组均有支持时的描述分解"],
    ["SOXS 重加权偏差较小，但 2026Q2 低组只有 5 个原点"])
store("ebp-fsr",a,"六次报告截面之间，相邻报告的 186 个重叠月对照中有 7 次水平反号。",["EBP"],
    "2018-04..2026-09",["r20/revisions.csv","r20/sources.csv"],["同一个月可存在于多组对照，早期表精度有限"],
    ["差分方向反号只有 2 次，不能推断首版方向"])
store("inventory-phase",b,"库存的季首风险改善依赖位置，前 20 个交易日分位置比较的两段中位改善均负。",["SOXS"],
    "2020-07..2026-10",["r26/scores.csv","r27/positions.csv"],["事后固定七企业，至少四家同时有效"],
    ["前段季首有 16.41% 改善但只有五个阳性窗口"],"insufficient_evidence")
store("week-range",c,"在无日历的两类对手上加周末项，BTC、ETH 次日典型振幅误差均下降。",["BTCUSDT","ETHUSDT"],
    "2024-01-01..2026-10-20",["freeze30.md","r30/results.json","r30/independent.json","r32/scores.csv"],
    ["UTC 日线，log(log(H/L)) 均方误差","相同历史的两币相关"],
    ["二元模型不如完整星期","高振幅事件样本不足"],"seen_rolling_validation",True)
store("weekday-transfer",c,"相对周末模型，完整星期令 SOL、BNB 次日对数振幅均方误差下降 4.10%、2.84%。",
    ["SOLUSDT","BNBUSDT"],"2024-01-01..2026-10-20",["freeze33.md","r33/results.json","r33/independent.json"],
    ["同一交易所、UTC 日、两种基线"],["BNB 在 2026 年部分区间仅改善 0.92%"],"seen_rolling_validation",True)
store("first-touch-open",c,"532 个 SOXS 触及窗口中，116 个首次触及日开盘已达到损失线。",["SOXS"],
    "2016-10-13..2026-10-21",["design29.md","r29/touch.csv"],["R06 主情景，重叠窗口"],
    ["第一天触及的 80 个窗口中开盘仅 10 个"])
store("schedule-transfer",d,"预排政策会议在 SOXS 的发现期改善没有跨期维持。",["SOXS"],"2024-01..2026-10",
    ["r35/scores.csv","r36/results.json","r36/independent.json"],["提前公布的暂定日程，控制星期"],
    ["后段会议日子集改善约 4%，仅 22 个日期，整体窗口反向"],"insufficient_evidence",True)

e="04c391ea2686830d2041961d7c088dbf49439c7d"
f="cde2bb3513bcaa3fb8f7456ebd4de27af8f93c7a"
g="93dec7d1a13402e9e3049a6b27383eb0ad8c261c"
store("oi-week",e,"未平仓数量变化和 BTC 下跌概率残差的相关在三套对手下约为 0.10，支持不足。",
    ["BTCUSDT","ETHUSDT"],"2021-12..2026-10",["design39.md","r39/files.csv","r40/residuals.csv"],
    ["周三 23:55 UTC 存量快照，周五收盘后复盘","仅 BTC 合约存量"],
    ["下降侧只有 13 次 BTC 阳性","2022 和 2025 年反向，ETH 整体微负"],"insufficient_evidence")
store("rate-credit",e,"剔除两年期共同变化后，SOXS 风险残差的方向仍因相位和年份而异。",["SOXS"],
    "2024-07..2026-10",["r42/residual.csv","r43/stress.csv"],["至少两会话延迟","评级差非 EBP"],
    ["相位 1 至 4 两套模型删块后仍为正"],"insufficient_evidence")
store("quantile-history",e,"缩短分位校准窗口至一年未能稳定降低分位损失。",["SOXS","SOXX","BTCUSDT","ETHUSDT"],
    "2020..2023",["design44.md","r45/scores.csv"],["预测下一完整日对数振幅第 90 百分位"],
    ["ETH 整体经验覆盖更接近目标，但 C 的损失更高"],"falsified_hypothesis")
store("sector-iv",f,"行业相对隐含波动和意外触及同向，时段不足一年，无法判断独立信息。",["SOXS","VXSMH","VXN"],
    "2025-11..2026-10",["r47/coverage.csv","r48/phases.csv"],["方法修订日截断后再退两个会话"],
    ["剔除两条贡献后 Down 在第三号相位反向"],"insufficient_evidence")
store("clock20",g,"冻结篮子在 UTC 20 时绝对收益目标下，周末效应未满足冻结复核。",["BTC20USDT","Z2ALTUSDT","RATIOUSDT"],
    "2025-09-04..2026-12-03",["freeze54.md","r54/results.json","r54/independent.json"],
    ["冻结三腿阶段仅两个年份"],["BTC 增量通过除年份外的检验"],"insufficient_evidence",True)
store("split-volume",g,"SOXS 拆股成交量出现 421 个零记录，不适合直接代表历日资金参与。",["SOXS","SOXL","SOXX"],
    "2016-10..2026-10",["r52/quality.csv","r52/revisions.csv","r53/scores.csv"],
    ["同源拆股行情，最早存档值"],["SOXL 没有零值，但增量未达到 1%"])


h="221ec1c88f222be86fa0071e2f319774661a7312"
i="5788a78eaca336f2e0a4296aa7cbbd9933d42bae"
j="a4a20d96b53dcb31269b73863afe0baf5dd99108"
k="63f6a74649f7a49d82e0ee7188e80407ea7be880"
store("calendar-extension",h,"原档案之后 52 个目标日，BTC 与 ETH 的周末增量转负，另两币删最佳周后转负。",["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"],
    "2026-10-22..2026-12-12",["r55/checks.csv","r56/extension.csv","r57/summary.csv"],
    ["季初训练截止固定","后段也发生在首次提交之前"],["删除 11-14 后 BTC 与 ETH 小幅为正，不能择日"])
store("eth-option-control",i,"ETH DVOL 的后段增量对简单对手较好，未通过复杂模型的全套门槛。",["ETHUSDT"],
    "2026-01-01..2026-10-20",["freeze63.md","r63/results.json","r63/independent.json"],["期权指数滞后一日","仅一个测试年"],
    ["HAR 改善 1.66%，两种区块检验均通过"],"insufficient_evidence",True)
store("capex-cumulative",j,"同一申报的累计资本支出同比变化未改进公司相对行业收益预测。",
    ["ADI","AMD","AVGO","MU","NVDA","ON","TXN"],"2016-10..2026-10",["design64.md","r64/coverage.csv","r65/diagnosis.csv"],
    ["累计财年口径","仅七个固定发行人"],["2022 和 2026 的复杂模型改善为正"],"insufficient_evidence")
store("sip-early",j,"完整日内路径的 515 个首次越线窗口中 231 个在 10:00 前触及，双收盘代理都漏了其中 70 个。",["SOXS","SOXX"],
    "2017-01-03..2026-10-21",["r66/checks.json","r67/timing.csv","r68/checks.json","r71/sessions.csv"],
    ["主成本","完整未来五会话","日收锚定，纽约时间"],["日收和末柱收经常不同，严格完全匹配子集仅三行"])
store("rv15-rejected",j,"完整 15 分钟路径估计的实现波动没有在直接风险复核中击败简单方向波动和当日区间。",["SOXS"],
    "2023-01..2026-10",["freeze70.md","r70/results.json","r70/independent.json"],
    ["仅原点当天完整性过滤"],["2024、2025 年相对 B 均有改善"],"falsified_hypothesis",True)
store("surviving-barrier",k,"更新风险时重置损失线会错计剩余风险，加入原线距离能减少预测误差。",["SOXS"],
    "2016-10-13..2026-10-21",["r72/reset.csv","r74/results.json","r74/independent.json"],
    ["未触及的存量路径","每个年龄单独估计"],["波动标准化的额外信息未通过两套基线检验"],"historical_description",True)

l="a3d03fa7197c636c428ab3d64d7da6e5992b792c"
m="e643bc6cb802df91ef535c8f1e04633cb88339b0"
store("week-direct-history",l,"周六状态向后 3–9 日的参照里，完整星期对周末二分的增量未普遍迁移。",["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"],
    "2024-01-09..2026-12-07",["r77/checks.csv","r78/comparison.csv","r78/quantiles.csv"],
    ["152 个不重叠目标周","不同步长分别重估"],["BTC、ETH 有正改善，但 SOL 几乎不变，BNB 反向"])
store("interest-coverage",m,"营业利润利息覆盖率的同比变化未改善预测下一月行业相对风险。",["ADI","AMD","AVGO","MU","NVDA","ON"],
    "2020..2026",["r80/coverage.csv","r81/issuers.csv","r81/diagnosis.csv"],
    ["同申报同口径，未来 21 会话相对风险"],["MU 在复杂模型为正但简单模型负"],"insufficient_evidence")
store("correlation-breadth",m,"动态交易对和固定芯片组平均相关没有稳定的尾部概率增量。",["BTCUSDT","ETHUSDT","SOXS","SOXX"],
    "2019..2023",["design82.md","r82/coverage.csv","r83/scores.csv"],["原市场与交易对样本相互依赖"],
    ["BTC 整体略好但删最佳年和 28 日区块后均不保留"],"falsified_hypothesis")
store("shape-misses",m,"按原点 EWMA 对历史不利路径归一化，BTC 与 SMH 的发现增量在后段均反向。",["SMH","BTCUSDT"],
    "2024-01..2026-10",["freeze86.md","r86/results.json","r86/independent.json"],
    ["历史复核分离阳性不足 30 个"],["SMH 在 2024 和 2026 仍小幅为正"],"insufficient_evidence",True)
store("state-coverage",m,"扩窗和近年上四分位定义在 BTC 复核段分别标高 52、307 次。",["BTCUSDT","ETHUSDT","SMH","SOXS","SOXX"],
    "2024-01..2026-10",["r88/coverage.csv","r89/bias.csv"],["使用已经成熟的训练行，不重新校准"],
    ["SOXS 两定义标高总数仅差一行，但 51 行归属不同"])

n="ddbb35b72f05f310dddd353f2dccbb3ae69df73b"
o="bf6a5d9561e17e34196a7cb431d10013ddf2ea88"
p="497b3e996487573edb0858d3f5d2b0811101377b"
store("delivery-missing",n,"按固定剩余期限切换的两币交割日档均有 143 日缺口，七日方向未见改善。",["BTCUSDT","ETHUSDT"],
    "2021-04..2026-10",["r90/coverage.csv","r90/roll.csv","r92/scores.csv"],
    ["至少 21 天剩余期限","不跨空档延用旧约"],["不能凭月度数据空档断言合约当时不可用"])
store("pre-state",o,"历史盘前位移使 SOXS 五日事件 Brier 评分降低，不能提前到前一晚。",["SOXS"],
    "2023-01-03..2026-10-15",["freeze102.md","r102/results.json","r102/independent.json","r103/contribution.csv"],
    ["纽约 09:20 观察，09:15 前末价","沿用前日收盘名义和主成本情景"],
    ["2026 年 Down 更新后仍低估 6.40 个百分点","未触及组损失反而变大"],"historical_description",True)
store("pre-sparse",p,"共同覆盖的 948 个原点里三个盘前更新时间的 B 误差改善接近。",["SOXS"],
    "2023-01..2026-10",["r104/delay.csv","r104/cutoffs.csv","r104/coverage.csv"],
    ["三组相同原点、各以当季前成熟标签重估"],["低于训练笔数下四分位的复核样本为零，不能证明稀疏期可靠"])
store("stable-denominator","59c509b2c3131bd46f9eee7189b64017713f4247","稳定币存量对 BTC/ETH 方向虽胜 B，却不如固定 0.5 与训练均值。",
    ["BTCUSDT","ETHUSDT"],"2024-01..2025-12",["design110.md","r110/coverage.csv","r111/scores.csv"],
    ["不同链覆盖不完整","滞后七日的回补代理"],["两年相对 B 都正，无法替代同日简单对手"],"falsified_hypothesis")

s="c1ea4a13a2566c4f81bc51c39e30576e72a02304"
u="17f4388769359b25749f32c5baf4c01675b6b524"
v="a7bbdaadbc92d4abc269eec617ebe947364a4073"
w="b1a77115f31c634be0992deeb177f98fdef3b288"
store("training-support",s,"BTC/ETH 方向的共同测试原点不能消除各输入的训练覆盖差异。",["BTCUSDT","ETHUSDT"],
    "2024-01..2025-12",["r112/intervals.csv","r113/components.csv","r114/comparison.csv"],
    ["相同标签、相同季度成熟约束"],["三类资料交集 2024Q1 仅 491 条，无法按 500 行训练"])
store("foundry-dating",u,"台积电月度同比速度未胜下一月 SOXX 相对 QQQ 收益为零的假设。",["SOXX","QQQ"],
    "2020-04..2026-07",["r115/coverage.csv","r116/diagnosis.csv","r116/support.csv"],
    ["公告日之后预留两个完整会话","首发金额时点未核实"],["相对 C 略正但删除单年可反向"],"insufficient_evidence")
store("severity-overlap",u,"盘前 DG 与 SG 对 SOXS 触及和严重度的风险排序相关约 0.99934。",["SOXS"],
    "2023-01..2026-10",["r119/results.json","r120/groups.csv","r120/rank.csv"],
    ["同为 Down 与前一收盘至盘前价的变动"],["排序相近仍有 11 个原点分组不同，不可假设定量预测相同"])
store("early-trigger",v,"17 个第一会话早触及原点也全部落在未建模的原始盘前位移高组。",["SOXS"],
    "2023-01..2026-10",["design123.md","r123/coverage.csv"],["按季初前外推 80% 分位作事后分组"],
    ["17 个原点只来自 11 组，原始位移组另含 196 个未早触及原点"],"insufficient_evidence")
store("original-pre",v,"存续一日后盘前更新明显改善前夜估计，未胜同钟标准化剩余距离。",["SOXS"],
    "2023-01..2026-10",["freeze126.md","r126/results.json","r126/independent.json"],
    ["仅一个会话存活后的原始损失线","当前 09:20 的假设更新"],["同一时刻 SG 与 CG 均略劣于 PZ"],"historical_description",True)
store("cot-overlap",w,"ETH 持仓对 B 的复核改善同时伴随对 U 和 T 的失利。",["ETHUSDT"],
    "2026-01..2026-10",["r131/state.md","r131/independent.json","r132/delta.csv"],
    ["只用修正隔离期后的 39 个周度原点"],["8 个事件且杠杆净多侧没有原点，不能确认稳定优势"],"insufficient_evidence",True)

x="77da9faea065f4d09a63a0d8c6d47840dc0cbc47"
y="5c72e3edc7db434486af9907e1a0d5afa3fb9ee6"
z="08db9ba0f2b7098453c84663b626376f5a8ae989"
aa="8bf816aa05bccea482128934d431df13e5b1f948"
ab="8235af81b63e5589107624376b7c1d9096e28556"
ac="bf031d2fbf9565b1cfdede3baeaebf2b82a9f639"
store("late-intraday",x,"15 个原档之后的盘前更新日有 12 个触及，但仅分布在 5 天和 2 组。",["SOXS"],
    "2026-10-16..2026-11-05",["r136/checks.json","r137/extension.csv","r138/dates.csv"],
    ["季度初训练不变","新旧价差核对"],["更新改善 Brier 但仍严重低估绝对触及率"])
store("usd-label-transfer",y,"Bitstamp 美元计价下原历史改善保持，新增目标窗在 Kraken 同样发生逆转。",["BTCUSDT","ETHUSDT"],
    "2024-01..2026-12",["freeze160.md","r160/independent.json","r161/stress.csv"],
    ["只替换评分标签","独立核验限原窗口"],["跨市场高度相关，不能视为额外独立样本"],"seen_rolling_validation",True)
store("cash-market-share","3031f975dd66137310d50d0141dbb1e4c0119513","交易对数不等于成交额的有效分散程度。",["BTCUSDT","ETHUSDT"],
    "2019..2025",["design152.md","r153/concentration.csv"],
    ["USDT 报价交易对去掉 BTC 和 ETH"],["稳定币互换在部分日期主导交易"])
store("term-supply",z,"逐季可核的银行标准、贷款需求和两年期利率共 66 季，SOXX 后期探索仅余 16 个分离窗口。",["SOXX"],
    "2010Q2..2026Q3",["design188.md","r188/vintages.csv","r189/diagnosis.csv"],["季度末档案与保守会话滞后"],
    ["后段 MSE 略好，MAE 和去最强两次发布后均负"],"insufficient_evidence")
store("m2-invalid",z,"把后来 M2 值放回原发布日期会反转 ETH 波动与价格基线的误差比较。",["ETHUSDT"],
    "2020-07..2026-09",["r190/revisions.csv","r192/attribution.csv","r193/invalid.csv"],
    ["正确输入取同一时刻观察两端","末版只演示错误"],["即使假设末版可得也没有证明额外交易收益"])
store("loan-standards",aa,"2007Q3 至 2009Q2 的五个短端下降季度都同时出现贷款标准收紧。",["DGS2","DRTSCILM","DRSDCILM"],
    "2006Q1..2010Q2",["r198/sources.csv","r199/direction.csv"],["18 次当期图表，危机切片事后确定"],
    ["其他五个下降季度只有一次收紧"])
store("rv-missing",aa,"BTC 和 ETH 每币两个分钟缺口在连续波动输入和评分中各影响 62 个原点。",["BTCUSDT","ETHUSDT"],
    "2024-01..2026-10",["r202/independent.json","r203/comparison.csv","r204/omission.csv"],
    ["输入连续 30 日，另需未来一日"],["一组日档可完整复原但不能据此修改冻结模型"],"historical_description",True)
store("price-at-close",ab,"SOXS 16:00 起始柱开更常匹配日线收盘，无法直接替换末柱。",["SOXS","SOXL"],
    "2017-01..2026-10",["r212/matching.csv","r213/crisis.csv"],
    ["仅限指定 SIP 存档，16:00 柱在观测时尚未完成"],["2020-03-16 极端差异并未因选择下一柱开盘而消失"])
store("reported-shorts",ac,"SOXS 212 个空头报告读数中回补天数字段有 211 个为一。",["SOXS","SOXL","SOXX"],
    "2017-12..2026-10",["r217/coverage.csv","r218/diagnosis.csv"],
    ["用报告持股数与日均成交量重建连续比例"],["缓冲后的 142 个原点未见跨期稳定改善"])

ad="c73322e7261fa4b201c3fa6e4be835de73d761c9"
store("dvol-direct",ad,"BTC 同期限隐含方差相对历史复杂模型误差下降，但扩展模型未胜直接隐含方差。",["BTCUSDT"],
    "R222, 669 个可评分日",["freeze222.md","r222/results.json","r222/independent.json"],
    ["30 日标记价格实现方差，滞后一天的 DVOL 平方"],["分离仅 23 行且 2026 年 QLIKE 反向"],"insufficient_evidence",True)
store("partition-overlap",ad,"相邻周度原点按每四次报告抽取，仍可能让标签重合。",["ETHUSDT","BTCUSDT"],
    "R191 与 R222",["r227/coverage.csv","r228/summary.csv","partition228.py"],
    ["按标签实际截止日分组"],["五组内各自分离，组间不能作为独立复现"])
store("cash-liability",ad,"24 笔分配使 60 个跨除息日窗口的正部峰值升高，新增一个触及。",["SOXS"],
    "2016-10-13..2026-10-14",["design229.md","r229/exdates.csv","r230/paths.csv","r230/changes.csv"],
    ["年化借费 5%，五个常规会话，按除息日应计"],["只取十笔发行方匹配子集则没有触及时间改变"])

ae="b9e45974b7af4fe0c05320731e562afb341fcb8e"
store("size-count-eth",ae,"ETH 仓位与人数多空比的分歧只改善已含人数的弱对手，直接给价格和费率模型加分歧后误差上升。",["ETHUSDT"],
    "2024-04-05..2026-10-09",["freeze235.md","r235/results.json","r235/independent.json"],
    ["132 个周五，未核历史接收时间"],["相对已含人数的复杂对手改善 2.40%，多重校正不支持"],"insufficient_evidence",True)
store("filing-clock",ae,"七家公司经营结果 8-K 在发现期披露子组内的局部改善没有在后段保持。",["SOXS"],
    "2023-01-25..2026-10-01",["freeze240.md","r240/results.json","r240/independent.json"],
    ["前日 16:00 至当日 08:20 的 SEC 接收记录，纽约时间"],["79 个分离原点只有 21 次阳性，去两段后两对手均转负"],"insufficient_evidence",True)
store("gross-versions",ae,"7 家半导体公司的 325 份可对照同季毛利中有 20 份与首次申报不一致。",["SOXX","NVDA","AMD"],
    "2009..2026-10",["r241/filing_status.csv","r242/pairs.csv","r243/compare.csv","r243/fourth.csv"],
    ["原报资产作分母，只换同一季度毛利"],["同比变化符号未变，6 个第四季由累计数相减和逐季相减存在差异"])
store("gross-delta",ae,"在行业盈利和库存中位数、最新库存变化上，最新毛利变化未改善五日触及和行业相对收益主指标。",["SOXX","SOXS","QQQ"],
    "2019-10..2026-10",["design243.md","r245/diagnostic.csv","r245/omit.csv"],
    ["七公司，报告生效日合并"],["相对收益分离后有微小改善，只有 64 个分离样本"],"insufficient_evidence")

af="ff79b12958dc8c73ff17a3e8acab43261f877079"
store("funding-artifact",af,"保留变频期时跨所结算差改善含单场所费率的对手，但未胜严格价格模型。",["BTCUSDT","Z2ALTUSDT"],
    "2023-07-01..2025-08-28",["freeze250.md","r250/results.json","r250/independent.json"],
    ["UTC 20:00，ETH 与 SOL 两腿冻结"],["变频模型相对各自弱对手的多重检验通过，113 个分离窗口仅 26 个阳性"],"insufficient_evidence",True)
store("opening-discrimination",af,"第一天盘前位移在五个分离相位都改善区分度，但并不保证误校准降低。",["SOXS"],
    "2023-01..2026-10",["design252.md","r252/score.csv","r254/months.csv","r255/weights.csv"],
    ["五日保持原始损失线，事后单调投影"],["2026 年逐删两个月仍低估，按最强事件整窗删除可翻号"])
store("treasury-small",af,"两次小额国债操作都令扩展模型对 BTC 未来七日下跌的概率大幅上升，实际没有触发。",["BTCUSDT"],
    "2019-07-01..2026-10-05",["r260/exceptions.csv","r262/scores.csv","r263/events.csv","r263/steps.csv"],
    ["提前确定的三个期限处理版本"],["同时重建训练与历史参照后仍弱于控制模型"],"falsified_hypothesis")
store("joint-calendar",af,"原历史后段完整星期模型相对复杂基线，对两币同步度与相对波动的 MSE 降低约 11.05% 与 17.90%。",["BTCUSDT","ETHUSDT"],
    "2024-01-01..2026-10-20",["freeze267.md","r267/results.json","r267/independent.json","r267/precision.json"],
    ["同一星期机制，288 个同步五分钟段，标记价格"],["发现只覆盖两个年份，维持 HISTORICAL_LIMITED"],"insufficient_evidence",True)
store("paired-quote-selection",af,"按直接 ETH/BTC 是否每五分钟都有交易筛选后，最近 52 行的完整星期相对波动优势翻转。",["BTCUSDT","ETHUSDT","ETHBTC"],
    "2026-10-22..2026-12-12",["r278/target.csv","r281/runs.csv","r282/summary.csv","r283/mechanical.csv"],
    ["只改评分标签，样本事后分组"],["按星期重加权仍反向，模拟价格停更并未复现全部差距"])
store("venue-resolution",af,"同期 Bitstamp USD 十五分钟标签下双币两项近期 MSE 仍略好，平均绝对误差均更差。",["BTCUSDT","ETHUSDT"],
    "2026-10-22..2026-12-12",["r279/quality.csv","r280/labels.csv"],
    ["目标日两币每根均有成交"],["删最强七日后两个 MSE 都转负"])

ag="ff25622306d26cd10757bb7a1a5d13218e806231"
store("three-pair",ag,"同一交易所三角价格偏离在控制成交与相对波动后，两个目标的误差均变大。",["BTCUSDT","ETHUSDT","ETHBTC"],
    "2020-01..2023-12",["design284.md","r285/attributes.csv","r286/scores.csv","r287/grid.csv"],
    ["五分钟各段末笔，不能认为严格同时"],["直接市场可见价格间隔改变了最小偏离"],"falsified_hypothesis")
store("fomc-window",ag,"93 场带记者会的定期会议中，35 场两段短端收益率变化方向相反。",["UST2Y","SP500"],
    "1994..2026-10",["design289.md","r290/windows.csv","r291/summary.csv"],
    ["只作事后窗口归因，不把研究数据库当日内输入"],["同期首版信用仅有 22 个会前截面"])
store("afternoon-risk",ag,"预排会议指示改善 SOXS 和 ETH 在纽约 13:45–15:30 的典型振幅预测。",["SOXS","ETHUSDT"],
    "2022-04..2026-10",["freeze295.md","r295/results.json","r295/independent.json","r303/combined.csv"],
    ["同族 36 个预排日，时间窗口按已见事件选定"],["BTC 子组未通过，双向振幅不能充当空头触及概率"],"insufficient_evidence",True)
store("morning-range",ag,"预排 FOMC 的会前两个等长时段均未通过三资产联合检验。",["BTCUSDT","ETHUSDT","SOXS"],
    "2022-04..2026-10",["freeze301.md","r301/results.json","r301/independent.json","r302/bounds.csv"],
    ["原钟日历，目标各 105 分钟"],["上午 SOXS 复杂基线的三会议块校正 p 近 0.066"],"falsified_hypothesis",True)
store("advance-forecast",ag,"上次公告的预告对 ETH 的纽约 08:15 至 08:45 振幅有局部增量。",["ETHUSDT"],
    "2025-01..2026-10",["freeze309.md","r309/results.json","r309/independent.json","r310/fallback.csv"],
    ["联合日历完整时段 390 行"],["只有两年，错期的两次可评分预告都使预测变差"],"insufficient_evidence",True)
store("first-ordinary",ag,"首个普通日的两个币种、两个时段共有四个真实前置结果，复杂扩展改善三行，简单扩展只改善一行。",["BTCUSDT","ETHUSDT"],
    "2026-12-14",["freeze312.md","r312/predictions.csv","r320/scored.json","r320/independent.json"],
    ["同一个非事件信息原点，先固定再核实完整日档"],["不能代表事件日或独立时间确认"],"insufficient_evidence",True)
store("same-sign",ag,"预告日两币分别 71 天与 SOXS 反向，交集达 67 天。",["BTCUSDT","ETHUSDT","SOXS"],
    "2022-07..2026-07",["freeze326.md","r326/results.json","r326/independent.json","r331/parts.csv"],
    ["只比较公告后同步变化概率"],["全体仅改善 0.78%，普通日恶化"],"falsified_hypothesis",True)
store("positive-peak",ag,"SOXS 盘前自身振幅对开盘后正部上行幅度的增量在删除两个区块后反向。",["SOXS"],
    "2025-01..2026-07",["freeze330.md","r330/results.json","r330/independent.json","r332/parts.csv"],
    ["09:05 观察，原始 08:30 柱收盘起算"],["只有两年，复杂扩展没有胜过简单未扩展对手"],"insufficient_evidence",True)

am="6dcc498a5c29ccbd3887823e20f73c795c66c4ea"
store("us-credit-growth",am,"大中型企业贷款标准未能稳定改善下一季实际增长的首报预测。",["US_REAL_GDP","DRTSCILM"],
    "2010Q2..2026Q3",["design411.md","r411/states.csv","r412/calendar.csv","r413/comparison.csv"],
    ["按调查可见季度，目标首报在再下一季度末确认。38 次评分，政策史按现档重建。"],
    ["简单和复杂基线均方误差上升 24.83% 和 30.37%，去掉目标或滞后含 2020 的样本仍恶化。"],"falsified_hypothesis")
store("us-phase-revisions",am,"241 个可比季度中 99 个增长和产出价格阶段与后续重估不同。",["ROUTPUT","P"],
    "1965Q3..2026Q2",["design414.md","r414/quarterly.csv","r415/revision.csv","r417/check.json"],
    ["用相邻两个半年的同版折年率之差，同一终点对照 2026Q4 版本。"],
    ["最新共同版和下一版修订不同。缺失三版，阶段持续只有相关窗口的描述意义。"])

cy="7b92156e4783b063fc6a3fe70b972bf427036b53"
store("us-rolling-phase",cy,"实际产出已知滚动端点有助于估算随后发布版持续反向。与包含四季增长交互的对手相比，178 期 Brier 降低 17.88%。",["ROUTPUT"],
    "1979Q3..2024Q4",["freeze457.md","r457/results.json","r457/independent.json","r457/pairs.json","r580/tests.csv","r581/intervals.csv"],
    ["先保持方向一版，再连续反向两版。按冻结组校正，历史受限。"],
    ["扩大到 R418–578 所有实际块检验，最弱调整 p 为 0.0621。", "最近修订版仅保留 21/45 个原阳性。","转移到资产收益未通过。"],"historical_description",True)
store("us-rolling-interpretation",cy,"阶段反转不能替代衰退判断。23 次从增长加速转为持续减速的原点中，仅三次接下来的两季首报拼接变化为负。",["ROUTPUT"],
    "1979Q3..2024Q4",["r479/diagnostics.csv","r481/scores.csv","r483/levels.csv"],
    ["保留原点版信息和首报口径。"],["整段历史重算后为两次，经济衰退本身还需多指标判断。"])
store("us-credit-clock",cy,"信用差转窄且工业仍在弱侧的五个原点中，仅一个早于首次工业转强所用的整个经济窗口。",["BAA","AAA","INDPRO"],
    "1999-09..2026-11",["freeze526.md","r526/pairs.json","r528/clock.csv","r530/visibility.csv"],
    ["信用侧两月持续在负 10 基点以外，工业用三个月对数变化。"],
    ["5/5 随后转强确认包含时钟滞后。较早档信用价差仅有后见版本。"],"insufficient_evidence")
store("us-credit-events",cy,"九次信用收窄后美国市场条件均值优势不能在早期信用档复现。",["BAA","AAA","market","Chips"],
    "1963-07..2026-11",["r526/controls.csv","r526/independent.json","r527/controls.csv","r532/controls.csv"],
    ["现代段独立核对，早期事后反证；不合并样本。"],["原始阶段只有九个独立触发期。"],"insufficient_evidence")
store("us-spf-noise",cy,"预测者分歧降低增长误差规模对简单模型的损失，但复杂模型改善的 98.92% 来自两季。",["RGDP"],
    "1980Q3..2025Q1",["freeze451.md","r451/results.json","r451/independent.json","r451/pairs.json"],
    ["下季增长四分位距，标签为首报与调查差的对数幅度。"],["复杂比较未通过校正。"],"falsified_hypothesis",True)
store("us-core-annual-base",cy,"年度基数和当时价格有助于刻画核心 CPI 同比升降，但相对已知基数的强模型不能通过确认。",["PCPIX"],
    "2006-03..2025-06",["freeze491.md","r491/independent.json","r491/results.json","r491/pairs.json"],
    ["t+4 版内比较 t+3 和 t 的同比差。"],["相比复杂基线删两个 12 行段后恶化 3.31%。"],"falsified_hypothesis",True)
store("us-policy-horizon",cy,"简单利差模型预测六个月有效基金利率变化，误差降低依赖对手和时期。",["FEDFUNDS","GS1","TB3MS"],
    "2007-05..2026-02",["freeze478.md","r478/results.json","r478/independent.json","r478/pairs.json"],
    ["两个端点均用 t+8 可见的同一版。"],["相对直接利差模型 MAE 恶化，发布后段 MSE 也反向。"],"falsified_hypothesis",True)
store("us-curve-crypto",cy,"美债曲率的五个周度加密风险候选在三腿时期均改善复杂基线、恶化简单基线。",["BTC","ETH","Z2ALTUSDT","ETH_BTC"],
    "2023-04..2026-10",["freeze542.md","r542/state.md","r542/independent.json","r542/pairs.json"],
    ["原段各 125 周，固定两腿模型再检三腿时期 55 周。"],["首版日期是历史可见代理，未见前瞻为零。"],"falsified_hypothesis",True)
store("us-stock-bond-clock",cy,"增长与价格对股债同向的历史改善主要来自阶段延续，新增持续转向不足。",["DGS10","US_EQUITY","IEF","TLT"],
    "1976Q2..2025Q3",["r503/periods.csv","r506/overlap.csv","r507/gain.csv","r509/scores.csv"],
    ["股票按共同市场区间计算，负利率变化仅作债价方向近似。"],["2000 年以前和 2020 年以后均不稳定。"],"insufficient_evidence")
store("us-recession-timing",cy,"倒挂触发和失业率提示的时间含义不同。八轮有完整前史的收缩中六轮前一年有倒挂确认。",["GS10","TB3MS","SAHMREALTIME"],
    "1960-01..2026-11",["r558/dates.csv","r562/cycles.csv","r566/classes.csv","r568/paths.csv"],
    ["利率按当前档额外滞后两月，Sahm 月份加一。"],["七个随后两年出现收缩的倒挂信号到收缩前月期间，市场有四次上涨。"],"insufficient_evidence")
store("cn-credit-ex-gov",cy,"2026 年 10 月社融累计少增缺口较 9 月缩小 3400 亿元，扣除政府债券后反而扩大 3608 亿元。",["CN_TSF","CN_M2"],
    "2026-09..2026-10",["r543/registry.csv","r545/credit.csv","r547/available.csv","r548/coverage.csv"],
    ["同比额先用同一发布稿中的多增、少增。"],["残差不等于私营借款，宏观共同样本只覆盖十个完整未来月。"])
store("us-consumption-boundary",cy,"增长阶段方法转移至实际消费时仅通过简单基线，未通过联合高斯残差等强对手。",["RCON"],
    "1980Q4..2024Q4",["freeze592.md","r592/results.json","r592/independent.json","r592/pairs.json"],
    ["同样的滚动与标签时钟，173 期。"],["组成与总量不是独立经济档案。"],"falsified_hypothesis",True)
store("us-lead-matrix",cy,"三组未来经济窗口、每组十二个方向的双基线检验没有完整通过者。",["INDPRO","CPIAUCSL","FEDFUNDS","BAA","AAA"],
    "2007-05..2026-05",["design593.md","r594/scores.csv","r595/scores.csv","r596/scores.csv","r597/comparison.csv"],
    ["完整历史按版本日加缓冲，宏观三月变化，至少 84 月训练。"],["通胀对未来信用差的短期增量主要集中在较早重建档。"],"falsified_hypothesis")

mc="d5702580c42c95ae9907d389b671abe1a11a513e"
store("us-label-null",mc,"即便打破季度之间的时间依赖，半年滚动结构也会产生类似的历史评分改善。",["ROUTPUT"],
    "1965Q4..2026Q3",["r610/summary.csv","r614/state.md","r615/pairs.json"],
    ["保留滚动动量定义，独立核对 32 例。"],["不能据此认定额外经济信息，结构反证不替代全部模拟复算。"],"insufficient_evidence",True)
store("us-service-break",mc,"家庭偿债率的跨版变化含统计方法断点，不能把直接跳升当成新季度家庭负担冲击。",["TDSP"],
    "2004Q1..2026Q3",["r651/bridge.csv","r653/summary.csv","r655/validation.json"],
    ["同一旧终点重估和本版新增月份拆分。"],["2024Q3 发布时约 97.36% 表观跳升来自旧终点重估。"])
store("us-oil-increment",mc,"油价相对核心物价的变化未能稳定提高石油板块相对回报预测。",["OILPRICEx","PCPIX","Oil"],
    "2007-02..2026-06",["r670/independent.json","r670/results.json","r670/pairs.json"],
    ["按当时版本获取输入，三个月未来经济窗口。"],["删去最有利两块后简单对手领先。"],"falsified_hypothesis",True)
store("us-policy-switch",mc,"短期政策变动有连续性，首次反向决议的独立日期极少。",["FEDFUNDS","DFEDTARU"],
    "1994-02..2026-10",["r690/actions.csv","r694/scores.csv","r696/observations.csv"],
    ["以前一次非零动作方向为参照，随后三个月第一步反向。"],["评分段十七个阳性窗口只有六个不同的反向日期。"],"insufficient_evidence")
store("us-after-inversion",mc,"倒挂后等待确认可能用完原有的提前时间。",["GS10","TB3MS","SAHMREALTIME","FEDFUNDS","BAA","AAA"],
    "1960-01..2026-11",["r698/events.csv","r699/lead.csv","r702/robust.csv"],
    ["两年内发生收缩的七段，固定以倒挂时起算。"],["等待利率下降仍有四次提前，等待评级差扩大一次也未保留。部分利率只有整理版。"],"insufficient_evidence")
store("us-housing-spf",mc,"两季后实际增长首报的平均误差改善无法通过分段及独立反证核查。",["HSTARTS","ROUTPUT","SPF"],
    "1979Q4..2025Q3",["r715/scores.csv","r718/independent.json","r718/results.json","r718/pairs.json"],
    ["三月开工对前三月，同一月度历史版本。"],["两套程序时间标签一致，删除最有利两个四季段后复杂对手领先。"],"falsified_hypothesis",True)
store("us-label-reuse",mc,"预测跨度不同仍可能反复使用同一经济季度首报。",["ROUTPUT"],
    "1979Q4..2025Q3",["r719/overlap.csv","r719/tests.csv","r719/status.json"],
    ["仅追加成对实施的确认检验，保留原有预设比较。"],["178 行对应相同经济首报，不能当作新的真实样本。"])

late="4bb280c3d39a0e4cb0ed7bcd91e506bcc9cad03d"
store("us-z1-arrival",late,"非金融公司债务的第三季度年度对数增速较上期表面高 1.196 个百分点，其中 99.41% 源于同一旧终点重估。",["CMDEBT","BCNSDODNS"],
    "2026Q2..2026Q3",["r735/bridge.csv","r735/decimal.json","r732/directions.csv","r734/scores.csv"],
    ["2026-09-30 和 2026-12-15 档，家庭及公司债务使用同版年度变化。"],["当前发布季度未结束，数字可能继续修订。"])
store("us-volumes-leads",late,"家庭债务增速转向后一年内观察到增长确认的七次中，只有一次提前于首个经济季度。",["CMDEBT","ROUTPUT","M2"],
    "1999Q2..2026Q3",["r744/counts.csv","r745/counts.csv"],["额外等待两季经济观察和一季持续确认。"],["事件少，不能把顺序当作可靠预警。"],"insufficient_evidence")
store("us-money-price-expectation",late,"M2 和产出价格反向时，等到确认的方向和未来价格意外可能明显背离。",["M2","P"],
    "1971Q2..2026Q3",["r750/counts.csv","r753/summary.csv","r757/spf.csv","r761/summary.csv","r760/scores.csv"],
    ["真实发布版本，次季起四个季度均已完成，使用调查误差。"],["1999Q2 起六个提前案例仅一次调查误差同向，早期证据较弱。"],"insufficient_evidence")
store("us-spf-annual-phase",late,"完整专业调查路径有助于定位增长动量转向，但超出基数与平坦调查的改善未通过独立检验。",["ROUTPUT","SPF"],
    "1981Q4..2025Q1",["r763/counts.csv","r765/scores.csv","r768/results.json","r768/independent.json","r768/pairs.json"],
    ["未来三季真正的首次转向，确认时间 q+6。"],["173 行去两块后对 C 恶化，所有校正检验失败。"],"falsified_hypothesis",True)
store("us-spf-growth-market",late,"仅调查隐含上转和仅均值隐含上转两类原点的随后市场超历史均值幅度接近。",["SPF","US_EQUITY"],
    "1968Q4..2026Q3",["r774/summary.csv","r771/scores.csv"],["对照不含未来实现的宏观转向。"],["完整机会集下市场 MSE 未胜复杂对手。"],"insufficient_evidence")
store("us-mbos-vintage",late,"制造业原始报告与回溯季调档会给出不同的预测评分。",["MBOS","CPIAUCSL","INDPRO"],
    "2002-01..2026-11",["r776/inputs.json","r777/summary.csv","r781/compare.csv","r787/overlap.csv","r785/scores.csv","r786/scores.csv"],
    ["原报告的当期字段按公告月末，2002–07 另做缓冲。"],["工业预测相对两基线均改善，误差仍大于训练历史均值。"],"falsified_hypothesis")

cn="e0d47af0775af3be8b378dae6e1cb3dba0dc17af"
store("cn-price-timing",cn,"制造业购进价格与 PPI 的强同期关系在真正可见后第一个完整月明显减弱。",["CN_PMI","CN_PPI"],
    "2021-12..2026-11",["r790/state.md","r793/lead.csv","r797/clock.csv"],["两天缓冲，迁移网页时间保守处理。"],["严格提前的可比目标只有 44 个月。"],"insufficient_evidence")
store("cn-price-nowcast",cn,"用当月制造业价格可以改善同月尚未公布的 PPI 估计，真实历史支持不足。",["CN_PPI","CN_PMI","CN_CPI"],
    "2024-10..2026-11",["r799/predictions.csv","r801/turns.csv","r803/independent.json","r803/results.json","r803/pairs.json"],
    ["严格早于最初价格公告，至少 18 条价格研究时钟已成熟。"],["26 个评分月、8 次直接方向反转，校正检验未通过，不能视为资产预测。"],"insufficient_evidence",True)

batch901="33aaf0778171006b19433b375ddef153048fb019"
store("cn-price-markets",batch901,"同月 PPI 公告前窗口的价格表现不足以支持半导体、债券或加密交易。",["SOXX","SPY","BTC","ETH","Z2ALT"],
    "2023-01..2026-11",["r830/clock.csv","r833/returns.csv","r834/controls.csv","r836/phases.csv"],
    ["按调查研究日后首次完整日收，区分公告前、跨日和公告后。"],["45 份价格信息窗口中 CPI 和 PPI 同时公开，不能归因于单独的 PPI。"],"insufficient_evidence")
store("us-pump-cpi",batch901,"周度汽油提供美国当月总体 CPI 读数信息，但未能通过预设独立确认。",["GASREGW","CPI"],
    "2014-10..2026-10",["r828/common.csv","r837/results.json","r837/independent.json","r837/pairs.json"],
    ["每月末所见的汽油周值，初次发布为标签，按真实确认过滤训练。"],["全部比较中仅汽油单列相对零变化的六行校正通过，下一月和核心价格未过初筛。"],"falsified_hypothesis",True)
store("us-public-cpi-reference",batch901,"将月末汽油估计与同时点公开联储即时估计相比，未得到额外预测资格。",["CPI","CORE_CPI"],
    "2014-10..2026-10",["r847/performance.csv","r849/scores.csv"],
    ["Federal Reserve Bank of Cleveland，CC BY 4.0，衍生比较。"],["公开模型集合历史不能证明完整的逐日历史版本，简单平均也胜过回归更新。"],"insufficient_evidence")
store("us-bond-event-persistence",batch901,"美国国债相对核心 CPI 模型误差的公告窗口相关，未稳定延续到后五个收盘变化。",["TLT","IEF","SPY","SOXX","BTC","ETH"],
    "2017-01..2026-10",["r854/response.csv","r855/robust.csv","r856/scores.csv","r857/scores.csv"],
    ["按纽约公告时间，价格目标始于第一条公告后日收。"],["核心偏差不等于交易商意外，未覆盖全部资产的八年评分。"],"falsified_hypothesis")
store("us-bank-composition",batch901,"商业银行工商业与房地产贷款的相对增长和货币数量常不一致，尚无稳定工业领先证据。",["BUSLOANS","REALLN","INDPRO","M2SL"],
    "1999-09..2026-11",["r862/counts.csv","r867/agreement.csv","r871/impact.csv"],
    ["经济观察统一留两个月。"],["紧急信贷需求也可能使工商业贷款大增。"],"insufficient_evidence")
store("foundry-release-timing",batch901,"合并营收能早于美国行业产出版本数天，但同月相关大多来自已经可见的同比部分。",["TSM","IPG3344S","SOXX"],
    "2015-01..2026-09",["r882/calendar.csv","r884/lead.csv","r888/links.csv","r890/diagnostic.csv","r893/agreement.csv"],
    ["原报告为约数，留出两个完整自然日缓冲。"],["可比较增量时钟只有 134 份，剩余 98 个评分，增长为负的窗口集中。"],"insufficient_evidence")
store("us-stock-sales-rounding",batch901,"用库存和两位小数的库存销售比反推销售，方向对取整误差敏感。",["BUSINVx","ISRATIOx"],
    "1999-09..2026-11",["r895/states.csv","r896/lead.csv","r900/impact.csv","r901/revisions.csv"],
    ["t−1 历史版的最新共同经济期 t−3。"],["105 个比率上升的窗口里，48 个无法在取整范围内确定销售变化方向。"],"insufficient_evidence")
batch987="c6bf224d05a98051ab3f62da0915cfab904733f1"
store("revision-recheck-vs-filter",batch987,"工业首报后一个月重查所有月份的稳定转向覆盖，高于只保留初版转向。",["INDPRO"],
    "755 个共同经济月份",["r910/state.md","r910/calendar.csv","r919/state.md"],
    ["一年后同月同方向为稳定性参照。"],["等待成本改变优先顺序，不能将一年后版本当成最终真值。"])
store("release-forward-segments",batch987,"美国 CPI 后 SOXX 相对 SPY 全年累计改善没有延续到最后半年。",["SOXX","SPY"],
    "2020-07..2025-09",["r957/comparisons.csv","r974/common.csv","r975/state.md"],
    ["相同 63 个公告从第一可用收盘形成预测。"],["仅五个整年窗口互不重叠。"],"insufficient_evidence")
store("cpi-error-economic-tenors",batch987,"加入美国 CPI 首报偏差后，四个期限未来消费价格的复杂模型均方误差均上升。",["CPIAUCSL"],
    "2016-10..2026-11",["design962.md","r965/scores.csv","r967/common.csv"],
    ["月末形成，1、3、6、12 个完整月。"],["长端支持不足，偏差基准为克利夫兰联储模型。"],"insufficient_evidence")
store("fomc-annual-risk",batch987,"美国预定政策调整对银行和大盘一年期风险的改善未在近期通过对照。",["Market","Banks"],
    "1994-02..2026-09",["freeze981.md","r981/results.json","r981/independent.json","r981/pairs.json"],
    ["两种档案控制及 252 日对数日均方根，8 与 16 会议块检验。"],["近期主组恶化，快速对照未胜历史均值。"],"falsified_hypothesis",True)
store("quarter-turn-publication-vs-onset",batch987,"未来四季内确认的增长转折多数已经开始。",["ROUTPUT","CMDEBT","M2","P"],
    "2007Q3..2024Q4",["r986/state.md","r986/common.csv","r987/scores.csv"],
    ["同样的 70 个季度原点。"],["信用到增长两季增量未通过去冲击和较快数据时钟。"],"insufficient_evidence")
batch1096="535297cddcff667d121a48a311460f28f9cc5365"
store("credit-conditional-versions",batch1096,"贷款供给对银行相对价格的改善在扩充早期训练档案后变小且仍输给历史均值。",["SLOOS","Banks","Market"],
    "2000Q2..2026Q3",["r1004/vintages.csv","r1012/comparisons.csv","r1018/shared.csv","r1020/scores.csv"],
    ["旧报告时刻不明者只用于训练压力测试。"],["不同公告可能覆盖重叠市场窗口。"],"insufficient_evidence")
store("growth-confirm-market",batch1096,"正式确认增长减速后美国大盘的历史反弹缺少足够多同相位比较。",["ROUTPUT","Market"],
    "1999Q2..2026Q3",["freeze1033.md","r1033/independent.json","r1033/results.json"],
    ["增长的同比变化连续两季转负后计 63 个交易日。"],["只有八个分离且有历史对照的窗口。"],"insufficient_evidence",True)
store("jobs-policy-turn-count",batch1096,"就业报告后 365 日的 121 个覆盖政策反向的原点只对应 11 个不同动作日。",["EMPLOY","FED_TARGET"],
    "1995-02..2026-09",["r1049/repetition.csv","r1051/net.csv","r1053/paired.csv"],
    ["按实际公布日，另核对下一步与净变动。"],["名义市场利率的方向不等同后续政策决定。"])
store("price-gap-vs-forward",batch1096,"CPI 首报偏差与半导体相对大盘前收至开盘的联动未持续至当日余下时段。",["SOXX","SPY","CPI"],
    "2017-01..2026-10",["r1045/parts.csv","r1046/comparisons.csv","r1046/common.csv"],
    ["日线开盘字段和收盘分开，前收至开盘可含其他消息。"],["85 次开盘后预测向复杂基线加入 CPI 使误差增加约 3.16%。"],"insufficient_evidence")
store("employment-output-calendar",batch1096,"就业报告对同一统计月的工业变化提供历史估计信息，未通过跨时段绝对误差与多重检验。",["EMPLOY","INDPRO"],
    "1966-05..2026-10",["freeze1060.md","r1060/results.json","r1060/independent.json","r1060/pairs.json"],
    ["按真实公布日期排序。"],["同月估计不意味着未来完整月存在优势。"],"falsified_hypothesis",True)
store("calendar-edge-90",batch1096,"工业到价格六次符合 90 日确认的严格提前原点距经济首月只有 14 至 17 天。",["INDPRO","CPI"],
    "1998-12..2026-10",["r1079/dates.csv","r1082/industry.csv","r1084/common.csv"],
    ["确认与首次变化经济月的第一天分开计时。"],["85 天和 95 天的计数不同。"],"insufficient_evidence")
store("conditional-industry-frequency",batch1096,"通胀转向后的工业提前频率对匹配规则敏感，未带来稳定概率增量。",["CPI","INDPRO"],
    "1999-02..2025-01",["freeze1085.md","r1085/pairs.json","r1085/results.json","r1085/independent.json","r1086/groups.csv"],
    ["当日价格及工业已知状态，观察随后六个经济月。"],["17 个匹配命中涉及 15 个不同事件。"],"insufficient_evidence",True)
block1266="b6be0e05d5b00a983e5af34fa78a10b7b42f58f3"
store("release-spot-intraday",block1266,"首个五分钟波动与后续预测价值不同，七项公告事实候选未通过全部比较。",["BTCUSDT","ETHUSDT","ETH_BTC"],
    "2017-08..2026-08",["r1114/reaction.csv","freeze1122.md","r1122/independent.json","r1122/pairs.json","r1126/diagnostics.csv"],
    ["只在已发生公告后做研究测量。"],["非农优势集中于非首周五样本。"],"falsified_hypothesis",True)
store("fixed-price-endpoint",block1266,"固定未来价格终点后，中途更新信息中的新宏观数值不一定带来改善。",["Market","SOXX","BTCUSDT"],
    "2004-05..2026-08",["r1135/status.csv","r1137/decomposition.csv","r1139/scores.csv"],
    ["同一段未来变化逐步比较训练量、价格及新增信息。"],["期限间的价格标签高度重合。"],"insufficient_evidence")
store("moving-threshold-baseline",block1266,"未来增速低于已知过去速度的分类命中率可由阈值产生。",["INDPRO","CPIAUCSL"],
    "2004-05..2026-08",["r1166/metrics.csv","r1168/state.md","r1169/compare.csv"],
    ["连续时间缺口保留，条件回放仅使用成熟标签。"],["工业半年总量下滑命中率虽高，却漏报所有下滑。"])
store("oil-breakthrough-refit",block1266,"油价三年新高对工业一年误差的少量改善来自对照项重新拟合。",["OILPRICEx","INDPRO"],
    "1999-09..2026-11",["r1178/revision.csv","r1182/scores.csv","r1185/attribution.csv"],
    ["油价除同版 CPI，要求前 36 月完整。"],["实际高位月份没有相同的预测效果。"],"falsified_hypothesis")
store("credit-funds-window",block1266,"信用差变化与半年政策利率的条件系数为正，但独立预测未胜简单对手。",["BAA","AAA","FEDFUNDS"],
    "1999-09..2026-11",["r1196/matrix.csv","freeze1197.md","r1197/independent.json","r1197/results.json","r1203/overall.csv"],
    ["月度真实发布时间按版本月保守滞后。"],["月末已公布的动作与较早信用数据时点不同。"],"falsified_hypothesis",True)
store("foreign-implementation-clock",block1266,"同一利率变更按决定日和生效日起算，随后汇率方向会改变。",["EURUSD","EURGBP"],
    "2000-01..2026-09",["r1210/state.md","r1217/map.csv","r1218/comparison.csv","r1229/scores.csv"],
    ["利率定义固定和参考汇率日期核对。"],["实施日不能充当对外披露的实际日期。"])
store("broad-activity-publication",block1266,"综合活动指数常晚于同期工业和非农，经济收缩开始后仍可能早于公开认定。",["CFNAI","INDPRO","EMPLOY"],
    "2001-03..2026-11",["r1231/state.md","r1234/coverage.csv","r1249/alerts.csv","r1252/changes.csv"],
    ["公开日期出现前不准把估计日当作原点。"],["样本期只有两次可核下穿事件。"],"insufficient_evidence")
store("volatility-offset-clock",block1266,"已成熟风险对数误差校正 VIX，在公告日和普通交易日的改善相近。",["VIX","Market"],
    "2001-04..2026-07",["freeze1260.md","r1260/results.json","r1260/pairs.json","r1265/conditions.csv"],
    ["美国整体市场组合为回顾代理。"],["相对自由估计斜率的增量较小，未通过全部统计校正。"],"falsified_hypothesis",True)

evidence1322="71c87e9ea9ddcd7723a292150d5e791bd540c5c7"
store("price-exclusion-common-oil",evidence1322,"总体价格与剔除住房价格的差额受到能源共同变动影响，未改善未来总体 CPI 的四个累计期限。",["CPI","OIL"],
    "1999-09..2026-11",["r1280/state.md","r1283/scores.csv","r1283/state.md"],
    ["对数相对变化，不等于房租贡献。"],["仅按公开版重训后样本过少。"],"insufficient_evidence")
store("first-warning-probability",evidence1322,"估计 CPI 首次反向时，经验误差概率在历史上优于固定 50%，但总体与核心的八个时点组合都未通过独立确认。",["CPI","CORE_CPI"],
    "2014-01..2026-10",["r1289/scores.csv","freeze1291.md","r1291/results.json","r1291/pairs.json"],
    ["克利夫兰联储历史图表按点内日期还原，额外延迟一天。"],["相同概率算法配上近期中位数后，核心项去掉两个月优势消失。"],"falsified_hypothesis",True)
store("pre-release-repricing",evidence1322,"已控制公布偏差时，月内总体 CPI 模型调整未同时改善各项预测和稳健性对照。",["SPY","SOXX","TLT","BTC","ETH"],
    "2017-01..2026-10",["design1292.md","r1294/metrics.csv","r1297/scores.csv","r1297/state.md"],
    ["公布后第一个收盘及再延一个收盘。"],["TLT 五天改善在删除贡献最大两次后反向。"],"insufficient_evidence")
store("interval-version-contamination",evidence1322,"从两份累计首报相减推导工业第 4–6 月变化，314 个可比区间有 25 个符号与同版计算相反。",["INDPRO","CPI","FEDFUNDS"],
    "1999-09..2026-11",["r1298/revisions.csv","r1299/sum.csv","DISTINCT-LEADS.md"],
    ["同一版区间两端重算，预测起点始终相同。"],["利率与利差未见同样的方向改写。"])
store("lending-standards-late-volume",evidence1322,"银行标准在需求已知后的半年至一年贷款预测出现全档改善，但独立支持与仅发布档重训均不足。",["BUSLOANS","SLOOS"],
    "2004-05..2026-08",["r1309/scores.csv","freeze1310.md","r1310/results.json","r1310/pairs.json","r1310/summary.csv"],
    ["大中企业调查与全体商业银行余额的对象不同。"],["全档 14 个不重叠区间，发布档仅 4 个。"],"insufficient_evidence",True)
store("bank-prices-quantity-clocks",evidence1322,"银行相对市场变化对半年贷款余额的预测增量随可见时钟改变符号。",["Banks_rel","BUSLOANS"],
    "1999-09..2026-11",["r1314/metrics.csv","r1315/common.csv","r1316/state.md"],
    ["当月价格、贷款末月价格及 93 日缓冲分开。"],["共同原点上出现的改善未能同时胜过简单模型。"],"insufficient_evidence")
store("nonrevolving-credit-units",evidence1322,"非循环消费信贷在 2025 年 2 月由十亿改为百万美元，不能跨版把千倍水平差当经济变化。",["NONREVSL","BUSLOANS"],
    "1999-08..2026-10",["r1317/state.md","r1317/revisions.csv","r1321/scores.csv","r1322/matched.csv"],
    ["同一版本内求比，按共同观察期比较。"],["消费品工业生产的四个期限未因该信贷加速度而改善。"])
store("financial-credit-vintage-gap","5c9d350d4650d261fcc1502e2f4327ea700759d0","168 个可比的跨版三个月末变化与同版 13 周变化有 30 次信用方向相反。",["NFCICREDIT","NFCIRISK"],
    "2012-07..2026-11",["r1273/state.md","r1274/summary.csv","r1276/order.csv","r1278/scores.csv"],
    ["周历与修订分开，以各次可见版本比较。"],["工业和政策半年项没有胜过零变化。"])
macro1414="87c3873481e66d04f5f7df9bcadfc2e2eda7a1c2"
store("weekly-release-date-gap",macro1414,"目标经济周相同的即时与月底版本可能给出不同方向，月末共同周五也可能落后于个别分项末周。",["NFCICREDIT","NFCIRISK"],
    "2012-07..2026-12",["r1332/state.md","r1333/monthly.csv","r1333/paired.csv"],
    ["按 ALFRED 的实际周度版本确认。"],["提前一周的 169 个可比四周方向有 39 次改写。"])
store("weekly-probability-reference",macro1414,"信用方向经验概率与近期误差、正态误差对照后的三组确认均未通过。",["NFCICREDIT"],
    "2012-07..2026-12",["freeze1345.md","r1345/results.json","r1345/pairs.json"],
    ["严格成熟，首份覆盖经济周的当时版本。"],["距目标 1 至 2 天的周变化已经部分发生。"],"falsified_hypothesis",True)
store("first-credit-warning-wait",macro1414,"信用首次反向多等一份再看原周，50 次预警中少 9 个误警，多漏掉 6 个后来成立的方向。",["NFCICREDIT"],
    "2012-07..2026-12",["r1353/summary.csv","r1377/scores_by_rule.csv","r1379/leads.csv"],
    ["同一原点，26 次后续披露，原有两个周五不滚动。"],["并非市场后续方向或按投资代价选择的阈值。"])
store("inflation-before-credit-clock",macro1414,"CPI 与信用相位相反时，下一次信用转向方向已由定义决定，真正需要判断的是时间。",["CPI","NFCICREDIT"],
    "2012-07..2026-12",["freeze1361.md","r1361/strata.csv","r1361/results.json","r1361/pairs.json"],
    ["确认须在 180 天内，当前时间早于首次经济周。"],["评分段只有 14 次不同命中，重叠限制下只有 18 个完整区间。"],"insufficient_evidence",True)
store("conditional-cpi-asset",macro1414,"CPI 偏差和先前信用相位的交互没有通过半导体相对风险与 BTC 年度变化的独立检验。",["SOXX_SPY","BTCUSDT"],
    "2016-10..2026-10",["RELEASE-CONDITIONS.md","freeze1374.md","r1374/results.json","r1374/pairs.json"],
    ["同日信用报告一律不纳入。"],["简单波动延续误差更低，年度加密资产区间只有四个。"],"insufficient_evidence",True)
store("public-gdpnow-gap",macro1414,"GDPNow 档案与定期汇总同日同季有 805 个可核值，19 个超出四位小数舍入差。",["GDPNOW","GDPC1"],
    "2014Q2..2026Q4",["r1388/first.csv","r1389/mapping.csv","r1392/errors.csv"],
    ["各经济季度使用真实新增版本。"],["只使用汇总表日期可能误当首次公开。"])
store("gdpnow-quarter-turn",macro1414,"42 个 GDP 首报季度的 27 次增长速度转向中，GDPNow 首次提示覆盖 26 次，均不早于经济季度开始。",["GDPNOW","GDPC1"],
    "2016Q2..2026Q3",["r1410/alerts.csv","r1411/diagnostics.csv","r1414/order.csv"],
    ["相对前季首次值，逐次同目标估计。"],["另有 8 次假警，重复更新不增加独立经济季度数量。"])
store("gdpnow-range-failure",macro1414,"季度估计超出滚动训练支持，BTC 90 日复杂加项预测的 90.72% 平方误差集中在 2020Q2。",["GDPNOW","BTCUSDT"],
    "2017-08..2026-10",["GDP-NOW-ASSETS.md","r1407/peak.csv","r1408/reconciliation.json"],
    ["完整期限与原点前成熟标签，增广最小二乘独立代码自审。"],["局部改善未能胜过训练均值。"],"falsified_hypothesis")
macro1453="948cbc0a6cc718073fc16a6d86d06d51c437ca8f"
store("growth-turn-timing",macro1453,"GDPNow 季末方向与季末后十日方向对应相同目标季，均不足 60 季。",["GDPNOW","GDPC1"],
    "2016Q2..2026Q3",["freeze1421.md","r1421/pairs.json","r1421/results.json","r1421/tests.csv"],
    ["实际首次 GDP 增速方向改变。"],["18 个单侧季度配对检验均未通过校正。"],"insufficient_evidence",True)
store("claims-calendar-misalignment",macro1453,"初请与续请共同披露的 891 个日期，最新观察周都差一周。",["ICSA","CCSA"],
    "2009-09..2026-12",["r1423/support.csv","r1426/alignment.csv","r1427/latest.csv"],
    ["同一报告内比较四周均值。"],["两条线窗口完整的 889 天中，初请回退到共同周会改变 149 次正与非正判断。"])
store("claims-payroll-first",macro1453,"初请已知后加入续请，五个判断日都没有达到非农首报放慢的概率改进要求。",["ICSA","CCSA","PAYEMS"],
    "2009-10..2026-09",["r1432/metrics.csv","r1434/scores.csv","r1435/steps.csv"],
    ["同一月固定 t−4 至 t−2 的首报中位数。"],["临近发布日期未必比月末更准。"],"falsified_hypothesis")
store("claims-pricing-controls",macro1453,"公告后 11 种价格和价格对的续请增量没有跨越初请与市场基线。",["ICSA","CCSA","BTCUSDT","SOXX_SPY"],
    "2016-10..2026-10",["CLAIMS-ASSETS.md","r1439/cache.csv","r1443/scores.csv"],
    ["归档日结束后完整收盘。"],["长窗口存在独立样本不足。"],"insufficient_evidence")
store("macro-refresh-attribution",macro1453,"工业下月误差大幅下降主要随历史模型重新拟合出现，仅替换当期宏观输入反而恶化。",["INDPRO","ICSA","CCSA"],
    "2011-09..2026-11",["r1451/parts.csv","r1452/years.csv","r1453/state.md"],
    ["相同训练月份和原有 76 个共同评估月。"],["相对历史均值预测仍差，删除 2020–21 的训练窗口后改善大幅缩小。"])
macro1520="78baeedb1f5df7c203fb71497a10597b3682b1c6"
store("policy-statement-vs-day",macro1520,"声明与完整事件窗口的十年实际利率反应有 28 次反向，限两段都超过一基点后为 9/50。",["DFII10","TIPS10Y"],
    "2005-11..2026-09",["r1474/flips.csv","r1477/resolution.csv","r1478/policy.csv"],
    ["仅限有记者会的 93 次定期会议。"],["基准券与常数期限报价不能完全替代。"])
store("funding-component-controls",macro1520,"按会议日拆分实际利率，三个月和半年资金价格均方误差有下降，但平均绝对误差仍落后于不变预测。",["FEDFUNDS","DFII5","DFII10"],
    "2005-11..2026-09",["POLICY-CURVES.md","r1479/pairs.json","r1479/results.json","r1481/losses.csv"],
    ["会后八天确认四条报价。"],["后续是否调息在原点未知，正式发布档重训样本不足。"],"insufficient_evidence",True)
store("ecb-survey-vintage",macro1520,"欧元区银行贷款调查按公布季度对齐，当期回顾和下一段预期不能同列配对。",["ECB_BLS"],
    "2003Q2..2026Q4",["r1487/values.csv","r1487/state.md","r1497/pairs.json"],
    ["95 轮原报告的四项数值。"],["错配附件的实际值用同一报告正文核验。"],"historical_description",True)
store("bank-demand-reference",macro1520,"银行需求预期的两种回归都没有超过实际值与偏差校正调查预测的等权组合。",["ECB_BLS_demand"],
    "2003Q2..2026Q3",["r1497/results.json","r1498/pairs.json","r1498/diagnostics.csv"],
    ["65 个严格成熟滚动原点。"],["等权组合本身也未通过独立删项与校正。"],"falsified_hypothesis",True)
store("euro-release-vs-quarter",macro1520,"欧元调查季末波动判断的局部改善不能复制在报告日后的首个五日定盘区间。",["EURUSD"],
    "2003Q2..2026Q3",["r1511/results.json","r1511/pairs.json","r1515/updates.csv","r1520/attribution.csv"],
    ["初版日期独立复核。补齐 19 日历原点的敏感性另行自审。"],["季末较晚，可以观察额外数十个交易日。"],"insufficient_evidence",True)
macro1560="e5fadf3983ff1a53c51be97a4036ae052bbc792e"
store("spf-fixed-year",macro1560,"跨年沿用下一年栏，与同一目标年修正相比，增长方向在 26 次中反转 17 次，通胀反转 13 次。",["RGDP","HICP"],
    "1999Q1..2026Q4",["r1522/sources.json","r1525/effects.csv","r1540/scores.csv"],
    ["只使用有真实日期的公告构造资产窗口。"],["同年修正也未改善三个汇率交叉盘的累计预测。"])
store("spf-credit-vs-zero",macro1560,"银行预期对增长预期修正的复杂模型有增量，但误差仍高于零修正。",["ECB_BLS","RGDP"],
    "2003..2026",["r1534/pairs.json","r1534/results.json"],
    ["固定同一个目标年与预测者。"],["65 个原点只覆盖 17 个目标年。"],"falsified_hypothesis",True)
store("spf-rolling-target",macro1560,"一年期增长与通胀预期到目标期初中位分别为 144 和 295.5 天。",["HICP","RGDP"],
    "1999..2026",["r1542/lead.csv","r1546/pairs.json","r1546/results.json"],
    ["核验使用后来调查报告中的参考值。"],["增长方向优势未通过多重调整。"],"insufficient_evidence",True)
store("spf-bins-vs-errors",macro1560,"调查概率没有击败先前已成熟预测误差构建的经验分布。",["HICP","RGDP"],
    "1999..2026",["r1554/controls.csv","r1554/results.json","r1554/pairs.json"],
    ["每种风险各 76 次，使用分档保守边界。"],["分离窗口各只有 16 个。"],"insufficient_evidence",True)
store("spf-quarter-clusters",macro1560,"16 个同比负增长季度只来自三段连续下行，起点均未得到半数概率提示。",["RGDP"],
    "1999..2026",["r1555/episodes.csv","r1556/removals.csv","r1560/starts.csv"],
    ["仅统计有前一季的首次转负。"],["删除贡献最大两段后一年期平均误差变号。"])
macro1609="35eaa6b93ae5d22e2cb384f4d1c7499fde166803"
store("mro-quarter-forecast",macro1609,"已知公告决议后未来三季 MRO 调查均值的平方误差仍明显低于不变预测，但绝对误差都高于同次中位数。",["MRO"],
    "2002Q1..2024Q3",["r1569/pairs.json","r1569/controls.csv","r1569/results.json"],
    ["只核对主要再融资利率。"],["上行次数不足，季度水平的相对准确也不等于转向预警。"],"insufficient_evidence",True)
store("policy-post-fix",macro1609,"半年和一年定盘的政策预期增量对分离区间不稳定。",["EURUSD"],
    "2002Q1..2024Q3",["r1573/metrics.csv","r1575/scores.csv"],
    ["同一批公开后定盘。"],["中位数输入一侧仅 5 到 6 次。"],"insufficient_evidence")
store("spf-distant-fx",macro1609,"第三季汇率预期改善模型平方误差后，仍落后于汇率不变。",["EURUSD"],
    "2002Q1..2026Q4",["r1582/pairs.json","r1582/controls.csv","r1582/results.json"],
    ["问卷对应的季度终点和均值分开。"],["252 个定盘日只属诊断。"],"insufficient_evidence",True)
store("energy-error-rotation",macro1609,"受访者内能源变化与两年实际增长误差同向，但移动最初一个年度组后相关更高。",["RGDP","OIL","EURUSD"],
    "2011..2026",["r1590/pairs.json","r1590/rotations.csv","r1590/tests.csv"],
    ["以目标季度年份成组。"],["首个年度组仅一条，不能解释为相隔一年。"],"insufficient_evidence",True)
store("energy-survey-change",macro1609,"一年后的同目标增长预期修正，增添能源假设后复杂模型均方误差增加 3.47%。",["RGDP","HICP"],
    "2002..2026",["r1595/summary.csv","r1598/models.csv","r1600/scores.csv"],
    ["R1517 日期与当时已知货币政策。"],["独立时间段只剩 13 个。"],"insufficient_evidence")
store("brent-distant-price",macro1609,"第三季平均布伦特预测相对报价不变的改善在删除两个最有利原点后反转。",["BRENT"],
    "2011Q2..2025Q4",["r1609/pairs.json","r1609/controls.csv","r1609/results.json"],
    ["价格发布日期逐版本核验。"],["2016 与 2020 的两次报告影响大，分离窗口只有 15 个。"],"insufficient_evidence",True)
macro1650="d4f20d3f8e7dceb92b5b912a1ac4a6e1657a3212"
store("brent-lag-calendar",macro1650,"81 个四周油价确认中一年内都等到 CPI 转向公告，但真正早于首次反向经济月的只有 37 个，去重为 23 个。",["BRENT","CPI"],
    "2011..2026",["r1614/support.csv","r1616/turns.csv","r1617/same_day.csv"],
    ["完全相同的可评分原点。"],["同日排除令市场信用失去大部分样本。"])
store("brent-turn-frequency",macro1650,"半年 CPI 与信用转向概率增量均未超过严格门槛。",["BRENT","CPI","NFCICREDIT"],
    "2011..2026",["r1621/metrics.csv","r1622/scores.csv"],
    ["由当日信息预测严格晚于当次报告的经济区间。"],["转向原点只有 18 个分离窗口。"],"insufficient_evidence")
store("brent-public-assets",macro1650,"新增布伦特报价在 139 个计分问题中没有同时战胜两类基准和通过时钟扰动。",["BTCUSDT","ETHUSDT","SOXX","GLD","TLT"],
    "2016..2026",["r1626/check.csv","r1628/primary.csv","r1629/scores.csv"],
    ["输入止于四周期皆有数据时。"],["三币篮子无可训练样本。"],"insufficient_evidence")
store("hicp-first-conflicts",macro1650,"2017 年 8 月以来欧元区总通胀首发档与 224 份公告标题有 4 处不同。",["HICP"],
    "2017-08..2026-12",["r1631/published.csv","edition1632.md"],
    ["按原始新闻稿核对当前同月确认研究。"],["不能将定义改变后的差值一律解释为常规修订。"])
store("hicp-conditional-confirmation",macro1650,"三月同比变化的快报判断在 30 次实际转向中均命中，但能证明预警有误的机会只有 6 次。",["HICP"],
    "2007-01..2026-10",["r1642/main.csv","r1642/pairs.json","r1642/results.json"],
    ["Agent 核对全部记录与事件，统计主程序复算。"],["仅属历史同月确认，不能视为实体领先。"],"insufficient_evidence",True)
store("hicp-fixing-risk",macro1650,"通胀快报后五日欧元风险扩展未在两个误差指标上胜过 21 日波动延续。",["EURUSD","HICP"],
    "2007..2026",["r1647/common.csv","r1650/pairs.json","r1650/results.json"],
    ["按两种时钟和两种入窗日期复核。"],["快报至正式月报前的窗口也未通过。"],"falsified_hypothesis",True)
macro1679="a429029ee2e872f4ed4c91ef410ac9819eb070a1"
store("euro-cycles-clock",macro1679,"同一批原点 90 天内，工业到通胀有 12 次等到确认，通胀到工业有 13 次，均未早于经济变化月份。",["EA_IP","HICP","DFR","ECB_BLS"],
    "2007..2026",["r1656/leads.csv","r1658/support.csv"],
    ["先前经济期不得跳过。"],["按银行回顾季确定的起点只作代理。"])
store("euro-reversal-buffer",macro1679,"物价快报增加的三次半年窗口真实提前均只剩一天，等下一笔报价后全部消失。",["EA_IP","HICP"],
    "2007..2026",["r1659/changes.csv","r1661/late.csv","r1664/summary.csv"],
    ["统一以快报日后 180 天截止。"],["三月变化符号还会受工业首报精度影响。"])
store("euro-news-to-growth",macro1679,"快报对工业下一月虽改善两个模型的均方误差，复杂扩展仍比零变化高 15.54%。",["EA_IP","HICP"],
    "2007..2026",["correction1672.md","r1672/pairs.json","r1672/controls.csv","r1672/results.json"],
    ["独立计算发现漏接一份快报，全部修正复算。"],["对四季度后银行标准只剩 13 个分离窗口。"],"falsified_hypothesis",True)
store("euro-news-btc-risk",macro1679,"工业公告后的 BTC 三十日风险增量在延迟一日后消失。",["BTCUSDT"],
    "2020-04..2025-10",["r1679/pairs.json","r1679/controls.csv","r1679/results.json"],
    ["当次欧洲日末后首个 UTC 日末收盘。"],["删两个最大贡献窗口后主时钟增量也变负。"],"falsified_hypothesis",True)
macro1733="d8ddb64296a6ee548e249fa89a1cd722c16351c9"
store("money-growth-restated",macro1733,"2002 年后 298 个月，M3 有 114 次前月重述，24 次改变与前次首报直接相比的方向分类。",["M3","M1"],
    "2002-01..2026-10",["r1681/printed.csv","r1696/revisions.csv","r1697/matches.csv"],
    ["以每一版当月减其内前月。"],["早期口径及目录日期另列。"])
store("money-private-borrowing",macro1733,"家庭贷款对半年企业贷款回归内部误差改善 41.90%，加入后仍比近期变化延续高约 78%。",["HH","NFC","M1"],
    "2016-06..2026-10",["r1694/pairs.json","r1694/results.json","r1694/controls.csv"],
    ["两类贷款同版同调整项。"],["半年只有 11 个分离窗口。"],"insufficient_evidence",True)
store("restatement-policy-price",macro1733,"M1、M3 的上期重述改善半年和一年利率预报，但未超过三个简单基准。",["M1","M3","DFR"],
    "2007-07..2025-10",["r1708/pairs.json","r1708/controls.csv","r1708/results.json"],
    ["训练标签严格成熟。"],["未从当期同比新变化取得同样优势。"],"insufficient_evidence",True)
store("excess-forecast-magnitude",macro1733,"121 条不同扩展预测路径中，87 条与目标的平均乘积为正，调整平方项却大于两倍乘积。",["HICP","DFR","NFC","M3"],
    "2007..2026",["r1709/groups.csv","r1711/benchmarks.csv","r1715/findings.csv"],
    ["事后损失恒等分解。"],["折半只用作诊断，不能选取事后最优权重。"])
store("existing-latest-headline",macro1733,"工业报告日 190 个原点中 188 个已有较新的通胀快报。直接沿用最新同比即可超过加入工业新闻后的复杂模型。",["HICP"],
    "2009..2025",["r1716/anchors.csv","r1721/comparisons.csv","r1722/summary.csv"],
    ["目标为下一完整月正式同比。"],["同一信息并未带来独立的工业预报优势。"])
store("energy-month-forecast",macro1733,"25 日快报预报加入能源变化过初筛，复杂模型不及带相同信息的简单扩展。",["HICP","BRENT","EURUSD"],
    "2015-07..2026-11",["r1730/pairs.json","r1730/results.json","r1733/diagnostics.csv"],
    ["实际归档与首次快报。"],["一项模拟临界值变化没有改变正式拒绝。"],"falsified_hypothesis",True)
macro1768="8b90da07c0cc9cc432ef2851f79b779edb534c33"
store("euro-yield-release-risk",macro1768,"欧元快报改善 126 报价日 AAA 短端风险模型，但只留分离窗口后误差恶化 1.81%。",["AAA2Y","HICP"],
    "2007..2026",["r1742/controls.csv","r1742/pairs.json","r1745/exact1742.csv"],
    ["预测和原始模拟经独立核查，后续精确质量为独立算法自审。"],["估计曲线缺即时版本证明。"],"falsified_hypothesis",True)
store("bootstrap-floor",macro1768,"R1679 和 R1742 的原模拟无法触及 5% 线，精确计数修复后，原校正下仍无通过项。",["BTCUSDT","AAA2Y","EA10Y"],
    "2011..2026",["r1743/resolution.csv","r1745/exact1679.csv","r1745/exact1742.csv","r1746/check.csv"],
    ["原方案和样本恒定。"],["年度重抽质量不等同于真实总体概率。"])
store("euro-credit-pricing",macro1768,"2013 年 7 月以来的 160 个企业综合借款成本首报有 95 个与更新后的数据库值不同。",["EA_MIR"],
    "2013-07..2026-10",["r1755/first.csv","r1756/prices.csv"],
    ["首次公布的企业和购房综合成本。"],["综合成本也受产品组合影响。"])
store("euro-realized-pending",macro1768,"将最新已公布的调息额直接加到企业利率月报的简单基准很强，但误差减少的 86% 来自 2022 年 7 月起的阶段。",["DFR","EA_MIR"],
    "2013-07..2026-10",["r1762/episodes.csv","r1762/pairs.json","r1762/results.json"],
    ["仅对银行月报实际发出后首个完整月。"],["分离后有政策缺口的仅 5 次。"],"insufficient_evidence",True)
store("mortgage-fixation",macro1768,"住房贷款第三月沿政策方向变化的短期与长期差，以统计月为基准 7 次均为正，改用决议日已公布水平仅 6 次。",["DFR","EA_MORTGAGE"],
    "2003-11..2026-10",["r1768/independent.csv","r1768/pairs.json","r1768/signs.csv"],
    ["独立核对 38 份原件。"],["2011 年 11 月改变符号，样本不足。"],"insufficient_evidence",True)
macro1802="3230259ea87b461a498b52524fd2f41a403a2f9b"
store("loan-volume-then-price",macro1802,"欧元区 125 份同月贷款增速报告比利率先公布中位六天，但短固定期增量依赖两次观察。",["EA_MIR","HH"],
    "2016-06..2026-10",["r1777/gap.csv","r1784/pairs.json","r1784/controls.csv"],
    ["统计月结束以后才估计同月读数。"],["删除 2020 年 5 月及 6 月后改善消失。"],"falsified_hypothesis",True)
store("ppi-next-headline",macro1802,"239 个可核月份中，221 次工业价格的首报已晚于下一统计月的消费者价格快报。",["EA_PPI","HICP"],
    "2007-01..2026-12",["r1786/calendar.csv","r1787/leads.csv"],
    ["使用官方公告标题与真实日期。"],["13 次同日，5 次早一天。"])
store("ppi-season-controls",macro1802,"当月快报预报加入生产价格后平方误差在全历史改善，排除 2022–23 后恶化。",["EA_PPI","HICP"],
    "2007..2026",["r1794/pairs.json","r1794/controls.csv","r1794/results.json"],
    ["按当日可见锚点计分，另核验额外控制能源和其他数据迟一天。"],["第六月分离支持不足。"],"falsified_hypothesis",True)
store("flash-parts-semiconductor",macro1802,"发布后 63 日 SOXX 及相对 SPY 预测未胜直接使用快报年率变化的价格模型。",["SOXX","SOXX_SPY","HICP"],
    "2019-04..2025-10",["r1802/pairs.json","r1802/controls.csv","r1802/results.json"],
    ["用本地滚动估计的偏差，不称市场意外。"],["多重计数核验使用同一计数程序、独立路径。"],"falsified_hypothesis",True)
