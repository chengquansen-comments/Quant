"""INSURANCE-LEADS 1.0. All three decisions predict exactly the same later economic months."""
from forecast1196 import pd,np,out,nonoverlap,ridge,measure,axes
from reprice1293 import store
def build():
    calendar=pd.period_range("2011-09","2026-11",freq="M")
    months=pd.read_csv("r1190/inputs.csv").rename(columns={"origin":"macro_month","last":"economic"})
    months.macro_month=pd.PeriodIndex(months.macro_month,freq="M")
    jobs=pd.read_csv("r1036/events.csv",parse_dates=["day"]).query("valid").dropna(subset=["first","day"])
    labor=pd.read_csv("r1436/releases.csv",parse_dates=["day","ICSA_last","CCSA_last"]).dropna(subset=["initial","season","continuing"])
    labor= labor.rename(columns={"end":"common_week"})
    m=[]
    for mode,offset in [("mid",1),("end",1),("refresh",0)]:
        days=calendar.start_time+pd.Timedelta(days=14) if mode=="mid" else calendar.end_time.normalize()
        base=pd.DataFrame(dict(origin=calendar,decision=days,mode=mode,macro_month=calendar-offset))
        base=base.merge(months,on="macro_month",how="left",validate="one_to_one")
        past=jobs[["period","day","first"]].rename(columns={"day":"payroll_date","first":"known_payroll"})
        base=pd.merge_asof(base,past,left_on="decision",right_on="payroll_date")
        for span,x in labor.groupby("span"):
            g=pd.merge_asof(base,x,left_on="decision",right_on="day",allow_exact_matches=False)
            g["initial_days"]=(g.decision-g.ICSA_last).dt.days
            g["continued_days"]=(g.decision-g.CCSA_last).dt.days
            g["ok"]=g.initial_days.le(14)&g.continued_days.le(21)&g.version.notna()
            m.append(g)
    v=pd.concat(m,ignore_index=True)
    out(v,"r1444/panel.csv")
    a=v[v.ok]
    assert (a.day<a.decision).all() and (a.payroll_date<=a.decision).all()
    assert (pd.PeriodIndex(a.period,freq="M")<a.origin).all()
    y=pd.read_csv("r1191/outcomes.csv")
    for k in ["origin","start","end","mature"]:y[k]=pd.PeriodIndex(y[k],freq="M")
    known=y[["origin","target","h","hold"]].rename(columns={"origin":"macro_month"})
    d=a.merge(y[["origin","start","end","target","h","mature","y"]].dropna(),on="origin").merge(known,on=["macro_month","target","h"],validate="many_to_one")
    d=d.dropna(subset=["hold","spread","slope"]+axes+[k+"prior" for k in axes])
    assert d.start.eq(d.origin+1).all() and (d.decision<d.start.dt.to_timestamp()).all()
    out(d.groupby(["mode","span","target","h"]).agg(n=("y","size"),first=("origin","min"),last=("origin","max"),
        up=("continuing_raw",lambda x:x.gt(0).sum()),down=("continuing_raw",lambda x:x.lt(0).sum())).reset_index(),"r1445/support.csv")
    return d
def predict(g,k):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.array.asi8,a.origin.array.asi8,side="left")
    ix=np.flatnonzero(n>=60)
    z=a.iloc[ix][["mode","span","origin","target","h","day","start","end","mature","y","hold"]].copy()
    z["side"]=np.sign(a.continuing_raw.to_numpy()[ix])
    z["last"]=a.mature.iloc[n[ix]-1].values
    z["n_train"]=n[ix]
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    y=a.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix];z["zero"]=0.
    small=[k,k+"prior"]
    c=small+[a for a in axes if a!=k]+["spread","slope"]
    for name,b in [("S",small),("C",c)]:
        for suffix,cols in [("0",[]),("",["initial","season"]),("x",["initial","season","continuing"])]:
            x=a[b+cols].to_numpy(float)
            z[name+suffix]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def summary(v):
    d=measure(v)
    ok=True
    for p in [1,2]:
        loss=v[["S0","C0","zero","S","C","Sx","Cx"]].sub(v.y,axis=0).abs().pow(p).mean()
        for k in ["S","C"]:
            ok &= loss[k+"x"]<min(loss.S0,loss.C0,loss.zero)
            d[k+"_initial"+str(p)]=1-loss[k]/loss[k+"0"]
            d[k+"_full"+str(p)]=1-loss[k+"x"]/loss[k+"0"]
    if d["pass_screen"] and not ok:d.update(pass_screen=False,outcome="REJECTED")
    return d
def run():
    d=build();rows=[];paths=[]
    for (k,h,mode,span),g in d.groupby(["target","h","mode","span"]):
        for tag,x in [("all",g),("clean",g[(g.origin.dt.year>2021)|(g.mature.dt.year<2020)])]:
            z=predict(x,k);z["sample"]=tag
            rows.append(dict(target=k,h=h,mode=mode,span=span,sample=tag,**summary(z)))
            paths.append(z)
    p=pd.concat(paths,ignore_index=True)
    p["common"]=p.groupby(["target","h","origin"]).origin.transform("size")==12
    store(p,"r1446/paths.csv.gz")
    a=pd.DataFrame(rows)
    out(a,"r1447/metrics.csv")
    changes=[];items=[]
    for (k,h),g in a.groupby(["target","h"]):
        v=p[(p.target==k)&(p.h==h)&p.common]
        keep=True
        for (span,tag),w in v.groupby(["span","sample"]):
            for model in ["S","C","Sx","Cx","S0","C0","U","hold","zero"]:
                e=w.pivot(index="origin",columns="mode",values=model)
                y=w.groupby("origin").y.first()
                assert w.groupby("origin").y.nunique().eq(1).all() and e.notna().all().all()
                loss=e.sub(y,axis=0).pow(2).mean()
                changes.append(dict(target=k,h=h,span=span,sample=tag,model=model,n=len(e),
                  mid=loss.mid,end=loss.end,refresh=loss.refresh,later_week=1-loss.end/loss.mid,new_macro=1-loss.refresh/loss.end))
                if model in ["Sx","Cx"]:
                    other=w.pivot(index="origin",columns="mode",values=model[0]).sub(y,axis=0).pow(2).mean()
                    keep &= (loss<other).all()
        v=g[(g["mode"]=="mid")&(g.span=="current")&(g["sample"]=="all")].iloc[0]
        support=g.outcome.ne("BLOCKED").all()
        passed=support and g.pass_screen.all() and keep
        items.append(dict(id=f"INSURED-{k}-{h}",asset=k,h=h,n=v.n,independent=v.independent,skill=v.C_gain,simple=v.S_gain,
              passes=g.pass_screen.sum(),minimum_n=g.n.min(),minimum_independent=g.independent.min(),pass_screen=passed,
              outcome="BLOCKED" if not support else "EXPLORATORY" if passed else "REJECTED"))
    out(pd.DataFrame(changes),"r1448/shift.csv")
    out(pd.DataFrame(items),"r1449/scores.csv")
    print(len(p),a.groupby(["sample","outcome"]).size())
if __name__=="__main__":run()
