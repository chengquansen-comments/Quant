"""FINANCIAL-WINDOWS 1.0. What can be known about the sign before a new Friday?"""
from financial1275 import pd,np,out,registry,names,series,snapshot
def read():
    files=registry()
    cache={}
    for t,g in files[files.status=="ok"].groupby("date"):
        if len(g)!=5:continue
        x=pd.concat({names[series.index(q.series)]:snapshot(q) for q in g.itertuples()},axis=1,sort=True)
        cache[pd.Timestamp(t)]=x
    return cache
def pos(v):
    return int(v>1e-10)
def run():
    cache=read()
    coverage=pd.read_csv("r1273/coverage.csv",index_col="version",parse_dates=["version","end"])
    rows=[];steps=[]
    for day,r in coverage[coverage.status.eq("ok")].iterrows():
        x=cache[day];e=r.end
        assert e==x.dropna().index[-1]
        for h in [1,4,13]:
            u=e+pd.Timedelta(weeks=h)
            timing="past" if u<=day else "started" if u-pd.Timedelta(days=6)<=day else "future"
            ready=next((t for t,v in cache.items() if t>day and v.dropna().index[-1]>=u and t<=day+pd.offsets.MonthEnd(5)),None)
            for w in [4,13]:
                lower=u-pd.Timedelta(weeks=w)
                common=dict(origin=day,known_week=e,h=h,w=w,start=lower,end=u,timing=timing,days=(u-day).days,mature=ready)
                if ready is None:
                    rows.append(dict(**common,state="no_version"));continue
                v=cache[ready]
                assert ready>day and u<=ready
                if coverage.at[ready,"status"]!="ok":
                    rows.append(dict(**common,state="stale"));continue
                if v.reindex(pd.date_range(lower,u,freq="W-FRI")).isna().any().any():
                    rows.append(dict(**common,state="missing_window"));continue
                rows.append(dict(**common,state="ok"))
                for k in ["credit","risk"]:
                    old=x.at[e,k]-x.at[e-pd.Timedelta(weeks=w),k]
                    y=v.at[u,k]-v.at[lower,k]
                    assert abs(old-round(old,9))<1e-10
                    info=dict(**common,axis=k,old=old,current=pos(old),value=y,y=pos(y),flip=pos(old)!=pos(y))
                    if h<=w:
                        carry=x.at[e,k]-x.at[lower,k]
                        revised=v.at[e,k]-v.at[lower,k]
                        shift=carry-old;rewrite=revised-carry;new=v.at[u,k]-v.at[e,k]
                        assert abs(y-old-shift-rewrite-new)<1e-10
                        changes=[pos(old)!=pos(carry),pos(carry)!=pos(revised),pos(revised)!=pos(y)]
                        assert sum(changes)%2==info["flip"]
                        info.update(known=carry,revised=revised,rolling=shift,correction=rewrite,new=new,
                           flat=pos(carry),post=pos(revised),shift_flip=changes[0],revision_flip=changes[1],week_flip=changes[2],
                           multiple=sum(changes)>1)
                    steps.append(info)
    d=pd.DataFrame(rows);z=pd.DataFrame(steps)
    out(d,"r1325/labels.csv")
    out(d.groupby(["w","h","timing","state"]).size().rename("n").reset_index(),"r1325/coverage.csv")
    out(z,"r1326/decomposition.csv")
    a=z.dropna(subset=["flat"]).copy()
    for col in ["shift_flip","revision_flip","week_flip","multiple"]:a[col]=a[col].astype(int)
    out(a.groupby(["axis","w","h"]).agg(n=("y","size"),positive=("y","sum"),changed=("flip","sum"),shift=("shift_flip","sum"),
           revision=("revision_flip","sum"),new=("week_flip","sum"),multiple=("multiple","sum"),
           carry_hit=("flat",lambda x:x.eq(a.loc[x.index,"y"]).sum())).reset_index(),"r1326/summary.csv")
    print(len(d),len(z))
if __name__=="__main__":run()
