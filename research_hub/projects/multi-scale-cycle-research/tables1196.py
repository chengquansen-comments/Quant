"""Emit the four-axis horizon tables directly from the numerical evidence."""
from pathlib import Path
import pandas as pd
def run():
    z=pd.read_csv("r1196/matrix.csv")
    assert len(z)==48 and not z.duplicated(["source","target","h"]).any()
    axis={"I":"工业增长","P":"消费价格","M":"政策利率","C":"信用利差"}
    s=["# 四个周期之间的领先关系与预测误差","","[逐期限比较](cycle-terms-report.html) · [已知政策差异](r1202/state.md) · [独立复核](r1197/state.md)","",
       "美国月度资料，同一版本下比较三个月变化。工业增长为工业产出，通胀用总体 CPI，货币用有效联邦基金利率，信用用 Baa 减 Aaa 公司债利差。后两者与货币数量、银行贷款标准分开研究。","",
       "每个 t 月末只读 t−1 版中截至 t−2 的资料。预测的是 t 之后新的完整月份。中间已经结束的两个月不计入目标。历史档案在 2015 年前采用重建版本。结果没有因果解释，也没有任何一项通过全部预测门槛。","",
       "[版本与规则](design1190.md) · [全部系数和区间](r1192/coefficients.csv) · [时间分段](r1193/sensitivity.csv) · [逐原点](r1194/paths.csv.gz) · [预测评分](r1195/scores.csv) · [矩阵](r1196/matrix.csv)",""]
    for key,title,description,mul,precision in [
         ("C_gain","加入来源轴后，复杂模型的均方误差改善百分比","正数表示加入来源轴的最新变化后，滚动预测误差降低。各期限以当时全部可用原点训练，评分日期会因成熟期变化。",100,2),
         ("S_gain","相对简单模型的均方误差改善百分比","简单基线只知道目标轴当前与之前三个月的变化。两套模型同时改善至少 1% 的只有四个组合。",100,2),
         ("vs_U","完整复杂模型相对历史均值的改善百分比","正数表示相对训练期已成熟目标的平均变化更准确。上面四个组合在此表全部为负。",100,2),
         ("effect","300 个共同原点上的条件关联","控制其余输入，来源变化增加一个样本标准差时，目标的同期估计差。目标为工业或 CPI 时单位是对数百分点，目标为利率或信用差时是百分点。正负只表示估计方向。",1,3)]:
        s.extend(["## "+title,"",description,"","|来源 → 目标|1 个月|3 个月|6 个月|12 个月|","|---|---:|---:|---:|---:|"])
        for j,jname in axis.items():
            for k,kname in axis.items():
                if j==k:continue
                v=z[(z.source==j)&(z.target==k)].sort_values("h")
                assert v.h.tolist()==[1,3,6,12]
                rates=[f"{x*mul:+.{precision}f}".replace("-","−") for x in v[key]]
                s.append("|"+"|".join([jname+" → "+kname]+rates)+"|")
        s.append("")
    s.extend(["## 最值得区分的一项","","信用差三月变化增加约 26.3 基点，与随后六个月政策利率变化增加 22.9 基点相关。按 48 个方向及期限调整后，两种协方差带宽均未覆盖零。对复杂基线的滚动误差改善约 5.99%，简单对照却恶化 1.41%，完整复杂模型还输给历史均值。不能据此建议提前押注政策方向。","",
              "[公告真实提前量](r1079/state.md) · [供需口径](r1012/state.md) · [市场后续表现](POST-RELEASE.md) · [证据索引](INDEX.md)"])
    Path("CYCLE-HORIZONS.md").write_text("\n".join(s)+"\n",encoding="utf8")
if __name__=="__main__":run()
