"""GC@1.0.0. Strategy variants are computed from the same observed price history."""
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

LIMIT=np.array([.65,.65,.3,.3])
SHOCK=.01*np.array([[15,20,10,10,-5,15,0],[20,-5,-2.5,10,15,20,0],[10,15,7.5,-5,-15,10,0],[15,10,5,10,10,15,0]])
# Ex-ante risk of a single, jointly held equity block. No duplicated stock budget.
def constant(cfg,j,t):
    q=cfg.qshare
    mapping=np.eye(7)[:5].copy()
    mapping[0,[0,5]]=1-q,q
    c=mapping@sh.cov[t]@mapping.T
    # Score the two stocks as one buy-and-hold basket over each lookback.
    sig=[]
    for h in ([126] if cfg.rule=='single' else [63,126,252]):
        ratio=sh.X[t]/sh.X[t-h]
        sig.append(np.log((mapping@ratio)/ratio[6]))
    score=np.mean(sig,axis=0)
    b=np.r_[cfg.stock,(1-cfg.stock)*np.array([.20,.30,.35,.15])]
    tilt=1.+cfg.trend*np.sign(score)
    if cfg.rule in ['risk','def','single']:
        z=sh.norm(b*tilt)
        equity=cfg.stock if cfg.rule=='def' else min(.60,z[0])
        b=np.r_[equity,(1-equity)*sh.norm(z[1:])]
    rb=a.st.risk_budget(c,b)
    resid=abs(rb*(c@rb)/(rb@c@rb)-b).max()
    assert resid<1e-8
    capital=a.st.cap(rb.copy(),LIMIT)
    if cfg.rule=='money':
        capital=a.st.cap(sh.norm(capital*tilt),LIMIT)
    part=.95*(capital@mapping)
    return part[:6],b,resid
def init_months(extra=None):
    global months,basis,diag,first_raw
    months=list(a.marks)
    if extra is not None:months.append(extra)
    first_raw=[]
    for i,t in enumerate(months):
        g=a.target('FIRST',i,t,sh.X[t-252:t+1],a.ret[t-209:t+1])
        v=g[:6].copy();v[4]=g[7];first_raw.append(v)
    basis={};diag={}
def prepare(k):
    if k in basis:return
    cfg=V.loc[k];rows=[];log=[]
    for j,t in enumerate(months):
        if cfg.parent in ('first','simple'):w=first_raw[j]
        elif cfg.parent=='walk':w=sh.raw['WALK'][j]
        else:w=sh.raw['L02c'][j]
        b=np.full(5,np.nan);er=0.
        if cfg.mix>0:
            core,b,er=constant(cfg,j,t)
            w=core if cfg.mix==1 else (1-cfg.mix)*w+cfg.mix*core
        rows.append(w.copy())
        log.append(dict(zip(['rb_equity','rb_TLT','rb_IEF','rb_GLD','rb_DBC','erc_error'],[*b,er])))
    basis[k]=np.array(rows);diag[k]=log
def half_target(k,t,scale):
    i=sh.which[t];raw=basis[k][i]
    protected=sh.clamp(t,a.st.protected(raw.copy(),a.guard[t],.5))
    return sh.clamp(t,sh.close6(protected[:6]*scale)),raw[4]*scale
def shadow_path(k,extension=None):
    if V.at[k,'parent'] not in ('simple','pure'):return sh.series
    # Independent pre-shock path, half-exit commodity rule as in the source shadow.
    q=[]
    for t in months:
        w,d=half_target(k,t,1.)
        q.append(np.r_[w,d])
    v=a.replay(np.array(q[:len(a.marks)]),'regular',{})[0]
    ans=list(np.r_[1.,v[:,0]/1e5])
    if extension is not None:
        opens,closes=extension
        nav=v[-1,0];x=sh.X[months[-1]];units=nav*v[-1,3:9]/x[:6];bill=nav*v[-1,9]
        bill*=opens[0,6]/x[6]
        units,bill,_,_=a.st.settle(units,bill,nav*q[-1][:6]/x[:6],opens[0,:6],.001)
        for day in closes[:-1]:
            ans.append((units@day[:6]+bill*day[6]/opens[0,6])/1e5)
    return np.asarray(ans)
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
def historical(out):
    check_files();sh.init(out)
    init_months()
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
        prepare(k)
        path=shadow_path(k)
        assert len(path)==len(a.dates)+1
        for t,signal,dd,ac,sl,clock,scale,flag in profile(k,days,path[:-1],start-1):
            states.append([k,signal,dd,ac,sl,clock,scale,flag])
            if not flag:continue
            target,dbc,log=target_at(t,k,scale)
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
    gz(out/'states.csv.gz',pd.DataFrame(states,columns='key decision shadow_dd acute confirmations shadow scale rebalance'.split()))
    save(out/'results.csv',summary);save(out/'audit.csv',checks);save(out/'targets.csv',targets)
    save(out/'windows.csv',regimes);save(out/'drawdowns.csv',spells)
    gz(out/'ledger.csv.gz',pd.concat(led,ignore_index=True));gz(out/'orders.csv.gz',pd.concat(trades,ignore_index=True))
    save(out/'nav.csv',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in data.items()}}))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':a.dates,**rr}))
    return rr,led,data,segs
if __name__=='__main__':
    command=argparse.ArgumentParser();command.add_argument('--out',type=Path,default=base/'replay')
    out=command.parse_args().out;out.mkdir(exist_ok=True,parents=True);historical(out)

