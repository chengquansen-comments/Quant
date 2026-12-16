"""BANK-EQUITY-QUANTITY 1.0. Calendar aligned and archival clocks, same-version loan labels."""
from quantities1305 import pd,np,out,Path,axes,terms,edges,monthly,Extension,archives,urls,series
from long978 import prices
def history():
    src=archives()
    for n in urls():
        if "rev" not in n:src[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    digests=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    cache={}
    for v,r in sorted(src.items()):
        if v>pd.Period("2026-10"):continue
        a,m=monthly(v,r,list(series.values()))
        assert digests.loc[str(v)]==m["sha256"]
        cache[v]={k:(100*np.log(a[col])).to_dict() for k,col in series.items()}
    def change(v,k,e,h):
        if v not in cache:return np.nan
        assert e<v and h>0
        seq=[cache[v][k].get(e-i,np.nan) for i in range(h+1)]
        return round(seq[0]-seq[-1],10) if np.isfinite(seq).all() else np.nan
    return change
def run():
    change=history()
    a,times,_=prices()[0]
    months=a.index.to_period("M")
    g=a.groupby(months).last()[["Market","Banks_rel","Chips_rel"]]
    assert g.index.equals(pd.period_range(g.index.min(),g.index.max(),freq="M"))
    x=g.to_dict()
    available=pd.Series(times,index=months).groupby(level=0).last().dt.normalize()+pd.Timedelta(days=94)
    def move(e,k,h):
        if e not in x[k]:return np.nan
        return x[k][e]-x[k][e-h]
    old=pd.read_csv("r1190/inputs.csv",index_col="origin")
    old.index=pd.PeriodIndex(old.index,freq="M")
    inputs=[];outcomes=[]
    ends=[(h,0) for h in terms]+list(edges.items())[1:]
    for t in pd.period_range(old.index.min(),old.index.max(),freq="M"):
        # Month-end midnight in New York converted to UTC.
        cutoff=(t+1).start_time.tz_localize("America/New_York").tz_convert("UTC")
        due=available.index[available<cutoff][-1]
        for method,p,b in [("fast",t,t-2),("aligned",t-2,t-2),("slow",due,t-2),("both",due,due)]:
            if b+2 not in old.index or p not in g.index:continue
            u=old.loc[b+2]
            assert str(b)==u["last"] and str(b+1)==u.version and b+2<=t
            row=dict(origin=t,clock=method,price_end=p,loan_end=b,version=b+1,history=u.history,
                  cutoff=cutoff,archive_ready=available[p],seasoned=available[p]<cutoff,
                  **u[axes+["spread","slope"]].to_dict())
            if method in ("slow","both"):assert row["seasoned"]
            for k in series:
                row[k]=change(b+1,k,b,3);row[k+"_prior"]=change(b+1,k,b-3,3)
            for k in x:
                row[k]=move(p,k,3);row[k+"_prior"]=move(p-3,k,3)
            for n in [1,2,3,6,12]:
                row["L"+str(n)]=change(b+1,"loans",b,n)
                for field in ["Banks_rel","Chips_rel"]:row[field+str(n)]=move(p,field,n)
            inputs.append(row)
        for h,l in ends:
            q=t+h
            for k in ["loans","Banks_rel","Chips_rel"]:
                if k=="loans":y=change(q+1,k,q,h-l);mature=q+2;ready=None
                else:
                    if q not in g.index:continue
                    ready=available[q]
                    if ready>=pd.Timestamp("2026-12-01",tz="America/New_York"):continue
                    y=move(q,k,h-l)
                    mature=ready.tz_convert("America/New_York").tz_localize(None).to_period("M")
                if mature>pd.Period("2026-11") or not np.isfinite(y):continue
                outcomes.append(dict(origin=t,h=h,offset=l,target=k,start=t+l+1,end=q,mature=mature,observed=ready,y=y))
    v=pd.DataFrame(inputs);d=pd.DataFrame(outcomes)
    out(v,"r1311/clocks.csv")
    rows=[]
    for clock,group in v.groupby("clock"):
        for name in ["loans","Banks_rel","Chips_rel"]:
            for side in [-1,1]:
                mask=np.sign(group[name]).eq(side)
                episodes=(mask&(~mask.shift(fill_value=False)|group.origin.ne(group.origin.shift()+1))).sum()
                rows.append(dict(clock=clock,field=name,side=side,n=mask.sum(),segments=episodes,years=group.origin[mask].dt.year.nunique()))
    out(pd.DataFrame(rows),"r1311/distribution.csv")
    out(d,"r1312/outcomes.csv")
    print(v.groupby("clock").seasoned.agg(["size","sum"]),len(d))
if __name__=="__main__":run()
