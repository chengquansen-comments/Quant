"""Independent share ledger and robustness checks for the 3x SOXX run."""
from pathlib import Path
import json
import numpy as np
from tools.soxs_template import soxx_margin_k as core
s=core.s
OUT=s.ROOT.with_name("soxx-3x-replay_20261225")
VER=core.VER
def run(w,u,d,rule,rate=.001,apr=.05,cap=3.,lag=1,fraction=1.,sched=None,omit=None,target=None):
    days,c,op,lo=w
    n=len(days)
    days_elapsed=np.diff(np.array(days,dtype="datetime64[D]")).astype(float)
    shares=1./c[0]
    cash=0.
    queue=np.zeros(n+lag)
    # nav, exposure, cash, turnover, fee, overnight, session, trade, desired, K, next$, low, return,
    # interest, opening leverage, cap sale, residual after trigger, gap mark, open value, low barrier distance
    a=np.zeros((n,20))
    a[0,[0,1,11,14,17,18,19]]=1.
    ruin=flat=0
    trigger=""
    for i in range(1,n):
        if ruin:break
        p=op[i]
        prev=a[i-1,0]
        debt=max(0.,-cash)
        interest=debt*apr*days_elapsed[i-1]/365
        cash-=interest
        old=shares*p
        eq=old+cash
        a[i,13]=interest
        a[i,17]=eq
        a[i,5]=shares*(p-c[i-1])
        if eq<=0.:
            ruin=i
            trigger="open"
            a[i,11]=eq
            a[i,16]=eq
            break
        req=queue[i]*p
        if target is not None:
            diff=target*eq-old
            req=diff/(1+target*rate*np.sign(diff))
        order=max(-old,req)*fraction
        # Constrain the fill after its own fee. Risk sales take priority.
        if old+order>cap*(eq-rate*abs(order)):
            if old>cap*eq:
                if rule=="strict":
                    order=(cap*eq-old)/(1-cap*rate)
                else:
                    order=min(0.,order)
            else:
                order=(cap*eq-old)/(1+cap*rate)
        order=max(-old,order)
        extra=max(0.,min(0.,max(-old,req)*fraction)-min(0.,order))
        cost=rate*abs(order)
        shares=0. if order<=-old else shares+order/p
        cash-=order+cost
        assert shares>=-1.e-13
        mark=shares*p
        if mark+cash<=0:trigger="fee"
        elif shares*lo[i]+cash<=0:trigger="low"
        a[i,3:5]=[abs(order)/prev,cost]
        a[i,7:9]=[order,req]
        a[i,11]=min(mark+cash,shares*lo[i]+cash)
        a[i,15]=extra
        a[i,18]=mark
        if trigger:
            ruin=i
            a[i,16]=a[i,11]
            break
        lev=mark/(mark+cash)
        assert rule=="buys" or lev<=cap+1.e-9
        assert order<=1.e-10*prev or lev<=cap+1.e-9
        a[i,14]=lev
        a[i,19]=(mark+cash)/mark if mark>0 else 1.
        if not flat and shares==0:
            flat=i
        a[i,6]=shares*(c[i]-p)
        value=shares*c[i]+cash
        assert abs(value-prev-a[i,5]-a[i,6]+cost+interest)<=prev*1.e-9 and value>0
        a[i,0:3]=[value,shares*c[i]/value,cash]
        step=(c[i]-c[i-1])/c[i]
        up,down=sched[days[i][:4]] if sched is not None else (u,d)
        k=(up if step>0 else down if step<0 else 0.) if days[i][:4]!=omit else 0.
        queue[i+lag]=max(-shares,-k*shares*step)
        a[i,9:11]=[k,queue[i+lag]*c[i]]
        a[i,12]=c[i]/c[i-1]-1.
    return a,ruin,flat,trigger

def summary(w,y):
    dates=w[0]
    a,dead,zero,trigger=y
    last=dead+1 if dead else len(dates)
    b=a[:last]
    metrics=s.describe(w,a) if not dead else dict(cagr=-1.,ending=0.,wealth=0.,drawdown=1.,total=-1.,
           exposure=b[:-1,1].mean(),fees=s.CASH*b[:,4].sum(),trades=int(sum(b[:,3]>1e-10)))
    metrics.update(ruin=dates[dead] if dead else "",stage=trigger,flat=dates[zero] if zero else "",
           interest=s.CASH*b[:,13].sum(),borrowed_days=int(sum(b[:,2]<-1e-10)),max_open=b[:,14].max(),
           max_close=b[:,1].max(),over3_closes=int(sum(b[:,1]>3+1.e-8)),min_buffer=b[:,19].min(),
           cap_sales=int(sum(b[:,15]>1e-10)),peak_debt=s.CASH*max(0.,-b[:,2].min()),
           min_nav=b[:,0].min(),min_low=b[:,11].min(),max_low_loss=1-min(b[1:,11]/b[:-1,0]),
           cap_sale_amount=s.CASH*b[:,15].sum())
    return metrics

