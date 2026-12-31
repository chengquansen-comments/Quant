"""PL@1.0.0. Strategy variants are computed from the same observed price history."""
from pathlib import Path
import sys,argparse,json,hashlib
import numpy as np,pandas as pd
base=Path(__file__).resolve().parent
prev=base.parent/'room-shock5-dbc-exit'
if not prev.exists():prev=base.parent/'room_shock5_dbc_exit'
sys.path.insert(0,str(prev))
from study import (sh,origin,dec,course,close,shift,execute,episode,rc,a,SY,read,save,gz,costs,audit,five,years)
V=read(base/'versions.csv').set_index('key')
versions=V.version.to_dict()
def check_files():
    for key,record in json.loads((base/'inputs.json').read_text()).items():
        home={'history':origin,'prev':prev,'course':course,'dec':dec,'close':close}[key]
        for f,h in record.items():assert hashlib.sha256((home/f).read_bytes()).hexdigest()==h,f


EQ=[0,5]; LEGS=[0,1,2,3,5]
TOL=1.e-9
def setup(days0,extra_open=None):
    global dates0,marks,W,op,lo,hi,profit,dd,price_gain,qual,age,armed,peak_gain,vol,baseline,calendar
    dates0=days0;X=sh.X
    marks=sorted(sh.mon)
    W=sh.raw['WALK']
    assert len(marks)==len(W)
    op=a.op if extra_open is None else np.vstack([a.op,extra_open])
    assert len(X)==len(op)==len(dates0)
    calendar={int(t):i for i,t in enumerate(marks)}
    n=len(X)
    lo=a.start-1;hi=n-1
    price_gain=np.zeros((n,6));qual=np.zeros_like(price_gain,dtype=bool)
    age=np.zeros_like(qual,dtype=int)
    profit=np.zeros_like(price_gain);dd=np.zeros_like(price_gain)
    peak_gain=np.zeros_like(price_gain)
    basis=np.zeros(6);peak=np.zeros(6);w=np.zeros(6)
    vol=pd.DataFrame(a.ret[:,:6]).rolling(63).std().to_numpy()*np.sqrt(21)
    # Only approved model targets, market data and prior signal state. No real holdings.
    for t in range(lo+1,n):
        if t-1 in calendar:
            q=W[calendar[t-1]]
            delta=(q-w).clip(min=0)
            opened=op[t,:6]
            basis=np.where(delta>0,(w*basis+delta*opened*1.001)/np.maximum(q,1e-18),basis)
            peak=np.where(delta>0,(w*peak+delta*opened*.999)/np.maximum(q,1e-18),peak)
            w=q.copy()
            peak[w<=TOL]=basis[w<=TOL]=0.
        active=w>TOL
        price=X[t,:6]*.999
        qual[t]=active;age[t]=(age[t-1]+1)*active
        price_gain[t]=basis
        peak[active]=np.maximum(peak[active],price[active])
        profit[t,active]=price[active]/basis[active]-1.
        peak_gain[t,active]=peak[active]/basis[active]-1.
        dd[t,active]=1.-profit[t,active]/np.maximum(peak_gain[t,active],1e-16)
    armed=peak_gain>=vol
    baseline=profile('X1',days0,sh.series[:hi-lo],lo)
    assert len(baseline)==hi-lo

def approve(t,v):
    # Frozen monthly half-protection model including reserved DBC capital.
    assert v.min()>-1.e-9 and v.sum()<=1+1.e-9
    y=np.maximum(v,0.)
    for g,c in zip(sh.groups,[.65,.65,.30,.30]):
        if y[g].sum()>c:y[g]*=c/y[g].sum()
    cap=a.limit[sh.which[t]]
    def inside(q):
        return rc(t,a.st.protected(q,a.guard[t],.5))<=cap+1.e-10
    if not inside(y):
        l,h=0.,1.;stock=y[EQ].copy()
        for _ in range(40):
            mid=(l+h)/2;y[EQ]=stock*mid
            if inside(y):l=mid
            else:h=mid
        y[EQ]=stock*l
    return y
