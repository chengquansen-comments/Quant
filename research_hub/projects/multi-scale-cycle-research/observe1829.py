"""Day-of-release controls, complete future economic windows, no stale interpolation."""
from days1826 import pd,np,out,store,macro
def known():
    a=pd.read_csv("r1825/vintages.csv",parse_dates=["day"])
    ok=pd.read_csv("r1826/dates.csv",parse_dates=["day"])
    g=macro()
    info=[]
    for k,s in a.groupby("axis"):
        valid=ok[(ok.axis==k)&ok.support].set_index("unit")
        b=s.reset_index(drop=True)
        for r in b.itertuples():
            u=r.unit
            eligible=u in valid.index and valid.at[u,"day"]<=r.day
            v=np.array([getattr(r,"v"+str(i)) for i in range(7)])
            if not np.isfinite(v).all():eligible=False
            info.append(dict(axis=k,unit=u,day=r.day,value=100*np.log(r.v0/r.v3),
                one=100*np.log(r.v0/r.v1),prior=100*np.log(r.v3/r.v6),usable=eligible,revision=not r.first))
    z=pd.DataFrame(info)
    bas=pd.read_csv("r1827/values.csv",parse_dates=["day"])
    pub=pd.read_csv("r1831/events.csv",parse_dates=["public"])
    bas=bas.merge(pub[["period","public"]],on="period",validate="one_to_one")
    streams=list(z.groupby("axis"))+list(g[g.axis.isin(["M","C"])].groupby("axis"))
    streams=[(k,pd.DatetimeIndex(h.day),list(h.itertuples())) for k,h in streams]
    rows=[]
    for style,tcol in [("later","day"),("release","public")]:
        for r in bas.itertuples():
            t=getattr(r,tcol);u=t.to_period("M")
            item=dict(clock=style,origin=t,period=r.period,net=r.net,headline=r.headline,strict=r.strict,precise=r.precise)
            for k,days,values in streams:
                j=days.searchsorted(t)
                if not j or j==len(days):continue
                v=values[j-1]
                item[k+"_same"]=days[j]==t
                item[k+"_day"]=v.day
                item[k+"_age"]=(t-v.day).days
                if k in ["I","P"]:
                    item[k+"_unit"]=v.unit;item[k+"_revision"]=v.revision
                    if not v.usable or pd.Period(v.unit)<u-2:continue
                    item[k+"_one"]=v.one;item[k+"_prior"]=v.prior
                else:
                    if not (v.valid and v.initialized):continue
                    item[k+"_phase"]=v.phase
                item[k]=v.value
            rows.append(item)
    b=pd.DataFrame(rows)
    b["complete"]=b[list("IPMC")].notna().all(axis=1)
    b["first_in_month"]=~b.assign(month=b.origin.dt.to_period("M")).duplicated(["clock","month"],keep="first")
    for k in "IPMC":assert (b[k+"_day"].isna()|b[k+"_day"].lt(b.origin)).all()
    out(b,"r1828/inputs.csv")
    return b,ok
def targets(b,ref):
    rows=[];miss=[]
    for k,v in ref.groupby("axis"):
        g=v.set_index("unit")
        for r in b[b.complete&b.first_in_month].itertuples():
            q=r.origin.to_period("M")
            for h in [0,1,3,6,12]:
                u=q+h;l=max(1,h)
                span=pd.period_range(q,u,freq="M").astype(str)
                meta=dict(clock=r.clock,axis=k,origin=r.origin,h=h,period=r.period)
                if not span.isin(g.index).all():reason="outside"
                elif not g.loc[span,"support"].all():reason="unverified"
                else:
                    z=g.loc[str(u)]
                    vals=np.array([z["v"+str(j)] for j in range(l+1)])
                    if not np.isfinite(vals).all():reason="gap"
                    else:
                        start=(u-l+1).start_time
                        assert (start>r.origin)==(h>0) and z.day>r.origin and z.day>u.end_time
                        rows.append(dict(**meta,start=start,end=u.end_time.normalize(),mature=z.day,
                              truth=100*np.log(vals[0]/vals[-1]),carry=getattr(r,k)*l/3))
                        reason="ok"
                miss.append(dict(**meta,status=reason))
    d=pd.DataFrame(rows)
    out(pd.DataFrame(miss).groupby(["clock","axis","h","status"]).size().reset_index(name="n"),"r1829/support.csv")
    store(d,"r1829/labels.csv.gz")
    print(b.groupby("clock").agg(n=("origin","size"),eligible=("complete","sum"),unique=("first_in_month","sum")))
    print(d.groupby(["clock","axis","h"]).size().unstack())
if __name__=="__main__":targets(*known())
