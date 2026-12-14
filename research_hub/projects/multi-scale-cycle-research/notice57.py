"""Attach immutable recent counterevidence to historical cards, without changing verdicts."""
from update import read,put,Path
import csv
def load_rows(file):
    with open(file,encoding="utf8") as f:
        return {r["asset"]:r for r in csv.DictReader(f) if r["model"]=="C"}
def load_quantiles(k):
    with open("r163/pinball.csv",encoding="utf8") as f:
        d={r["period"]:float(r["skill"]) for r in csv.DictReader(f) if r["model"]=="C" and r["asset"]==k and r["state"]=="all"}
    return d["base"],d["late"]
def attach():
    latest=load_rows("r56/extension.csv")
    summary=load_rows("r57/summary.csv")
    app=read("application.json")
    for row in app["historical_predictive"]:
        k=row["asset"]
        a,b=latest[k],summary[k]
        row["extension"]="SHORT_HISTORY_UNSTABLE"
        row["extension_ref"]="r56/extension.csv"
        p=Path(row["card"])
        original=p.read_text(encoding="utf8")
        marker="## 新增 52 日反证"
        if marker in original:
            continue
        header,body=original.split("\n",1)
        warning=f"""
{marker}

**近期不稳，暂不用于配置。** [外延窗口](../r56/extension.csv)的目标日为 2026-10-22 至 12-12。按下文相同的复杂基线，改善 {float(a['skill']):+.2%}，周末子集 {float(a['weekend']):+.2%}，去贡献最高一周 {float(a['omit_week']):+.2%}。去最差单日则为 {float(b['omit_worst']):+.2%}。15 个周末目标仅 {b['weekend_wins']} 个优于对手。去除只是敏感性核算，原始全段结果优先。[对账](../r55/checks.csv) · [同长度分段](../r57/summary.csv) · [归因限制](../r57/state.md)

这一段是冻结前已发生的历史，沿用季度初参数。以下原验收结论限原窗口。
"""
        venue={"BTCUSDT":"原 1,024 日在 Bitstamp 改善 20.67%，新段 Kraken −2.60%、Bitstamp −2.01%。",
               "ETHUSDT":"原 1,024 日在 Bitstamp 改善 11.64%，新段 Kraken −0.82%。",
               "SOLUSDT":"新段 Kraken +0.70%，去最强一周 −2.00%。",
               "BNBUSDT":"新段 Kraken +0.43%，去最强一周 −2.16%。"}[k]
        extra="\n[美元市场复核](../r160/state.md)与[近期反证](../r161/stress.csv)使用相同预测，仅换实际标签。"+venue+"市场相关，不能重复计数。\n"
        q=load_quantiles(k)
        note=f"\n[90% 条件分位压力检验](../r163/state.md)的全样本分位损失改善为原段 {q[0]:+.2%}、新增 52 日 {q[1]:+.2%}。原版本只针对典型振幅，不用于放宽尾部限制。\n"
        if k=="BNBUSDT":
            note+="\n[最低改善审计](../r184/margins.csv)中，改为检验改善超过 1% 后，原族调整 p 最大 0.1384，不能确认这一幅度。\n"
        p.write_text(header+"\n"+warning+extra+note+body,encoding="utf8")
    put("application.json",app)
if __name__=="__main__":
    attach()
