"""Inner crypto allocation diagnostics under the frozen Z2 daily authorization."""
from pathlib import Path
from math import fsum
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from tools.market.all_weather_v30.core import erc
from . import z2_bottom_entry_through_latest as src, z2_robustness as gate
from .backtest_catalog import catalog_lock, read_json

x=src.x
RUN=src.RUN.with_name('z2-inner-erc_20261219')
SYMS=('ETHUSDT','SOLUSDT','HYPEUSDT')
CASES={f'z2-inner-{kind}-{n}@0.1.0':(kind,n) for kind in ('erc','down','shrink','signal') for n in (45,60,90)}
FIRST='2025-09-05'


def allocation_inputs(model,values,prices):
    groups,env,_,_,_,original,bars,_=values
    h=model.common.own_weights(model.model.prior.with_floor(env,model.model.CANDIDATE_PARAMS),bars)[SYMS[0]][0]
    selected=jm8_v11.verify_selection()
    eth=model.SignalLibrary(env,bars,selected['parameters'],h).make(SYMS[0],selected['variants'][jm8_v11.CASE])
    signals={}
    for cfg,c,_,_ in groups:
        signals[c]={d:np.array([eth.get(d,cfg['parent'][d][SYMS[0]]),cfg['parent'][d][SYMS[1]],h[d]],float)
                    for d in original[c] if d>x.SEAM}
    days=sorted(set.intersection(*(set(prices[s]) for s in SYMS)))
    returns=np.diff(np.log([[prices[s][d][0] for s in SYMS] for d in days]),axis=0)
    return signals,days,returns


def allocate(parent,raw,signal,days,returns,scores,model,kind,n,lag):
    post=parent[1].copy()
    lower,upper=dict.fromkeys(SYMS,.25),dict.fromkeys(SYMS,.38)
    cov=None
    changed={}
    for i,d in enumerate(days):
        if i>=n+lag and (d.endswith('-01') or cov is None):
            panel=returns[i-lag-n:i-lag]
            cov=np.cov(panel.T)
            if kind=='down':
                neg=np.minimum(panel,0)
                cov=neg.T@neg/n
            if kind=='shrink':
                cov=.5*cov+.5*np.diag(np.diag(cov))
            weights=erc(cov,[1/3]*3)
            coeff=model.bounds.bounded(dict(zip(SYMS,weights)),lower,upper)
        if d<=x.SEAM or d not in post or d not in raw:
            continue
        old=post[d]
        total=fsum(old[s] for s in SYMS)
        if total<=1e-12 or cov is None:
            continue
        sig=signal[d]
        if kind=='signal':
            active=sig>0
            w=np.zeros(3)
            w[active]=erc(cov[np.ix_(active,active)],sig[active]/sig[active].sum())
        else:
            w=sig*np.array([coeff[s] for s in SYMS])
            w/=w.sum()
        if w[2]>1/3:
            w[:2]*=(2/3)/w[:2].sum()
            w[2]=1/3
        original=2*fsum(raw[d][s] for s in SYMS)
        proposed={s:float(v*original) for s,v in zip(SYMS,w)}
        adjusted=x.pressure.probe.peak.study.assign(proposed,{s:v*total/original for s,v in proposed.items()},scores,d,1.)
        assert abs(sum(adjusted.values())-total)<1e-10 and all(adjusted[s]<1e-10 or sig[j]>0 for j,s in enumerate(SYMS))
        post[d]=old|adjusted
        if max(abs(old[s]-adjusted[s]) for s in SYMS)>1e-10:
            changed[d]=adjusted
    return (parent[0],post),changed


