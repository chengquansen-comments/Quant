"""SOXX-only signed two-K research. No strategy state, no borrowing, no external I/O in simulation."""
from pathlib import Path
from datetime import datetime,timezone,date
import csv,io,json,gzip,hashlib,sys
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
from tools.soxs_template import backtest_catalog as catalog, z1_audit_engine as stats

ROOT=catalog.ROOT/"soxx-fixed-k_20261225"
SRC=catalog.ROOT/"z3-brkb-inputs_20261219"
VER="1.0.0"
COSTS={"main":.001,"stress":.003}
BASE="SOXX-K2-U+0.00-D+0.00@1.0.0"
CASH=100000.
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def clean(x):
    return json.loads(json.dumps(x,default=lambda o:o.tolist(),allow_nan=False))
def csvout(name,rows):
    obj=io.StringIO(newline="")
    writer=csv.DictWriter(obj,list(dict.fromkeys(k for row in rows for k in row)))
    writer.writeheader()
    writer.writerows(rows)
    atomic_write(ROOT/name,obj.getvalue().encode("utf-8-sig"))
def blob(name,data):
    buf=io.BytesIO()
    np.savez_compressed(buf,**data)
    atomic_write(ROOT/name,buf.getvalue())
def tag(u,d):
    return f"SOXX-K2-U{u:+.2f}-D{d:+.2f}@{VER}"
def data():
    f=SRC/"SOXX.json.gz"
    raw=gzip.decompress(f.read_bytes())
    oracle=json.loads((SRC/"receipts.json").read_bytes())["SOXX"]["raw"]
    assert hashlib.sha256(raw).hexdigest()==oracle=="676e60fd6ff5f599320a8ef77829a064e89bbc5fe52b598b7a0e83f6061f4157"
    h=json.loads(raw)["chart"]["result"][0]
    days=[datetime.fromtimestamp(t,timezone.utc).date().isoformat() for t in h["timestamp"]]
    cl=np.array(h["indicators"]["adjclose"][0]["adjclose"])
    q=h["indicators"]["quote"][0]
    op=cl*np.asarray(q["open"])/q["close"]
    low=cl*np.asarray(q["low"])/q["close"]
    assert np.isfinite([cl,op,low]).all() and min(low)>0 and days==sorted(set(days)) and days[-1]=="2026-12-10"
    assert (low<=np.minimum(op,cl)+1.e-7).all()
    spans={"trailing10":("2016-12-09",days[-1]),"full10":("2015-12-31","2025-12-31"),
           "aligned":("2017-01-03",days[-1]),"train":("2015-12-31","2020-12-31")}
    for year in range(2016,2027):
        ix=[i for i,d in enumerate(days) if int(d[:4])==year]
        spans[str(year)]=(days[ix[0]-1],days[ix[-1]])
    return days,cl,op,low,spans,oracle

def window(m,start,end):
    ds,close,opening,low=m[:4]
    sl=slice(ds.index(start),ds.index(end)+1)
    return ds[sl],close[sl],opening[sl],low[sl]

