"""TURN-NULL 1.0. Independent increments with the actual release calendar and historical gaps."""
from macro1055 import history,pd,np,out,Path
import gzip
def transitions(values,valid):
    n,t=values.shape
    sign=np.where(abs(values)>1.e-9,np.sign(values),0).astype(np.int8)
    sign[:,~valid]=0
    state=np.zeros_like(sign);turn=np.zeros_like(sign,dtype=bool)
    for j in range(1,t):
        if not valid[j]:continue
        confirm=(sign[:,j]!=0)&(sign[:,j]==sign[:,j-1])
        state[:,j]=np.where(confirm,sign[:,j],state[:,j-1])
        turn[:,j]=state[:,j]*state[:,j-1]<0
    watch=state*sign<0
    nxt=np.minimum.accumulate(np.where(turn,np.arange(t),t)[:,::-1],axis=1)[:,::-1]
    return state,watch,turn,np.column_stack([nxt,np.full(n,t)])
def samples(a,k,method,begin,raw,dates,labels):
    valid=a.valid.to_numpy()
    state,watch,turn,next_event=transitions(raw,valid)
    n=len(raw)
    history=method=="observed"
    if history:
        assert np.array_equal(state[0],a.phase.values) and np.array_equal(turn[0],a.turn.values)
    results=[]
    records=[]
    days=pd.DatetimeIndex(a.day)
    starts=pd.PeriodIndex(a.unit,freq="M").asi8-1
    first=np.r_[starts,99999]
    ix=days.searchsorted(dates,side="right")-1
    period=dates.to_period("M").asi8
    init=state[:,ix]!=0
    flag=watch[:,ix]
    hit=next_event[:,ix+1]
    lag=first[hit]-period[None,:]
    agree=(turn[:,1:]&watch[:,:-1]).sum(axis=1)
    attempted=(watch[:,:-1]&valid[None,1:]).sum(axis=1)
    for h in [1,3,6,12]:
        mature=(dates.to_period("M")+h+2).end_time.normalize()
        endpos=days.searchsorted(mature,side="right")
        gaps=np.r_[0,np.cumsum(~valid)]
        eligible=init&(mature<=days[-1])[None,:]&(gaps[endpos]==gaps[ix+1])[None,:]
        current=(hit<endpos[None,:])&(lag<=0)
        future=(hit<endpos[None,:])&(lag>0)&(lag<=h)
        none=~(current|future)
        if history:
            ref=labels[labels.h==h].set_index("origin").loc[dates]
            assert np.array_equal(eligible[0],ref.why.eq("ok"))
            assert np.array_equal(future[0,eligible[0]],ref.y[eligible[0]].to_numpy(bool))
            assert np.array_equal(flag[0,eligible[0]],ref.watch[eligible[0]].to_numpy(bool))
            assert np.array_equal(current[0,eligible[0]],(ref.begins<ref.start)[eligible[0]])
            records.append(dict(axis=k,h=h,n=int(eligible.sum()),current=int((eligible&current).sum()),
                       future=int((eligible&future).sum()),none=int((eligible&none).sum())))
        for scope,limit in [("release",120),("month",60)]:
            use=eligible.copy()
            if scope=="month":
                # Last actual four-axis publication in each month, never choose by the future outcome.
                use &= np.r_[period[:-1]!=period[1:],True][None,:]
            due=mature.searchsorted(dates,side="left")
            index=np.arange(len(dates))
            def past(mask):
                return np.column_stack([np.zeros(n,dtype=int),np.cumsum(mask,axis=1)])[:,due]
            alln=past(use);condn=past(use&flag)
            enough=use&(alln>=limit)
            err=[];counts={}
            for label,y in [("current",current),("future",future),("none",none)]:
                count=past(use&y);group=past(use&y&flag)
                prob=(count+1)/(alln+3)
                cond=np.where(flag,(group+1)/(condn+3),(count-group+1)/(alln-condn+3))
                first_loss=((prob-y)**2*enough).sum(axis=1)
                new_loss=((cond-y)**2*enough).sum(axis=1)
                err.append((first_loss,new_loss))
                counts[label]=(use&y).sum(axis=1)
                counts[label+"_watch"]=(use&y&flag).sum(axis=1)
                counts[label+"_gain"]=1-new_loss/first_loss
            full=np.sum(err,axis=0)
            counts["total_gain"]=1-full[1]/full[0]
            seen=np.where(use&future,hit+1,0)
            unique=np.zeros((n,len(days)+2),dtype=bool)
            unique[np.arange(n)[:,None],seen]=True
            results.append(pd.DataFrame(dict(axis=k,h=h,method=method,draw=np.arange(begin,begin+n),
                       scope=scope,origins=use.sum(axis=1),scored=enough.sum(axis=1),unique=unique[:,1:].sum(axis=1),
                       confirmed=agree/attempted,**counts)))
    return results,records
