"""US-POLICY-ACTION v1.0. Match announcements before grouping decisions by month."""
from get690 import root,keys
from policy289 import tables
from curve475 import series
from turn422 import out,Path,hashlib,json,pd,np,rolling,metrics,valid
from update import put
from long436 import assets
final=pd.Period("2026-10",freq="M")
def raw(k):
    a=pd.read_csv(root/(k+".csv"),index_col=0,parse_dates=[0])[k]
    assert a.index.is_monotonic_increasing and a.index.is_unique
    return a
def events():
    lock=Path("r690/inputs.json")
    lock.parent.mkdir(exist_ok=True)
    hashes={k:hashlib.sha256((root/(k+".csv")).read_bytes()).hexdigest() for k in keys}
    if lock.exists():assert json.loads(lock.read_bytes())==hashes
    else:put(lock,hashes)
    old=raw("DFEDTAR");u=raw("DFEDTARU");l=raw("DFEDTARL")
    assert old.index.max()+pd.Timedelta(days=1)==l.index.min()
    assert l.index.equals(u.index) and (abs(u-l-.25)<1e-8).all()
    mid=pd.concat([old,(u+l)/2])
    upper=pd.concat([old,u])
    assert mid.index.equals(pd.date_range(mid.index.min(),mid.index.max())) and mid.notna().all()
    sample=mid.diff().loc["1994-02-01":final.end_time]
    changes=sample[sample!=0]
    archive=tables()[0]
    index=archive.index.get_indexer(changes.index,method="pad")
    assert np.min(index)>=0 and len(changes)==92
    announce=archive.index[index]
    assert announce.is_unique and (changes.index-announce).days.isin([0,1]).all()
    a=pd.DataFrame(dict(date=announce,effective=changes.index,delta=changes.values,
          midpoint=mid[changes.index].values,upper=upper[changes.index].values,
          upper_delta=upper.diff()[changes.index].values,unscheduled=archive.loc[announce,"Unscheduled"].values))
    a["dir"]=np.sign(a.delta)
    a["prior"]=a["dir"].shift()
    a["switch"]=a["dir"]*a.prior<0
    a["same_month"]=a.date.dt.to_period("M")==a.effective.dt.to_period("M")
    a["month"]=a.date.dt.to_period("M")
    out(a,"r690/actions.csv")
    dates=pd.period_range(a.month.min(),final,freq="M")
    def levels(kind):
        return a.groupby("month")[kind].last().reindex(dates).ffill()
    f=pd.DataFrame(dict(target=levels("midpoint"),upper=levels("upper"),direction=levels("dir")))
    f["rate_move"]=f.target.diff(3)
    f["eff"]=raw("FEDFUNDS").set_axis(raw("FEDFUNDS").index.to_period("M")).diff(3)
    f["count"]=a.groupby("month").size().reindex(dates).fillna(0)
    f["age"]=np.log1p(np.arange(len(f))-pd.Series(np.where(f["count"].gt(0),np.arange(len(f)),np.nan)).ffill().values)
    out(f.reset_index().rename(columns={"index":"month"}),"r691/monthly.csv")
    return a,f
def constructs(a,f):
    d=series()
    f=f.join(d[["one_bill","bill_funds","slope","ip","infl","c","m"]])
    v=f.dropna(subset=["m","rate_move"])
    rows=[]
    for name,rate in [("target","rate_move"),("actual_effective","eff")]:
        b=v[["m",rate]].dropna()
        x=b.m*b[rate]
        rows.append(dict(versus=name,n=len(x),same=x.gt(0).sum(),opposite=x.lt(0).sum(),
              action_without_price=(b.m.eq(0)&b[rate].ne(0)).sum(),price_without_action=(b.m.ne(0)&b[rate].eq(0)).sum(),
              both_zero=(b.m.eq(0)&b[rate].eq(0)).sum(),rank=b.m.rank().corr(b[rate].rank())))
    out(pd.DataFrame(rows),"r692/prices.csv")
    sample=f.loc["1999-09":final-3].copy()
    def response(g,direction,k):
        if g.empty:return pd.NaT
        if k=="switch":
            first=g.iloc[0]
            return first.date if first["dir"]!=direction else pd.NaT
        selected=g[g["dir"]==(1 if k=="up" else -1)]
        return selected.date.iloc[0] if len(selected) else pd.NaT
    for k in ["up","down","switch"]:
        ticks=[]
        for q in sample.index:
            future=a[a.month.between(q+1,q+3)]
            past=a[a.month.between(q-2,q)]
            ticks.append(dict(q=q,trigger=response(future,f.at[q,"direction"],k),
                    hold=float(pd.notna(response(past,f.at[q-3,"direction"],k)))))
        block=pd.DataFrame(ticks).set_index("q")
        sample[k]=block.trigger.notna().astype(float)
        sample[k+"_event"]=block.trigger
        sample[k+"_last"]=block.hold
    sample["mature"]=sample.index+4
    return f,sample
