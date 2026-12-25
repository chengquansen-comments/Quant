"""SOXX monthly forward estimates, strictly prior labels; offline only."""
from pathlib import Path
import json,csv,sys,io
import numpy as np
from tools.soxs_template import soxx_monthly_k_review_r1 as prior

m,s,core,share=prior.m,prior.s,prior.core,prior.share
OUT=m.ROOT.with_name("soxx-k-forecast_20261225")
VERSION="1.0.0"
SEED=20261225
PANELS={"recent":(179,299),"earlier":(60,179),"all":(60,299)}
FEATURES={"A":"A","B":"B","C":"C","R":"R","T":"T","BC":"BC","RT":"RT","AT":"AT",
          "without_R":"ABCT","full":"ABCRT","no_T":"ABCR","low":"ABCRT","high":"ABCRT","rolling":"ABCRT"}
MODELS=["mean","median","previous",*FEATURES]
POLICIES=["hold","fixed",*MODELS,"joint","time","risk_R","robust_low","robust_high"]
STRESS=["hold","fixed","previous","mean","full","without_R","joint","time","risk_R"]
ACTIONS=np.array(sorted(((u,d) for u in (-1.,-.5,0.,.5,1.) for d in (-1.,-.5,0.,.5,1.)),
                        key=lambda pair:(abs(pair[0])+abs(pair[1]),abs(pair[0]),pair)))
def label(k):
    return f"SOXX-KF-{k}@{VERSION}"

def save(name,items):
    buf=io.StringIO(newline="")
    wr=csv.DictWriter(buf,list(dict.fromkeys(k for q in items for k in q)))
    wr.writeheader()
    wr.writerows(items)
    s.atomic_write(OUT/name,buf.getvalue().encode("utf-8-sig"))

def protocol(data,months):
    roots=(m.ROOT,prior.R,m.cap.ROOT,share.OUT)
    hashes={d.name:core.previous.b.audit.verify(d) for d in roots}
    assert hashes[m.ROOT.name]=="50012fd34824cd548aa8f012e54d5a0cdab80b339ac0c9d730b7fab0c8d95899"
    assert hashes[prior.R.name]=="ca5f5bd524b6c6945b917664e1715c727dad189ee0938294978b8fb3548daf5c"
    parent=json.loads((m.ROOT/"protocol.json").read_bytes())
    names=list(months)
    return dict(strategy_id="SOXX-KF",strategy_version=VERSION,orders_enabled=False,variants=[label(k) for k in POLICIES],
        baseline=["hold","previous","fixed","mean","median","time"],capital=parent["capital"],costs=parent["costs"],
        execution=parent["execution"]+" Last close of previous month fixes K through next signal month, first decision after first new close, next regular open fill. The outstanding order from the old month carries at its old size. No month-end reset except separate diagnostics.",
        data_visibility=dict(mode="consumed_history",source=hashes,raw=data[-1],
                code={Path(q).name:s.sha(Path(q)) for q in (__file__,m.__file__,prior.__file__,share.__file__)}),
        windows={k:[names[i],names[j-1]] for k,(i,j) in PANELS.items()},
        hypothesis="At the prior close, 21-session directional balance, directional 5/63 expansion and trend may explain next month's two K values or improve a bounded action over time weighting. Invalidate if no forecast improvement, excess leverage, failed comparator or isolated block dependence.",
        parameters=dict(support="Recent 120 decisions, counts above/below neutrality A 67/53 B 46/74 C 43/77 R 70/50 T 77/43. 5d zero up/down 2/4. Prior years permit lagged 63-day warmup.",
           features="A=contrast(U21,D21), B=contrast(U5,U63), C=contrast(D5,D63), R=contrast(U5*D63,D5*U63), T=21-session log mean/RMS. contrast(x,y)=(x-y)/(x+y), 0 if undefined. Include prior month closing bar only. No pooling across future grids.",
           forecast="Start with 60 months 2002-01..2006-12. Independent original same-month best signed pairs, never common hindsight set. Regress asinh(K) for each side, training-only standardized ridge, intercept unpenalized, penalty n/5. Expanding training, 120-month sensitivity, penalties n/10 and 2n/5. Also no-flat and +/-10 targets as descriptive robustness. No tuning.",
           models=FEATURES,primary="full vs expanding mean on each side; independent marginal R via full vs without_R. Diagnostics A,B,C,R,T and 5d change of R. Report Spearman and asinh MSE/MAE.",
           budget="One frozen family. No parameter selection on evaluation windows. Non-overlapping month labels. Wild sign flip calendar year score nulls (9999 draws, Holm over model/feature contrasts on both sides), leave year out. Partial 2026-12 excluded from all forecasts and tests.",
           decision="Fixed K pair chosen once on continuous Jan 2002-Dec 2006 training ledger, max net wealth among 25 actions feasible at both fees. joint conditional utility reuses monthly one-times-start action responses, time and R-only ablations. No return requirement for K=0. No action accepted after low samples or loss of support.",
           actions=ACTIONS,policy="Joint Gaussian distance on training standardized A,B,C,R,T divided by dimension. Age half-life 60 months. Disallow all actions with any earlier main or stress breach. Require Kish>=24 and positive mean incremental log gain after deleting best case and after one standard error (neighbors .75,1.25). At most .5 absolute K per leg initially; magnitude 1 requires same sign in that leg last month. Ties choose smaller L1.",
           scoring="Frozen prediction contrasts plus subgroups. Costs main 10bp/5%, stress 30bp/8%; debt ACT/365. Extra delay and 50% fills. Reset monthly success counts require no cap breach and beating hold. Full-account forward paths with no reentry after sale; breaches invalidate rather than removing bad months. Annual vetoes and exposure-matched reference diagnostic only.",
           seed=SEED),
        scoring="Require lower error than expanding mean, Holm <=.05, and economic gate separately: zero breach, higher terminal wealth and Calmar without worse MDD vs hold and fixed under both costs. No release or independent OOS claim.")

