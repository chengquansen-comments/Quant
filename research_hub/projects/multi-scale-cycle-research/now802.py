"""CN-PRICE-RELEASE 1.0. Release-time estimates only, with exact dates and no future month leakage."""
from transmission796 import pd,np,out
from turn422 import ridge
def timings():
    f=pd.read_csv("r790/clock.csv",parse_dates=["posted","known"])
    value=pd.read_csv("r791/facts.csv")
    assert f[["kind","month"]].equals(value[["kind","month"]])
    f=f.join(value[["mom","inputs","factory","orders","production"]])
    f.month=pd.PeriodIndex(f.month,freq="M")
    f=f[f.timely&~f.joint]
    by={k:x.set_index("month").sort_index() for k,x in f.groupby("kind")}
    p=by["PMI"];x=[]
    for k in ["PPI","CPI","IP"]:
        for t in p.index.intersection(by[k].index):
            signal=p.at[t,"known"]
            announcement=by[k].at[t,"posted"]
            days=(announcement-signal).days
            x.append(dict(kind=k,month=t,pmi_date=p.at[t,"posted"].date(),signal=signal,
                   first=announcement,available=by[k].at[t,"known"],days=days,usable=days>0))
    z=pd.DataFrame(x)
    out(z,"r797/clock.csv")
    records=[]
    for k,g in z.groupby("kind"):
        eligible=g[g.usable]
        records.append(dict(kind=k,n=len(g),eligible=len(eligible),min=eligible.days.min(),median=eligible.days.median(),max=eligible.days.max()))
    out(pd.DataFrame(records),"r797/summary.csv")
    return z,by
def one(z,by,k):
    data=[]
    for v in z[(z.kind==k)&z.usable].itertuples():
        t=v.month
        a=by[k]
        signal=by["PMI"].loc[t]
        def prior(item,j):
            s=by[item]
            return float(s.at[t-j,"mom"]) if t-j in s.index and s.at[t-j,"known"]<v.signal else None
        first=prior(k,1);second=prior(k,2)
        hist=a[(a.index<t)&(a.known<v.signal)].mom
        frow=dict(month=t,origin=v.signal,mature=v.available,days=v.days,y=a.at[t,"mom"],
              raw=first,lag2=second,cpi=prior("CPI",1),ppi=prior("PPI",1),ppi2=prior("PPI",2),
              input=signal.inputs-50,output=signal.factory-50,majority=np.sign(np.sign(hist).sum()) if len(hist) else None)
        assert v.signal<v.first<=v.available
        data.append(frow)
    u=pd.DataFrame(data).set_index("month")
    u["mean2"]=(u.ppi+u.ppi2)/2
    return u
def directions(a):
    z=a.copy()
    n=[]
    for k in ["output","input","raw","majority"]:
        y=np.sign(z.y)
        pred=np.sign(z[k])
        for name,mask in [("eligible",pred.notna()),("common",z[["raw","majority"]].notna().all(axis=1))]:
            p=pred[mask]
            hit=p==y[mask]
            n.append(dict(key=k,sample=name,n=len(p),correct=hit.sum(),wrong=(~hit).sum(),
                  pred_up=(p>0).sum(),pred_down=(p<0).sum(),pred_flat=(p==0).sum(),actual_flat=(y[mask]==0).sum(),
                  median_days=z.days[mask].median(),episodes=(p.diff().ne(0)|p.index.to_series().sub(p.index.to_series().shift()).map(lambda x:getattr(x,"n",0)>1)).sum()))
    out(z.reset_index(),"r798/signs.csv")
    out(pd.DataFrame(n),"r798/summary.csv")
    rec=[]
    for k in ["input","output","majority","raw"]:
        for tag in [-1,1]:
            at_risk=z[np.sign(z.raw)==-tag]
            actual=np.sign(at_risk.y)==tag
            warn=np.sign(at_risk[k])==tag
            rec.append(dict(k=k,direction=tag,at_risk=len(actual),events=actual.sum(),alerts=warn.sum(),
                     correct=(actual&warn).sum(),miss=(actual&~warn).sum(),false=(~actual&warn).sum(),
                     flat=(at_risk.y==0).sum()))
    out(pd.DataFrame(rec),"r801/turns.csv")
def fit(a,k):
    f=a.dropna(subset=["raw","cpi","mean2","input","output","y"]).copy()
    s=["raw"];c=list(dict.fromkeys(["raw"]+([] if k=="CPI" else ["cpi"])+["mean2"]))
    add=["input","output"]
    rows=[]
    for t,row in f.iterrows():
        tr=f[f.mature<row.origin]
        if len(tr)<18:continue
        assert tr.index.max()<t
        summary=dict(month=t,origin=row.origin,mature=row.mature,last=tr.mature.max(),n_train=len(tr),
                k=k,y=row.y,U=tr.y.mean(),hold=row.raw,zero=0.,days=row.days)
        for name,fields in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
            summary[name]=ridge(tr[fields].to_numpy(float),tr.y.to_numpy(float),row[fields].to_numpy(float))
        rows.append(summary)
    z=pd.DataFrame(rows)
    result=[]
    for power in [2,1]:
        errors=z[["U","hold","zero","S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power)
        for b in ["S","C"]:
            base=errors[b]
            delta=base-errors[b+"x"]
            gain=lambda mask:delta[mask].sum()/base[mask].sum()
            ends=[j for j in range(2,len(z)) if z.month.iloc[j-2]+2==z.month.iloc[j]]
            best=max(ends,key=lambda j:delta.iloc[j-2:j+1].sum())
            masks=[(z.mature.dt.year<yr)|(z.origin.dt.year>yr) for yr in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)]
            result.append(dict(k=k,power=power,base=b,n=len(z),status="BLOCKED",first=z.month.min(),last=z.month.max(),
                gain=delta.sum()/base.sum(),drop=gain(~z.index.isin(delta.nlargest(2).index)),block=gain(~z.index.isin(range(best-2,best+1))),
                end=z.month.iloc[best],year=min(gain(m) for m in masks),**errors.mean().to_dict()))
    return z,result
if __name__=="__main__":
    z,d=timings()
    a=one(z,d,"PPI");directions(a)
    items=[fit(u,k) for k,u in [("PPI",a),("CPI",one(z,d,"CPI"))]]
    out(pd.concat([u for u,v in items],ignore_index=True),"r799/predictions.csv")
    out(pd.DataFrame(sum([v for u,v in items],[])),"r800/sensitivity.csv")
    snap=pd.read_csv("r791/facts.csv").query("month=='2026-11'")
    out(snap,"r802/november.csv")
