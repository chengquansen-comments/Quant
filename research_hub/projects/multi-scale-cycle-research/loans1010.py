"""CREDIT-RELEASE-PATH 1.0. No retroactive replacement of original results."""
from predict956 import pd,np,read,fit,groups,out
from effects959 import variables
from long978 import prices,main
def audit():
    f=pd.read_csv("r1004/vintages.csv").set_index("quarter")
    old=pd.read_csv("r949/events.csv").query("event=='SLOOS'").set_index("period")
    z=old.join(f[["supply","demand"]])
    assert z.index[z.v1.ne(z.supply)|z.v2.ne(z.demand)].tolist()==["2019Q3"]
    assert np.sign(z.v1).equals(np.sign(z.supply))
    out(z.reset_index(),"r1008/changes.csv")
    a=read()
    a=a[(a.event=="SLOOS")&(a["mode"]=="base")].copy()
    a["v1"]=a.period.map(f.supply);a["v2"]=a.period.map(f.demand)
    rows=[]
    for k,g in a.groupby(groups):
        est=fit(g)
        if est:rows.extend(est)
    p=pd.concat(rows,ignore_index=True)
    by=groups+["measure"]
    keys=by+["period"]
    old=pd.read_csv(".local/path956.csv")
    old=old[(old.event=="SLOOS")&(old["mode"]=="base")]
    m=old.merge(p,on=keys,suffixes=("","_now"),validate="one_to_one")
    assert len(m)==len(p)==len(old)
    for k in ["truth","S","C","hold","U"]:
        assert abs(m[k]-m[k+"_now"]).max()<1e-8
    z=[]
    for key,g in m.groupby(by):
        for k in ["S","C"]:
            r=g.truth
            v=g[k+"x"];b=g[k+"x_now"]
            cost=((g[k]-r)**2).mean()
            z.append(dict(zip(by,key),control=k,n=len(g),changed=sum(abs(v-b)>1e-8),max_diff=abs(v-b).max(),
                    mse_before=((v-r)**2).mean(),mse_after=((b-r)**2).mean(),reference=cost))
    out(pd.DataFrame(z),"r1008/impact.csv")
    print(len(m),len(z),abs(m.Cx-m.Cx_now).max())
def prepare():
    x=pd.read_csv("r1004/vintages.csv").dropna(subset=["supply","demand"]).set_index("quarter")
    c=pd.read_csv("r1005/calendar.csv",parse_dates=["ready","origin","prior"]).set_index("quarter")
    a=x[["supply","demand"]].join(c)
    # Update-only reports are eligible as past controls once their dated page is known.
    history=pd.read_csv("r1003/calendar.csv",index_col="quarter")
    for q in a.index[a.ready.isna()]:
        assert q in ("2004Q1","2004Q3")
        a.at[q,"ready"]=(pd.Timestamp(history.at[q,"updated"])+pd.Timedelta(days=1)).tz_localize("America/New_York").tz_convert("UTC")
    a[["prior_s","prior_d","prior_publish"]]=a[["supply","demand","ready"]].shift()
    a=a[a.exact.eq(True)].copy()
    assert len(a)==88
    meetings=pd.read_csv("r976/clock.csv",parse_dates=["ready"]).query("event=='FOMC'").set_index("ready")
    moves=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date")
    a["policy"]=a.prior.map(meetings.v1)
    for h in [93,365]:
        r=[]
        for t in a.ready.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize():
            r.append(100*moves.loc[(moves.index<t)&(moves.index>=t-pd.Timedelta(days=h)),"delta"].sum())
        a["pol"+str(h)]=r
    assert a.policy.notna().all() and (a.prior<a.ready).all()
    out(a.reset_index(),"r1009/inputs.csv")
    rows=[];missing=[]
    for x,times,bond in prices():
        days=x.index
        for asset in (["DGS2","DGS10"] if bond else ["Market","Banks","Banks_rel","Chips_rel"]):
            f=x[asset].to_numpy()
            r=np.diff(f)
            def rms(u,v):return np.sqrt(np.mean(r[u:v]**2))
            for e in a.itertuples():
                date=e.ready.tz_convert("America/New_York").tz_localize(None).normalize()
                i=days.searchsorted(date,side="right") if bond else times.searchsorted(e.ready,side="right")
                if not bond:assert times[i]==e.origin
                assert times[i]>e.ready
                assert pd.notna(e.prior_publish)
                assert e.prior_publish<e.ready
                for regime,lag in [("slow",93),("fast",1)]:
                    k=days.searchsorted(date-pd.Timedelta(days=lag),side="right")-1
                    assert times[k]<e.ready and k>=252
                    state=dict(period=e.Index,event="SLOOS",asset=asset,regime=regime,ready=e.ready,control=times[k],
                         prior_s=e.prior_s,prior_d=e.prior_d,supply=e.supply,demand=e.demand,policy=e.policy,pol93=e.pol93,pol365=e.pol365)
                    for length in [21,63,252]:
                        state[f"ret{length}"]=f[k]-f[k-length]
                        state[f"risk{length}"]=np.log(rms(k-length,k))
                        assert np.isfinite(state[f"risk{length}"])
                    for mode,j in [("base",i),("delay",i+1)]:
                        for h in main:
                            stop=j+h
                            info=dict(**state,mode=mode,h=h,origin=times[j])
                            if stop>=len(times):
                                missing.append(dict(**info,reason="no_endpoint"));continue
                            mature=times[stop].normalize()+pd.Timedelta(days=94)
                            if mature>=pd.Timestamp("2026-12-15",tz="UTC"):
                                missing.append(dict(**info,reason="immature"));continue
                            rows.append(dict(**info,end=times[stop],mature=mature,y=round(f[stop]-f[j],10),rms=rms(j,stop)))
    d=pd.DataFrame(rows)
    out(d,".local/loans1010.csv")
    out(d.groupby(groups).agg(n=("y","size"),zero=("rms",lambda v:(v==0).sum())).reset_index(),"r1010/coverage.csv")
    out(pd.DataFrame(missing).groupby(groups+["reason"]).size().rename("n").reset_index(),"r1010/incomplete.csv")
    print(len(d),d[(d.h>=5)&(d.rms==0)].groupby(["asset","h"]).size())
if __name__=="__main__":audit();prepare()
