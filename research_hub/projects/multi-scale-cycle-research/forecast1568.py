"""ECB-SPF-POLICY 1.0. Commitments known by publication count as baseline information."""
from rates1563 import pd,np,Path,out,official
from eurofx1510 import ridge,nonoverlap
day=pd.Timedelta(days=1)
groups=["instrument","h","measure"]
def panel():
    d,c=official()
    z=pd.read_csv("r1562/views.csv")
    dates=pd.read_csv("r1523/timing.csv",parse_dates=["end_date","publication_date"])
    rows=[]
    for symbol,g in z.merge(dates,on="period",validate="many_to_one").groupby("instrument"):
        moves=c[c.instrument==symbol].sort_values("effective")
        net=moves.groupby("decision").delta.sum()
        net=net[net.abs()>1.e-8]
        turns=net[np.sign(net)!=np.sign(net.shift())].index[1:]
        for r in g.itertuples():
            a=r.publication_date
            q=pd.Period(r.target,freq="Q")
            start,end=q.start_time,q.end_time.normalize()
            if end>d.index.max():continue
            assert a<end and (r.h==0 or a<start)
            values=d.loc[start:end,symbol]
            def hold(t):
                x=moves[moves.decision<=t]
                return x.set_index("effective").level.reindex(values.index,method="ffill")
            base=hold(a);old=hold(r.end_date)
            known=net[net.index<=a]
            last=np.sign(known.iloc[-1])
            action=turns[(turns>a)&(turns<=end)]
            event=action.min() if len(action) else pd.NaT
            prior=known[known.index>a-365*day]
            meta=dict(instrument=symbol,period=r.period,target=r.target,h=r.h,origin=a,start=start,end=end,mature=end+day*7,
                  agg=r.agg,median=r.median,deadline=r.end_date,announced=base.iloc[-1],direction=last,
                  since=(a-known.index[-1]).days,short=known[known.index>a-93*day].sum(),long=prior.sum(),gross=prior.abs().sum(),
                  event=event,lead=(event-a).days,already=(values.index<=a).sum(),waiting=moves.decision.between(r.end_date,a,inclusive="right").sum())
            for label,fn in [("avg",lambda v:v.mean()),("end",lambda v:v.iloc[-1])]:
                rows.append(dict(**meta,measure=label,y=fn(values),hold=fn(base),old=fn(old),wrong=fn(d.loc[start:end,"DFR" if symbol=="MRO" else "MRO"])))
    a=pd.DataFrame(rows)
    a["actual"]=np.sign((a.y-a.hold).round(9))
    a["predict"]=np.sign((a["agg"]-a.announced).round(9))
    return a
def fit(v):
    v=v.sort_values("origin").copy().reset_index(drop=True)
    v["separate"]=nonoverlap(v)
    s=["hold","short"];b=s+["long","since","gross"]
    y=v.y.to_numpy()
    assert v.mature.is_monotonic_increasing
    for i,r in v.iterrows():
        n=(v.mature<r.origin).sum()
        assert n<=i
        v.loc[i,"trained"]=n
        if n<24:continue
        v.loc[i,"U"]=y[:n].mean()
        for k,fields in [("S",s),("C",b)]:
            x=v[fields].to_numpy(dtype=float)
            v.loc[i,k]=ridge(x[:n],y[:n],x[i])
    return v
def stats(v):
    return dict(n=len(v),distinct=nonoverlap(v).sum(),years=v.origin.dt.year.nunique(),
                up=v.actual.gt(0).sum(),flat=v.actual.eq(0).sum(),down=v.actual.lt(0).sum(),
                median_lead=(v.start-v.origin).dt.days.median(),known=v.already.median(),
                announced_in_wait=v.waiting.gt(0).sum())
