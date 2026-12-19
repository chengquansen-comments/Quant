"""Separate Z3.02 sleeve effects from constant Z2 leverage."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_competition as z
from .backtest_catalog import catalog_lock,read_json

x,gate,engine,BASE=z.x,z.gate,z.engine,z.BASE
RUN=z.RUN.with_name('z3-trend-leverage_20261219')
CASES={(f'Z3.02-{depth}@0.1.0' if side=='both' else f'Z3.02-{side}-{depth}@0.1.0'):(side,depth/100)
       for side in ('crypto','v7','both') for depth in (10,20,30)}
CASES.update({f'z2-scale-{factor}@0.1.0':('scale',factor/100) for factor in (102,105,110,115)})
SHOCKS={'crypto':[-.30]*4+[0.,0.,0.], 'semi':[0.]*4+[.30,-.30,-.10],
        'joint':[-.30]*4+[.30,-.30,-.10], 'severe':[-.40]*4+[.45,-.45,-.15]}


def scale(base,gross,fee,multiple):
    # Start with a fixed allocation, then rebalance the synthetic sleeve after each return.
    gain=base[1:]/base[:-1]
    m=np.broadcast_to(multiple,base.shape)
    growth=1+m[:-1]*(gain-1)
    net=growth.copy()
    for _ in range(6):
        turnover=abs(m[1:]*net-m[:-1]*gain)*gross[1:]
        net=growth-fee*turnover
    assert net.min()>0
    return base[0]*np.r_[1.,net.cumprod()],turnover


def stress(nav,weights,dates):
    result={}
    for key,shock in SHOCKS.items():
        loss=-weights@np.array(shock)
        gross=abs(weights*(1+np.array(shock))).sum(axis=1)
        buffer=1-loss-.10*gross
        result[key]=dict(worst=float(loss.max()),date=dates[loss.argmax()],min_buffer=float(buffer.min()),
            buffer_day=dates[buffer.argmin()],breaches=int(sum(buffer<=0)))
    for n in (1,5,20):
        ret=nav[n:]/nav[:-n]-1
        j=int(ret.argmin())
        result[str(n)]=dict(loss=float(-ret[j]),start=dates[j],end=dates[j+n])
    return result


def bootstrap(paths,base):
    output={}
    matrix=np.column_stack([np.diff(np.log(v)) for v in [base,*paths.values()]])
    for n in (5,20,60,126):
        rng=np.random.default_rng(20261219+n)
        paths_dd=[]
        for _ in range(40):
            ix=(rng.integers(0,len(matrix)-n+1,(250,(len(matrix)+n-1)//n))[:,:,None]+np.arange(n)).reshape(250,-1)[:,:len(matrix)]
            levels=matrix[ix].cumsum(axis=1)
            peaks=np.maximum(0,np.maximum.accumulate(levels,axis=1))
            paths_dd.append(-np.expm1((levels-peaks).min(axis=1)))
        dist=np.concatenate(paths_dd)
        output[n]={k:dict(p95=float(np.percentile(dist[:,i],95)),over40=float(np.mean(dist[:,i]>.40)))
                   for i,k in enumerate([BASE,*paths])}
    return output


def run():
    source=z.pool.source.RUN
    hashes={p.name:z.pool.shared.old.verified(p) for p in (source,z.RUN)}
    books=read_json(source/'ledger.json')
    old=read_json(z.RUN/'ledger.json')
    protocol=dict(strategy_id='z3-trend-leverage',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
        parameters=dict(shocks=SHOCKS,order=z.pool.source.ASSETS,margin=.10,financing=[.05,.10],
            bootstrap=dict(n=10000,length=[5,20,60,126],seed=20261219),
            support='加密891日、V7 1301日有仓。连续系数沿用原Z3.02，额外倍数由用户指定。'),
        execution='原Z2保护及调拨。趋势按已完成纽约共同收盘确认，下一收盘执行，另晚一天。恒定倍数从建账即用，净收益等比例放大并扣除增量名义调节费。另以超额权益收年化融资。按前收七合约净名义施加瞬间价格冲击。',
        scoring='双成本较小Calmar，分族及合并PBO。趋势邻域同侧另两档，放大最近两档。预热60日后首尾对齐。非重叠126收益块按段取消，504训练后每126重选。分块抽取已实现净收益，不重跑底层信号。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False),
        data_visibility=dict(inputs=hashes,scripts={p.name:x.Z1.digest(p) for p in (Path(__file__),Path(z.__file__),Path(z.drift.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        tables,history,daily,simulations,walk={},{},{},{},{}
        for c,book in books.items():
            data=z.pool.features(book)
            dates=data[0]
            elapsed=np.diff(np.array(dates,dtype='datetime64[D]')).astype(int)/365.25
            base=np.asarray(book['base'])
            fee=x.Z1.FEES[c]
            exp,scores=z.features(book,data)
            signed=data[3]*np.repeat(book['shares'],4,axis=1)[:,:,None]
            original=signed.sum(axis=1)
            gross=abs(original).sum(axis=1)
            ref=z.pool.shared.prepare(z.read_json(z.pool.shared.SOURCE/'ledger.json')[c],c)[1]
            np.testing.assert_allclose(base,ref['nav'],rtol=1e-11)
            np.testing.assert_allclose(gross,ref['gross'],atol=1e-8)
            tables[c],history[c],policies,series={},{},{},[]
            for name,(side,value) in {BASE:('scale',1.),**CASES}.items():
                def evaluate(lag=1,omit=None):
                    if side=='scale':
                        m=np.full(len(base),value)
                        if lag==2:
                            m[0]=1.
                        if omit is not None:
                            m[omit]=1.
                        nav,turn=scale(base,gross,fee,m)
                        return nav,original*m[:,None],turn,None
                    tilt=z.plan(exp,scores,2,value,lag)
                    if side=='crypto':
                        tilt[:,4:]=0
                    if side=='v7':
                        tilt[:,:4]=0
                    if omit is not None:
                        tilt[omit]=0.
                    nav,_,turn=z.drift.replay(book,data,tilt,fee)
                    return nav,np.einsum('ij,ijk->ik',1+tilt,signed),turn,tilt
                nav,weights,turn,tilt=evaluate()
                if name==BASE:
                    np.testing.assert_allclose(nav,base,rtol=1e-11)
                elif side=='both':
                    np.testing.assert_allclose(nav,old['paths'][c][name]['nav'],rtol=1e-11)
                if name!=BASE:
                    series.append(np.diff(nav)/nav[:-1])
                if tilt is not None:
                    policies[name]=tilt
                nominal=abs(weights).sum(axis=1)
                ratio=nominal.mean()/gross.mean()
                matched=scale(base,gross,fee,ratio)[0]
                if side=='scale':
                    np.testing.assert_allclose(nav,matched,rtol=1e-11)
                events,removed={},{}
                diff=np.diff(np.log(nav/base))
                for i in range(0,len(diff),126):
                    events[dates[i]]=float(diff[i:i+126].sum())
                    other=evaluate(omit=slice(i,i+126))[0]
                    removed[dates[i]]=engine.nav_stats(other,dates)['calmar']
                annual={}
                for rate in (.05,.10):
                    premium=max(0.,value-1) if side=='scale' else 0.
                    financed=nav*np.exp(-rate*premium*np.r_[0.,elapsed.cumsum()])
                    annual[str(rate)]=z.stats(dates,financed,base)
                row=dict(full=z.stats(dates,nav,base),stress=stress(nav,weights,dates),financing=annual,
                    matched=z.stats(dates,matched,base),delay=z.stats(dates,evaluate(2)[0],base),
                    average=float(nominal.mean()),peak=float(nominal.max()),turnover=float(turn.sum()),cost=float(fee*turn.sum()),
                    events=events,concentration=gate.concentration(events),omit=removed,
                    native=engine.nav_stats(nav[-95:],dates[-95:]),windows={f'{n}-{a}':gate.windows(dates[60:],nav[60:],base[60:],n,a=='tail')
                        for n in (126,252) for a in ('head','tail')})
                if tilt is not None:
                    row['residual']=z.stats(dates,z.drift.replay(book,data,tilt,fee,True)[0],base)
                tables[c][name]=row
                history[c][name]=dict(nav=nav.tolist(),gross=nominal.tolist())
            daily[c]=np.column_stack(series)[60:]
            selected={k:np.array(v['nav']) for k,v in history[c].items() if k!=BASE}
            simulations[c]=bootstrap(selected,base)
            print(c,'paired simulation verified',flush=True)
        families={'trend':[k for k,(a,_) in CASES.items() if a!='scale'],'scale':[k for k,(a,_) in CASES.items() if a=='scale'],'all':list(CASES)}
        pbo={}
        for family,names in families.items():
            indices=[list(CASES).index(k) for k in names]
            pbo[family]={str(n):gate.audit.pbo({c:v[:,indices] for c,v in daily.items()},n,names) for n in (6,8)}
            if family=='all':
                continue
            picks={}
            for i in range(564,len(dates)-1,126):
                def score(k):
                    return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in history.values())
                picks[i]=max(names,key=score)
            walk[family]=dict(picks=picks)
            for c,book in books.items():
                data=z.pool.features(book)
                base=np.array(book['base'])
                exp,scores=z.features(book,data)
                m=np.ones(len(base))
                tilt=np.zeros_like(exp)
                for i,k in picks.items():
                    side,value=CASES[k]
                    period=slice(i+1,i+127)
                    if side=='scale':
                        m[period]=value
                    else:
                        columns={'crypto':slice(0,4),'v7':slice(4,8),'both':slice(None)}[side]
                        tilt[period,columns]=z.plan(exp,scores,2,value)[period,columns]
                if family=='scale':
                    path=scale(base,np.array(history[c][BASE]['gross']),x.Z1.FEES[c],m)[0]
                else:
                    path=z.drift.replay(book,data,tilt,x.Z1.FEES[c])[0]
                walk[family][c]={k:engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',path),('base',base)]}
        def better(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in tables.values())
        audit={}
        for i,(k,(side,value)) in enumerate(CASES.items()):
            near=sorted([a for a,(s,d) in CASES.items() if side==s and k!=a],key=lambda a:abs(CASES[a][1]-value))[:2]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in tables.items()},dsr,pbo['all']['8']['pbo'],[better(a) for a in near],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar']+1e-10 for t in tables.values()) if side!='scale' else None,
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in tables.values()) if side!='scale' else None,better(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in tables.values()))
            audit[k].update(neighbors=near,dsr=dsr)
        lines=['# Z3.02 分仓与 Z2 恒定放大 v0.1.0','','2021-10-06 至 2026-12-10。历史含代理。联合冲击与重采样为条件模拟。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|夏普|最差日|最差5日|最差5%均损|联合冲击最差|60日块回撤P95|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,*CASES):
            for c,t in tables.items():
                a=t[k]
                m,s=a['full'],a['stress']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{m['sharpe']:.3f}|{s['1']['loss']:.2%}|{s['5']['loss']:.2%}|{m['cvar95']:.2%}|{s['joint']['worst']:.2%}|{simulations[c][60][k]['p95']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=tables,audit=audit,pbo=pbo,walk=walk,bootstrap=simulations))


if __name__=='__main__':
    run()
