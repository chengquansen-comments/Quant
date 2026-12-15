from update import put,read
from pathlib import Path
import csv
def register():
    app=read("application.json")
    app["historical_limited"]=[r for r in app["historical_limited"] if not r["id"].startswith("MEETING-RANGE-")]
    with open("r297/scores_by_period.csv") as f: extension=list(csv.DictReader(f))
    with open("r296/effects.csv") as f: effects=list(csv.DictReader(f))
    for k in ["ETHUSDT","SOXS"]:
        r=read("r295/results.json")[k]
        assert r["status"]=="HISTORICAL_LIMITED"
        stamp="MEETING-RANGE-"+k
        path="cards/"+stamp+".md"
        app["historical_limited"].append(dict(id=stamp,asset=k,version="1.0",status=r["status"],reading="UNKNOWN",card=path))
        mult=[float(x["multiple"]) for x in effects if x["asset"]==k and x["model"]=="C"]
        extended=next(x for x in extension if x["sample"]=="new" and x["asset"]==k and x["model"]=="C")
        lines=[f"# MEETING-RANGE 1.0 · {k} 预排会议日下午振幅","","**HISTORICAL_LIMITED · 受限历史证据 · 当前读数 UNKNOWN**","",
            "## 预测时钟与含义","",
            "纽约时间 09:20，使用前一完整交易日及以前的历史和事先公布的 FOMC 初定第二日，预测当日 13:45–15:30 的 ln(ln(最高价/最低价))。目标日任何成交、实际利率决定和记者会内容不可见。早收会话没有该完整目标。只覆盖美股常规交易日。",
            "SOXS 取真实 SIP 十五分钟高低。53 场实际会议中，前收原锚 15% 损失线仅 1 次在研究窗内首次触及。不能把振幅估计替代空头尾部预警。" if k=="SOXS" else
            "ETHUSDT 为 Binance USDⓈ-M 一分钟标记价格高低。时段服从美国夏令时，不对应 UTC 自然日振幅，不改变 Z2 日线时钟。","",
            "S 为历史同窗前 1、5、21 会话均值。C 再加入 09:30–16:00 同尺度均值。两者均控制星期、季度末月和月内日期分组。季度初前至少 500 条成熟训练标签，标准化、裁剪、岭惩罚 10。各自扩展仅加预排日标志。","",
            f"保持市场状态及其他日期变量相同，复杂模型的预排日典型振幅为普通日的 {min(mult):.2f}–{max(mult):.2f} 倍。该倍数来自对数尺度的预测差，不等同于收益、算术均值或交易方向。","",
            "## 已见历史与复核","",f"{r['first']} 至 {r['last']} 的 {r['n']} 个可评分日，36 个预排日期。正数表示 MSE 下降。两套实现逐行核验。","",
            "|对手|原 MSE|加入日程|全体改善|预排日|普通日|删最强两次会议|最大调整 p|","|---|---:|---:|---:|---:|---:|---:|---:|"]
        for m in ["S","C"]:
            t=r["tests"][m+"_28"]
            p=max(x["adjusted"] for key,x in r["tests"].items() if key.startswith(m))
            lines.append(f'|{m}|{r["loss"][m]:.6f}|{r["loss"][m+"x"]:.6f}|{t["skill"]:.2%}|{r["tests"][m+"_3"]["skill"]:.2%}|{t["ordinary"]:.2%}|{t["trim"]:.2%}|{p:.4f}|')
        lines+=["",f'已见外延共 {extended["n"]} 日，仅 {extended["meetings"]} 个会议。复杂模型全体改善 {float(extended["gain"]):.2%}。会议数不足以判断持续性。',"",
            "实际会议样本已在 R293 用于发现，日历测试重用了对应日期，不能计作独立时间确认。跨资产共享同一组会议。BTC 的会议子集校正未通过。原全天日历拒绝不变。缺档、会期变更或数据接收时刻无法证实时保持未知。没有会议日前瞻成绩或仓位应用。","",
            "[初定日程与公告](../r34/tentative.csv) · [冻结条件](../freeze295.md) · [原始结果](../r295/results.json) · [独立复核](../r295/independent.json) · [季度影响](../r296/effects.csv) · [外延](../r297/scores_by_period.csv) · [实际触及](../r293/touches.csv)"]
        lines+=["","[上午和午间六项反证](../r301/state.md)全部拒绝。下午结论经[跨时段校正](../r303/state.md)不变。"]
        if k=="SOXS":lines+=["","[逐年龄核算](../r299/state.md)的 238 行共享 53 场会议，窗内仅 1 次首触。[峰值损失](../r300/state.md)受个别会议影响明显。"]
        if k=="ETHUSDT":lines+=["","[普通日实测](../r320/state.md)已评分一天。下午 Cx 仍高估当日振幅，未检验会议日。"]
        Path(path).write_text("\n".join(lines)+"\n",encoding="utf8")
    put("application.json",app)
if __name__=="__main__":register()
