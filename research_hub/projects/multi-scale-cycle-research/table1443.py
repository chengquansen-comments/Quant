"""Readable tables with explicit market horizons, margins and effective sample counts."""
from assets1399 import universe,coins,calendar,trading,pd,Path
def run():
    s=pd.read_csv("r1443/scores.csv")
    rows=["# 续请增加之后，披露日以后的资产效果",
        "每次保险数据共同更新时，用新申请人数和上次可见的持续领取人数作为已知背景。比较新增的持续领取最近四周均值相对前四周的变化，能否改善资产后续的累计变化和波动预测。宏观输入使用相对前 104 个有效版本的排序。价格控制按慢时钟、各系列最新经济周、纽约归档日期结束后第一次合格收盘。历史版本日不保证就是劳动部发稿的分秒。",
        "[协议](design1436.md) · [周报信息](r1436/releases.csv) · [滚动核验](r1438/checks.csv) · [全部口径](r1440/metrics.csv) · [相同原点](r1441/shared.csv) · [筛选](r1443/scores.csv)",
        "均方误差相对复杂模型下降百分比，负值代表变差。括号内为可评分次数 / 原点至目标末端的不重叠区间数。＊表示支持不足。ETF 为拆股调整价格，不计股息及交易费用。数字不能视为投资回报。"]
    total=0
    for metric in ["target","vol"]:
        rows.append("## "+("累计对数价格变化" if metric=="target" else "日变动均方根的对数"))
        for coin in [False,True]:
            terms=(calendar if coin else trading)[int(metric=="vol"):]
            block=["|"+("自然日" if coin else "交易日")+"|"+"|".join(map(str,terms))+"|","|---|"+"---:|"*len(terms)]
            for k in universe:
                if (k in coins)!=coin:continue
                g=s[(s.asset==k)&(s.measure==metric)].set_index("h")
                record=[k]
                for h in terms:
                    v=g.loc[h]
                    record.append(f"{100*v.skill:+.2f}（{v.n}/{v.independent}）"+("＊" if v.outcome=="BLOCKED" else ""))
                    total+=1
                block.append("|"+"|".join(record)+"|")
            rows.append("\n".join(block))
    assert total==len(s)==121
    rows.append("本次 121 项的正式筛选计数为 "+"，".join(f"{k} {v} 项" for k,v in s.outcome.value_counts().items())+"。各期限共享公告，不是独立发现。")
    Path("CLAIMS-ASSETS.md").write_text("\n\n".join(rows)+"\n",encoding="utf8")
if __name__=="__main__":run()