def solve(m,record,control):
    stats=[]
    curves={}
    neighbors=[]
    yearly=[]
    checks=0
    def choice(name,mode,method="best"):
        return record[name][mode]["parameters"][method]
    def add(arm,u,d,scenario,rate,apr,**params):
        nonlocal checks
        y=run(w,u,d,mode,rate,apr,**params)
        a,dead,zero,stage=y
        report=summary(w,y)
        identity=core.label(u,d,mode)
        if "sched" in params:identity=f"SOXX-M3-{mode}-PREV@{VER}"
        if "target" in params:identity=f"SOXX-M3-{mode}-MATCH-{period}@{VER}"
        stats.append(dict(period=period,start=w[0][0],end=w[0][-1],rule=mode,arm=arm,scenario=scenario,
                          ku=u if "sched" not in params else None,kd=d if "sched" not in params else None,
                          version=identity,rate=rate,apr=apr,**report))
        if scenario=="main" and arm in record.get(period,{}).get(mode,{}).get("indices",{}):
            j=record[period][mode]["indices"][arm]
            goal=grid[j,core.RULES.index(mode)]
            np.testing.assert_allclose([a[-1,0],report["drawdown"],dead,zero,report["max_open"],1-report["max_low_loss"]],goal,
                                      rtol=1e-7,atol=1e-8)
            checks+=1
        curves[f"{period}_{mode}_{arm}_{scenario}"]=a[:,[0,1,2,3,4,5,6,7,11,13,14,15]]
        return report
    with np.load(core.ROOT/"grid.npz") as matrix:
        for period,(start,end) in m[4].items():
            w=s.window(m,start,end)
            curves[period+"_dates"]=np.array(w[0])
            grid=matrix[period+"-results"]
            for mode in core.RULES:
                u,d=choice(period,mode)
                for key in record[period][mode]["indices"]:
                    ku,kd=choice(period,mode,key)
                    for c,terms in core.TERMS.items():
                        res=add(key,ku,kd,c,*terms)
                        if key=="best" and c=="main":
                            aim=res["exposure"]
                add("hold",0.,0.,"main",.001,.05)
                ku,kd=control[period]["outer"]
                add("unfinanced",ku,kd,"main",.001,.05,cap=1.)
                add("old_pair",ku,kd,"main",.001,.05)
                add("best",u,d,"interest8",.001,.08)
                add("best",u,d,"delay",.001,.05,lag=2)
                add("best",u,d,"half",.001,.05,fraction=.5)
                add("best",u,d,"cap2",.001,.05,cap=2.)
                add("best",u,d,"cap1",.001,.05,cap=1.)
                add("up_only",u,0.,"main",.001,.05)
                add("down_only",0.,d,"main",.001,.05)
                if period.isdigit() and int(period)>2016:
                    add("previous",*choice(str(int(period)-1),mode),"main",.001,.05)
                if mode=="strict":
                    lo,hi=0.,3.
                    for _ in range(25):
                        val=(lo+hi)/2
                        trial=run(w,0.,0.,mode,target=val)
                        if trial[0][:-1,1].mean()<aim:lo=val
                        else:hi=val
                    add("matched",0.,0.,"main",.001,.05,target=hi)
                    for iu in (-5,-1,0,1,5):
                        for idn in (-5,-1,0,1,5):
                            ku,kd=round(u*(1+iu/100),2),round(d*(1+idn/100),2)
                            if (u,d)==(ku,kd):continue
                            t=summary(w,run(w,ku,kd,mode))
                            neighbors.append(dict(period=period,change_u=iu,change_d=idn,version=core.label(ku,kd,mode),
                                                   ku=ku,kd=kd,**t))
                    if period in ("trailing10","full10","aligned"):
                        for c,terms in core.TERMS.items():
                            original=curves[f"{period}_{mode}_best_{c}"][:,0]
                            for year in sorted(set(t[:4] for t in w[0][1:])):
                                ix=[j for j in range(1,len(w[0])) if w[0][j][:4]==year]
                                trial=run(w,u,d,mode,*terms,omit=year)
                                yearly.append(dict(period=period,cost=c,year=year,annual=original[ix[-1]]/original[ix[0]-1]-1,
                                     veto_cagr=summary(w,trial)["cagr"],veto_ruin=trial[1]))
            print("reconciled",period,flush=True)
    for period,start in (("walk","2016-12-30"),("locked","2020-12-31")):
        w=s.window(m,start,m[0][-1])
        curves[period+"_dates"]=np.asarray(w[0])
        for mode in core.RULES:
            for c,terms in core.TERMS.items():
                if period=="walk":
                    sched={str(year):choice(str(year-1),mode) for year in range(2017,2027)}
                    add("transfer",0.,0.,c,*terms,sched=sched)
                else:
                    add("transfer",*choice("train",mode),c,*terms)
                add("hold",0.,0.,c,*terms)
    core.writer.store(OUT/"paths.npz",**curves)
    for name,rows in (("metrics.csv",stats),("neighbors.csv",neighbors),("annual.csv",yearly)):
        core.writer.save(OUT,name,rows)
    return dict(profiles=len(stats),comparisons=checks,neighbors=len(neighbors),yearly=len(yearly))

def main():
    OUT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(core.previous.b.audit.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        spec=json.loads((core.ROOT/"protocol.json").read_bytes())
        parent=core.previous.b.audit.verify(core.ROOT)
        assert parent=="b9a1895dd24bee80db5f99afe2ad2eb3ad7802c26dc32f2991c1a2297c63846f"
        spec.update(strategy_id="SOXX-M3-REPLAY",parent=parent,replay=s.sha(Path(__file__)),
            checks="Independent shares vs value recursion, same terminal/ruin/flat/open cap/DD. Matched diagnostic uses retrospective target opening weight, not a signal. Extra mandatory risk sales filled before the partial fill stress.")
        s.write_frozen(OUT/"protocol.json",s.clean(spec))
        try:
            record=json.loads((core.ROOT/"results.json").read_bytes())["results"]
            control=json.loads((core.previous.b.ROOT/"results.json").read_bytes())["results"]["winners"]
            result=solve(s.data(),record,control)
            core.writer.finish(OUT,result,code=s.sha(Path(__file__)))
            print(core.previous.b.audit.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                s.write_frozen(OUT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=VER,error=str(exc)[:500]))
            raise
if __name__=="__main__":
    main()