def predict(sample,k):
    s=["target","rate_move","direction","age"]
    c=s+["slope","one_bill","bill_funds"]
    z=rolling(sample.assign(y=sample[k]),s,c,["ip","infl","c"],84,True)
    z["event"]=sample.loc[z.origin,k+"_event"].values
    z["hold"]=sample.loc[z.origin,k+"_last"].values
    assert z.y.eq(z.event.notna()).all() and z["last"].lt(z.origin).all()
    assert z.mature.le(pd.Period("2026-11")).all()
    r=metrics(z)
    r.update(distinct=z.event.nunique(),events=int(z.y.sum()),hold=float(((z.hold-z.y)**2).mean()))
    enough=len(z)>=120 and r["years"]>=10 and r["distinct"]>=30 and min(r["events"],len(z)-r["events"])>=30
    passed=valid(r) and min(r["S_gain"],r["C_gain"])>=.01 and max(r["Sx"],r["Cx"])<r["hold"]
    for tag,mask in [("pub",z.origin>=pd.Period("2015-02"))]+[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]:
        g=z[mask]
        for b in ["S","C"]:
            r[tag+b]=1-((g[b+"x"]-g.y)**2).sum()/((g[b]-g.y)**2).sum()
            passed=passed and r[tag+b]>0
    return dict(id=k,asset="FEDFUNDS",n=len(z),skill=r["C_gain"],pass_screen=bool(enough and passed),
            outcome="BLOCKED" if not enough else "EXPLORATORY" if passed else "REJECTED",**r),z.assign(task=k)
def effects(a,f):
    prices=assets()[["market","Chips","Banks","Oil","Gold","Util"]]
    rows=[];before=[];history=[]
    for r in a.dropna(subset=["prior"]).itertuples():
        q=r.month
        if r.switch:
            for lead in [1,3,6]:
                obs=q-lead
                if obs not in f.index:continue
                h=f.loc[obs]
                history.append(dict(date=r.date,up=r.dir==1,known=obs,lead=lead,slope=h.slope,ip=h.ip,infl=h.infl,
                             credit=h.c,policy=h.rate_move))
        for horizon in [3,12]:
            if q+horizon>prices.index.max():continue
            pre=100*prices.loc[q-horizon:q-1].sum()
            post=100*prices.loc[q+1:q+horizon].sum()
            for k in prices:
                rows.append(dict(date=r.date,month=q,side=r.dir,switch=r.switch,h=horizon,asset=k,forward=post[k]))
                if r.switch:before.append(dict(date=r.date,month=q,side=r.dir,h=horizon,asset=k,before=pre[k],after=post[k]))
    all=pd.DataFrame(rows)
    out(all.groupby(["asset","side","switch","h"]).agg(n=("date","size"),months=("month","nunique"),positive=("forward",lambda v:(v>0).sum()),
       median=("forward","median"),mean=("forward","mean")).reset_index(),"r695/responses.csv")
    out(pd.DataFrame(history),"r696/observations.csv")
    out(pd.DataFrame(before),"r697/before_after.csv")
if __name__=="__main__":
    a,f=events()
    f,rows=constructs(a,f)
    for i,labels in [(693,["up","down"]),(694,["switch"])]:
        results=[];pred=[]
        for k in labels:
            r,z=predict(rows,k)
            results.append(r)
            pred.append(z)
        x=pd.DataFrame(results)
        out(x,f"r{i}/scores.csv")
        out(pd.concat(pred,ignore_index=True),f"r{i}/predictions.csv")
        print(x[["id","n","events","distinct","S_gain","C_gain","outcome"]].to_string(index=False))
    effects(a,f)