def make_features(data,months):
    dates,prices=data[:2]
    rr=np.diff(np.log(prices))
    rows=[]
    for month,(days,*_) in months.items():
        i=dates.index(days[0])
        assert i>=68 and days[0]<days[1] and days[0][:7]<month
        def calc(cut):
            def power(n):
                y=rr[cut-n:cut]
                return np.sqrt((np.maximum(y,0)**2).mean()),np.sqrt((np.minimum(y,0)**2).mean())
            u,d=power(5);up,dn=power(21);a,b=power(63)
            def f(x,y):
                return (x-y)/(x+y) if x+y else 0.
            x=rr[cut-21:cut]
            return dict(A=f(up,dn),B=f(u,a),C=f(d,b),R=f(u*b,d*a),T=x.mean()/np.sqrt((x*x).mean()),
                        U5=u,D5=d,U21=up,D21=dn,U63=a,D63=b)
        row=calc(i)
        row["R_change"]=row["R"]-calc(i-5)["R"]
        rows.append(dict(month=month,cut=dates[i],end=days[-1],**row))
    return rows

def predict(features,target,i):
    y=np.arcsinh(target[:i])
    out=dict(mean=np.sinh(y.mean(0)),median=np.median(target[:i],axis=0),previous=target[i-1].copy())
    for k,fields in FEATURES.items():
        begin=max(0,i-120) if k=="rolling" else 0
        xx=np.array([[q[name] for name in fields] for q in features[begin:i+1]])
        x,x0=xx[:-1],xx[-1]
        yy=y[begin:]
        std=x.std(axis=0)
        std[std<1.e-12]=1
        t=(x0-x.mean(0))/std
        x=(x-x.mean(0))/std
        lam=dict(low=.1,high=.4).get(k,.2)*len(x)
        coef=np.linalg.solve(x.T@x+lam*np.eye(x.shape[1]),x.T@(yy-yy.mean(0)))
        out[k]=np.sinh(yy.mean(0)+t@coef)
    return out

