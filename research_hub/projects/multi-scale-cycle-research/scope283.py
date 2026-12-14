from scope245 import origin,lineage,pd,read,put,write
def one(r):
    n=int(r["path"].split("/")[0][1:])
    if n<=245:return origin(r)
    assert n in (250,267)
    if n==250:
        x=pd.read_csv(".local/r250.csv",index_col=0,parse_dates=[0])
        task="close_event_20UTC"
        end=x.index+pd.Timedelta(days=7)
        venue="primary"
    else:
        field=r["id"].split("-")[2]
        x=pd.read_csv(".local/r267-"+field+".csv",index_col=0,parse_dates=[0])
        end=pd.DatetimeIndex(x.end)
        assert end.equals(x.index+pd.Timedelta(days=1))
        task="sync_z" if field=="z" else "relative_log_rv"
        venue="mark"
    assert len(x)==r["n"] and x.index.is_unique
    return pd.DataFrame(dict(id=r["id"],asset=r["asset"],anchor=x.index,end=end,task=task,venue=venue,y=x.y.values,clock=x.index))
if __name__=="__main__":
    rows=[r for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=283]
    hist=pd.DataFrame(lineage(rows))
    x=pd.concat([one(r) for r in rows],ignore_index=True)
    key=["asset","task","anchor","end"]
    strict=key+["venue"]
    by=x.groupby(strict).y
    assert (by.max()-by.min()).abs().max()<1e-9
    check={k:v for k,v in read("reconciliation.json").items() if int(k.split("-")[0][1:])<=283}
    n=sum(v["n"] for v in check.values())
    assert n==27751 and len(x)==n+5560+2*962
    delayed=sum(v["delayed"]["n"] for k,v in check.items() if k.startswith("R267-"))
    assert delayed==1924
    overview=dict(decisions=len(rows),protocols=int(hist.freeze.nunique()),comparison_rows=len(x),
        shared_version_rows=2*962,primary_paths=len(x)-2*962,reviewed_by_agent=n,self_review=5560,
        lag_checks_excluded=delayed,with_venue=len(x.drop_duplicates(strict)),ignoring_venue=len(x.drop_duplicates(key)))
    print(overview)
    write(hist,"r283/commits.csv")
    put("r283/scope.json",overview)
