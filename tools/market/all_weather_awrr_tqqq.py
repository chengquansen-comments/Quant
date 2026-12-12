"""AW-RR-TQQQ isolated historical replay. QQQ controls and TQQQ runs never own both."""
from dataclasses import replace
from pathlib import Path
import json,gzip,hashlib
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_mixgrid as h
from tools.market.all_weather_awrr_mixgrid import dr,save,verified,metrics,years,js,sha

O=h.OUT.parent/'tqqq-retune'
H=O.parent/'history-2012'
V=pd.read_csv(O/'versions.csv').set_index('key')
FIX=V.index[V.role.eq('fixed')].tolist()
K=(75,100,125,150)
SC=[(10,'regular'),(20,'regular'),(10,dr.MODES[1]),(10,dr.MODES[2])]
DEFAULT='TQ-B40-K100'
TQ='TQ-WF'
QQ='QQ-WF-MATCH'
QA='QQ-WF-ACTUAL'
def sym(use):return ['SPY','TLT','IEF','GLD','DBC','TQQQ' if use else 'QQQ','BIL']
def data():
    global m,tm,ts,days,guard,book,trail,ratio,tcov,rf,starts
    proto=json.loads((O/'protocol.json').read_text())
    assert sha(O/'plan.md')==proto['plan'] and sha(O/'versions.csv')==proto['versions']
    h.init_data()
    receipt=json.loads((O/'receipt.json').read_text())
    raw=gzip.decompress((O/'TQQQ.json.gz').read_bytes())
    assert hashlib.sha256(raw).hexdigest()==receipt['sha256']
    z=json.loads(raw)['chart']['result'][0]
    assert z['meta']['symbol']=='TQQQ' and z['meta']['currency']=='USD'
    def stamp(v):return pd.to_datetime(v,unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
    dates=stamp(z['timestamp'])
    q=pd.DataFrame(z['indicators']['quote'][0],index=dates)
    q['adj']=z['indicators']['adjclose'][0]['adjclose']
    assert dates.tolist()==[d for d in h.m.dates if d>='2010-02-11']
    assert len(q)==4226 and np.isfinite(q.values).all() and q.min().min()>0
    q['total_open']=q.open*q.adj/q.close
    q['total_return']=q.adj.pct_change()
    q['gap']=q.total_open/q.adj.shift()-1
    q['distribution']=0.
    q['split']=1.
    for typ,events in z['events'].items():
        for v in events.values():
            dt=stamp(v['date'])
            assert dt in q.index and typ in ('dividends','splits')
            if typ=='splits':q.at[dt,'split']=v['numerator']/v['denominator']
            else:q.at[dt,'distribution']+=v['amount']
    q['factor_error']=(q.total_return-(q.close/(q.close.shift()-q.distribution)-1)).abs()
    splits=q.split!=1
    assert splits.sum()==8 and q.distribution.gt(0).sum()==22
    assert q.factor_error.max()<1e-6 and q.loc[splits,'gap'].abs().max()<.20
    q['qqq']=pd.Series(h.m.returns[:,5],index=h.m.dates)
    q['daily_residual']=q.total_return-3*q.qqq
    q.index.name='date'
    save(O/'market.csv.gz',q.reset_index())
    save(O/'actions.csv',q[splits|q.distribution.gt(0)].reset_index())
    start=h.m.dates.index('2012-01-03')
    m=replace(h.m,start=start)
    ts=[t for t in h.ts if t>=start-1]
    days=pd.Series(m.dates[start:])
    rf=m.cash_returns[start:]
    guard=h.g
    assert len(days)==3749 and len(ts)==179 and m.dates[ts[0]]=='2011-12-30'
    starts=[t+1-start for t in ts]
    oq,cq,rt=m.opens.copy(),m.closes.copy(),m.returns.copy()
    aligned=q.reindex(m.dates)
    oq[:,5]=aligned.total_open
    cq[:,5]=aligned.adj
    rt[:,5]=aligned.total_return
    assert np.isfinite(rt[start-252:start,5]).all()
    tm=replace(m,opens=oq,closes=cq,returns=rt,log_index=np.log(cq),symbols=tuple(sym(True)[:6]))
    ratio={t:m.returns[t-62:t+1,5].std(ddof=1)/rt[t-62:t+1,5].std(ddof=1) for t in ts}
    tcov={t:dr.pipe_a.estimate(np.c_[rt,m.cash_returns],t)*252 for t in ts}
    for t in ts:
        # Recreate the already completed prefix only.
        r=cq[t-63:t+1,5]
        u=m.closes[t-63:t+1,5]
        assert abs((u[1:]/u[:-1]-1).std()/(r[1:]/r[:-1]-1).std()-ratio[t])<1e-10
        np.testing.assert_allclose(tcov[t],dr.pipe_a.estimate(np.c_[rt[:t+1],m.cash_returns[:t+1]],t)*252,atol=1e-12,rtol=0)
    book={b:{t:v*h.frac[t] for t,v in h.allocation(b).items() if t in ratio} for b in (35,40,45,50,60)}
    trail=pd.read_csv(verified('paths/A0-targets.csv'),float_precision='round_trip').set_index('date')
    js(O/'input_checks.json',dict(plan=proto['plan'],preregistration='7a00ca42c6f3b2b9300df6f4c8bf6fc2b4dab0e6',receipt=receipt,market=sha(O/'market.csv.gz'),
         first=dates[0],last=dates[-1],sessions=len(q),warmup=int(sum(dates<'2012')),start=days.iloc[0],end=days.iloc[-1],
         splits=int(splits.sum()),distributions=int(q.distribution.gt(0).sum()),max_split_gap=q.loc[splits,'gap'].abs().max(),
         max_adjustment_error=q.factor_error.max(),min_volume=int(q.volume.min()),missing=0,
         max_qqq3_gap=q.daily_residual.abs().max(),largest_date=q.daily_residual.abs().idxmax(),
         monthly_count=len(ts),ratio_min=min(ratio.values()),ratio_max=max(ratio.values()),ratio_mean=np.mean(list(ratio.values())),
         baseline_targets=sha(verified('fixed-scale/paths/S95-RB40-targets.csv')),prefix_checks=len(ts)))

def risk(t,w,lever):
    after=w.copy()
    if guard[t]:after[4]*=.5
    y=h.full(after)
    c=tcov[t] if lever else h.cov[t]
    e=y*(c@y)
    rc=e[dr.EQ].sum()/e[:-1].sum()
    bad=[]
    if (np.bincount(dr.GROUPS,weights=w)>dr.ROUTE_CAPS+1e-9).any():bad.append('capital')
    if rc>h.limit[t]+2e-9:bad.append('Euler')
    return y,rc,np.sqrt(e.sum()),'+'.join(bad)

def route(key,t):
    lev=key.startswith('TQ-')
    chain=[]
    b,k=40,0
    if key in FIX:
        b=int(V.at[key,'budget']);k=int(round(V.at[key,'k']*100))
        chain=[(b,c,'ratio') for c in reversed(K) if c<=k]
        chain+=[(n,75,'ratio') for n in range(b-5,34,-5)]+[(40,0,'B-bill'),(0,0,'cash')]
    elif key=='TQ-THIRD':chain=[(40,0,'third')]
    else:
        if key.startswith('QQ-B'):b=int(key[-2:])
        if key=='ROOM':b=60
        chain=[(b,0,key)]
        if key=='ROOM':chain.append((40,0,'B'))
    attempts=[]
    for j,(nb,nk,kind) in enumerate(chain):
        w=book[nb or 40][t].copy()
        q=w[5]
        if kind=='A0':
            r=trail.loc[m.dates[t]]
            w=np.array([r.Equity,r.TLT,r.IEF,r.GLD,r.DBC*(2 if guard[t] else 1),0.])
            q=0.
        elif kind=='SPY':w=np.eye(6)[0];q=0.
        elif kind=='ROOM':w[0]=0.;w[5]=2*q
        elif kind=='cash':w*=0
        elif kind=='B-bill':w[5]=0.
        elif kind=='third':w[5]=q/3
        elif kind=='ratio':w[5]=q*min(2/3,ratio[t]*nk/100)
        if lev:assert 0<=w[5]<=q*(2/3)+1e-12
        y,rc,vol,bad=risk(t,w,lev)
        attempts.append(dict(key=key,date=m.dates[t],trial=j,kind=kind,b=nb,k=nk/100,stock_rc=rc,limit=h.limit[t],reason=bad))
        if not bad or len(chain)==1:break
    if len(chain)>1:assert not bad
    assert y.min()>-1e-10 and np.isfinite(y).all()
    return w,dict(key=key,chosen=key,date=m.dates[t],execution=m.dates[t+1],budget=b,k=k/100,actual_b=nb,actual_k=nk/100,
        kind=kind,steps=j,initial_breach=attempts[0]['reason'],breach=bad,ratio=ratio[t],q_before=q,pre_guard_DBC=w[4],
        rc=rc,limit=h.limit[t],sigma=vol,exposure=y[0]+(3 if lev else 1)*y[5],QQQ=0. if lev else y[5],
        TQQQ=y[5] if lev else 0.,SPY=y[0],TLT=y[1],IEF=y[2],GLD=y[3],DBC=y[4],BIL=y[-1]),attempts

def stat(r,mask):
    return metrics.risk_metrics(r[mask],rf[mask],years(days[mask]))

def select(R):
    picks={}
    records=[]
    for year in range(2012,2027):
        chosen=DEFAULT
        reason='initial'
        if year>=2017:
            use=days.str[:4].astype(int).between(year-5,year-1).values
            assert days[use].iloc[-1]==m.dates[next(t for t in ts if m.dates[t+1].startswith(str(year)))]
            winners=[]
            for key in FIX:
                row=dict(year=year,start=days[use].iloc[0],end=days[use].iloc[-1],key=key)
                ok=True
                for cost in (10,20):
                    v=stat(R[key,cost,'regular'],use)
                    cap=stat(R['A0',cost,'regular'],use)['daily_es95']*1.05
                    ok=ok and v['max_drawdown']<=.157748 and v['daily_es95']<=cap
                    row.update({f'{field}{cost}':v[field] for field in ('cagr','max_drawdown','daily_es95')})
                    row['limit'+str(cost)]=cap
                score=min(row['cagr10'],row['cagr20'])
                records.append(dict(**row,eligible=ok,score=score))
                if ok:winners.append((-score,V.at[key,'k'],V.at[key,'budget'],key))
            if winners:chosen=min(winners)[-1];reason='qualified'
            else:reason='no_eligible'
        picks[year]=dict(year=year,chosen=chosen,why=reason,eligible=len(winners) if year>=2017 else 0)
    save(O/'training.csv',pd.DataFrame(records))
    save(O/'selection.csv',pd.DataFrame(picks.values()))
    return picks

def run():
    data()
    books,configs,R={}, {}, {}
    anchors=[];checks=[];targets=[];trials=[]
    for key in [k for k in V.index if k not in (TQ,QQ,QA)]+[TQ,QQ,QA]:
        lev=key.startswith('TQ-')
        model=tm if lev else m
        if key==TQ:picks=select(R)
        books[key],configs[key]={},{}
        for t in ts[:1] if key=='SPY' else ts:
            if key in [TQ,QQ,QA]:
                pick=picks[int(m.dates[t+1][:4])]['chosen']
                sig=configs[pick][t]
                if key==TQ:
                    w=books[pick][t].copy()
                    rec=dict(sig,key=key,chosen=pick)
                else:
                    b=sig['budget'] if key==QQ else sig['actual_b']
                    w,rec,_=route('QQ-B'+str(b or 40),t)
                    if key==QA and sig['kind'] in ('B-bill','cash'):
                        w=books[pick][t].copy()
                        rec=dict(sig,actual_k=0,QQQ=0.,TQQQ=0.)
                    rec.update(key=key,chosen=pick)
            else:
                w,rec,attempts=route(key,t)
                trials.extend(attempts)
            targets.append(rec)
            books[key][t]=w
            configs[key][t]=rec
        frames=[];fills=[]
        for fee,mode in SC:
            f,o,p,err=dr.x1.replay(model,key,books[key],guard,fee,mode,None if mode=='regular' else frozen)
            if fee==10 and mode=='regular':frozen=p
            if lev:
                for df in (f,o):df.rename(columns={col:col[:-3]+'TQQQ' for col in df if col.endswith('_QQQ')},inplace=True)
                f['w_QQQ']=f['pnl_QQQ']=0.
            else:f['w_TQQQ']=f['pnl_TQQQ']=0.
            assert err<1e-7 and f.cash.min()>=0
            assert abs(o.notional.sum()*fee/10000.-f.cost.sum())<1e-7
            f['stock']=f.w_SPY+f.w_QQQ+f.w_TQQQ
            f['exposure']=f.stock+2*f.w_TQQQ
            f['pnl_stock']=f.pnl_SPY+f.pnl_QQQ+f.pnl_TQQQ
            f['drift']=f.exposure-f.date.map({row['execution']:row['exposure'] for row in configs[key].values()}).ffill()
            f['drawdown']=1-f.nav/f.nav.cummax().clip(lower=1e5)
            R[key,fee,mode]=metrics.returns(f)
            if key in ('A0','B','SPY'):
                ref=pd.read_csv(H/'daily'/(key+'.csv.gz'),float_precision='round_trip')
                ref=ref[(ref.bps==fee)&(ref['mode']==mode)]
                assert f.date.tolist()==ref.date.tolist()
                diff=abs(f.nav.values-ref.nav.values).max()
                assert diff<1e-6,(key,mode,diff)
                anchors.append(dict(key=key,fee=fee,mode=mode,max_nav_diff=diff))
            if key=='ROOM':
                old=pd.read_csv(O.parent/'equity-switch/months/ROOM.csv').set_index('date')
                ix=['SPY','QQQ','TLT','IEF','GLD','DBC','BIL']
                q=pd.DataFrame(configs[key].values()).set_index('date')
                err_room=abs(q[ix].values-old.loc[q.index,ix].values).max()
                assert err_room<1e-10
                anchors.append(dict(key=key,fee=fee,mode=mode,max_target_diff=err_room))
            checks.append(dict(key=key,fee=fee,mode=mode,min_cash=f.cash.min(),max_error=err,orders=len(o),
                       fee_error=abs(o.fee.sum()-f.cost.sum()),zero_qqq=bool((f.w_QQQ==0).all())))
            frames.append(f.assign(fee=fee,mode=mode))
            fills.append(o.assign(bps=fee,mode=mode))
        save(O/f'daily/{key}.csv.gz',pd.concat(frames,ignore_index=True))
        save(O/f'orders/{key}.csv.gz',pd.concat(fills,ignore_index=True))
        print(key,flush=True)
    save(O/'checks.csv',pd.DataFrame(checks))
    save(O/'anchors.csv',pd.DataFrame(anchors))
    save(O/'targets.csv',pd.DataFrame(targets))
    save(O/'attempts.csv',pd.DataFrame(trials))

if __name__=='__main__':run()