def assign(cfg,t,i,streak):
    # Evaluate eligibility before inspecting inventory or free cash.
    d=int(cfg.trend);X=sh.X
    pos=profit[t]>0
    trend=X[t,:6]/X[t-d,:6]>X[t,6]/X[t-d,6]
    good=pos&trend
    policy=cfg.policy
    if policy=='profit':good=pos
    if policy=='trend':good=trend
    if policy=='always':good=np.ones(6,bool)
    if policy=='equity':good=good&np.isin(np.arange(6),EQ)
    eligible=qual[t]&(W[i]>TOL)
    if policy=='legacy':eligible=np.ones(6,bool)
    eligible=eligible&(streak<cfg.months)&((streak==0)|good)
    if policy=='strict':eligible &= good
    eligible[4]=False
    return eligible,good,trend
def build_book(k,outlog):
    # Variant-specific virtual inventory reproduces L02c before portfolio guard trading.
    cfg=V.loc[k]
    X=sh.X;book=np.zeros(6);held=np.zeros(6);bill=nav=1.e5
    prevgoal=np.zeros(6);streak=np.zeros(6,int);pending=None;rawdbc=0.
    raw=[];kept=[];cut_ok=[]
    for t in range(lo,marks[-1]+1):
        if t>lo:
            bill*=op[t,6]/X[t-1,6]
            if pending is not None:
                book,bill,_,_=a.st.settle(book,bill,pending,op[t,:6],.001)
                pending=None
            bill*=X[t,6]/op[t,6]
            nav=bill+book@X[t,:6];held=book*X[t,:6]/nav
        if t in calendar:
            i=calendar[t];q=W[i].copy()
            allowed,good,trend=assign(cfg,t,i,streak)
            sell=(held-q).clip(min=0)
            drift=np.minimum(sell,(held-prevgoal).clip(min=0))
            if i:drift*=X[t,:6]>X[marks[i-1],:6]
            active=sell-drift
            rate_d=np.where(good,cfg.passive,.5)
            rate_a=np.where(good,cfg.active,.5)
            request=(rate_d*drift+rate_a*active)*allowed
            # Do not let model inventory authorize a complete exit or new position.
            assert (request<=sell+1e-10).all()
            if cfg.policy!='legacy':assert not (request[q<=TOL]>1e-10).any()
            buys=(q-held).clip(min=0);buys[4]=0
            free=max(0.,1-q.sum())
            add=sh.norm(request)*min(request.sum(),free+buys.sum()) if request.sum()>free+buys.sum() else request.copy()
            fund=sh.norm(buys)*max(0.,add.sum()-free)
            z=approve(t,q+add-fund)
            extra=np.minimum(add,(z-q).clip(min=0))
            assert (extra<=sell+1e-9).all() and add[4]==fund[4]==0.
            prior=streak.copy()
            streak=np.where((z>q+1e-9)&(add>0),streak+1,0)
            if cfg.policy!='legacy':assert not (streak[q<=TOL]>0).any()
            assert np.max(streak)<=cfg.months
            raw.append(z);kept.append(extra)
            cut_ok.append((extra>TOL)&(profit[t]>0)&allowed)
            for j in LEGS:
                outlog.append(dict(key=k,signal=dates0[t],asset=SY[j],ref_active=int(qual[t,j]),age=age[t,j],reference_cost=price_gain[t,j],
                    net_mark=X[t,j]*.999,gain=profit[t,j],mfe=peak_gain[t,j],giveback=dd[t,j],trend=int(trend[j]),qualifies=int(good[j]),
                    permission=int(allowed[j]),prev_approvals=prior[j],approved_streak=streak[j],model_held=held[j],
                    last_approved=prevgoal[j],mandate=q[j],sell=sell[j],drift=drift[j],active=active[j],
                    ask=request[j],allocated=add[j],displaced=fund[j],approved=z[j],extra=extra[j]))
            prevgoal=z;goal=a.st.protected(z,a.guard[t],.5)
            rawdbc=z[4];pending=goal[:6]*nav/X[t,:6]
        elif a.guard[t]!=a.guard[t-1] and rawdbc>0:
            pending=book.copy()
            w4=min(held[4],rawdbc*.5) if a.guard[t] else held[4]+max(0.,min(rawdbc-held[4],.3-held[4],bill/nav))
            pending[4]=nav*w4/X[t,4]
    raw=np.array(raw)
    if k in ('S01','X1'):
        np.testing.assert_allclose(raw,sh.raw['L02c'],atol=1.e-10,rtol=0.)
        raw=sh.raw['L02c'].copy()
    if k=='XN':np.testing.assert_allclose(raw,W,atol=1e-9,rtol=0.)
    return raw,np.array(kept),np.array(cut_ok)