def frozen(m):
    ds,cl,op,lo,windows,oracle=m
    counts={}
    for k,(start,end) in windows.items():
        d,c,*_=window(m,start,end)
        r=np.diff(c)[:-1]
        counts[k]=dict(up=int(sum(r>0)),down=int(sum(r<0)),flat=int(sum(r==0)),
                       runs=int(sum(np.sign(r)[1:]!=np.sign(r)[:-1])+1))
    return dict(strategy_id="SOXX-FIXED-K",strategy_version=VER,orders_enabled=False,
        baseline=BASE,variants=dict(naming="SOXX-K2-U{up:+.2f}-D{down:+.2f}@1.0.0 assigned on grid definition; same pair same ID. Cash-only matched control SOXX-CASH-{period}@1.0.0",
             walk="SOXX-PREVIOUS-YEAR@1.0.0",locked="SOXX-LOCK-2016-2020@1.0.0"),
        hypothesis="Only SOXX and unremunerated cash. Retaining or restoring exposure helps capture drift if subsequent returns justify it. Down- and up-response can fail separately through lost rallies, cash exhaustion, compounding or closure. Challenge using next-year transfer and fixed chronological split.",
        capital=dict(initial=CASH,weight=1,leverage=1,short=False,interest=0,margin=0,initial_position="existing SOXX shares marked at opening boundary close"),
        windows=windows,costs=COSTS,execution="Previous boundary close initializes a full position. First in-window close produces first order, executed at next regular open from known shares and close. Never use next open in share request. Fractional adjusted units; clip by holdings or cash including fee at fill; no carry of unfilled orders. No order after last close, no forced liquidation. Mark daily.",
        data_visibility=dict(mode="consumed historical archive",origin=SRC.name,SOXX_raw=oracle,code=sha(Path(__file__)),adjusted="Adjusted close. Open and low scaled by adjusted/raw close. No separate dividend. Not point-in-time."),
        parameters=dict(signal="r=Ct/Cprev-1; order=-Kside*q_t*r/(1+r); clamp to >= -q_t. K held fixed for every scoring horizon. K=0 hold, positive contrarian, negative trend. Zero shares absorbing. No other indicators or queues.",
             support=counts,grid="Signed [-10,10] on each side by .10, includes 0 and all signs. Additional outer diagnostic [-20,20] by .50. No retuning if clipped. Refine up to four separated seeds on each of signed and nonnegative grids plus best Calmar (positive CAGR only), each box +/- .10 by .01 clipped to bounds. Seeds separated by > .20 Chebyshev. Report all tested pairs. Distinct parameters with identical actions may tie.",
             selection="Max final net wealth main cost, equivalent to max CAGR for fixed window. Ties within 1e-11 of unit NAV: prefer lower |up|+|down| then smaller |up| then lexicographic. Supplement nonnegative winner, positive Calmar winner, stress winner among tested and coarser wider-domain diagnostic. Use same primary winner for all sensitivity comparisons.",
             checks="Buy-and-hold, exact long-window pair per year with annual reset, previous-year transfer reset and compounded rolling path, locked first five years then 2021 onward. Eliminate one feedback side, 1 extra open lag, 50% fills, double-sided neighborhood +/-0.1,+/-0.25, matched mean exposure passive SOXX/cash ex post. Withdraw responses by year on trailing window. No live promotion."),
        scoring="Report normalized return and risk, drawdown time, market features, cash & fees, turnover, exits and inactive states. Rank only by predeclared historical objective. All windows consumed, including chronological checks.")

def grid(lo,hi,step):
    axis=np.arange(lo,hi+1,step,dtype=int)
    return np.column_stack((np.repeat(axis,len(axis)),np.tile(axis,len(axis))))
def sim(pair,w,fee):
    """Vector cash and adjusted shares. No observation of an opening gap until settlement."""
    _,close,opening,_=w
    up,down=pair.T/100.
    cash=np.zeros(len(pair))
    shares=np.full(len(pair),1./close[0])
    peak=np.ones(len(pair))
    dd=np.zeros(len(pair))
    for t in range(1,len(close)-1):
        u=(close[t]-close[t-1])/close[t]
        k=up if u>0 else down
        amount=np.maximum(-shares,-k*shares*u)
        price=opening[t+1]
        amount=np.minimum(amount,cash/(price*(1+fee)))
        shares+=amount
        cash=np.maximum(0.,cash-price*(amount+fee*abs(amount)))
        value=cash+shares*close[t+1]
        if t==1:
            high=max(1.,close[1]/close[0])
            dd.fill(1.-close[1]/close[0]/high)
            peak.fill(high)
        peak=np.maximum(peak,value)
        dd=np.maximum(dd,1.-value/peak)
    assert np.isfinite(value).all() and np.all(value>0)
    return np.column_stack([value,dd])

def best(pairs,values,mask):
    ix=np.flatnonzero(mask & np.isfinite(values))
    if not len(ix):
        return None
    tied=ix[values[ix]>=values[ix].max()-1.e-11]
    a,b=pairs[tied].T
    return int(tied[np.lexsort((b,a,abs(a),abs(a)+abs(b)))[0]])