def state_policy(features,payoffs,i,key,prev):
    fields="R" if key=="risk_R" else "ABCRT"
    x=np.array([[q[col] for col in fields] for q in features[:i+1]])
    scale=x[:-1].std(0)
    scale[scale<1.e-12]=1
    distance=((x[:-1]-x[-1])/scale)**2
    w=np.exp2((np.arange(i)+1-i)/60.)
    if key!="time":
        w*=np.exp(-.5*distance.mean(1))
    w=w/w.sum()
    h=w@w
    lam={"robust_low":.75,"robust_high":1.25}.get(key,1.)
    best=np.zeros(2)
    score=0.
    ok=0
    for j,pair in enumerate(ACTIONS):
        if not pair.any() or h>1/24 or np.any((abs(pair)>.5)&(pair*prev<=0)):
            continue
        y=payoffs[:i,j]
        if not np.isfinite(y).all():
            continue
        ok+=1
        mu=w@y
        se=np.sqrt(w@((y-mu)**2)*h/(1-h))
        val=mu-lam*se
        if mu-w[y.argmax()]*y.max()>0 and val>score+1.e-12:
            best=pair
            score=val
    return best.copy(),score,1/h,ok

def library(data,months):
    train=s.window(data,months[next(iter(months))][0][0],list(months.values())[59][0][-1])
    candidates=[]
    for j,(u,d) in enumerate(ACTIONS):
        a=share.run(train,u,d,"buys")
        b=share.run(train,u,d,"buys",*core.TERMS["stress"])
        if not prior.marks(a)[1] and not prior.marks(b)[1]:
            candidates.append((a[0][-1,0],j))
    fixed=ACTIONS[max(candidates,key=lambda q:q[0])[1]]
    payoff=np.full((len(months),len(ACTIONS)),np.nan)
    with np.load(m.ROOT/"panels.npz") as z:
        refs=z["values"]
        grid=z["panel"]/100.
    cols=[int(np.flatnonzero(np.all(grid==t,axis=1))[0]) for t in ACTIONS]
    for i,(month,w) in enumerate(months.items()):
        for j,(u,d) in enumerate(ACTIONS):
            if refs[i,cols[j]]<=0:continue
            b=share.run(w,u,d,"buys",*core.TERMS["stress"])
            if prior.marks(b)[1]:continue
            payoff[i,j]=1.e4*np.log(refs[i,cols[j]]/(w[1][-1]/w[1][0]))
    return fixed,payoff

def training(features,months,fixed,payoffs):
    archive=list(csv.DictReader((m.ROOT/"monthly.csv").open(encoding="utf-8-sig")))
    schedules={k:{} for k in POLICIES}
    targets={}
    rows=[]
    for arm in ("best","no_flat","bound10"):
        source=[q for q in archive if q["arm"]==arm and q["month"]<="2026-11"]
        assert [q["month"] for q in source]==list(months)
        target=np.array([[float(q[k]) for k in ("ku","kd")] for q in source])
        targets[arm]=target
        last={k:np.zeros(2) for k in POLICIES if k not in MODELS}
        for i in range(60,len(months)):
            predictions=predict(features,target,i)
            extra={}
            if arm=="best":
                predictions.update(hold=np.zeros(2),fixed=fixed)
                for k in ("time","joint","risk_R","robust_low","robust_high"):
                    choice,val,ess,n=state_policy(features,payoffs,i,k,last[k])
                    last[k]=choice
                    predictions[k]=choice
                    extra[k]=dict(utility=val,effective=ess,eligible=n)
            this=features[i]
            assert features[i-1]["end"]==this["cut"]
            for k,value in predictions.items():
                if arm=="best":
                    schedules[k][this["month"]]=value
                rows.append(dict(target=arm,month=this["month"],cut=this["cut"],method=k,version=label(k),
                    train_end=features[i-1]["month"],train_n=i if k!="rolling" else min(i,120),
                    up=value[0],down=value[1],actual_up=target[i,0],actual_down=target[i,1],**extra.get(k,{})))
            if i in (60,179,268):
                masked=target.copy()
                masked[i:]=np.nan
                for k,v in predict(features[:i+1],masked,i).items():
                    np.testing.assert_array_equal(v,predictions[k])
    save("predictions.csv",rows)
    return schedules,targets,rows