def profile(k,days,series,first):
    # Independent shadow. A cut can apply only once. Two fresh positive ten-day returns restore.
    peak=1.;held=0;confirm=0;trace=[]
    for n,val in enumerate(series):
        t=n+first;peak=max(peak,val);prior=held
        if n>=10:
            hit=val/series[n-5]-1<-.03
            confirm=confirm+1 if not hit and val>series[n-10] else 0
            if hit:held=1
            elif confirm>=2 and held:held=0;confirm=0
        scale=1.-held*.25
        trace.append((t,days[t],1-val/peak,held,confirm,val,scale,int(t in sh.mon or held!=prior)))
    return trace
def target_at(t,k,scale):
    cfg=V.loc[k];j=sh.which[t]
    w,dbc=half_target(k,t,scale)
    x,uncut=shift(t,w,k!='S01')
    before=x.copy()
    loss0=SHOCK@x;pressure=cfg.stress;move=0.;factor=1.
    if pressure in ('both','bond','all') and loss0[0]>cfg.budget:
        move=min(x[1],(loss0[0]-cfg.budget)/.10)
        x[1]-=move;x[2]+=move
        x=sh.clamp(t,x)
    if pressure in ('both','cash','all'):
        loss=SHOCK@x
        cap=max(loss) if pressure=='all' else loss[0]
        if cap>cfg.budget:
            factor=cfg.budget/cap
            x=sh.clamp(t,sh.close6(x[:6]*factor))
            dbc*=factor
        assert np.max((SHOCK@x)[:4 if pressure=='all' else 1]) <= cfg.budget+1e-9
    assert k=='S01' or not a.guard[t] or x[4]==0.
    return x,dbc,dict(**diag[k][j],half_rc=rc(t,w),raw_rc=rc(t,uncut),pre_stock=before[0]+before[5],
        defense_move=move,coefficient=factor,pre_loss=loss0[0],final_loss=(SHOCK@x)[0],worst=max(SHOCK@x),
        vol_pre=np.sqrt(before@sh.cov[t]@before))