def run():
    states=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2")
    dates=pd.DatetimeIndex(pd.read_csv("r1128/panel.csv",parse_dates=["date"]).date)
    labels=pd.read_csv("r1141/labels.csv",parse_dates=["origin","begins","start"])
    rng=np.random.default_rng(20261216)
    stats=[];checks=[];source=[]
    for k,name in [("I","ipt"),("P","pcpi")]:
        a=states[states.axis==k].reset_index(drop=True)
        t=len(a)
        assert pd.PeriodIndex(a.unit,freq="M").equals(pd.period_range(a.unit.iloc[0],a.unit.iloc[-1],freq="M"))
        frame=history(name)
        values=[]
        for v in a.itertuples():
            u=pd.Period(v.unit)
            if v.valid:values.append(frame.at[u,u+1]-frame.at[u-1,u+1])
        x=np.array(values)
        assert np.isfinite(x).all()
        source.append(dict(axis=k,n=len(x),mean=x.mean(),std=x.std(),seed=20261216,simulations=2000))
        initial,real=samples(a,k,"observed",0,a.value.to_numpy()[None,:],dates,labels[labels.axis==k])
        checks+=real;stats+=initial
        for method in ["iid","gaussian"]:
            for j in range(0,2000,100):
                z=rng.choice(x,(100,t+5)) if method=="iid" else rng.normal(x.mean(),x.std(),(100,t+5))
                recent=z[:,5:]+z[:,4:-1]+z[:,3:-2]
                if k=="P":recent-=z[:,2:-3]+z[:,1:-4]+z[:,:-5]
                parts,_=samples(a,k,method,j,recent,dates,labels[labels.axis==k])
                stats+=parts
        print(k,flush=True)
    out(pd.DataFrame(checks),"r1153/check.csv")
    out(pd.DataFrame(source),"r1154/protocol.csv")
    d=pd.concat(stats,ignore_index=True)
    out(d[d.method=="observed"],"r1155/observed.csv")
    path=Path("r1156/draws.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    rows=[]
    for (k,h,scope),v in d.groupby(["axis","h","scope"]):
        observed=v[v.method=="observed"].iloc[0]
        for method,g in v[v.method!="observed"].groupby("method"):
            assert len(g)==2000
            for col in ["confirmed","current","future","none","unique","total_gain","current_gain","future_gain"]:
                series=g[col]
                rows.append(dict(axis=k,h=h,scope=scope,method=method,metric=col,observed=observed[col],
                           p05=series.quantile(.05),median=series.median(),p95=series.quantile(.95),
                           at_least=(series>=observed[col]).mean(),zero=(series==0).mean()))
    table=pd.DataFrame(rows)
    out(table,"r1157/compare.csv")
    out(table[table.metric.isin(["none","future_gain","total_gain"])&table.h.isin([6,12])],"r1158/summary.csv")
if __name__=="__main__":run()
