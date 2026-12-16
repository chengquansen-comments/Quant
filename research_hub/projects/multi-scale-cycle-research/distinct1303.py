"""Interval matrix. Positive gain is lower forecast error, never an asset return."""
from distinct1299 import pd,np,out,Path
def run():
    m=pd.read_csv("r1301/metrics.csv").query("sample=='all' and timing=='fast'")
    a=pd.read_csv("r1299/coefficients.csv").query("b=='C' and timing=='fast'")
    cols=["source","target","h"]
    d=a[cols+["effect","lower","upper","per_month","sd"]].merge(m[cols+["n","full_span","S_gain","C_gain","Cx","U","zero","hold"]],on=cols,validate="one_to_one")
    d["vs_mean"]=1-d.Cx/d.U
    d["vs_zero"]=1-d.Cx/d.zero
    assert d.groupby(["target","h"]).Cx.nunique().max()==1
    out(d,"r1303/matrix.csv")
    labels=dict(I="工业",P="物价",M="政策利率",C="信用利差")
    texts=["# 四周期在公布后不同月份还剩多少变化",
     "从同一个月末预测四个互不重叠的区间。每段都不使用预测起点之后的信息。下表中的每个数字都属于其标明的一段，不能当成到该月的累计变化。以美国工业产出、CPI、月平均有效联邦基金利率、Baa 减 Aaa 信用利差为代理。月末只读上月版本截至上上月的数值，未来第一个月才开始计分。这是保守可用时点，和精确到公告时分的[资产效果](POST-RELEASE.md)不同。",
     "[冻结设计](design1298.md) · [全部数字](r1303/matrix.csv) · [逐条预测](r1300/paths.csv.gz) · [累计对照](CYCLE-HORIZONS.md) · [公告前估计调整对资产的影响](r1297/state.md)",
     "## 一、历史关系分布在哪一段",
     "300 个共同月末，控制目标自身及其他轴后，来源最近三个月变化增加一个样本标准差，目标在该段的条件变化。工业和物价的单位为百分之一对数百分点，利率和信用为基点。各段长度不同，括号中为每个月的平均量。方向不代表因果。用两组带宽并校正 96 项比较后，没有一项能在两种带宽下都排除零。"]
    head="|来源 → 目标|第 1 月|第 2–3 月|第 4–6 月|第 7–12 月|\n|---|---:|---:|---:|---:|"
    for j in range(2):
        rows=[head]
        for (source,target),g in d.sort_values("h").groupby(["source","target"]):
            parts=[labels[source]+" → "+labels[target]]
            for r in g.itertuples():
                parts.append(f"{r.effect*100:+.2f}（{r.per_month*100:+.2f}）" if not j else f"{r.S_gain*100:+.2f} / {r.C_gain*100:+.2f}")
            rows.append("|"+"|".join(parts)+"|")
        texts.append("\n".join(rows))
        if not j:
            texts.extend(["信用利差三月变化增加 26.28 个基点，随后利率在第 4–6 月的条件变化为 +12.40 基点，平均每月 +4.13。第 7–12 月合计仅 +2.63，且只看公开版本时符号转负。不能据此定出政策转向日。各段使用本段结束后同一版数据，两段相加有时和晚些发布的累计值不同。[统一版本加总核验](r1299/sum.csv)",
              "## 二、在当时加入这个来源能否减少误差",
              "每格为加入来源后相对简单模型 / 复杂模型的均方误差改善百分比。负数表示恶化。全档含早期重建，从最初可用的 60 个成熟标签向前滚动。各段用自己的可评日期。首月仅复核。"])
    texts.extend(["利差对第 4–6 月利率预测在复杂基线上改善 7.01%，简单基线上恶化 5.17%。加项后复杂模型的均方误差 0.285，仍高于历史均值 0.214 和零变化 0.198。没有选择性采纳改善的一列。",
      "## 三、限制和可重复性",
      "36 个新增组合都受公开版本训练期过短限制，长段仅 5 个从原点到终点互不重叠的样本。全档也没有任何一项通过全部检验。在同一目标和期限上，复杂加项模型的全部输入相同，三行只改变去掉的基线变量，不能视为三份独立证据。[全部稳健性](r1301/metrics.csv) · [分段或相减](r1302/state.md) · [版本造成的方向错误](r1298/state.md)。"])
    Path("DISTINCT-LEADS.md").write_text("\n\n".join(texts)+"\n",encoding="utf8")
if __name__=="__main__":run()
