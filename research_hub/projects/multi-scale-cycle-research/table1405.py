"""Six fixed forecast horizons after a dated model update, with sample support."""
from assets1399 import universe,coins,calendar,trading,pd,Path
def run():
    d=pd.read_csv("r1405/scores.csv")
    lines=["# GDPNow 更新后，各资产的六个期限",
     "这项研究问的是当季增长估计的最新修正，能否改善对更新日之后资产变化的预测。相邻两次估计必须是同一目标季。用 [ALFRED 历史档](https://alfred.stlouisfed.org/series/downloaddata?seid=GDPNOW)日期，按纽约日期结束才可使用，留到再下一次市场收盘开始计分。当时已知的前次估计、所处季度阶段、最近市场趋势和波动都已入基线。慢价格口径下，市场数据须已通过原档成熟缓冲。",
     "[方法](design1398.md) · [原点](r1398/releases.csv) · [全部对手与敏感性](r1402/metrics.csv) · [共同日期](r1403/shared.csv) · [与后来公告重合](r1403/overlap.csv) · [模型和归档时钟](r1389/state.md)",
     "数字为加入最新 GDPNow 修正后，均方误差相对复杂基线下降的百分比，负数表示恶化。括号内为可用预测次数 / 不重叠区间。＊表示未达到支持要求，其余也未能通过全部门槛。披露时刻无法精确到分钟。ETF 只作拆股调整，未计分红和交易成本。任何一格均不能当作投资收益。"]
    n=0
    for measure in ["target","vol"]:
        lines.append("## "+("累计价格对数变化" if measure=="target" else "日变动均方根的对数"))
        for coin in [False,True]:
            terms=(calendar if coin else trading)[int(measure=="vol"):]
            table=["|"+("UTC 自然日" if coin else "交易日")+"|"+"|".join(map(str,terms))+"|","|---|"+"---:|"*len(terms)]
            for k in universe:
                if (k in coins)!=coin:continue
                row=[k]
                a=d[(d.asset==k)&(d.measure==measure)].set_index("h")
                for h in terms:
                    v=a.loc[h]
                    row.append(f"{100*v.skill:+.2f}（{v.n}/{v.independent}）"+("＊" if v.outcome=="BLOCKED" else ""))
                    n+=1
                table.append("|"+"|".join(row)+"|")
            lines.append("\n".join(table))
    assert n==len(d)==121
    lines.extend(["## 为什么不能只读正值",
      "BTC 的 90 个自然日价格变化有 494 次评分，来自 28 个增长季度，最多可分出 27 个独立价格区间。复杂基线上改善 6.03%，只取六期共同日期变为约 −2.5%。复杂加项模型均方误差 18,537，训练历史均值预测只有 1,276。2020Q2 在复杂加项模型的全部平方误差里占 90.72%。[最大误差的独立代码检查](r1408/state.md)",
      "黄金的 63 交易日波动在同一对照上改善 6.09%，但不含 2020–21 的评分区间反而恶化 0.35%，且加项后误差 0.368 高于历史均值预测的 0.144。121 项中 77 项未通过，44 项支持不足。不能把某个期限的改善归结为宏观数据引起的交易机会。"])
    Path("GDP-NOW-ASSETS.md").write_text("\n\n".join(lines)+"\n",encoding="utf8")
if __name__=="__main__":run()