def diagnose(v):
    v=v.reset_index(drop=True)
    data=stats(v)
    ok=data["n"]>=60 and data["years"]>=10 and data["distinct"]>=20 and min(data["up"],data["down"])>=12
    sep=nonoverlap(v);ys=v.end.dt.year;o=v.origin.dt.year
    i,j=np.where(v.end.values[:,None]<v.origin.values[None,:])
    passed=True
    for p in [1,2]:
        loss=v[["agg","hold","median","U","S","C"]].sub(v.y,axis=0).abs().pow(p)
        name="mse" if p==2 else "mae"
        data.update({name+"_"+k:a for k,a in loss.mean().items()})
        for b in ["hold","U","S","C"]:
            delta=(loss[b]-loss["agg"]).to_numpy()
            def gain(mask):
                den=loss.loc[mask,b].sum()
                return delta[mask].sum()/den if den>1.e-12 else -np.inf
            top=np.argmax(delta[i]+delta[j])
            main=gain(ys.notna())
            minimal=min(gain(sep),gain(~np.isin(np.arange(len(v)),[i[top],j[top]])),
                   gain((ys<2008)|(o>2009)),gain((ys<2022)|(o>2023)),min(gain(ys!=y) for y in ys.unique()))
            data[name+"_skill_"+b]=main
            data[name+"_worst_"+b]=minimal
            passed &= main>=(.01 if p==2 else 0) and main>0 and minimal>0 and loss["median"].mean()<loss[b].mean()
    return dict(**data,support=ok,pass_screen=ok and passed)
def run():
    for n in range(1564,1569):Path("r"+str(n)).mkdir(exist_ok=True)
    d=panel()
    a=[];full=[];results=[];checks=[];signals=[]
    for k,v in d.groupby(groups):
        meta=dict(zip(groups,k))
        x=fit(v)
        a.append(x)
        full.append(dict(**meta,**stats(x)))
        if k[1]==0:continue
        trained=x[x.trained>=24]
        if len(trained):results.append(dict(**meta,**diagnose(trained)))
        else:results.append(dict(**meta,n=0,distinct=0,support=False,pass_screen=False))
        check=dict(**meta,n=len(x))
        for b in ["old","hold","agg","median"]:
            err=(x[b]-x.y).abs()
            check.update({b+"_mse":err.pow(2).mean(),b+"_mae":err.mean()})
        check["wrong_mse"]=(x["agg"]-x.wrong).pow(2).mean()
        checks.append(check)
        if k[2]!="avg":continue
        for mode in ["full","bp"]:
            spread=x["agg"]-x.announced
            call=(spread if mode=="full" else spread.round(2))*x.direction<0
            hit=call & x.event.notna()
            lead=x.loc[hit].groupby("event").lead.max()
            signals.append(dict(**meta,precision=mode,n=len(x),alarms=call.sum(),hits=hit.sum(),false=(call&~hit).sum(),
                               event_windows=x.event.notna().sum(),events=x.event.nunique(),unique_hits=len(lead),median_earliest=lead.median()))
    v=pd.DataFrame(results)
    out(pd.DataFrame(full),"r1564/support.csv")
    out(pd.concat(a,ignore_index=True),"r1565/paths.csv")
    out(v,"r1566/models.csv")
    out(pd.DataFrame(signals),"r1567/alerts.csv")
    out(pd.DataFrame(checks),"r1568/clocks.csv")
    scores=[]
    for (instrument,h),g in v.groupby(["instrument","h"]):
        r=g[g.measure=="avg"].iloc[0]
        assert len(g)==2
        passed=g.pass_screen.all()
        scores.append(dict(id=f"SPF-POLICY-{instrument}-{h}",asset=instrument,h=h,n=r.n,independent=r.distinct,skill=r.mse_skill_hold,
                        pass_screen=passed,outcome="EXPLORATORY" if passed else "REJECTED" if g.support.all() else "BLOCKED"))
    out(pd.DataFrame(scores),"r1566/scores.csv")
    print(pd.DataFrame(scores).to_string(index=False))
if __name__=="__main__":run()
