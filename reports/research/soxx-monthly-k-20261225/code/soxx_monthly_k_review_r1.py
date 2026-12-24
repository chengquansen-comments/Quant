"""Predeclared continuity, transfer, alias and timing tests on monthly fixed K pairs."""
from pathlib import Path
import numpy as np
import json,csv,inspect
from tools.soxs_template import soxx_monthly_k as m

R=m.ROOT.with_name("soxx-k-monthly-review-r1_20261225")
s,core,cap,share=m.s,m.core,m.cap,m.share
V="1.0.0"
KEYS=["rho_up","rho_down","rho_exposure","sign_match","jaccard","transfer_win"]
def marks(y):
    if not y[1]:
        return cap.marks(y)
    # A ruined path may already have exceeded the leverage limit on an earlier day.
    arr=y[0][:y[1]]
    if len(arr)<=1:
        return None,y[1]
    peak,first=cap.marks((arr,0,0,""))
    return peak,first or y[1]

def rank(a):
    a=np.asarray(a)
    return np.sum(a[:,None]>a[None,:],axis=1)+np.sum(a[:,None]==a[None,:],axis=1)*.5
def corr(x,y):
    x=x-x.mean(axis=-1,keepdims=True)
    y=y-y.mean(axis=-1,keepdims=True)
    scale=np.sqrt((x*x).sum(axis=-1)*(y*y).sum(axis=-1))
    return np.divide((x*y).sum(axis=-1),scale,out=np.zeros_like(scale),where=scale>0)
def rho(x,y):
    return float(corr(rank(x),rank(y)))
def rank_lag(values,idx):
    # Half-tie ranks after removing the nonpaired end points, vectorized.
    u=values[idx]
    r=rank(values)[idx]
    a,b=u[:,:-1],u[:,1:]
    return corr(r[:,:-1]-(a>u[:,-1:])-.5*(a==u[:,-1:]),r[:,1:]-(b>u[:,:1])-.5*(b==u[:,:1]))
def overlap(panel,gap):
    masks=((panel>=panel.max(1,keepdims=True)-gap-1e-11)&(panel>0)).astype(float)
    n=masks.sum(1)
    shared=masks@masks.T
    return shared/(n[:,None]+n[None,:]-shared)
def endpoints(values,jacc,wins,idx):
    u,d,ex=values
    left,right=idx[:,:-1],idx[:,1:]
    sign=np.column_stack((np.sign(u),np.sign(d)))
    same=np.all(sign[:,None,:]==sign[None,:,:],axis=2)
    return np.column_stack([*[rank_lag(t,idx) for t in (u,d,ex)],same[left,right].mean(1),
                             jacc[left,right].mean(1),wins[right,left].mean(1)])
def inference(values,common,win,dates,seed,restricted):
    n=len(dates)
    rng=np.random.default_rng(seed)
    observed=endpoints(values,common,win,np.arange(n)[None,:])[0]
    sim=[]
    years=np.asarray([x[:4] for x in dates])
    for i in range(0,9999,250):
        size=min(250,9999-i)
        order=np.argsort(rng.random((size,n)),axis=1)
        if restricted:
            order=np.tile(np.arange(n),(size,1))
            for yr in np.unique(years):
                ix=np.flatnonzero(years==yr)
                order[:,ix]=ix[np.argsort(rng.random((size,len(ix))),axis=1)]
        sim.append(endpoints(values,common,win,order))
    dist=np.vstack(sim)
    out=[]
    for j,key in enumerate(KEYS):
        actual=observed[j]
        null=dist[:,j]
        center=np.mean(null)
        count=(abs(null-center)>=abs(actual-center)-1.e-12).sum() if j<3 else (null>=actual-1.e-12).sum()
        out.append(dict(metric=key,observed=actual,null_avg=center,
                   p=(1+count)/10000,lo=np.quantile(null,.025),hi=np.quantile(null,.975)))
    value=0.
    for i,t in enumerate(sorted(out,key=lambda row:row["p"])):
        value=max(value,min(1.,t["p"]*(len(KEYS)-i)))
        t["holm"]=value
    return out

def monthly_replay():
    text=inspect.getsource(share.run)
    key='sched[days[i][:4]]'
    assert text.count(key)==1
    ns=dict(vars(share))
    exec(compile(text.replace(key,'sched[days[i][:7]]'),"<monthly mapping, same share ledger>","exec"),ns)
    return ns["run"]
