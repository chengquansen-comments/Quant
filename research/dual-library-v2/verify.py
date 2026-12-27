"""Check the published snapshot, create or validate the Markdown edition, optionally audit local shards."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return path.read_text(encoding="utf8")


def handbook(cards,routes):
    buf=["# Cowen × 投机实验室 · 中文手册 2.0",
         "[返回总览](README.md) · [下载离线研读版](index.html)",
         "先读 16 张新卡，再按主题浏览原有 57 张卡。C 代表 Cowen，S 代表投机实验室。所有卡片是中文整理笔记，时间点定位相关段落。节目中的案例、数字与人物履历未做独立核实。"]
    groups=[("新增 · Cowen",[c for c in cards if c["new"] and c["code"][0]=="C"]),
            ("新增 · 投机实验室",[c for c in cards if c["new"] and c["code"][0]=="S"])]
    for topic in dict.fromkeys(c["topic"] for c in cards):
        groups.append((topic,[c for c in cards if c["topic"]==topic and not c["new"]]))
    buf.append("## 目录")
    for topic,part in groups:
        buf.append("**"+topic+"**　"+" · ".join("["+c["code"]+" "+c["title"]+"](#"+c["code"].lower()+")" for c in part))
    for topic,part in groups:
        buf.append("## "+topic)
        for c in part:
            code=c["code"]
            buf.extend(["### "+code,"**"+c["title"]+"**　"+c["tag"],c["idea"]])
            if c["detail"]:
                buf.append(c["detail"])
            buf.append("**适用边界**　"+c["limit"])
            if c["audit"]:
                buf.append("**复核问题**　"+c["audit"])
            other=[r for r in routes if code in r["links"]]
            if other:
                buf.append("**关联问题**　"+" · ".join(r["title"]+" "+" ".join("["+k+"](#"+k.lower()+")" for k in r["links"] if k!=code) for r in other))
            links=[]
            for p in c["refs"]:
                m,s=divmod(p["sec"],60)
                links.append(f"- [{p['date']} · {m:02d}:{s:02d}](https://www.youtube.com/watch?v={p['id']}&t={p['sec']}s)　{p['note']}")
            buf.append("\n".join(links))
    return "\n\n".join(buf)+"\n"


def verify(local,write):
    data=read(ROOT/"library.json").strip()
    d=json.loads(data)
    cards,routes=d["cards"],d["routes"]
    codes={c["code"] for c in cards}
    require(codes=={f"{pre}{i:02d}" for pre,n in [("C",25),("S",48)] for i in range(1,n+1)},"Card IDs")
    refs=[p for c in cards for p in c["refs"]]
    subsets=[{p["id"] for c in cards if c["new"]==flag for p in c["refs"]} for flag in [False,True]]
    require(not subsets[0]&subsets[1] and list(map(len,subsets))==[72,21],"Coverage")
    require(len(cards)==73 and len(refs)==221 and len({(p["id"],p["sec"]) for p in refs})==216,"Count")
    require(all(re.fullmatch("[a-zA-Z0-9_-]{11}",p["id"]) and p["sec"]>=0 and p["note"] for p in refs),"Reference")
    template=read(ROOT/"template.html").replace("{{LIBRARY}}",data)
    require(read(ROOT/"index.html")==template.replace("{{PRIVATE}}","null"),"Public edition")
    for r in routes:
        require(set(r["links"])<=codes and len({k[0] for k in r["links"]})==2,"Reading order")
        if r["code"].startswith("P"):
            name=r["code"].lower()[:2]+"-predictive-v1"
            results=json.loads(read(ROOT.parent/name/"results.json"))["results"]
            for h,row in r["series"].items():
                y=results[r["code"][-1]+h]
                require(row["hold"]==y["annual"][-1] and all(row[k]==y[k] for k in ("gain","n","holm")),"Results mismatch")
    book=handbook(cards,routes)
    if write:
        (ROOT/"handbook.md").write_bytes(book.encode())
    require(book==read(ROOT/"handbook.md"),"Handbook")
    if local:
        page=read(local/"index.html")
        shards=json.loads(re.search(r'shardInfo=(\[.*?\]), \$=',page).group(1))
        require(page==template.replace("{{PRIVATE}}",json.dumps(shards,separators=(",",":"))),"Private edition")
        points={(p["id"],p["seq"]):p["sec"] for p in refs}
        checked=set()
        n=Counter()
        for key,count in shards:
            js=read(local/"pages"/(key+".js"))
            rows=json.loads(js.split(",",1)[1][:-1])
            require(len(rows)==count,"Archive shard")
            for vid,day,title,flags,lines in rows:
                n["texts"]+=1
                n["passages"]+=len(lines)
                require(day[:4]==key[1:],"Year mismatch")
                for seq,(sec,promo,body) in enumerate(lines):
                    if (vid,seq) in points:
                        require(sec-1<=points[vid,seq] and body.strip(),"Local context")
                        checked.add((vid,seq))
        require(n==dict(texts=3263,passages=114968) and checked==set(points),"Transcript verification")
        print(n)
    print("PASS", d["counts"], "routes",len(routes))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--local",type=Path)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    verify(args.local,args.write)
