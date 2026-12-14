"""Scope accounting on the closed R01–245 slice. No model fits or new decisions."""
from scope205 import collect,lineage,pd,np,read,put,write,prices
def origin(r):
    n=int(r["path"].split("/")[0][1:])
    if n<=204:return collect(r)
    assert n in [211,222,235,240]
    f=pd.read_csv(f".local/r{n}.csv",index_col=0,parse_dates=[0])
    assert len(f)==r["n"] and f.index.is_unique
    anchor=f.index
    if n==240:
        ix=prices["SOXS"].index
        positions=ix.get_indexer(f.index)
        assert min(positions)>0
        anchor=ix[positions-1]
        assert pd.DatetimeIndex(f.end).equals(ix[positions+4])
    if n==235:
        end=anchor+pd.Timedelta(days=7)
    else:
        end=pd.DatetimeIndex(f.end)
    if n==222:assert end.equals(anchor+pd.Timedelta(days=30))
    if n==211:assert end.equals(anchor)
    return pd.DataFrame(dict(asset=r["asset"],id=r["id"],anchor=anchor,end=end,clock=f.index,
        task={211:"first_30_remaining",222:"30d_annual_variance",235:"close_event",240:"short_event"}[n],
        venue="mark" if n==222 else "primary",y=f["target" if n==222 else "y"].values))
if __name__=="__main__":
    records=[r for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=245]
    history=pd.DataFrame(lineage(records))
    write(history,"r245/commits.csv")
    a=pd.concat([origin(r) for r in records],ignore_index=True)
    key=["asset","task","anchor","end"]
    strict=key+["venue"]
    y=a.groupby(strict).y
    assert (y.max()-y.min()).abs().max()<1e-9
    agent=sum(v["n"] for k,v in read("reconciliation.json").items() if int(k.split("-")[0][1:])<=245)
    assert agent==history.loc[history["round"]>10,"n"].sum()
    out=dict(decisions=len(records),protocols=int(history.freeze.nunique()),labels=len(a),agent=agent,
        self_review=len(a)-agent,with_venue=len(a.drop_duplicates(strict)),ignoring_venue=len(a.drop_duplicates(key)))
    put("r245/scope.json",out)
    print(out)
