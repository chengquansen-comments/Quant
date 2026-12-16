"""Read-only NFCI alignment with the earlier pinned observation manifest. No price targets."""
from source18 import connect
from financial1275 import pd,np,root,Path,snapshot,out
def reconcile():
    a=pd.read_csv("r1273/registry.csv")
    db=connect("observations")
    x=db.sql("""select distinct observation_time, vintage_start, vintage_end, value from observations
      where series='NFCI' and source='fred' order by observation_time, vintage_start, vintage_end""").df()
    x["week"]=pd.to_datetime(x.observation_time,unit="ms")
    x["date"]=pd.to_datetime(x.vintage_start)
    assert x.groupby(["week","date"]).value.nunique().max()==1 and (x.week.dt.dayofweek==4).all()
    rows=[]
    for item in a.query("series=='NFCI' and status=='ok'").itertuples():
        if not (x.vintage_start.min()<=item.date<=x.vintage_end.max()):continue
        v=snapshot(item)
        old=x[(x.vintage_start<=item.date)&(x.vintage_end>=item.date)].copy()
        assert old.groupby("week").value.nunique().max()==1
        z=old.drop_duplicates("week").set_index("week").value
        pairs=pd.concat([v.rename("web"),z.rename("prior")],axis=1,sort=True).loc[pd.Timestamp(item.date)-pd.Timedelta(days=120):pd.Timestamp(item.date)]
        ok=pairs.dropna()
        gap=(ok.web-ok.prior).abs()
        rows.append(dict(date=item.date,overlap=len(ok),web_only=pairs.prior.isna().sum(),other_only=pairs.web.isna().sum(),
               same_week=int(v.index.max()==z.index.max()),max_error=gap.max(),different=(gap>1e-10).sum()))
    out(pd.DataFrame(rows),"r1273/crosscheck.csv")
if __name__=="__main__":reconcile()
