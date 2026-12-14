from opening29 import bars,pd,np,write,Path,json
from update import put
import hashlib
def archive():
    f=Path("H:/Quant/data/local/soxs_template/decade_inputs/20261029T022049_846745Z/manifest.json")
    digest=lambda b:hashlib.sha256(b).hexdigest()
    hashes={"manifest":digest(f.read_bytes())}
    pages={}
    for r in json.loads(f.read_bytes())["requests"]:
        k=r["kind"]
        if not k.startswith("alpaca_"): continue
        b=(f.parent/r["path"]).read_bytes()
        assert digest(b)==r["sha256"]
        rec=pages.setdefault(k,[])
        if rec: assert rec[-1]["next_page_token"]
        hashes[k+str(len(rec))]=digest(b)
        rec.append(json.loads(b))
    assert all(not x[-1]["next_page_token"] for x in pages.values()) and len(pages["alpaca_actions"])==1
    def get(k):
        d=pd.DataFrame([a for pg in pages["alpaca_"+k] for a in pg["bars"].get("SOXS",[])])
        d.index=pd.to_datetime(d.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        assert d.index.is_unique and d.index.is_monotonic_increasing
        return d[["o","h","c"]].rename(columns=dict(o="open",h="high",c="close"))
    a=bars().loc[:"2026-10-14"]
    raw,split=get("raw"),get("split")
    assert raw.index.equals(split.index) and raw.loc[a.index.min():].index.equals(a.index)
    m=pd.Series(1.,index=raw.index)
    cash=m*0
    log=[]
    for k,v in pages["alpaca_actions"][0]["corporate_actions"].items():
        for x in v:
            if x["symbol"]!="SOXS": continue
            t=pd.Timestamp(x["ex_date"])
            assert t in m.index
            if k=="reverse_splits": m.loc[m.index<t]*=x["old_rate"]/x["new_rate"]
            else:
                assert k=="cash_dividends" and cash.at[t]==0
                cash.at[t]=x["rate"]
            log.append(dict(ex_date=str(t.date()),kind=k,value=x.get("rate") or x["old_rate"]/x["new_rate"]))
    stats=[]
    for source,u,v in [("raw_scaled_split",raw.mul(m,axis=0),split),("split_R06",split.loc[a.index],a)]:
        for k in a:
            b=(u[k]/v[k]-1).abs()
            stats.append(dict(pair=source,field=k,n=len(b),diff_gt_1e_10=(b>1e-10).sum(),
                max_abs_bps=b.max()*10000,worst=str(b.idxmax().date()) if b.max()>1e-10 else ""))
    return a,(cash*m).loc[a.index],pd.DataFrame(log),pd.DataFrame(stats),hashes,raw.mul(m,axis=0).loc[a.index]
if __name__=="__main__":
    Path("r229").mkdir(exist_ok=True)
    a,c,log,b,h,_=archive()
    put("r229/inputs.json",h)
    print(b.to_string(index=False))
    write(b,"r229/units.csv")
    write(log,".local/actions229.csv")
