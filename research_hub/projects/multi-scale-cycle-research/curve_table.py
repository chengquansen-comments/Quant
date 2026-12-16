"""Publish the decision-relative time origin and actual sample sizes for each term."""
from reaction1468 import universe,legacy,coins,trading,calendar,pd
from pathlib import Path
def run():
    macro=pd.read_csv("r1465/scores.csv")
    market=pd.read_csv("r1472/scores.csv")
    missing=pd.read_csv("r1472/unavailable.csv")
    assert len(market)+len(missing)==176 and len(macro)==28
    lines=["# 议息决定后的利率构成与分期限预测",
        "在相同交易日，名义利率的变化可拆成实际利率变化和通胀补偿变化。问题是已经知道政策动作、五年和十年名义变动后，分解还增加多少预测信息。通胀补偿还可能包含流动性和风险补偿，不能直接当作通胀预期。",
        "所有主比较按公告日 t 后第八个自然日的版本复查当日和上个共同报价日，t+8 的纽约日期结束前不采用任何会后分解。市场从此后第一收盘再数足期限，宏观从所在月份结束后再计完整月份。在会议日到资料核验之间已经实现的价格变化不计入未来。不能将下面的结果解释成公告后头八天的可执行收益。",
        "[声明日与回看日期](r1455/calendar.csv) · [报价同日性](r1456/meetings.csv) · [四轴模型](r1463/metrics.csv) · [市场模型](r1469/metrics.csv) · [同日样本](r1470/shared.csv)",
        "每格为在名义利率等复杂基线上再加入两条实际利率变化后，均方误差下降的百分比。负数表示预测更差。括号内为实际可评分原点 / 不重叠区间。＊为未满足全部支持要求。— 为无法评分。",
        "## 宏观变化",
        "月末控制，未来完整月。前四列截至该月的累计变化，后三列结束于同一月份，只算单独一段。重叠区间按整个预测期计算。"]
    def value(t):
        if not len(t):return "—"
        assert len(t)==1
        v=t.iloc[0]
        return f"{100*v.skill:+.2f}（{v.n}/{v.independent}）"+("＊" if v.outcome=="BLOCKED" else "")
    block=["|经济目标|1 月|3 月|6 月|12 月|2–3 月|4–6 月|7–12 月|","|---|"+"---:|"*7]
    for k,name in [("I","工业生产"),("P","总体 CPI"),("M","有效联邦基金利率"),("C","Baa 减 Aaa")]:
        cells=[value(macro[(macro.asset==k)&(macro.h==h)&(macro.offset==offset)]) for h,offset in [(1,0),(3,0),(6,0),(12,0),(3,1),(6,3),(12,6)]]
        block.append("|"+name+"|"+"|".join(cells)+"|")
    lines.append("\n".join(block))
    lines.extend(["## 资产和利率",
           "较长历史使用美国市场、银行业和电子设备行业相对市场的组合以及两条定盘利率。DGS2、DGS10 是负的收益率基点变化，并非债券总回报。ETF 拆股调整，未计现金分配和交易成本。采用较慢的历史行情可见性口径，另做首收盘可用及推迟一收盘复算。"])
    for what in ["target","vol"]:
        lines.append("### "+("累计价格或利率变化" if what=="target" else "日变动均方根的对数"))
        for unit,domain,terms in [("长历史有效日",legacy,trading),("ETF 交易日",[k for k in universe if k not in coins],trading),("现货自然日",coins,calendar)]:
            seq=terms[int(what=="vol"):]
            block=["|"+unit+"|"+"|".join(map(str,seq))+"|","|---|"+"---:|"*len(seq)]
            for k in domain:
                x=market[(market.asset==k)&(market.measure==what)]
                block.append("|"+k+"|"+"|".join(value(x[x.h==h]) for h in seq)+"|")
            lines.append("\n".join(block))
    for name,g in [("宏观",macro),("市场",market)]:
        lines.append(name+"组中，"+"，".join(f"{k} 有 {v} 项" for k,v in g.outcome.value_counts().items())+"。")
    lines.append("另有 "+str(len(missing))+" 项没有形成预测。[缺失记录](r1472/unavailable.csv) · [零波动处理](units1468.md) · [原始价格资料](r423/state.md)。")
    Path("POLICY-CURVES.md").write_text("\n\n".join(lines)+"\n",encoding="utf8")
if __name__=="__main__":run()