def generate(k,outlog,trail):
    cfg=V.loc[k]
    raw,extra,tickets=build_book(k,outlog)
    stop=cfg.stop
    first,second={'early':(.25,.5),'late':(.5,.75)}.get(stop,(1/3,2/3))
    level=np.zeros(6,int);confirm=np.zeros(6,int);watch=np.zeros(6,bool)
    plan={};states=[]
    for t,signal,fal,ac,up,shadow,scale,flag in baseline:
        i=sh.which[t];old=level.copy();hit=False
        if stop!='off':
            if t in calendar:
                # Never carry an old cut through a lapse of holding or extension permission.
                continuous=watch&(extra[i]>TOL)&qual[t]&(W[i]>TOL)
                level=np.where(continuous&(dd[t]>=first),level,0)
                watch=continuous|tickets[i]
                confirm[:]=0
            if watch.any():
                if stop!='monthly':
                    threshold=np.where(level==0,first,second)
                    ok=watch&armed[t]&(level<(1 if stop=='one' else 2))&(dd[t]>=threshold)
                    confirm=np.where(ok,confirm+1,0)
                    if t in calendar:
                        confirm+= (ok&armed[t-1]&(dd[t-1]>=threshold)).astype(int)
                    cut=confirm>=2
                    level[cut]+=1;confirm[cut]=0
                elif t in calendar:
                    # A single transition at most per decision.
                    threshold=np.where(level==0,first,second)
                    level+=(watch&(level<2)&armed[t]&armed[t-1]&(dd[t]>=threshold)&(dd[t-1]>=threshold)).astype(int)
            hit=bool((level>old).any())
            for j in np.flatnonzero(old!=level):
                trail.append(dict(key=k,decision=signal,execution=dates0[t+1],asset=SY[j],monthly=int(t in calendar),
                    before=old[j],after=level[j],giveback=dd[t,j],gain=profit[t,j],mfe=peak_gain[t,j],vol=vol[t,j],
                    eligible=int(watch[j]),nominal=extra[i,j],reduction=extra[i,j]*level[j]*.5 if stop!='clock' else 0.))
        flag=int(flag or hit)
        states.append([k,signal,fal,ac,up,shadow,scale,flag,int(level.max()),int(hit)])
        if not flag:continue
        cut=extra[i]*level*.5 if stop!='clock' else np.zeros(6)
        assert (cut<=extra[i]+1e-12).all()
        def target(q):
            w=sh.clamp(t,a.st.protected(q,a.guard[t],.5))
            h=sh.clamp(t,sh.close6(w[:6]*scale))
            return shift(t,h,k!='S01')[0]
        uncut=target(raw[i]);dbc=raw[i,4]*scale
        # Sell only the approved excess over the unextended, contemporaneous target.
        # A stock limit can bind again as defensive holdings are reduced.
        floor=target(W[i])
        possible=np.minimum((uncut[:6]-floor[:6]).clip(min=0.),extra[i]*scale)
        release=possible*level*.5 if stop!='clock' else np.zeros(6)
        goal=sh.clamp(t,sh.close6(uncut[:6]-release)) if release.sum()>0 else uncut.copy()
        assert np.all(goal[:6]<=uncut[:6]+1.e-10) and goal[6]>=uncut[6]+release.sum()-1e-10
        if k!='S01':assert not (a.guard[t] and goal[4]>1e-12)
        log=dict(nominal_extra=extra[i].sum(),executable=possible.sum(),theoretical_cut=cut.sum(),withdrawn=release.sum(),cash_effect=goal[6]-uncut[6],
            **dict(zip(['approved_'+s for s in SY[:6]],possible)),
            extra_clock=int(hit and t not in calendar and not baseline[t-lo][-1]),
            **dict(zip(['withdraw_'+s for s in SY[:6]],release)))
        plan[t]=(goal,dbc,scale,k,log)
    return plan,states
