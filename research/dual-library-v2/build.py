"""Reconcile the local source archives, publish summaries and optionally build a private transcript reader."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from notes import NEW

HERE = Path(__file__).resolve().parent
PARENT = "df3470b13de4ec9db7daa4066be573137fdd2ffc"
BASE = "https://github.com/chengquansen-comments/Quant/blob/"+PARENT+"/research/"
HASHES = ["9e0bb509d6abc1996f9ad05d699ac9da8ede4c213f12350400c34cdd77ba9a00",
          "355343e0c0436f0f7178a34c9b464e059249b0ca5e5c77fb2fc9df3c49e612a2"]
GROUPS = {
    "市场状态": "C01 C02 C05 C06 S14 S15 S18 S37 S38",
    "宏观与估值": "C03 C04 C07 C08 C09 C10 S26",
    "波动与突破": "S03 S04 S28 S29",
    "反转与失效": "S07 S08 S09 S30",
    "相对强弱": "C11 C12 S05 S06",
    "成交与结构": "S10 S11 S12 S13 S31 S36",
    "风险与资金": "C13 C14 C15 C16 C17 S19 S20 S21 S22 S32 S35 S39 S40",
    "复盘与验证": "S01 S02 S16 S17 S23 S24 S25 S27 S33 S34"
}
# Cross-reading prompts are editorial hypotheses. They are not attributions of the tested rules.
ROUTES = [
 ("P0A","收缩之后，方向和风险能一起预测吗？","C18 S41 S03 S28 C19",
  "先看低波动可能结束，再看领涨后的有序整理。两者都提到收缩，但前者关心波幅，后者还要确认趋势、量能和位置。",
  "上穿前 55 日最高收盘时，加入前日 21 日与 63 日波动率之比及收缩标记。",
  "没有验证完整 VCP、突破时的成交量或回踩路径。风险预测误差降低，不代表风险本身下降。",1),
 ("P0B","急跌、耗时和放量，哪个才叫投降？","C20 S43 S44 S07 S45",
  "把耗时、成交量和跌幅分栏。第一次回到均线可能发生在一轮下跌中途，最终方向与途中路径并不等价。",
  "价格低于或等于 25 日均线的 95% 时，加入相对此前 63 日的标准化下行冲击。",
  "没有验证放量、第一次回访或先后触及目标与失效线的次序。2026 年仅 1 个纯急跌组。",0),
 ("P1A","越界之后，是延续、回踩还是失败？","C19 S42 S37 C05 S47",
  "阻力带与箱体的边界画法不同。两套观察都需要分清首次越界与事后确认。只知道三个周期同向，还不知道价格刚离开哪一段结构。",
  "过去 5 日与 21 日收益同号时，加入 63 日方向与幅度，评价未来收益与过去 5 日同号的概率。",
  "没有验证周线支撑带或盘中收盘出框。收益误差虽有改善，增强模型仍弱于训练均值。",3),
 ("P1B","相对领先，能说明市场参与面变宽吗？","C24 C12 S04 S46 S47",
  "先写比较对象和分母。某个币跑赢 BTC、三币中有两个上涨、整个山寨市场轮动分别回答不同问题。个股消息跳空另有自己的可见时点。",
  "ETH 或 SOL 过去 15 日累计收益高于 BTC 时，加入三币过去 3 日上涨占比。主目标为后续跑赢 BTC 的概率。",
  "没有验证全市场宽度或稳定币调整市占率。21 日趋势延续变差是另一项目标，不能直接推导相对收益。",4),
 ("P1C","高相关和同步下跌，差别在哪里？","C21 S40 S20 C18 S35",
  "先区分线性同步、排名同步和同向亏损，再看敞口与损失上限。相同仓位不保证每条腿承担相同风险。",
  "本币 21 日波动率较五日前上升时，在已控制相关水平的基础上加入三币平均相关的五日变化。",
  "结果只描述这一篮子的同跌概率。没有识别传染方向、盘中强平或实际持仓尾损。",4),
 ("R6","一次盈利能证明一次决策做对了吗？","C23 S47 S48 S23 S25 C25",
  "改变投入日期、遗漏前几次止损、把以后才出现的信号画回过去，都可能改变结论。先留存可行的替代路径，再谈成功来自哪里。",
  "复盘时先填可用资金和可见信息，再填每次尝试与退出。将执行偏差同结果好坏分开。","这是一条复盘路线，未做新的策略回测。",None),
 ("R7","宏观曲线、风险图和现金计划，如何对齐时间？","C22 C09 C10 C13 C15 C16 C17 S01",
  "把观测日、发布时间、图表版本与现金到账日放在同一张表。平移曲线或更换风险指标时，旧阈值未必还适用。",
  "优先找同一时间已发布的旧版本，用未修订数据复原当时能观察到的信号。","不把节目示例阈值或图表拟合当作可复现的实盘规则。",None)
]
TERMS = [
 "波动 波幅 volatility", "收缩 收紧 contraction compression", "突破 breakout break out",
 "震荡 横盘 盘整 sideways consolidation", "反弹 rally bounce", "回踩 回测支撑 retest",
 "急跌 暴跌 crash selloff sell-off", "投降 capitulation", "回撤 drawdown", "均值回归 mean reversion",
 "支撑带 牛市支撑带 bull market support band", "阻力 resistance", "熊市 bear market bare market",
 "牛市 bull market", "流动性 liquidity", "市占率 主导率 dominance", "相关 相关性 correlation correlated",
 "分散 diversify diversification diversified", "风险 risk", "定投 dca dollar cost averaging",
 "一次投入 lump sum", "周期 cycle", "趋势 trend", "均线 moving average", "山寨 altcoin altcoins alt season",
 "成交量 volume", "减半 halving", "止损 stop loss", "收益递减 diminishing returns", "稳定币 stablecoin stable coins",
 "比特币 bitcoin btc", "以太坊 以太币 ethereum eth", "季节性 seasonality", "通胀 inflation", "失业 unemployment"
]
# Entries separated explicitly so English multi-word phrases remain intact.
def terms(line):
    parts = line.split()
    first = next(i for i,p in enumerate(parts) if p.isascii())
    suffix = " ".join(parts[first:])
    phrases = {"contraction compression":["contraction","compression"],"breakout break out":["breakout","break out"],
               "sideways consolidation":["sideways","consolidation"],"rally bounce":["rally","bounce"],
               "crash selloff sell-off":["crash","selloff","sell-off"],
               "bear market bare market":["bear market","bare market"],
               "correlation correlated":["correlation","correlated"],
               "diversify diversification diversified":["diversify","diversification","diversified"],
               "dca dollar cost averaging":["dca","dollar cost averaging"],
               "altcoin altcoins alt season":["altcoin","altcoins","alt season"],
               "stablecoin stable coins":["stablecoin","stable coins"],"bitcoin btc":["bitcoin","btc"],
               "ethereum eth":["ethereum","eth"]}
    return parts[:first]+phrases.get(suffix,[suffix])


def load(path,expected):
    data=path.read_bytes()
    if sha256(data).hexdigest()!=expected:
        raise ValueError("Source changed: "+str(path))
    return json.loads(data)


def save(path,text):
    path.write_bytes(text.encode("utf8"))


def compact(v):
    return json.dumps(v,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")


def build(sources,local):
    if local:
        if local.resolve().is_relative_to(HERE.parents[1]):
            raise ValueError("Private data must be outside the checkout")
        (local/"pages").mkdir(parents=True,exist_ok=True)
    assigned={code:name for name,items in GROUPS.items() for code in items.split()}
    cards,stats,pages=[],[],[]
    for i,src in enumerate(sources):
        pre="CS"[i]
        lib=load(src/"digest/research.json",HASHES[i])
        db=sqlite3.connect((src/"library.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)
        db.row_factory=sqlite3.Row
        metadata={r["id"]:dict(r) for r in db.execute("select * from videos")}
        offsets,shards={},defaultdict(dict)
        total=0
        for vid,j,start,end,promo,body in db.execute("select * from passages"):
            v=metadata[vid]
            if (vid,j) in offsets or end<=start or not body.strip():
                raise ValueError((vid,j))
            offsets[vid,j]=(start,end,promo)
            day=v["date"].replace("-","")
            group=pre+day[:4]
            record=shards[group].setdefault(vid,[vid,day,v["title"],v.get("flags",""),[]])
            record[-1].append([start//1000,promo,body] if local else None)
            total+=1
        db.close()
        for shard,records in sorted(shards.items(),reverse=True):
            if local:
                save(local/"pages"/(shard+".js"),"receive("+compact(shard)+","+compact(list(records.values()))+")")
            pages.append([shard,len(records)])
        saved=sum(len(z) for z in shards.values())
        if saved != (3135,128)[i] or total != (112024,2944)[i]:
            raise ValueError("Transcript snapshot changed")
        stats.append(dict(source=pre,saved=saved,passages=total,catalog=len(metadata)))
        def point(vid,seq,desc,label,sec=None):
            start,end,promo=offsets[vid,seq]
            if sec is None:
                if promo:
                    raise ValueError("Check promotional content")
                sec=start//1000
            if not start//1000-1<=sec<=end//1000+1 or not re.fullmatch(r"[\w-]{11}",vid):
                raise ValueError((vid,seq,sec))
            meta=metadata[vid]
            day=meta["date"].replace("-","")
            return dict(id=vid,seq=seq,sec=sec,date=day[:4]+"-"+day[4:6]+"-"+day[6:],
                        title=meta["title"],kind=meta["kind"],note=desc,label=label)
        for j,v in enumerate(lib["cards"],1):
            code=pre+str(j).zfill(2)
            refs=[point(r["id"],r["seq"],r.get("note",r.get("point")),r["label"],r["sec"]) for r in v["refs"]]
            cards.append(dict(code=code,title=v["title"],topic=assigned[code],new=False,refs=refs,
                              tag=v.get("status",v.get("source")),keywords=" ".join(v.get(k,"") for k in ("english","aliases","scope")),
                              idea=v.get("summary",v.get("idea")),detail=v.get("context",v.get("rule")),
                              limit=v.get("limit",v.get("risk")),audit=v.get("audit","")))
        for code,title,topic,keywords,idea,limit,audit,rows in NEW:
            if code[0]==pre:
                refs=[point(vid,j,n,"原片定位") for vid,j,n in rows]
                cards.append(dict(code=code,title=title,topic=topic,new=True,refs=refs,keywords=keywords,
                                  tag="情景对读" if not i else ("博主讲解" if code=="S44" else "频道案例转述"),
                                  idea=idea,limit=limit,audit=audit,detail=""))
    studies=[load(HERE.parent/f"p{i}-predictive-v1"/"results.json",digest)["results"] for i,digest in enumerate([
        "674e13da4110418769a548b61bfda15383a3c585c8cda3c1a9d54c4c53952d14",
        "c8101fe6dec2e3e710721f87ced75ae866df10fc86fa4b0e7a667ccee75dc68e"])]
    routes=[]
    for code,title,links,reading,definition,boundary,k in ROUTES:
        route=dict(code=code,title=title,links=links.split(),reading=reading,definition=definition,boundary=boundary)
        if k is not None:
            p=int(code[1])
            route["target"]=k
            route["report"]=BASE+f"p{p}-predictive-v1/README.md"
            route["series"]={}
            for h in (5,10,21):
                result=studies[p][code[2]+str(h)]
                route["series"][h]={key:result[key] for key in ["n","gain","holm"]}
                route["series"][h]["hold"]=result["annual"][-1]
        routes.append(route)
    catalog=load(HERE.parent/"cross-library-factors-v1"/"catalog.json","c589144450a6f98f04e917a410850e870edb716c335c44056a4973a992446a75")
    refs=[r for c in cards for r in c["refs"]]
    counts=dict(cards=len(cards),references=len(refs),points=len({(r["id"],r["sec"]) for r in refs}),
                videos=len({r["id"] for r in refs}),texts=sum(x["saved"] for x in stats),passages=sum(x["passages"] for x in stats))
    obj=dict(version="2.0",cards=cards,stats=stats,counts=counts,routes=routes,terms=list(map(terms,TERMS)),gaps=catalog["gaps"])
    save(HERE/"library.json",compact(obj)+"\n")
    template=(HERE/"template.html").read_text(encoding="utf8")
    page=template.replace("{{LIBRARY}}",compact(obj))
    save(HERE/"index.html",page.replace("{{PRIVATE}}","null"))
    if local:
        save(local/"index.html",page.replace("{{PRIVATE}}",compact(pages)))
    print(counts)


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("cowen",type=Path)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--local",type=Path)
    args=parser.parse_args()
    build([args.cowen,args.lab],args.local)
