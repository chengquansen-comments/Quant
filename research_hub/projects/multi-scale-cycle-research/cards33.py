from update import read,put,Path
def deliver(app):
    app["historical_predictive"]=[v for v in app["historical_predictive"] if not v["id"].startswith("DOW-")]
    for k,r in read("r33/results.json").items():
        other=read("r33/independent.json")[k]
        assert other["status"]==r["status"]=="HISTORICAL_PREDICTIVE"
        for base in ["C","HAR"]:
            assert abs(other["tests"][base]["skill"]-r["tests"][base]["skill"])<1e-10
            for b in ["28","84"]:
                assert other["tests"][base]["bootstrap"][b]["p"]==r["tests"][base][b]["p"]
        asset=k[:-4]
        key="DOW-TRANSFER-"+asset
        card="cards/"+key+".md"
        app["historical_predictive"].append(dict(id=key,asset=k,version="1.0",status=r["status"],reading="UNKNOWN",card=card))
        c,h=r["tests"]["C"],r["tests"]["HAR"]
        a=r["loss"]
        p=max(t[b]["adjusted"] for t in [c,h] for b in ["28","84"])
        Path(card).write_text(f"""# {key} 1.0 · {asset} 次日振幅

**HISTORICAL_PREDICTIVE · L2 历史通过 · 当前读数 UNKNOWN**

## 定义与边界

Binance {k} 现货完整 UTC 日线。预测次日 log(log(最高价/最低价)) 的条件均值，损失为该尺度均方误差。每季用此前严格成熟的至少 500 行扩窗重估。用次日星期一至日七个互斥指示变量代替周末二分。HAR 使用当日及 7、30 日平均对数振幅，C 再加趋势、回撤、波动、下行波动和 EWMA。训练标准化、截断和岭回归按[冻结规则](../freeze33.md)。行情缺失或未完成时不出读数。

## 证据

已见历史原点 2024-01-01 至 2026-10-20，共 1,024 天。独立 Agent 复核，前瞻 0。按星期取训练均值的误差 {a["type"]:.6f}。

|对手|无日历|周末二分|完整星期|相对周末改善|删最强两块|
|---|---:|---:|---:|---:|---:|
|C|{a["C"]:.6f}|{a["X"]:.6f}|{a["full"]:.6f}|{c["skill"]:.2%}|{c["omit2"]:.2%}|
|HAR|{a["HAR"]:.6f}|{a["Hplus"]:.6f}|{a["Hfull"]:.6f}|{h["skill"]:.2%}|{h["omit2"]:.2%}|

C 相对周末二分逐年改善 {c["annual"]["2024"]:.2%}、{c["annual"]["2025"]:.2%}、{c["annual"]["2026"]:.2%}，末年不完整。两种对手、28/84 日循环区块、两币共八项，族内校正 p 最大 {p:.4f}。共享市场日期，存在资产选择和回补历史限制，不能视作独立市场或全项目搜索校正。

## 风险与失效

只识别星期结构给典型振幅带来的额外信息。若市场参与时段变化或不再优于周末对手，应停止应用评估。收盘时点延迟未做实时验证，不能用来推断方向、尾部安全或交易收益。无 L3 或仓位操作。

[主计算](../transfer33.py) · [逐项结果](../r33/results.json) · [独立实现](../review33.py) · [独立复算](../r33/independent.json) · [输入哈希](../r33/{k}.json)
""",encoding="utf8")
    return app
if __name__=="__main__":
    put("application.json",deliver(read("application.json")))
