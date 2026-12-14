from pairs242 import *
def compare():
    records,facts=extract()
    table={r["accn"]:r for r in records}
    vals=[]
    for x in read_pairs():
        r=table[x["accn"]]
        p=table[x["previous"]]
        comp={v for s,e,v in facts[r["accn"]]["GrossProfit"] if s==p["start"] and e==p["end"]}
        if not comp:continue
        assert len(comp)==1
        gp=next(iter(comp))
        old=r["gp"]/r["assets"]-p["gp"]/p["assets"]
        new=r["gp"]/r["assets"]-gp/p["assets"]
        vals.append(dict(symbol=r["symbol"],period=r["end"],diff=gp!=p["gp"],bps=(new-old)*1e4,
            reverse=old*new<0))
    by=[]
    for r in records:
        if r["form"]!="10-K" or r["status"] not in ("ok","q4_conflict"):continue
        sy=r["symbol"]
        annual=[(s,v) for s,e,v in facts[r["accn"]]["GrossProfit"] if e==r["end"] and 350<=(e-s).days+1<=380]
        start,gp=annual[0]
        quarters=sorted([x for x in records if x["symbol"]==sy and x["form"]=="10-Q" and x["status"]=="ok"
            and start<=x["start"]<r["end"] and x["accepted"]<r["accepted"]],key=lambda x:x["end"])
        assert len(quarters)==3
        q=quarters[-1]
        run={v for s,e,v in facts[q["accn"]]["GrossProfit"] if s==start and e==q["end"]}
        v1=gp-sum(x["gp"] for x in quarters)
        v2=gp-next(iter(run)) if len(run)==1 else None
        direct=[v for s,e,v in facts[r["accn"]]["GrossProfit"] if e==r["end"] and s==q["end"]+delta]
        by.append(dict(symbol=sy,end=r["end"],status=r["status"],has_ytd=v2 is not None,
            delta_usd=v2-v1 if v2 is not None else None,direct=len(direct)==1,
            ytd_matches=direct==[v2] if direct and v2 is not None else None))
    return pd.DataFrame(vals),pd.DataFrame(by)
def read_pairs():
    import csv
    with open("r242/pairs.csv") as f:
        return [x for x in csv.DictReader(f) if x["matches"]=="1"]
if __name__=="__main__":
    Path("r243").mkdir(exist_ok=True)
    v,b=compare()
    write(v,"r243/compare.csv")
    write(b,"r243/fourth.csv")
    print(v.groupby("symbol").agg(n=("diff","size"),different=("diff","sum"),flip=("reverse","sum"),low=("bps","min"),high=("bps","max")))
    print(len(b),b.has_ytd.sum(),b.delta_usd.abs().gt(0).sum(),b.ytd_matches.value_counts())
    print(b[b.delta_usd.abs().gt(0)].head(10).to_string(index=False))