def search(w):
    # All K coordinates stored as exact integer hundredths.
    initial=grid(-1000,1000,10)
    v=sim(initial,w,COSTS["main"])
    years=(date.fromisoformat(w[0][-1])-date.fromisoformat(w[0][0])).days/365.25
    def ratio(y):
        return np.divide(y[:,0]**(1/years)-1,y[:,1],out=np.full(len(y),-np.inf),where=(y[:,0]>1)&(y[:,1]>0))
    centers=[]
    for obj,eligible,count in [(v[:,0],np.ones(len(v),bool),4),(v[:,0],initial.min(1)>=0,4),(ratio(v),np.ones(len(v),bool),1)]:
        for _ in range(count):
            pick=best(initial,obj,eligible)
            if pick is None:
                break
            centers.append(initial[pick])
            eligible&=np.max(abs(initial-initial[pick]),axis=1)>20
    refined=np.unique(np.clip(np.vstack([m+grid(-10,10,1) for m in centers]),-1000,1000),axis=0)
    refined=refined[np.any(refined%10!=0,axis=1)]
    outer=grid(-2000,2000,50)
    outer=outer[np.max(abs(outer),axis=1)>1000]
    extra=np.vstack([refined,outer])
    p=np.vstack([initial,extra])
    v=np.vstack([v,sim(extra,w,COSTS["main"])])
    stress=sim(p,w,COSTS["stress"])
    ok=abs(p).max(1)<=1000
    ix=dict(winner=best(p,v[:,0],ok),nonnegative=best(p,v[:,0],ok&(p.min(1)>=0)),
         calmar=best(p,ratio(v),ok),stress_best=best(p,stress[:,0],ok),
         wide=best(p,v[:,0],np.all(p%50==0,axis=1)),hold=best(p,v[:,0],np.all(p==0,axis=1)))
    return np.column_stack([p,v,stress]),{k:i for k,i in ix.items() if i is not None}

def path(w,up,down,rate,delay=1,fill=1.,start=1.,schedule=None,veto=None):
    dates,c,o,low=w
    n=len(c)
    q=start/c[0]
    cash=1.-start
    ticket=np.zeros(n+delay)
    a=np.zeros((n,13))
    a[0]=[1,start,cash,0,0,0,0,0,0,0,0,1,0]
    for j in range(1,n):
        old=q
        prior=a[j-1,0]
        req=ticket[j]
        done=fill*min(max(req,-q),cash/(o[j]*(1+rate)))
        trade=done*o[j]
        fee=abs(trade)*rate
        cash-=trade+fee
        assert cash>=-1e-11*prior
        cash=max(0.,cash)
        q+=done
        nav=cash+q*c[j]
        night=old*(o[j]-c[j-1])
        session=q*(c[j]-o[j])
        assert q>=0 and nav>0 and abs(nav-prior-night-session+fee)<1e-9*prior
        u,d=(up,down) if schedule is None else schedule[dates[j][:4]]
        ret=c[j]/c[j-1]-1
        k=(u if ret>0 else d if ret<0 else 0.) if dates[j][:4]!=veto else 0.
        order=max(-q,-k*q*((c[j]-c[j-1])/c[j]))
        ticket[j+delay]=order
        a[j]=[nav,q*c[j]/nav,cash,abs(trade)/prior,fee,night,session,trade,req*o[j],k,order*c[j],cash+q*low[j],ret]
    return a

