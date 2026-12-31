"""DX@1.0.0. Strategy variants are computed from the same observed price history."""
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
def profile(config,days,series,first):
    """Compute slow and acute brakes independently. Do not repeatedly multiply."""
    typ=config.brake
    offset={'early':-.01,'late':.01}.get(typ,0.)
    thresholds=np.array([.06] if typ=='one' else [.06,.08,.10])+offset
    factors=[1.,.75] if typ=='one' else [1.,.9,.75,.5]
    slow=confirm=0;prior=1.;peak=1.;trace=[]
    fast=dict(level=0,shock=0,up=0,clear=0,trough=0.)
    for n,val in enumerate(series):
        t=n+first;peak=max(peak,val);dd=1-val/peak
        acute=sh.risk_step('S01',t,None,None,fast) if config.shock else 0
        if typ not in ('off','static'):
            if slow<len(thresholds) and dd>=thresholds[slow]:
                slow+=1;confirm=0
            elif slow:
                confirm=confirm+1 if dd<=thresholds[slow-1]-.01 else 0
                if confirm==2:slow-=1;confirm=0
        slow_factor=.90 if typ=='static' else factors[slow]
        clock=min(1-.25*acute,slow_factor)
        factor=1-.25*acute if typ=='sham' else clock
        trace.append((t,days[t],dd,acute,slow,clock,factor,int(t in sh.mon or clock!=prior)))
        prior=clock
    return trace
def rank_direction(route,t):
    horizons=[126] if route in ('short','halfyear') else [63,126,252]
    score=np.mean([np.log(sh.X[t]/sh.X[t-h]) for h in horizons],axis=0)
    sd=np.std(a.ret[t-62:t+1],axis=0,ddof=1)
    groups=[[1,2],[3]] if route in ('def','restore','short') else [[0,5],[1,2],[3]]
    winners=[max(group,key=lambda j:score[j])for group in groups]
    selected=sorted([j for j in winners if score[j]>score[6] and sd[j]>0],key=lambda j:-score[j])[:1 if route=='top1' else 2]
    vec=np.zeros(6)
    for j in selected:vec[j]=1/sd[j]
    return sh.norm(vec)
def target_at(t,k,scale):
    cfg=V.loc[k]
    w,dbc=sh.allocation('S01',t,scale,None,0,0)
    parent,pre=shift(t,w,k!='S01')
    route=cfg.route;eq=[0,5]
    C=sh.cov[t];cap=a.limit[sh.which[t]]
    var=lambda q:q@C@q
    actual_release=max(0.,parent[6]-w[6])
    available=max(0.,min(actual_release,parent[6]-dbc)) if scale==1 and a.guard[t] and var(parent)<var(w) else 0.
    def add(q,delta):
        def ok(f):
            trial=sh.close6(q[:6]+delta*f)
            return (trial[6]>=dbc-1e-12 and trial[eq].sum()<=.65+1e-12 and trial[1:3].sum()<=.65+1e-12 and
                   trial[3]<=.3+1e-12 and rc(t,trial)<=cap+2e-10 and var(trial)<=var(w)+1e-14)
        if delta.sum()<1e-12:return q.copy()
        return sh.close6(q[:6]+delta*sh.fit(ok))
    dest=parent.copy();restored=0.;direction=np.zeros(6)
    if available>1e-10 and cfg.dose>0:
        if route in ('plain','pro'):
            direction=parent[:6].copy()
            if route=='plain':direction[eq]=0.
            direction=sh.norm(direction)
        else:direction=rank_direction(route,t)
        dest=add(parent,direction*available*cfg.dose)
        if route in ('restore','plain','short') and parent[6]-dest[6]>1e-10:
            # Tagged stock cash may be reinstated only after a feasible defensive purchase.
            original=dest.copy()
            inc=np.zeros(6);inc[eq]=np.maximum(0,w[eq]-parent[eq])
            dest=add(original,sh.norm(inc)*min(inc.sum(),max(0.,available-parent[6]+original[6])))
            restored=dest[eq].sum()-original[eq].sum()
    used=parent[6]-dest[6]
    assert -1e-9<=used<=available+1e-9
    if used>1e-10:assert var(dest)<=var(w)+1e-12 and dest[6]>=dbc-1e-9 and scale==1.
    assert k=='S01' or not a.guard[t] or dest[4]==0.
    log=dict(release=actual_release,available=available,used=used,restored=restored,
             exposure_cut=w[eq].sum()-parent[eq].sum(),pre_rc=rc(t,pre),variance_limit=var(w),
             var_exit=var(parent),var_final=var(dest),**dict(zip(['extra_'+s for s in SY[:6]],dest[:6]-parent[:6])))
    return dest,dbc,log
def historical(out):
    check_files();sh.init(out)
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
        for t,signal,dd,ac,sl,clock,scale,flag in profile(cfg,days,sh.series[:-1],start-1):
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
    gz(out/'states.csv.gz',pd.DataFrame(states,columns='key decision shadow_dd acute slow clock scale rebalance'.split()))
    save(out/'results.csv',summary);save(out/'audit.csv',checks);save(out/'targets.csv',targets)
    save(out/'windows.csv',regimes);save(out/'drawdowns.csv',spells)
    gz(out/'ledger.csv.gz',pd.concat(led,ignore_index=True));gz(out/'orders.csv.gz',pd.concat(trades,ignore_index=True))
    save(out/'nav.csv',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in data.items()}}))
    gz(out/'returns.csv.gz',pd.DataFrame({'date':a.dates,**rr}))
    return rr,led,data,segs
if __name__=='__main__':
    command=argparse.ArgumentParser();command.add_argument('--out',type=Path,default=base/'replay')
    out=command.parse_args().out;out.mkdir(exist_ok=True,parents=True);historical(out)

