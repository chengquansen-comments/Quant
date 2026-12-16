"""Direction changes in three policy areas. Effective and communication dates stay separate."""
from policy1211 import pd,np,start,last,zones,out,actions,official
from itertools import permutations
terms=[30,90,180,365]
def timeline(a,kind):
    f=a.copy();f["date"]=f.effective
    if kind=="us_announcement":f.loc[f.zone=="US","date"]=f.loc[f.zone=="US","announce"]
    return {k:v.set_index("date").sort_index().loc[:last] for k,v in f.groupby("zone")}
def calendar(a):
    records=[];months=[]
    for basis in ["effective","us_announcement"]:
        d=timeline(a,basis)
        for s,t in permutations(zones,2):
            given=d[s];target=d[t]
            flips=target[target.turn]
            for date,r in given[given.turn&(given.index>=start)].iterrows():
                prior=flips[flips.index<=date]
                nxt=flips[flips.index>date]
                future=nxt.index.min()
                lag=(future-date).days if pd.notna(future) else None
                near=any(abs((i-date).days)<=7 for i in flips.index)
                for h in terms:
                    stop=date+pd.Timedelta(days=h)
                    hit=bool(pd.notna(future) and future<=stop)
                    records.append(dict(clock=basis,source=s,target=t,date=date,side=r.side,near=near,same=date in flips.index,
                      past=prior.index.max(),h=h,complete=stop<=last,next_event=future,days=lag,observed=hit,
                      aligned=bool(hit and nxt.side.iloc[0]==r.side)))
            if basis!="effective":continue
            for month in pd.period_range("2000-01","2026-08",freq="M"):
                date=month.end_time.normalize();v=given.loc[:date];z=target.loc[:date]
                if not len(v) or not len(z):continue
                switch=v.turn.iloc[-1] and v.index[-1].to_period("M")==month
                age=(date-z.index[-1]).days
                nxt=flips[(flips.index>date)]
                later=nxt.index.min()
                for h in terms:
                    stop=date+pd.Timedelta(days=h)
                    if stop>last:continue
                    hit=bool(pd.notna(later) and later<=stop)
                    months.append(dict(source=s,target=t,origin=date,end=stop,h=h,turn=switch,source_dir=v.side.iloc[-1],
                             target_dir=z.side.iloc[-1],age=age,hit=hit,event=later if hit else None,
                             aligned=int(hit and nxt.side.iloc[0]==v.side.iloc[-1])))
    d=pd.DataFrame(records);m=pd.DataFrame(months)
    out(d,"r1212/turns.csv")
    out(m,"r1213/months.csv")
    counts=[]
    for k,v in d.groupby(["clock","source","target","h"]):
        for part,q in [("all",v),("exclude_7",v[~v.near]),("clean",v[~(v.date.dt.year.isin([2007,2008,2009,2019,2020,2021]))])]:
            b=q[q.complete];f=b[b.observed]
            counts.append(dict(zip(["clock","source","target","h"],k),scope=part,n=len(b),later=len(f),
                    aligned=f.aligned.sum(),events=f.next_event.nunique(),same_day=b.same.sum(),near=b.near.sum(),unfinished=len(q)-len(b)))
    out(pd.DataFrame(counts),"r1212/counts.csv")
    return m
def comparison(m):
    pairs=[]
    for (s,t,h),v in m.groupby(["source","target","h"]):
        controls=v[~v.turn]
        for r in v[v.turn].itertuples():
            d=controls[(controls.end<r.origin)&(controls.source_dir==r.source_dir)&(controls.target_dir==r.target_dir)].copy()
            d["distance"]=abs(d.age-r.age)
            selected=[]
            for b in d.sort_values(["distance","origin"],ascending=[True,False]).itertuples():
                if all(b.origin>=c.end or b.end<=c.origin for c in selected):selected.append(b)
                if len(selected)==5:break
            pairs.append(dict(source=s,target=t,h=h,origin=r.origin,side=r.source_dir,target_dir=r.target_dir,
                      hit=r.hit,event=r.event,aligned=r.aligned,n=len(selected),
                      baseline=np.mean([a.hit for a in selected]) if len(selected)>=3 else None,
                      same_direction=np.mean([a.aligned for a in selected]) if len(selected)>=3 else None,
                      dates="|".join(str(a.origin.date()) for a in selected)))
    f=pd.DataFrame(pairs)
    out(f,"r1214/pairs.csv")
    out(f[f.n>=3].groupby(["source","target","h"]).agg(n=("origin","size"),events=("event","nunique"),hit=("hit","mean"),
         reference=("baseline","mean"),aligned=("aligned","mean"),aligned_ref=("same_direction","mean")).reset_index(),"r1214/matched.csv")
if __name__=="__main__":comparison(calendar(actions(official())))