def diagnose(archive):
    prices=s.data()
    windows=m.month_windows(prices)
    groups={key:[q for q in archive if q["arm"]==key] for key in ("best","stress","no_flat","bound10")}
    winners=groups["best"]
    dates=[row["month"] for row in winners]
    assert dates==list(windows)
    with np.load(m.ROOT/"panels.npz") as data:
        panel=data["values"]
        cross=data["transfer"]
        assert data["months"].tolist()==dates
    n=len(dates)
    vec=lambda source,tag:np.array([float(q[tag]) for q in source])
    hold=vec(winners,"hold")
    np.testing.assert_allclose(cross[np.arange(n),np.arange(n),0],vec(winners,"ending"),rtol=1e-8)
    win=(cross[:,:,2]==0)&(cross[:,:,0]>1.+hold[:,None]+1.e-11)
    jacs={q:overlap(panel,q) for q in (.0025,.005,.01)}
    pairs=[]
    flow=[]
    annual=[]
    metrics=[]
    summary=[]
    lagged=[]
    book={}
    episodes=[]
    for i in range(1,n):
        prev,q=winners[i-1:i+1]
        dates0,c,o,l=windows[dates[i]]
        j0=dates[i]
        pu,pd=[float(prev[k]) for k in ("ku","kd")]
        main_result=share.run(windows[j0],pu,pd,"buys")
        peak,breach=marks(main_result)
        x=main_result[0]
        assert (not breach)==(cross[i,i-1,2]==0)
        if not breach:
            np.testing.assert_allclose(x[-1,0],cross[i,i-1,0],rtol=1e-7)
        active=share.run(windows[j0],float(q["ku"]),float(q["kd"]),"buys")[0]
        daydiff=abs(x[:,1]-active[:,1])
        sign_same=[np.sign(float(q[k]))==np.sign(float(prev[k])) for k in ("ku","kd")]
        item=dict(month=j0,prior=prev["month"],ku=pu,kd=pd,sign_u=int(sign_same[0]),sign_d=int(sign_same[1]),
             prior_return=x[-1,0]-1,hold=hold[i],excess=x[-1,0]-1-hold[i],breach=dates0[breach] if breach else "",
             ruin=dates0[main_result[1]] if main_result[1] else "",flat=dates0[main_result[2]] if main_result[2] else "",
             win=int(win[i,i-1]),mean_weight_gap=daydiff.mean(),identical=int(daydiff.max()<1e-8),
             j025=jacs[.0025][i-1,i],j05=jacs[.005][i-1,i],j10=jacs[.01][i-1,i],peak=peak,
             near=int(not breach and x[-1,0]>=float(q["ending"])-.005-1e-11))
        pairs.append(item)
        for scenario,terms,lag,frac in (("main",core.TERMS["main"],1,1.),("stress",core.TERMS["stress"],1,1.),
                                        ("delay",core.TERMS["main"],2,1.),("half",core.TERMS["main"],1,.5)):
            y=share.run(windows[j0],pu,pd,"buys",*terms,lag=lag,fraction=frac)
            high,bad=marks(y)
            flow.append(dict(month=j0,scenario=scenario,return_net=y[0][-1,0]-1,hold=hold[i],peak=high,
                    cap_failed=int(bad!=0),ruin=int(y[1]!=0),outperform=int(not bad and y[0][-1,0]-1>hold[i]+1e-11)))
    rolling=monthly_replay()
    for offset,(name,(left,right)) in enumerate(m.CUTS.items()):
        ids=np.array([i for i,t in enumerate(dates) if left<=t<=right])
        subset=[winners[i] for i in ids]
        ys=dates[ids[0]:ids[-1]+1]
        u,d,e=[vec(subset,k) for k in ('ku','kd','exposure')]
        wmask=win[np.ix_(ids,ids)]
        jac=jacs[.005][np.ix_(ids,ids)]
        for within in (False,True):
            for row in inference((u,d,e),jac,wmask,ys,m.SEED+offset*2+int(within),within):
                metrics.append(dict(window=name,shuffle="year" if within else "all",**row))
        rows=[pairs[i-1] for i in ids[1:]]
        ok=[q for q in rows if not q["breach"]]
        alt={}
        for key,source in groups.items():
            entries=[source[i] for i in ids]
            ku,kd=[vec(entries,f) for f in ("ku","kd")]
            for j in (1,2,3,6,12):
                lagged.append(dict(window=name,arm=key,lag=j,pairs=len(ku)-j,
                    up=rho(ku[:-j],ku[j:]),down=rho(kd[:-j],kd[j:]),both=np.mean(
                    (np.sign(ku[:-j])==np.sign(ku[j:]))&(np.sign(kd[:-j])==np.sign(kd[j:])))))
        for scenario in ("main","stress","delay","half"):
            items=[q for q in flow if left<q["month"]<=right and q["scenario"]==scenario]
            valid=[q for q in items if not q["cap_failed"]]
            alt[scenario]=dict(pairs=len(items),over=sum(q["cap_failed"] for q in items),
                      zero=sum(q["ruin"] for q in items),success=sum(q["outperform"] for q in items),
                      conditional_excess=np.mean([q["return_net"]-q["hold"] for q in valid]) if valid else None)
        def ratio(field):
            return np.mean([q[field] for q in rows])
        summary.append(dict(window=name,months=len(ids),transitions=len(rows),tie_months=sum(int(q["ties"])>1 for q in subset),
              flat_months=sum(bool(q["flat"]) for q in subset),unique=len(set(zip(u,d))),
              raw_up=corr(u[:-1],u[1:]),raw_down=corr(d[:-1],d[1:]),
              rank_up=rho(u[:-1],u[1:]),rank_down=rho(d[:-1],d[1:]),
              same_up=ratio("sign_u"),same_down=ratio("sign_d"),same_both=np.mean([q["sign_u"]*q["sign_d"] for q in rows]),
              exact_up=np.mean(u[:-1]==u[1:]),exact_down=np.mean(d[:-1]==d[1:]),
              move_up=np.median(abs(np.diff(u))),move_down=np.median(abs(np.diff(d))),
              j025=ratio("j025"),j05=ratio("j05"),j10=ratio("j10"),
              same_path=sum(q["identical"] for q in rows),near=sum(q["near"] for q in rows),
              within=len(ok),over=len(rows)-len(ok),zero=sum(bool(q["ruin"]) for q in rows),
              active_wins=sum(q["win"] for q in rows),median_excess=np.median([q["excess"] for q in ok]),
              median_weight_gap=np.median([q["mean_weight_gap"] for q in ok]),
              median_oracle=np.median(vec(subset,"total")),median_hold=np.median(vec(subset,"hold"))))
        for yr in sorted(set(t[:4] for t in ys)):
            use=np.array([i for i,t in enumerate(ys) if t[:4]!=yr])
            valid=use[1:][np.diff(use)==1]
            annual.append(dict(window=name,omit=yr,n=len(valid),up=rho(u[valid-1],u[valid]),down=rho(d[valid-1],d[valid])))
        # Only transfers entirely inside each window. First applicable close is in the second month.
        w=s.window(prices,windows[ys[1]][0][0],windows[ys[-1]][0][-1])
        schedule={dates[i]:(float(winners[i-1]["ku"]),float(winners[i-1]["kd"])) for i in ids[1:]}
        def take(tag,terms,lag,fr):
            y=rolling(w,0.,0.,"buys",*terms,lag=lag,fraction=fr,sched=schedule)
            high,bad=marks(y)
            episodes.append(dict(window=name,scenario=tag,version="SOXX-PREV-MONTH-best@1.0.0",start=w[0][0],end=w[0][-1],
                  first_breach=w[0][bad] if bad else "",peak_before_ruin=high,
                  hold=w[1][-1]/w[1][0]-1,**share.summary(w,y)))
            book[name+"_"+tag]=y[0][:,[0,1,2,3,4,11,13,14]]
        take("main",core.TERMS["main"],1,1.)
        take("stress",core.TERMS["stress"],1,1.)
        take("delay",core.TERMS["main"],2,1.)
        take("half",core.TERMS["main"],1,.5)
        book[name+"_dates"]=np.array(w[0])
        book[name+"_hold"]=w[1]/w[1][0]
        s.write_frozen(R/(name+".json"),s.clean(alt))
    for file,arr in (("pairs",pairs),("sensitivity",flow),("permutations",metrics),("summary",summary),("lags",lagged),("years",annual),("continuous",episodes)):
        core.writer.save(R,file+".csv",arr)
    core.writer.store(R/"continuous.npz",**book)
    return dict(summary=summary,episodes=len(episodes),pairs=len(pairs),tests=len(metrics))

def main():
    R.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(R):
        if (R/"results.json").exists():
            print(core.previous.b.audit.verify(R))
            return
        assert not (R/"failed_run.json").exists()
        record=core.previous.b.audit.verify(m.ROOT)
        p=json.loads((m.ROOT/"protocol.json").read_bytes())
        p.update(audit_revision="1.0.1",first_review=core.previous.b.audit.verify(R.with_name("soxx-k-monthly-review_20261225")),correction="If a diagnostic path later goes to zero, search earlier dates for first observed excess, not the zero-equity date. No change to strategy or eligibility.",strategy_id="SOXX-K-MONTH-AUDIT",parent=record,code=s.sha(Path(__file__)))
        s.write_frozen(R/"protocol.json",s.clean(p))
        try:
            rows=list(csv.DictReader((m.ROOT/"monthly.csv").open(encoding="utf-8-sig")))
            info=diagnose(rows)
            core.writer.finish(R,s.clean(info),code=s.sha(Path(__file__)))
            print(core.previous.b.audit.verify(R))
        except Exception as err:
            if not (R/"results.json").exists():
                s.write_frozen(R/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version=V,error=str(err)[:400]))
            raise
if __name__=="__main__":
    main()
