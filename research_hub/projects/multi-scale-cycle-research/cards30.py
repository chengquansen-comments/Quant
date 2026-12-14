"""Publish only after both implementations agree."""
from update import read,put,Path
import csv,math
def deliver(app):
    app["historical_predictive"]=[]
    for k,r in read("r30/results.json").items():
        other=read("r30/independent.json")[k]
        assert other["status"]==r["status"]=="HISTORICAL_PREDICTIVE"
        for base in ["C","HAR"]:
            assert abs(other["tests"][base]["skill"]-r[base+"_skill"])<1e-10
            for b in ["28","84"]:
                assert other["tests"][base]["bootstrap"][b]["p"]==r[base+"_test"][b]["p"]
        asset=k[:-4]
        key="WEEK-RANGE-"+asset
        card="cards/"+key+".md"
        app["historical_predictive"].append(dict(id=key,asset=k,version="1.0",status=r["status"],reading="UNKNOWN",card=card))
        with open(f"r30/{k}-effects.csv",encoding="utf8") as f:
            effects=[math.exp(float(v["C"])) for v in csv.DictReader(f)]
        ci=r["C_test"]["84"]["ci"]
        Path(card).write_text(f"""# {key} 1.0 · {asset} 次日振幅

**HISTORICAL_PREDICTIVE · L2 历史通过 · 当前读数 UNKNOWN**  
仅适用 Binance {k} 现货 UTC 日线。独立前瞻 0，未进入 L3。未给出仓位或交易建议。

## 预测什么

预测次日 log(log(最高价/最低价)) 的条件均值，以该尺度均方误差评分。次日 UTC 为周六或周日记 1，其他为 0。固定其他输入，12 次季度拟合中周末效应均负。把模型预测取一次指数，周末典型对数振幅相当于相同状态工作日的 {min(effects):.1%}–{max(effects):.1%}。这不是原始振幅的算术平均预测。不能推断价格方向、罕见跳跃、杠杆安全性或收益。

完整收盘后计算，当天与次日相邻，实时发布和处理延迟未验证。HAR 输入为当日对数振幅与其 7、30 日均值。C 另含 21 日趋势、63 日回撤、21 日波动、30 日下行波动和 EWMA。X 为 C 加周末项。季度扩窗，训练末标签严格早于季初，按训练集标准化，岭惩罚 10。缺日、异常高低或未收盘不出读数。

## 同日比较

已见历史，原点 2024-01-01 至 2026-10-20，最后标签 2026-10-21，{r['n']} 日含 {r['weekend_n']} 个周末目标。

|基线|原误差|加周末项|改善|去贡献最大两个 28 日块|
|---|---:|---:|---:|---:|
|C|{r['C']:.6f}|{r['X']:.6f}|{r['C_skill']:.2%}|{r['C_test']['omit2']:.2%}|
|HAR|{r['HAR']:.6f}|{r['Hplus']:.6f}|{r['HAR_skill']:.2%}|{r['HAR_test']['omit2']:.2%}|

X 对 C 逐年改善 {r['C_2024']:.2%}、{r['C_2025']:.2%}、{r['C_2026']:.2%}（末年不完整）。工作日 {r['C_weekday']:.2%}，周末 {r['C_weekend']:.2%}。只按周末两组预测的误差 {r['type']:.6f}。84 日循环块未校正 95% 配对损失差区间 [{ci[0]:.5f}, {ci[1]:.5f}]。两币、两基线、两块长共八项，族内调整 p 均为 0.0004，未校正整个项目的搜索。资产和测试期相关。

## 后续反证

[延迟与完整星期](../r31/lag.csv)显示完整星期优于二元周末项。二元版本的增量仅相对无日历对手成立。[高振幅事件](../r32/state.md)样本不足。两项均为复用历史。

## 复核与失效

[设计](../design28.md) · [发现](../r28/scores.csv) · [冻结](../freeze30.md) · [主实现](../validate30.py) · [独立 Agent](../review30.py) · [主结果](../r30/results.json) · [独立结果](../r30/independent.json) · [季度差](../r30/{k}-effects.csv)

输入为本地哈希锁定的历史回补。交易时段、参与者组成或周末流动性变化可使效应漂移。如前瞻不再优于无日历对手，应停止应用评估。不得据典型振幅较低放宽风险限制。
""".replace("  \n","\n"),encoding="utf8")
    return app
if __name__=="__main__":
    put("application.json",deliver(read("application.json")))
