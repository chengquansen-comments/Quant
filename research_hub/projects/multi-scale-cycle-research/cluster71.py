from opening29 import bars,touch,pd,np,Path,write
from screen import prices

def analyze(d,rate):
    w=pd.read_csv(f".local/r67-{int(rate*100)}.csv",parse_dates=["origin","hit"])
    g=w.dropna(subset=["hit"]).sort_values(["hit","origin"]).set_index("origin")
    g["early"]=g.slot.isin(["open","first15","second15"])
    g["sessions"]=d.index.get_indexer(g.hit)-d.index.get_indexer(g.index)-1
    assert g.sessions.between(0,4).all()
    close=d.copy()
    close["high"]=close.close
    g["close_missed"]=touch(close,rate)["first"].reindex(g.index).eq(0)
    p=prices["SOXX"]
    g["proxy_missed"]=(p.rolling(5).min().shift(-5)/p>.95).reindex(g.index)
    assert g.index.isin(p.index).all()
    by_day=g.groupby("hit").early.mean()
    ix=d.index.get_indexer(by_day.index)
    group=pd.Series(np.cumsum(np.r_[True,np.diff(ix)>5]),index=by_day.index)
    g["group_id"]=g.hit.map(group)
    sizes=g.groupby("group_id").size().sort_values(ascending=False,kind="stable")
    after=g[~g.group_id.isin(sizes.index[:2])]
    result=dict(apr=rate,n=len(g),days=len(by_day),all_early=(by_day==1).sum(),any_early=(by_day>0).sum(),
        equal_days=by_day.mean(),early=g.early.mean(),clusters=len(sizes),largest=sizes.iloc[0],
        largest_share=sizes.iloc[0]/len(g),omit_two=len(after),remaining_early=after.early.sum(),
        fraction=after.early.mean())
    rows=[]
    for lead,z in [("all",g),*g.groupby("sessions")]:
        rows.append(dict(apr=rate,full_sessions=lead,n=len(z),days=z.hit.nunique(),early=z.early.sum(),
            at_open=z.slot.eq("open").sum(),close_missed=z.close_missed.sum(),proxy_missed=z.proxy_missed.sum(),
            missed_both=(z.close_missed&z.proxy_missed).sum(),early_missed_both=(z.early&z.close_missed&z.proxy_missed).sum()))
    return result,rows
if __name__=="__main__":
    Path("r71").mkdir(exist_ok=True)
    d=bars()
    totals=[]
    rows=[]
    for r in [0,.05,.1]:
        a,b=analyze(d,r)
        totals.append(a)
        rows.extend(b)
    write(pd.DataFrame(totals),"r71/clusters.csv")
    write(pd.DataFrame(rows),"r71/sessions.csv")
    print(pd.DataFrame(totals).to_string(index=False))
    print(pd.DataFrame(rows).query("apr==.05").to_string(index=False))