def historical(out):
    check_files();sh.init(out)
    setup(list(a.days))
    orderlog=[];trail=[]
    tag=read(prev/'evidence/returns.csv.gz')
    frozen=read(prev/'evidence/targets.csv')
    days,start,op,cl,months,_,guard=audit.load_inputs()
    np.testing.assert_array_equal(a.guard,guard)
    assert list(a.dates)==tag.date.tolist() and len(a.dates)==4654
    g=guard[start-1:-1];segs=episode.spans(g)
    assert len(segs)==25 and sum(g)==2208
    summary=[];targets=[];led=[];trades=[];checks=[];data={};regimes=[];spells=[];rr={};states=[];reviews=[]
    _,_,_,_,ids,gain=next(five.markets(sh.X,start-1,len(a.dates)))
    for k,version in versions.items():
        cfg=V.loc[k];full=k!='S01';plan={};rows=[]
        decisions,srows=generate(k,orderlog,trail)
        states.extend(srows)
        for t,(target,dbc,scale,source,log) in decisions.items():
            signal=days[t]
            plan[t]=(target,dbc,scale,k)
            rows.append(dict(key=k,signal=signal,execution=days[t+1],monthly=int(t in sh.mon),guard=int(guard[t]),scale=scale,
                raw_DBC=dbc,**dict(zip(SY,target)),limit=a.limit[sh.which[t]],stock_rc=rc(t,target),**log,
                vol=np.sqrt(target@sh.cov[t]@target)))
        if k in ['S01','X1']:
            ref=frozen[frozen.key==k]
            assert list(ref.signal)==[a.days[t]for t in plan]
            np.testing.assert_allclose(ref[SY].values,[y[0]for y in plan.values()],atol=1e-11,rtol=0)
        panel=pd.DataFrame(rows)
        audit.inspect_targets(panel,[k],days,start,cl,months)
        targets.extend(rows)
        fixed={};mainnav=None
        for mode,rate in costs.items():
            v,tx,_,err,scaled=execute(k,mode,plan,fixed)
            ret=a.changes(v)
            orders=pd.DataFrame(tx,columns='key mode signal execution kind monthly turnover_usd fee'.split()+SY+['req_'+s for s in SY[:6]])
            trades.append(orders)
            tpath=audit.inspect_path(k,mode,orders,panel,days,start,op,cl,guard,mainnav)
            delta=np.max(abs(ret-tpath['net']))
            assert delta<1e-10 and np.max(abs(v[:,0]-tpath['nav']))<1e-5
            lag=int(mode in ('shares','weight'))
            observed=guard[start-1-lag:-1-lag]
            if full:
                assert np.max(np.abs(v[observed,7]))<1e-10,(k,mode)
            base_err=None if k not in ['X1','S01'] else np.max(abs(ret-tag[k+'_'+mode].values))
            if base_err is not None:assert base_err<1.e-10
            checks.append(dict(key=k,mode=mode,check='replay',daily_difference=delta,vs_archive=base_err,balance=err,orders=len(tx),partial=scaled,guard_peak_dbc=v[observed,7].max(),max_actual_stock=(v[:,3]+v[:,8]).max()))
            rr[k+'_'+mode]=ret
            extra=five.underwater(np.r_[1.,v[:,0]/1e5],days[start-1:],k,mode,spells)
            up=a.stocks_ret>0;down=a.stocks_ret<0
            metrics=a.risk(ret,a.win['全期'])
            stats=dict(key=k,version=version,mode=mode,bp=rate,terminal=v[-1,0],**metrics,**extra,turnover=v[:,2].sum()/years(a.dates),fees=v[:,1].sum(),
                **dict(zip(SY,v[:,3:10].mean(0))),stock=v[:,3].mean()+v[:,8].mean(),up_vs_spy=ret[up].sum()/a.stocks_ret[up].sum(),
                down_vs_spy=ret[down].sum()/a.stocks_ret[down].sum(),beta=np.cov(ret,a.stocks_ret)[0,1]/np.var(a.stocks_ret,ddof=1))
            summary.append(stats)
            if mode in ['regular','high']:
                nav=np.r_[1.,np.cumprod(1+ret)]
                stats5=five.wood(nav,ids,gain>0,None)[0]
                ref=sh.ref['WALK_'+mode].values
                stats5.update(key=k,mode=mode,**extra,cagr=metrics['cagr'],es=metrics['daily_es95'],turnover=stats['turnover'],BIL=stats['BIL'],
                    up=ret[ref>0].sum()/ref[ref>0].sum(),down=ret[ref<0].sum()/ref[ref<0].sum())
                reviews.append(stats5)
            if mode=='regular':
                mainnav=v[:,0]
                data[k]=v
                frame=pd.DataFrame(v,columns=['nav','fee','turnover']+SY+['pnl_'+s for s in SY]).assign(key=k,date=a.dates,dbc_guard=g.astype(int))
                led.append(frame)
                for name,idx in {**a.win,**{str(y):a.yr==y for y in np.unique(a.yr)}}.items():
                    regimes.append(dict(key=k,window=name,**a.risk(ret,idx)))
        print(k,*[round(summary[-5][col]*100,5) for col in ('cagr','max_drawdown','daily_es95','DBC','BIL')],flush=True)
        if k==V[V['round']==cfg['round']].index[-1]:
            save(out/'results.csv',summary);save(out/'five.csv',reviews)
            print('CHECKPOINT',int(cfg['round']),flush=True)
    gz(out/'states.csv.gz',pd.DataFrame(states,columns='key decision shadow_dd acute confirmations shadow scale rebalance profit_level trigger'.split()))
    gz(out/'permissions.csv.gz',pd.DataFrame(orderlog));save(out/'stops.csv',trail)
    save(out/'results.csv',summary);save(out/'audit.csv',checks);save(out/'targets.csv',targets)
    save(out/'windows.csv',regimes);save(out/'drawdowns.csv',spells)
    gz(out/'ledger.csv.gz',pd.concat(led,ignore_index=True));gz(out/'orders.csv.gz',pd.concat(trades,ignore_index=True))
    save(out/'nav.csv',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in data.items()}}))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':a.dates,**rr}))
    return rr,led,data,segs
if __name__=='__main__':
    command=argparse.ArgumentParser();command.add_argument('--out',type=Path,default=base/'replay')
    out=command.parse_args().out;out.mkdir(exist_ok=True,parents=True);historical(out)
