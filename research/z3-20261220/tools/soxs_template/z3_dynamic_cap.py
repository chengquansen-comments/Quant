"""Delayed portfolio stress caps on the frozen crypto-only Z3.02 signal."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z3_trend_leverage as prior
from .backtest_catalog import catalog_lock, read_json

z,x,gate,engine,BASE=prior.z,prior.x,prior.gate,prior.engine,prior.BASE
RUN=prior.RUN.with_name('z3-dynamic-cap_20261219')
FIX='z2-scale-105@0.1.0'
TREND='Z3.02-crypto-30@0.1.0'
CASES={f'z3-cap-t{depth}-s{shift:+d}@0.1.0':(depth,shift) for depth in (0,10,20,30) for shift in (-5,0,5)}
MAIN='z3-cap-t30-s+0@0.1.0'
LEVELS=[1.10,1.05,1.,.90,.75]
CUTS=np.array([.20,.30,.40,.60])


def load(book,cost):
    data=z.pool.features(book)
    exposure,scores=z.features(book,data)
    signed=data[3]*np.repeat(book['shares'],4,axis=1)[:,:,None]
    return data,exposure,scores,signed,x.Z1.FEES[cost]


def simulate(book,inputs,depth,shift=0,lag=1,fixed=None,off=None):
    data,exp,scores,signed,fee=inputs
    dates=data[0]
    tilt=z.plan(exp,scores,2,depth/100,lag)
    tilt[:,4:]=0
    if off is not None:
        tilt[off]=0
    anchor,nominal,internal=z.drift.replay(book,data,tilt,fee)
    weights=np.einsum('ij,ijk->ik',1+tilt,signed)
    shock=np.array(prior.SHOCKS['joint'])
    risk=-weights@shock+.1*(abs(weights*(1+shock))).sum(axis=1)
    if fixed is not None:
        multiple=np.full(len(dates),fixed,dtype=float)
    else:
        multiple=np.ones(len(dates))
        for i in range(lag,len(dates)):
            j=i-lag
            goal=LEVELS[np.searchsorted(CUTS+shift/100,risk[j],side='right')]
            if goal<.9 and (not j or risk[j-1]<CUTS[-1]+shift/100):
                goal=.9
            multiple[i]=multiple[i-1]+min(.05,max(-.1,goal-multiple[i-1]))
    if off is not None:
        multiple[off]=1.
    nav,turn=prior.scale(anchor,nominal,fee,multiple)
    return nav,weights*multiple[:,None],multiple,turn+internal*multiple[1:],risk


def metrics(dates,sim,base,fee):
    nav,w,m,turn,risk=sim
    gross=abs(w).sum(axis=1)
    elapsed=np.diff(np.array(dates,dtype='datetime64[D]')).astype(int)/365.25
    borrow=np.cumsum(elapsed*np.maximum(m[:-1]-1,0))
    finance={str(n):z.stats(dates,nav*np.exp(-np.r_[0.,borrow]*n/100),base) for n in (5,10)}
    return dict(full=z.stats(dates,nav,base),average=float(gross.mean()),peak=float(gross.max()),
        avg_multiple=float(m.mean()),above=int(sum(m>1+1e-9)),below=int(sum(m<1-1e-9)),
        turnover=float(turn.sum()),fee_rate_sum=float(turn.sum()*fee),financing=finance,
        native=engine.nav_stats(nav[-95:],dates[-95:]),stress=prior.stress(nav,w,dates))


def study(book,cost,archived):
    inputs=load(book,cost)
    dates=book['dates']
    fee=x.Z1.FEES[cost]
    base=np.array(book['base'])
    sims={BASE:simulate(book,inputs,0,fixed=1),FIX:simulate(book,inputs,0,fixed=1.05),
          TREND:simulate(book,inputs,30,fixed=1),'trend105':simulate(book,inputs,30,fixed=1.05)}
    for k in (BASE,FIX,TREND):
        np.testing.assert_allclose(sims[k][0],archived[k]['nav'],rtol=1e-10)
    control_gross=abs(sims[BASE][1]).sum(axis=1).mean()
    stats={k:metrics(dates,v,base,fee) for k,v in sims.items()}
    ledger={}
    panel=[]
    for key,(depth,shift) in CASES.items():
        sim=simulate(book,inputs,depth,shift)
        nav,w,m,turn,risk=sim
        a=stats[key]=metrics(dates,sim,base,fee)
        match=a['average']/control_gross
        matched=simulate(book,inputs,0,fixed=match)
        same=simulate(book,inputs,depth,fixed=1.)
        trend_match=a['average']/abs(same[1]).sum(axis=1).mean()
        constant=simulate(book,inputs,depth,fixed=trend_match)
        for label,path in [('matched',matched),('trend_matched',constant)]:
            a[label]=metrics(dates,path,base,fee)
            assert abs(a[label]['average']-a['average'])<1e-10
        a['delay']=metrics(dates,simulate(book,inputs,depth,shift,lag=2),base,fee)
        a['windows']={f'{n}-{side}':gate.windows(dates[60:],nav[60:],base[60:],n,side=='tail')
                      for n in (126,252) for side in ('head','tail')}
        delta=np.diff(np.log(nav/base))
        groups={dates[i]:float(delta[i:i+126].sum()) for i in range(0,len(delta),126)}
        a['concentration']=gate.concentration(groups)
        a['blocks']=groups
        a['omit']={}
        for i in range(0,len(delta),126):
            path=simulate(book,inputs,depth,shift,off=slice(i,i+126))[0]
            a['omit'][dates[i]]=engine.nav_stats(path,dates)['calmar']
        active=np.flatnonzero(m<1-1e-9)
        a['crises']={}
        for segment in np.split(active,np.where(np.diff(active)>6)[0]+1):
            if not len(segment):
                continue
            i,j=int(segment[0]),int(segment[-1])+1
            a['crises'][dates[i]]=float(delta[i-1:min(j,len(delta))].sum())
        a['crisis_concentration']=gate.concentration(a['crises'])
        panel.append(np.diff(nav)/nav[:-1])
        ledger[key]=dict(nav=nav.tolist(),multiple=m.tolist(),unscaled_risk=risk.tolist(),gross=abs(w).sum(axis=1).tolist())
        if key==MAIN:
            sims[key]=sim
            sims['matched']=matched
            sims['trend_matched']=constant
    return stats,ledger,np.column_stack(panel)[60:],sims,inputs


def run():
    source=z.pool.source.RUN
    hashes={p.name:z.pool.shared.old.verified(p) for p in (source,prior.RUN)}
    books=read_json(source/'ledger.json')
    archived=read_json(prior.RUN/'ledger.json')['paths']
    protocol=dict(strategy_id='z3-dynamic-cap',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        controls=[FIX,TREND,'trend105','matched','trend_matched'],capital=x.Z1.SEED,costs=x.Z1.FEES,
        windows=['2021-10-06','2026-07-29','2026-12-10'],parameters=dict(primary=MAIN,levels=LEVELS,cuts=CUTS.tolist(),
            support='主成本20/30/40/60点以上各802/495/225/54天，72/69/62/10段。80点以上6天仅2025年。',
            shocks=prior.SHOCKS,maintenance=.1,blocks=[5,20,60,126],samples=10000,seed=20261219),
        execution='纽约共同日收盘按未放大七腿计算联合冲击损失加冲击后总名义10%。次共同收盘变更，最多降0.10升0.05，连续两次极端才准低于0.90。趋势原20日公式，仅加密。基础净收益及增量换手复利，超额融资5%及10%另测。',
        scoring='双成本较低Calmar，轴向邻档。分组126收益块逐段撤销，低于1倍危机间隔五空日内合并。60日预热后504收益训练，每126重选。按全窗平均总名义分别匹配固定Z2与固定趋势底仓。重采样仅重排实现收益。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(inputs=hashes,scripts={p.name:x.Z1.digest(p) for p in (Path(__file__),Path(prior.__file__),Path(z.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results,history,daily,bootstrap,features={},{},{},{},{}
        for c,b in books.items():
            dates=b['dates']
            results[c],history[c],daily[c],sims,features[c]=study(b,c,archived[c])
            bootstrap[c]=prior.bootstrap({k:v[0] for k,v in sims.items() if k!=BASE},sims[BASE][0])
            print(c,'verified',flush=True)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,b in books.items():
            data,exp,scores,signed,fee=features[c]
            tilt=np.zeros_like(exp)
            m=np.ones(len(dates))
            for i,k in picks.items():
                region=slice(i+1,i+127)
                tilt[region,:4]=z.plan(exp,scores,2,CASES[k][0]/100)[region,:4]
                shift=CASES[k][1]
                for j in range(i+1,min(i+127,len(dates))):
                    risk=history[c][k]['unscaled_risk']
                    goal=LEVELS[np.searchsorted(CUTS+shift/100,risk[j-1],side='right')]
                    if goal<.9 and risk[j-2]<CUTS[-1]+shift/100:
                        goal=.9
                    m[j]=m[j-1]+min(.05,max(-.1,goal-m[j-1]))
            nav,gross,_=z.drift.replay(b,data,tilt,fee)
            selected=prior.scale(nav,gross,fee,m)[0]
            walk[c]={k:engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),('base',b['base']),('fixed',archived[c][FIX]['nav'])]}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(depth,shift)) in enumerate(CASES.items()):
            near=[o for o,(a,b) in CASES.items() if abs(depth-a)/10+abs(shift-b)/5==1]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                all(t[k]['full']['calmar']>max(t[k][q]['full']['calmar'] for q in ('matched','trend_matched')) for t in results.values()),
                all(t[k]['delay']['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=near)
        lines=['# Z3 加密趋势与动态杠杆 v0.1.0','','2021-10-06 至 2026-12-10。联合与严重冲击为假设场景，按收盘库存估值。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|平均名义|最差日|联合冲击|严重冲击|严重缓冲不足日|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,FIX,TREND,'trend105',MAIN,'matched','trend_matched',*[v for v in CASES if v!=MAIN]):
            for c,t in results.items():
                a=t[MAIN][k] if k in ('matched','trend_matched') else t[k]
                m,s=a['full'],a['stress']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['average']:.2%}|{s['1']['loss']:.2%}|{s['joint']['worst']:.2%}|{s['severe']['worst']:.2%}|{s['severe']['breaches']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=audit,pbo=pbo,walk=walk,picks=picks,bootstrap=bootstrap))


if __name__=='__main__':
    run()