def evaluate(features,targets,rows):
    err=[]
    tests=[]
    rng=np.random.default_rng(SEED)
    raw={}
    for row in rows:
        raw.setdefault((row["target"],row["method"]),[]).append([row["up"],row["down"]])
    for window,(lo,hi) in PANELS.items():
        yr=np.array([q["month"][:4] for q in features[lo:hi]])
        blocks=np.unique(yr)
        ids=np.arange(lo,hi)
        null=rng.choice([-1.,1.],size=(9999,len(blocks)))
        def inference(unit,name,side,y,two):
            vec=np.array([sum(y[yr==v]) for v in blocks])
            stat=sum(vec)
            res=null@vec
            p=(1+sum(abs(res)>=abs(stat)-1.e-13) if two else 1+sum(res>=stat-1.e-13))/10000
            leave=np.array([y[yr!=u].mean() for u in blocks])
            tests.append(dict(window=window,side=side,measure=unit,name=name,n=len(yr),clusters=len(blocks),
                         effect=y.mean(),p=p,leave_min=min(leave),leave_max=max(leave)))
        for boundary in targets:
            for j,side in enumerate(("up","down")):
                y=targets[boundary][ids,j]
                ref=np.arcsinh(y)
                losses={}
                for k in MODELS:
                    pred=np.asarray(raw[boundary,k])[ids-60,j]
                    delta=np.arcsinh(pred)-ref
                    losses[k]=delta**2
                    err.append(dict(window=window,target=boundary,side=side,method=k,n=len(y),
                         mae=abs(delta).mean(),mse=losses[k].mean(),relative=1-losses[k].mean()/losses["mean"].mean(),
                         med_abs_K=np.median(abs(pred-y)),rho=prior.rho(y,pred),
                         sign=np.mean(np.sign(y)==np.sign(pred)),positive=np.mean(y>0),negative=np.mean(y<0)))
                if boundary!="best":continue
                for k in ("full","R","A","B","C","T","RT","AT","BC","without_R"):
                    inference("reduced_mse",k,side,losses["mean"]-losses[k],False)
                inference("incremental_R","full_minus_without_R",side,losses["without_R"]-losses["full"],False)
                for col in ("A","B","C","R","T","R_change"):
                    v=np.array([features[i][col] for i in ids])
                    def std(q):
                        z=prior.rank(q)
                        return (z-z.mean())/z.std()
                    inference("spearman",col,side,std(y)*std(v),True)
        for group in [("spearman",),("reduced_mse","incremental_R")]:
            choose=[t for t in tests if t["window"]==window and t["measure"] in group]
            value=0.
            for i,t in enumerate(sorted(choose,key=lambda q:q["p"])):
                value=max(value,min(1.,t["p"]*(len(choose)-i)))
                t.update(holm=value,family=len(choose))
    save("accuracy.csv",err)
    save("inference.csv",tests)

