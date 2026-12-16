"""Term tables with own sample size and honest support annotations, including the frozen basket."""
from conditions1367 import pd,np,events,etf,coins,h1,h2
from pathlib import Path
def run():
    d=pd.read_csv("r1373/scores.csv")
    miss=pd.read_csv("r1372/missing.csv")
    assert len(d)+len(miss)==308
    lines=["# 公布前的信用背景能否改变公告后的预测",
        "美国总体 CPI 和费城制造业新订单分别检验。第一项取总体 CPI 首报减去克利夫兰联储公告前模型估计，第二项取新订单扩散指数。信用背景是报告日期严格之前、最新已确认的 13 周信用变化相位。同日金融条件报告不用。仅在两个主效应之外加入二者的乘积。因此以下数值只说明同一个公告指标在不同信用环境下是否需要不同系数。",
        "[设计](design1366.md) · [原点](r1366/inputs.csv) · [慢一周及迟一收盘](r1370/timing.csv) · [同批事件](r1371/shared.csv) · [全部筛选](r1373/scores.csv) · [缺失](r1372/missing.csv)",
        "各格为加入交互项后，相对复杂对照的均方误差下降百分比。负值说明变差，括号为当期已有完整结果的滚动评分次数。星号表示未达到完整支持要求；无记录用空横线。S、C、历史均值及简单延续比较、阶段剔除和时钟检验全部保留。98 项未通过、158 项支持不足、52 项未形成评分。所有可评分项都未通过全部检验。",
        "预测原点是信息可用后的首个收盘。ETF 取拆股调整价格，按交易日，不计分红、费用。加密现货按 UTC 日收。冻结篮子和 BTC 相对篮子按 UTC 20 时标记。两币段为 ETH、SOL，三币段加入 HYPE，不跨接、不补价。这些是误差变化，不是投资收益。"]
    total=0
    for event in events:
        for name in ["return","risk"]:
            heading="CPI" if event=="US_CPI" else "费城制造业新订单"
            lines.append("## "+heading+"公布后的"+("累计对数价格变化" if name=="return" else "日变动均方根的对数"))
            for group,terms in [(etf,h1),(coins,h2)]:
                hs=terms[int(name=="risk"):]
                table=["|"+("交易日" if group==etf else "自然日")+"|"+"|".join(map(str,hs))+"|","|---|"+"---:|"*len(hs)]
                for asset in group:
                    for regime in (["two","three"] if asset in ["ALT","BTC_ALT"] else ["all"]):
                        a=d[(d.asset==asset)&(d.measure==name)&(d.event==event)&(d.regime==regime)].set_index("h")
                        label=asset+dict(all="",two=" 两币段",three=" 三币段")[regime]
                        row=[label]
                        for h in hs:
                            if h not in a.index:row.append("—");continue
                            value=a.loc[h];total+=1
                            flag="＊" if value.outcome=="BLOCKED" else ""
                            row.append(f"{100*value.skill:+.2f}（{value.n}）{flag}")
                        table.append("|"+"|".join(row)+"|")
                lines.append("\n".join(table))
    assert total==len(d)
    lines.extend(["## 两个容易被误读的数字",
      "CPI 公布后，SOXX 相对 SPY 的 63 日波动预测在复杂基线上改善 11.40%，但加项模型误差 0.1301 仍高于历史波动延续 0.1183。简单模型的平均绝对误差也没有改善。",
      "BTC 现货 365 日累计变化的 47 次评分在复杂基线上改善 15.65%，只有 4 个独立区间。不能把这 47 次当作 47 年数据。[两项复核方案](freeze1374.md) · [独立核验结论](r1374/state.md)"])
    Path("RELEASE-CONDITIONS.md").write_text("\n\n".join(lines)+"\n",encoding="utf8")
if __name__=="__main__":run()