def run():
    r=read_json(src.RUN/'results.json')
    evidence={'protocol.json':r['protocol_sha256'],**r['artifacts_sha256']}
    x.Z1.verify_hashes({src.RUN/k:v for k,v in evidence.items()})
    snap=read_json(x.b.RUN/'ledger.json')
    anchors=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive=read_json(src.RUN/'ledger.json')
    ext=read_json(src.RUN/'v7_extension.json')['books']
    days=x.r.days_between(x.r.FIRST,src.LAST)
    clocks=x.PH.F.schedule(min(snap['clocks']),src.LAST)
    dates=days,clocks,snap['portfolio_start']
    protocol=dict(strategy_id='z2-inner-erc',strategy_version='0.1.0',baseline=x.BASE,variants=CASES,
        capital=x.Z1.SEED,costs=read_json(src.RUN/'protocol.json')['costs'],windows=[dates[-1],FIRST,'2026-07-29',src.LAST],
        parameters=dict(bounds=[.25,.38],hype_cap=1/3,shrink=.5,signal='positive relative signals as budgets, no coefficient bounds',
            down='uncentered lower partial second moments',lookback=[45,60,90]),
        execution='UTC20完成日线，月初更新协方差。保留原日线成交时钟、BTC、保护后三腿总名义、临时和周保护日历、V7。HYPE上限作用于原优先减仓前。额外延迟一日的协方差信息仅作敏感性。外层复利调拨重算。',
        scoring='HYPE接管后双成本较低组合Calmar，45和90日为60日邻档，按月归因。原生短窗另列。完整历史同前缀。已见历史。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(hashes=evidence,code=x.Z1.digest(Path(__file__)),inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p)
            for p in (Path(src.__file__),Path(gate.__file__),Path(erc.__code__.co_filename),x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json')}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        cache={}
        def capture(model,hype):
            values=src.crypto_inputs(model,hype)
            cache.update(model=model,values=values)
            return values
        ctx,plans,prices,_=src.rebind(src.targets_and_prices,crypto_inputs=capture)(read_json(src.RUN/'hype_extension.json'))
        signals,labels,returns=allocation_inputs(cache['model'],cache['values'],prices)
        scores=x.pressure.probe.peak.study.readings({s:{d:v[0] for d,v in series.items()} for s,series in prices.items()})[15,False]
        basket,checks,levels=src.setup_week(prices,days)
        results,ledger,daily={},{},{}
        for cost in x.Z1.FEES:
            parent=plans[cost][x.PARENT]
            native=src.replay(ctx[cost],parent,x.BASE)
            raw=anchors[cost]|{'crypto_hour':native['hourly']}
            pair=src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sorted(clocks),clocks,ext[cost],prices,raw['v7_existing'])
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
            def evaluate(book):
                return x.evaluate(book,{'semi':pair['semi']},dates,cash,week,cost,raw)
            base=evaluate(native)
            assert all(x.b.matches(base[k],archive[cost][x.BASE][k]) for k in ('crypto','portfolio'))
            def variant(kind,n,lag):
                plan,adjusted=allocate(parent,cache['values'][5][cost],signals[cost],labels,returns,scores,cache['model'],kind,n,lag)
                return evaluate(src.replay(ctx[cost],plan,key)),adjusted
            results[cost],ledger[cost]={},{}
            panel=[]
            for key in (x.BASE,*CASES):
                if key==x.BASE:
                    a,changes=base,{}
                else:
                    kind,n=CASES[key]
                    a,changes=variant(kind,n,0)
                info={}
                for leg,annual in [('crypto',365.),('portfolio',252.)]:
                    info[leg]={label:x.scoring.metric(a[leg],base[leg],annual,start,src.LAST)
                      for label,start in [('full',dates[-1]),('active',FIRST),('native','2026-07-29')]}
                rows=[v for v in a['portfolio'] if v['date']>=FIRST]
                ds=[v['date'] for v in rows]
                nav=np.array([v['equity'] for v in rows])
                if key==x.BASE:
                    ref=nav
                    ref_gross=info['portfolio']['active']['average_gross']
                else:
                    panel.append(np.diff(nav)/nav[:-1])
                    if n==60:
                        slow,_=variant(kind,n,1)
                        info['stale_cov']=x.scoring.metric(slow['portfolio'],base['portfolio'],252.,FIRST,src.LAST)
                ratio=info['portfolio']['active']['average_gross']/ref_gross
                flat=ref[0]*np.r_[1.,np.cumprod(1+ratio*np.diff(ref)/ref[:-1])]
                increments=np.diff(np.log(nav/ref))
                monthly={m:float(sum(v for d,v in zip(ds[1:],increments) if d.startswith(m))) for m in sorted({d[:7] for d in ds[1:]})}
                info.update(changed_days=len(changes),fills=a['contract_trades']['four'],transfers=a['outer'],
                    matched=gate.engine.nav_stats(flat,ds),concentration=gate.concentration(monthly),months=monthly,
                    windows={f'{w}-{end}':gate.windows(ds,nav,ref,w,end=='tail') for w in (126,252) for end in ('head','tail')})
                results[cost][key]=info
                ledger[cost][key]=dict(changes=changes,portfolio=rows,crypto=[v for v in a['crypto'] if v['date']>=FIRST])
                print(cost,key,info['portfolio']['active']['relative'],flush=True)
            daily[cost]=np.column_stack(panel)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        audit={}
        def improves(k):
            return all(t[k]['portfolio']['active']['calmar']>t[x.BASE]['portfolio']['active']['calmar'] for t in results.values())
        for i,(k,(kind,n)) in enumerate(CASES.items()):
            neighbors=[improves(o) for o,(method,length) in CASES.items() if method==kind and length!=n]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[k]['portfolio']['active']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                None,improves(k),original_limits=all(t[k]['portfolio']['active']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z2 三币风险平价 v0.1.0','',f'{FIRST} 至 {src.LAST}。三币按月重估，四腿合约累计成交名义按各自复利路径计。','',
            '|版本|成本|加密收益|加密回撤|组合收益|组合回撤|组合Calmar|相对组合终值|四腿成交笔数|四腿名义|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in (x.BASE,*CASES):
            for cost,t in results.items():
                a=t[key]
                c,m,f=a['crypto']['active'],a['portfolio']['active'],a['fills']
                lines.append(f"|{key}|{cost}|{c['total']:.2%}|{c['drawdown']:.2%}|{m['total']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{m['relative']:+.2%}|{f['trades']}|{f['notional']:.0f}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit))


if __name__=='__main__':
    run()
