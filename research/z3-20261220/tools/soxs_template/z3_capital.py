"""Z3.38-42: cross-sleeve budgets above the frozen Z3.20 execution overlay."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z2_three_comparison as prev
from .z2_three_comparison import c,s,x,p,g,gate,z,inp,read_json,catalog_lock,BASE

RUN=inp.ROOT/'z3-capital-verified_20261219'
OLD=c.OLD
CASES={f'Z3.{m}-b{d}@0.1.0':(m,d/100) for m in range(38,43) for d in (20,40,60)}
NAMES=(BASE,OLD,*CASES)
SCREENS={'cagr_delta':.20,'max_dd_increase':.01,'dd_drop':.05,'calmar_multiple':1.20}


def hurdle(a,b):
    return dict(growth=a['cagr']-b['cagr']>=.20 and a['drawdown']<=b['drawdown']+.01,
                defense=a['drawdown']<=b['drawdown']-.05 and a['cagr']>=b['cagr'],
                efficiency=a['calmar']>=1.20*b['calmar'])


def features(b,raw):
    prices=np.asarray(raw['marks'])[:,:,0]
    r=np.diff(np.log(prices),axis=0)
    start=len(prices)-len(b['dates'])
    assert start>=252 and raw['sessions'][start:]==b['dates']
    np.testing.assert_allclose(np.expm1(r[start:]),b['returns'],atol=1e-11)
    out=[]
    for i,share in enumerate(np.array(b['shares'])):
        past=r[start+i-252:start+i]
        recent=past[-63:]
        def trend(a):
            return np.tanh(a.sum(axis=0)/np.maximum(np.linalg.norm(a,axis=0),1e-12))
        strength=.5*(trend(recent)+trend(past[-126:]))
        # Transfer capital between the two sides without increasing their total.
        pair=(strength[0]-strength[1])/2
        transfer=np.array([pair,-pair])*min(share)/share
        def downside(a):
            return np.sqrt(np.mean(np.minimum(a,0)**2,axis=0))
        long=downside(past)
        short=downside(past[-21:])
        safety=(long-short)/np.maximum(long+short,1e-12)
        inv=1/np.maximum(downside(recent),1e-8)
        risk_weights=inv/inv.sum()
        parity=(risk_weights-share)/share
        parity/=max(1.,max(abs(parity)))
        # Shared risk budget using predicted portfolio downside, not independent forecasts.
        vol=lambda a:np.linalg.norm(np.minimum(a@share,0))/np.sqrt(len(a))
        target=vol(past)
        observed=vol(past[-21:])
        pooled=np.repeat(np.clip(target/max(observed,1e-9)-1,-1.,1.),2)
        out.append([transfer,strength,np.clip(2*safety,-1,1),parity,pooled])
    return np.array(out)


def policy(scores,key,lag=1,switch=None,off=None):
    state=np.zeros(2)
    factors=np.ones((len(scores),2))
    for i,row in enumerate(scores):
        if switch and i in switch:key=switch[i]
        if key is None:continue
        m,d=CASES[key]
        target=d*row[m-38]
        state+=np.clip(target-state,-.05,.05)
        factors[i]+=state
    if off:factors[off[0]:off[1]]=1
    now=np.vstack((np.ones((lag,2)),factors[:-lag]))
    return now,factors


def replay(args,key,lag=1,off=None,switch=None):
    b,contexts,scores,ratio=args
    data,trend,current,goal,fee=contexts[lag]
    now,future=policy(scores,key,lag,switch,off)
    tilt=(1+trend)*np.repeat(now,4,axis=1)-1
    ctx=data,tilt,current*np.repeat(now,[4,3],axis=1),goal*np.repeat(future,[4,3],axis=1),fee
    ref=p.replay(b,ctx,c.TABLE,c.SEED,c.STD,lag)
    result=c.prev.runpath(ref[:2],ratio,fee,(20,.85))
    return ref,result,now


def events(dates,books):
    # Defer 63-return cuts until both cost paths in both references have recovered from deep drawdowns.
    deep=np.zeros(len(dates),bool)
    for b in books.values():
        for k in (BASE,OLD):
            nav=np.array(b[k]['normal'])
            dd=1-nav/np.maximum.accumulate(nav)
            for seg in np.split(np.flatnonzero(dd>1e-10),np.where(np.diff(np.flatnonzero(dd>1e-10))>1)[0]+1):
                if len(seg) and max(dd[seg])>=.1:deep[seg]=True
    bounds=[0]
    for i in range(1,len(dates)-1):
        if i-bounds[-1]>=63 and not deep[i] and len(dates)-1-i>=32:bounds.append(i)
    return list(zip(bounds,bounds[1:]+[len(dates)-1]))


def run():
    files=[prev.RUN,s.RUN,s.shared.SOURCE,c.RUN,p.RUN]
    evidence={f.name:z.pool.shared.old.verified(f) for f in files}
    parent=read_json(c.prev.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in parent['data_visibility']['files'].items()})
    baseline=read_json(prev.RUN/'ledger.json')
    dates=baseline['dates']
    spans=events(dates,baseline['paths'])
    protocol=dict(strategy_id='z3-capital',strategy_version='0.1.0',baseline=BASE,controls=[OLD],variants=CASES,
        windows=[dates[0],'2025-09-05','2026-07-29',dates[-1]],capital=x.Z1.SEED,costs=x.Z1.FEES,
        parameters=dict(screens=SCREENS,events=spans,shocks=parent['parameters']['shocks'],step=.05,
        support='126日两仓累计收益越过零的主成本上穿18/28次，压力16/24次。无硬信号分界，系数20/40/60%为宽幅风险偏好，按日最多5点。中心40。',
        rules='38两仓相对趋势转配，39按各仓63及126日标准化复利趋势独立调整，40按21对252下行风险调整，41用63日下行倒波动重新分配，42按组合21对252日下行风险统一调整。沿用17与20的逐腿及换仓保险，不修改原资本账本。'),
        execution='历史252预热。纽约共同收盘后确定风险乘数，下一共同收盘实施。联合延迟趋势与保险及新增预算一日。另测全部目标晚一日、半退和持续未退。复利及换手按原日级影子账本。',
        scoring='双成本较低Calmar排序。对正式及20分别验同一条大增量标准，基本不变定义回撤最多增1个百分点。两端126/252窗口。63日分段且推迟切分至基准10%回撤恢复。对两个基准的最大贡献段交叉撤销。20与Z2分别等名义，504训练每126重选。同族20点邻档。非正权益为情景失败，立即停止该路径。全搜索历史与前瞻不足。',
        robustness=gate.ID,data_visibility=dict(hashes=evidence,scripts={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(p.__file__),Path(g.__file__),Path(c.prev.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ratio=np.array(read_json(inp.PANEL)['ratio'])
        raw=read_json(s.shared.SOURCE/'ledger.json')
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        results,ledger,daily,inputs={},{},{},{}
        for cost,b in read_json(s.RUN/'ledger.json').items():
            fee=x.Z1.FEES[cost]
            ctx={i:g.reconstruct(b,cost,old[cost],ext[cost],i) for i in (1,2)}
            args=inputs[cost]=(b,ctx,features(b,raw[cost]),ratio)
            t=results[cost]={}
            l=ledger[cost]={}
            matrix=[]
            for k in NAMES:
                if k==BASE:
                    pos=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))
                    ref=(np.array(b['base']),pos)
                    sim=c.prev.runpath(ref,ratio,fee,(0,1.))
                    now=np.ones((len(dates),2))
                else:
                    ref,sim,now=replay(args,None if k==OLD else k)
                nav,w,peak,_,release,_=sim
                gross=abs(w).sum(axis=1)
                if k in (OLD,BASE):
                    np.testing.assert_allclose(nav,baseline['paths'][cost][k]['normal'],rtol=1e-10)
                a=t[k]=dict(full=z.stats(dates,nav,np.array(b['base'])),gross=float(gross.mean()),
                  peak=c.prev.shock(peak,dates),blocked=int(sum(release<1)),native=p.engine.nav_stats(nav[-95:],dates[-95:]),
                  periods={d:p.engine.nav_stats(nav[i:j],dates[i:j]) for d,i,j in [('early',0,dates.index('2025-09-05')+1),('late',dates.index('2025-09-05'),len(dates))]})
                l[k]=dict(nav=nav.tolist(),gross=gross.tolist(),multipliers=now.tolist())
                # Daily signed contract turnover proxy for comparable reporting.
                trade=abs(w[1:]-w[:-1]*ratio*(nav[:-1]/nav[1:])[:,None]).sum(axis=1)
                a.update(turnover=float(trade.sum()),fee_proxy=float(trade.sum()*fee))
                for tag,done,late in [('late_order',1.,True),('half',.5,False),('stuck',0.,False)]:
                    try:
                        v=c.prev.runpath(ref[:2],ratio,fee,(0,1.) if k==BASE else (20,.85),done,late=late)
                    except AssertionError as err:
                        frame=err.__traceback__.tb_next.tb_frame.f_locals
                        if frame.get('before',1)>0:raise
                        a[tag]=dict(failed='nonpositive equity',date=dates[frame['i']],growth=float(frame['before']))
                        continue
                    a[tag]=dict(full=z.stats(dates,v[0],nav),risk=c.prev.shock(v[2],dates))
                if k==BASE:continue
                lag=replay(args,None if k==OLD else k,lag=2)[1]
                a['delay']=z.stats(dates,lag[0],np.array(b['base']))
                a['delay_peak']=c.prev.shock(lag[2],dates)
                if k==OLD:continue
                matrix.append(np.diff(nav)/nav[:-1])
                for ctrl in (BASE,OLD):
                    compare=a[ctrl]={}
                    anchor=np.asarray(l[ctrl]['nav'])
                    xgross=np.array(l[ctrl]['gross'])
                    m=gross.mean()/xgross.mean()
                    match=g.p.dyn.prior.scale(anchor,xgross,fee,m)[0]
                    compare.update(relative=float(nav[-1]/anchor[-1]-1),scale=float(m),matched=z.stats(dates,match,anchor),
                        windows={f'{n}-{side}':gate.windows(dates,nav,anchor,n,side=='tail') for n in (126,252) for side in ('head','tail')})
                    delta=np.diff(np.log(nav/anchor))
                    values={dates[i]:float(delta[i:j].sum()) for i,j in spans}
                    compare.update(events=values,concentration=gate.concentration(values),screen=hurdle(a['full'],t[ctrl]['full']))
                print(cost,k,round(a['full']['cagr']*100,2),round(a['full']['drawdown']*100,2),flush=True)
            daily[cost]=np.column_stack(matrix)
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,l in ledger.items():
            selected=replay(inputs[cost],None,switch=picks)[1][0]
            walk[cost]={k:p.engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',selected),*((k,l[k]['nav']) for k in NAMES)]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        audit={}
        for ix,(k,(m,d)) in enumerate(CASES.items()):
            dsr={cost:gate.dsr(v,ix,len(CASES)) for cost,v in daily.items()}
            near=[o for o,(n,u) in CASES.items() if m==n and abs(abs(d-u)-.2)<1e-9]
            best={v[k][ctrl]['concentration']['best'] for v in results.values() for ctrl in (BASE,OLD)}-{None}
            for cost,t in results.items():
                a=t[k]
                a['omit']={}
                for i,j in spans:
                    if dates[i] not in best:continue
                    alt=replay(inputs[cost],k,off=(max(0,i-1),j-1))[1][0]
                    a['omit'][dates[i]]=p.engine.nav_stats(alt,dates)
            audit[k]=dict(neighbors=near,dsr=dsr)
            for ctrl in (BASE,OLD):
                def improves(o):return all(t[o]['full']['calmar']>t[ctrl]['full']['calmar'] for t in results.values())
                passed=[n for n in ('growth','defense','efficiency') if all(t[k][ctrl]['screen'][n] for t in results.values())]
                decision=gate.decide({cost:t[k][ctrl]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                    all(t[k]['full']['calmar']>t[k][ctrl]['matched']['calmar'] for t in results.values()),
                    all(t[k]['delay']['calmar']>t[ctrl].get('delay',t[ctrl]['full'])['calmar'] for t in results.values()),improves(k),
                    independent_events={cost:t[k][ctrl]['events'] for cost,t in results.items()},
                    omissions={cost:{d:a['calmar']>t[ctrl]['full']['calmar'] for d,a in t[k]['omit'].items()} for cost,t in results.items()},
                    walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=bool(passed))
                audit[k][ctrl]=dict(decision,large=passed)
        lines=['# Z3.38 至 Z3.42 双仓风险预算 v0.1.0','','|版本|成本|年化|最大回撤|Calmar|Sharpe|平均名义|相对20终值|等名义20年化|重叠110%触线日|',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for cost,t in results.items():
                a=t[k];b=a['full']
                match=f"{a[OLD]['matched']['cagr']:.2%}" if k in CASES else '—'
                lines.append(f"|{k}|{cost}|{b['cagr']:.2%}|{b['drawdown']:.2%}|{b['calmar']:.3f}|{b['sharpe']:.3f}|{a['gross']:.2%}|{b['ending']/t[OLD]['full']['ending']-1:+.2%}|{match}|{a['peak']['severe110']['days']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id='z3-capital',strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()