def markets(data,months,schedules):
    reset=[]
    continuous=[]
    panel=[]
    controls=[]
    withdrawals=[]
    arrays={}
    roll=prior.monthly_replay()
    modes={"main":(.001,.05,1,1.),"stress":(.003,.08,1,1.),"delay":(.001,.05,2,1.),"half":(.001,.05,1,.5)}
    for scenario,(fee,apr,delay,frac) in modes.items():
        use=POLICIES if scenario in ("main","stress") else STRESS
        for i,(month,w) in enumerate(months.items()):
            if i<60:continue
            hold=w[1][-1]/w[1][0]-1.
            for arm in use:
                u,d=schedules[arm][month]
                a=share.run(w,u,d,"buys",fee,apr,lag=delay,fraction=frac)
                peak,breach=prior.marks(a)
                net=a[0][-1,0]-1.
                reset.append(dict(month=month,arm=arm,scenario=scenario,up=u,down=d,hold=hold,net=net,
                     excess=net-hold,pass_cap=int(not breach),win=int(not breach and net>hold+1.e-11),
                     breach=w[0][breach] if breach else "",flat=w[0][a[2]] if a[2] else "",
                     ruin=w[0][a[1]] if a[1] else "",peak_observed=peak,exposure=a[0][:-1,1].mean()))
        for window,(lo,hi) in PANELS.items():
            start=list(months.values())[lo][0][0]
            end=list(months.values())[hi-1][0][-1]
            w=s.window(data,start,end)
            times=list(months)[lo:hi]
            arrays[window+"_dates"]=np.array(w[0])
            for arm in use:
                sel=[q for q in reset if q["arm"]==arm and q["scenario"]==scenario and times[0]<=q["month"]<=times[-1]]
                valid=[q for q in sel if q["pass_cap"]]
                panel.append(dict(window=window,arm=arm,scenario=scenario,n=len(sel),valid=len(valid),
                    wins=sum(q["win"] for q in sel),ruins=sum(bool(q["ruin"]) for q in sel),flat=sum(bool(q["flat"]) for q in sel),
                    mean_excess=np.mean([q["excess"] for q in valid]) if valid else None,
                    median_excess=np.median([q["excess"] for q in valid]) if valid else None,
                    trades=sum(q["up"]!=0 or q["down"]!=0 for q in sel)))
                sim=roll(w,0.,0.,"buys",fee,apr,lag=delay,fraction=frac,sched=schedules[arm])
                peak,hit=prior.marks(sim)
                v,dead,flat,reason=sim
                metrics=share.summary(w,sim)
                continuous.append(dict(window=window,scenario=scenario,arm=arm,version=label(arm),
                       start=start,end=end,first_breach=w[0][hit] if hit else "",peak_observed=peak,**metrics))
                arrays[f"{window}_{scenario}_{arm}"]=v[:,[0,1,2,3,4,5,6,7,11,13,14]]
                if scenario not in ("main","stress") or window!="recent" or arm not in ("full","joint","time","risk_R"):
                    continue
                for year in sorted(set(q[:4] for q in times)):
                    veto={key:(0.,0.) if key[:4]==year else pair for key,pair in schedules[arm].items()}
                    test=roll(w,0.,0.,"buys",fee,apr,sched=veto)
                    pk,hd=prior.marks(test)
                    withdrawals.append(dict(arm=arm,year=year,scenario=scenario,without=test[0][-1,0],with_all=v[-1,0],
                              breach=w[0][hd] if hd else "",ruin=int(test[1]>0)))
                if hit or dead:continue
                goal=metrics["exposure"]
                left,right=0.,3.
                for _ in range(24):
                    target=.5*(left+right)
                    model=share.run(w,0.,0.,"buys",fee,apr,target=target)
                    if model[0][:-1,1].mean()<goal:left=target
                    else:right=target
                k,mh=prior.marks(model)
                controls.append(dict(original=arm,scenario=scenario,original_mean=goal,open_target=target,
                             breach=w[0][mh] if mh else "",**share.summary(w,model)))
        print("reconciled",scenario,flush=True)
    save("monthly.csv",reset)
    save("economic.csv",panel)
    save("continuous.csv",continuous)
    save("withdrawals.csv",withdrawals)
    if controls:save("matched.csv",controls)
    core.writer.store(OUT/"daily.npz",**arrays)
    return dict(monthly=len(reset),continuous=len(continuous),matched=len(controls),omissions=len(withdrawals))

def main():
    OUT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(core.previous.b.audit.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        data=s.data()
        months=m.month_windows(data)
        months.pop("2026-12")
        assert list(months)[179]=="2016-12" and list(months)[60]=="2007-01" and list(months)[-1]=="2026-11"
        p=protocol(data,months)
        s.write_frozen(OUT/"protocol.json",s.clean(p))
        print("frozen",s.sha(OUT/"protocol.json"),flush=True)
        try:
            feats=make_features(data,months)
            save("features.csv",feats)
            fixed,payoff=library(data,months)
            core.writer.store(OUT/"responses.npz",actions=ACTIONS,payoffs=payoff)
            schedules,targets,rows=training(feats,months,fixed,payoff)
            evaluate(feats,targets,rows)
            print("fixed",fixed,flush=True)
            info=markets(data,months,schedules)
            core.writer.finish(OUT,s.clean(dict(fixed=fixed,forecasts=len(rows),**info)),code=s.sha(Path(__file__)))
            print(core.previous.b.audit.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                s.write_frozen(OUT/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version=VERSION,error=str(exc)[:350]))
            raise
if __name__=="__main__":
    main()
