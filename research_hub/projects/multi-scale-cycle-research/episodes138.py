from extension137 import ARCH,daily,pd,np,hashlib,json,Path,write,put
from opening29 import touch
from sip67 import source
def raw(item):
    meta=json.loads((ARCH/"manifest.json").read_bytes())
    r=next(x for x in meta["responses"] if x["name"]==item)
    b=(ARCH/r["path"]).read_bytes()
    assert r["status"]==200 and hashlib.sha256(b).hexdigest()==r["sha256"]
    return json.loads(b),r["sha256"]
def compare(d):
    a,sha=raw("raw")
    r=pd.DataFrame(a["bars"]["SOXS"])
    r.index=pd.to_datetime(r.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    r=r[["o","h","c"]].rename(columns=dict(o="open",h="high",c="close"))
    assert r.index.equals(d.loc["2026-10":].index)
    c,h=raw("actions")
    acts=[]
    for k,records in c["corporate_actions"].items():
        for u in records:
            if u.get("symbol")=="SOXS":
                acts.append((k,u.get("ex_date",u.get("process_date","unknown"))))
    print("actions",acts)
    return r,dict(raw_sha=sha,actions_sha=h,SOXS_actions=acts,max_diff=(r-d.loc[r.index]).abs().max().to_dict())
def audit():
    d,_=daily()
    raw_bars,res=compare(d)
    z=pd.read_csv(".local/r137.csv",index_col=0,parse_dates=[0]).loc["2026-10-16":]
    idx=d.index.get_indexer(z.index)
    orig=d.index[idx-1]
    first=touch(d,.05).loc[orig,"first"]
    unadj=touch(raw_bars,.05).loc[orig,"first"]
    assert np.array_equal(first.gt(0),z.y)
    res.update(disagreements=int((unadj!=first).sum()),origins=len(z),events=int(z.y.sum()))
    b,_=source()
    h=b.pivot(index="day",columns="slot",values="h")
    o=b.pivot(index="day",columns="slot",values="o")
    rows=[]
    for j,(start,hit) in enumerate(first.items()):
        if hit==0:
            continue
        v=d.index.get_loc(start)
        end=d.index[v+hit]
        fee=sum(d.close.iloc[t-1]*(d.index[t]-d.index[t-1]).days*.05/365 for t in range(v+1,v+hit+1))
        line=(d.close[start]*1.15-fee)/1.00036
        full=end in h.index and h.loc[end].notna().sum()==26
        at_open=d.open[end]>=line
        if full:
            assert h.loc[end].max()>=line
        rows.append(dict(hit=end,session=hit,full=full,daily_open=at_open,
              bar_open=bool(full and o.loc[end,0]>=line),early=bool(full and h.loc[end,[0,1]].max()>=line)))
    a=pd.DataFrame(rows)
    g=a.groupby("hit").agg(n=("hit","size"),earliest=("session","min"),latest=("session","max"),
        complete=("full","sum"),open_day=("daily_open","sum"),open_bar=("bar_open","sum"),early=("early","sum"))
    g["group"]=np.cumsum(np.r_[True,np.diff(d.index.get_indexer(g.index))>5])
    res.update(distinct_days=len(g),episodes=int(g.group.nunique()),phases=[int(z.y.iloc[j::5].sum()) for j in range(5)])
    print(res)
    print(g)
    Path("r138").mkdir(exist_ok=True)
    write(g.reset_index(),"r138/dates.csv")
    put("r138/audit.json",res)
if __name__=="__main__":
    audit()
