"""Versioned findings reference only commits at which evidence already exists."""
from update import put
def store(key,sha,claim,assets,dates,refs,conditions,exceptions,category="historical_description",agent=False):
    base="https://github.com/chengquansen-comments/Quant/blob/"+sha+"/research_hub/projects/multi-scale-cycle-research/"
    put_dir="knowledge/"+key
    from pathlib import Path
    Path(put_dir).mkdir(exist_ok=True)
    put(put_dir+"/v1.json",dict(protocol_version="1.0.0",project_id="multi-scale-cycle-research",knowledge_version="v1",
        knowledge_id=key,assets=assets,claim=claim,sources=[base+x for x in refs],category=category,
        evidence_grade="已见历史，独立 Agent 复核" if agent else "已见历史，自审",conditions=conditions,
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
