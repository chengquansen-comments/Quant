from filing238 import root,syms,read,put,Path,pd,write,json,hashlib,gzip,base64
from collections import defaultdict
from datetime import date,timedelta
delta=timedelta(days=1)
def load():
    locked=read("r238/sources.json")
    hashes={}
    forms={}
    values=defaultdict(lambda:defaultdict(set))
    for sym in syms:
        for p in sorted((root/("honghao2027_sec_"+sym.lower())).rglob("*.gz")):
            if p.name not in locked:continue
            x=json.loads(gzip.decompress(p.read_bytes()))["payload"]
            for k,u in x.items():
                b=base64.b64decode(u["bytes_base64"])
                assert hashlib.sha256(b).hexdigest()==u["sha256"]
                if k=="companyfacts":
                    if sym in hashes:
                        assert hashes[sym]==u["sha256"]
                        continue
                    hashes[sym]=u["sha256"]
                    tags=json.loads(b)["facts"]["us-gaap"]
                    for tag in ["GrossProfit","InventoryNet","Assets"]:
                        for v in tags[tag]["units"]["USD"]:
                            if v["form"] in ("10-K","10-Q"):
                                values[v["accn"]][tag].add((date.fromisoformat(v.get("start",v["end"])),date.fromisoformat(v["end"]),v["val"]))
                    continue
                assert u["sha256"]==locked[p.name][k]["sha"]
                s=json.loads(b)
                if "filings" in s:s=s["filings"]["recent"]
                for m,r,t,a in zip(s["form"],s["reportDate"],s["acceptanceDateTime"],s["accessionNumber"],strict=True):
                    if m not in ("10-K","10-Q") or t<"2009":continue
                    stamp=pd.Timestamp(t).tz_convert("America/New_York")
                    if stamp.date()>date(2026,10,21):continue
                    key=(sym,m,date.fromisoformat(r) if r else None,stamp)
                    assert forms.setdefault(a,key)==key
    assert set(hashes)==set(syms)
    path=Path("r241/inputs.json")
    if path.exists():assert hashes==read(path)
    else:put(path,hashes)
    return forms,values
def extract():
    forms,facts=load()
    rows=[]
    seen=set()
    qs=defaultdict(dict)
    for a,(sym,m,r,stamp) in sorted(forms.items(),key=lambda x:x[1][3]):
        x=facts[a]
        out=dict(symbol=sym,accn=a,form=m,end=r,accepted=stamp.isoformat(),status="missing_report_date")
        rows.append(out)
        if not r:continue
        if (sym,r) in seen:
            out["status"]="duplicate_period"
            continue
        seen.add((sym,r))
        assert r<=stamp.date()
        def single(k):
            y={v for s,e,v in x[k] if s==e==r}
            return next(iter(y)) if len(y)==1 else 0
        def flows(low,high):
            return [(s,v) for s,e,v in x["GrossProfit"] if e==r and low<=(e-s).days+1<=high]
        q=flows(75,105)
        if m=="10-Q":
            if len(q)!=1:
                out["status"]="missing_quarter" if not q else "ambiguous_quarter"
                continue
            start,gp=q[0]
            qs[sym][start]=(r,gp,stamp)
        else:
            fy=flows(350,380)
            if len(fy)!=1:
                out["status"]="missing_annual" if not fy else "ambiguous_annual"
                continue
            start,gp=fy[0]
            for j in range(3):
                if start not in qs[sym]:break
                end,v,t=qs[sym][start]
                assert t<stamp
                start=end+delta
                gp-=v
            if not 75<=(r-start).days+1<=105:
                out["status"]="broken_chain"
                continue
            out["direct_q4"]=bool(q)
            if q and q!=[(start,gp)]:
                out["status"]="q4_conflict"
                continue
        if min(single("Assets"),single("InventoryNet"))<=0:
            out["status"]="missing_or_conflicting_balance"
            continue
        out.update(status="ok",start=start,gp=gp,assets=single("Assets"),inventory=single("InventoryNet"))
    return rows,facts
if __name__=="__main__":
    Path("r241").mkdir(exist_ok=True)
    rows,_=extract()
    b=pd.DataFrame(rows).drop(columns=["gp","assets","inventory"])
    write(b,"r241/filing_status.csv")
    print(pd.crosstab(b.symbol,b.status).to_string())
    print(b[b.status=="ok"].groupby("symbol").end.agg(["min","max","size"]),b.direct_q4.value_counts())