def describe(w,a):
    dates,c,op,lo=w
    v=a[:,0]
    ret=v[1:]/v[:-1]-1.
    bm=c[1:]/c[:-1]-1.
    draw=1-v/np.maximum.accumulate(v)
    j=draw.argmax()
    prev=int(v[:j+1].argmax())
    back=np.flatnonzero(v[j:]>=v[prev]-1.e-12*v[prev])
    m=stats.nav_stats(v,dates,a[:,1],a[:,3])
    m.update(wealth=CASH*v[-1],exposure=a[:-1,1].mean(),cash_end=CASH*a[-1,2],
        deepest_recovery=int(back[0]) if len(back) else None,
        underwater_max=int(np.diff(np.r_[np.where(draw<1.e-12)[0],len(v)]).max()-1),
        dd10=int(sum((draw[1:]>=.10)&(draw[:-1]<.10))),dd20=int(sum((draw[1:]>=.20)&(draw[:-1]<.20))),
        worst_low=float(min(a[1:,11]/v[:-1]-1)),fees=CASH*a[:,4].sum(),
        trades=int(sum(a[:,3]>1e-10)),turnover=a[:,3].sum(),
        idle=int(sum(a[1:,1]<1.e-12)),up_capture=float(ret[bm>0].sum()/bm[bm>0].sum()),
        down_capture=float(ret[bm<0].sum()/bm[bm<0].sum()),
        constrained=int(sum(abs(a[1:,7]-a[1:,8])>1e-10*v[:-1])))
    return m

def indicators(w):
    ds,c,op,lo=w
    v=np.diff(np.log(c))
    def slope(g):
        return np.corrcoef(g[1:],g[:-1])[0,1]
    def rms(t):
        return np.sqrt(np.mean(t*t))
    u,d=np.maximum(v,0),np.minimum(v,0)
    def z(n):
        return np.asarray([v[i]/np.std(v[i-n:i],ddof=1) for i in range(n,len(v))])
    return dict(start=ds[0],end=ds[-1],n=len(v),up=int(sum(v>0)),down=int(sum(v<0)),flat=int(sum(v==0)),
        up_avg=np.expm1(v[v>0]).mean(),down_avg=np.expm1(v[v<0]).mean(),vol=v.std(ddof=1)*np.sqrt(252),
        up_vol=rms(u)*np.sqrt(252),down_vol=rms(d)*np.sqrt(252),ud=rms(u)/rms(d),
        up5_63=rms(u[-5:])/rms(u[-63:]),down5_63=rms(d[-5:])/rms(d[-63:]),
        trend=v.mean()/rms(v),eff=abs(v.sum())/abs(v).sum(),acf=slope(v),abs_acf=slope(abs(v)),
        volatility5_63=rms(v[-5:])/rms(v[-63:]),over2=int(sum(abs(z(63))>=2)),eligible_z=len(z(63)),
        return_sigma=v.sum()/(v.std(ddof=1)*np.sqrt(len(v))))


