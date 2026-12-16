"""Separate maturity, weeks and vintages. One-to-one risk and credit crossings."""
from financial1275 import pd,np,out,names
def bridge(archive):
    rows=[]
    for t,(end,x) in archive.items():
        for n,h in [(1,4),(3,13)]:
            if t-n not in archive:continue
            prev,old=archive[t-n]
            if prev not in x.index:continue
            for k in names:
                new=x.at[end,k]
                start=x.at[end-pd.Timedelta(weeks=h),k]
                earlier=old.at[prev,k]
                aligned=x.at[prev,k]
                if not np.isfinite(aligned):continue
                cross=new-earlier;move=new-start;calendar=start-aligned;revision=aligned-earlier
                assert abs(cross-move-calendar-revision)<1e-9
                rows.append(dict(month=t,k=k,months=n,weeks=h,actual=(end-prev).days//7,from_week=prev,to_week=end,
                   cross=cross,move=move,calendar=calendar,revision=revision,opposite=cross*move<-1e-14))
    d=pd.DataFrame(rows)
    out(d,"r1274/bridge.csv")
    out(d.groupby(["k","weeks"]).agg(n=("cross","size"),short=("actual",lambda u:(u<d.loc[u.index,"weeks"]).sum()),
        long=("actual",lambda u:(u>d.loc[u.index,"weeks"]).sum()),opposite=("opposite","sum"),
        absolute_calendar=("calendar",lambda a:a.abs().mean()),absolute_revision=("revision",lambda a:a.abs().mean())).reset_index(),"r1274/summary.csv")
def pair(r):
    d=r.sort_values("month").set_index("month")
    timing=[];catalog=[]
    for h in [4,13]:
        crossed={}
        for k in ["credit","risk"]:
            x=d[k+str(h)]
            prior=x.reindex(d.index-1).to_numpy()
            direction=(x.gt(0)&(prior<=0)).astype(int)-(x.lt(0)&(prior>=0)).astype(int)
            crossed[k]=direction[direction!=0].to_dict()
            for t,v in direction.items():
                catalog.append(dict(month=t,weeks=h,k=k,level=d.at[t,k],level_sign=np.sign(d.at[t,k]),move=x[t],cross=v))
        options=[]
        for a,s in crossed["credit"].items():
            for b,e in crossed["risk"].items():
                dist=b.ordinal-a.ordinal
                if s==e and abs(dist)<=3 and pd.period_range(min(a,b),max(a,b),freq="M").isin(d.index).all():
                    options.append((abs(dist),b,a,s,dist))
        used=set();seen=set()
        for _,b,a,s,dist in sorted(options):
            if a in used or b in seen:continue
            used.add(a);seen.add(b)
            timing.append(dict(weeks=h,direction=s,credit=a,risk=b,months=dist,order="risk_before" if dist<0 else "credit_before" if dist>0 else "same"))
        for axis,done in [("credit",used),("risk",seen)]:
            for t,s in crossed[axis].items():
                if t not in done:timing.append(dict(weeks=h,direction=s,order=axis+"_alone",**{axis:t}))
    a=pd.DataFrame(timing)
    out(pd.DataFrame(catalog),"r1276/cross.csv")
    out(a,"r1276/order.csv")
    out(a.groupby(["weeks","direction","order"]).size().rename("n").reset_index(),"r1276/counts.csv")
def diagnostics(r,events):
    pair(r)
    d=r.set_index("month")
    points=[]
    for axis,date,value,demand in events:
        t=date.to_period("M")
        if t<d.index.min() or t>d.index.max():continue
        info=dict(axis=axis,date=date,value=value,demand=demand)
        for flag,u in [("before",t-1),("later",t+1)]:
            info[flag]=u
            for k in ["credit4","credit13","risk4","risk13"]:
                info[flag+"_"+k]=d.at[u,k] if u in d.index else np.nan
        points.append(info)
    x=pd.DataFrame(points).sort_values("date")
    assert not x.duplicated(["axis","date"]).any()
    out(x,"r1276/events.csv")