def main():
    ROOT.mkdir(exist_ok=True)
    with catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            result=json.loads((ROOT/"results.json").read_bytes())
            assert result["protocol_sha256"]==sha(ROOT/"protocol.json")
            for filename,h in result["artifacts_sha256"].items():
                assert sha(ROOT/filename)==h
            print("verified",sha(ROOT/"results.json"))
            return
        assert not (ROOT/"failed_run.json").exists()
        m=data()
        protocol=frozen(m)
        write_frozen(ROOT/"protocol.json",clean(protocol))
        print("frozen",sha(ROOT/"protocol.json"),flush=True)
        try:
            tables={}
            picks={}
            winners={}
            for name,(left,right) in m[4].items():
                arr,sel=search(window(m,left,right))
                tables[name]=arr
                picks[name]=sel
                winners[name]=arr[sel["winner"],:2]/100
                print(name,len(arr),arr[sel["winner"]],flush=True)
            blob("grid.npz",tables)
            rows=[]
            features=[]
            curves={}
            extra=[]
            years=[str(i) for i in range(2016,2027)]
            for name,(left,right) in m[4].items():
                w=window(m,left,right)
                features.append(dict(period=name,**indicators(w)))
                ds=w[0]
                curves[name+"_dates"]=np.array(ds)
                u,d=winners[name]
                cases={kind:tables[name][ix,:2]/100 for kind,ix in picks[name].items()}
                cases.update(up_only=(u,0.),down_only=(0.,d))
                if name in years:
                    cases["long_fixed"]=winners["trailing10"]
                    if int(name)>2016:
                        cases["prev"]=winners[str(int(name)-1)]
                for c,fee in COSTS.items():
                    def record(label,ku,kd,val,version=None):
                        row=dict(period=name,start=ds[0],end=ds[-1],arm=label,cost=c,ku=ku,kd=kd,
                            version=version or tag(ku,kd),**describe(w,val))
                        rows.append(row)
                        curves[f"{name}_{label}_{c}"]=val
                        return row
                    for k,(uk,dk) in cases.items():
                        a=path(w,uk,dk,fee)
                        item=record(k,uk,dk,a)
                        if k in picks[name]:
                            ref=tables[name][picks[name][k]]
                            col=2 if c=="main" else 4
                            np.testing.assert_allclose([item["ending"],item["drawdown"]],ref[col:col+2],rtol=1e-9,atol=1e-9)
                        if k=="hold":
                            np.testing.assert_allclose(a[:,0],w[1]/w[1][0],rtol=1.e-10)
                    for kind,kw in [("delay",dict(delay=2)),("half",dict(fill=.5))]:
                        record(kind,u,d,path(w,u,d,fee,**kw))
                    target=curves[f"{name}_winner_{c}"][:-1,1].mean()
                    lo,hi=0.,1.
                    ratios=w[1][:-1]/w[1][0]
                    for _ in range(52):
                        b=(lo+hi)*.5
                        if np.mean(b*ratios/(1.-b+b*ratios))<target:lo=b
                        else:hi=b
                    record("exposure_match",0.,0.,path(w,0.,0.,fee,start=hi),f"SOXX-CASH-{name}@{VER}")
                    if name=="trailing10":
                        for year in years:
                            record("omit"+year,u,d,path(w,u,d,fee,veto=year))
                    around=set()
                    for size in (.1,.25):
                        for du in (-size,0.,size):
                            for dd in (-size,0.,size):
                                a1,a2=round(u+du,2),round(d+dd,2)
                                if (du or dd) and max(abs(a1),abs(a2))<=10:
                                    around.add((a1,a2))
                    for a1,a2 in sorted(around):
                        v=path(w,a1,a2,fee)
                        extra.append(dict(period=name,cost=c,version=tag(a1,a2),ku=a1,kd=a2,**describe(w,v)))
            for label,start,ver in [("walk","2016-12-30","SOXX-PREVIOUS-YEAR"),("locked","2020-12-31","SOXX-LOCK-2016-2020")]:
                w=window(m,start,m[0][-1])
                ds=w[0]
                curves[label+"_dates"]=np.array(ds)
                schedule={year:winners[str(int(year)-1)] for year in years[1:]}
                for c,fee in COSTS.items():
                    for k in ("hold","forward"):
                        known=(0.,0.) if k=="hold" or label=="walk" else winners["train"]
                        a=path(w,*known,fee,schedule=schedule if label=="walk" and k=="forward" else None)
                        curves[f"{label}_{k}_{c}"]=a
                        rows.append(dict(period=label,arm=k,cost=c,start=ds[0],end=ds[-1],
                            ku=known[0] if label=="locked" else None,kd=known[1] if label=="locked" else None,
                            version=BASE if k=="hold" else f"{ver}@{VER}",**describe(w,a)))
            blob("paths.npz",curves)
            csvout("metrics.csv",rows)
            csvout("indicators.csv",features)
            csvout("neighbors.csv",extra)
            summary=dict(strategy_id=protocol["strategy_id"],strategy_version=VER,protocol_sha256=sha(ROOT/"protocol.json"),
                         artifacts_sha256={f.name:sha(f) for f in ROOT.iterdir() if f.suffix in (".npz",".csv")},
                         results=dict(winners=winners,indices=picks,scanned=sum(len(v) for v in tables.values()),
                                      profiles=len(rows),neighbors=len(extra)))
            write_frozen(ROOT/"results.json",clean(summary))
            print("finished",sha(ROOT/"results.json"))
        except Exception as err:
            if not (ROOT/"results.json").exists():
                write_frozen(ROOT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version=VER,
                    error=str(err)[:500],protocol_sha256=sha(ROOT/"protocol.json")))
            raise

if __name__=="__main__":
    main()
