"""Three-sleeve risk budgets on frozen paired Z2 and G1.09 paths."""
from pathlib import Path
from itertools import product
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from tools.market.all_weather_v30.core import erc
from . import z2_capital_restarts as old
from .backtest_catalog import catalog_lock,read_json

x,gate,engine,BASE=old.x,old.gate,old.engine,old.BASE
SOURCE=old.ramp.parent.RUN
G1=x.Z1.REPO/'data/local/market_research/g1/20261129T220648_933483Z'
RUN=SOURCE.with_name('z2-g109-risk-parity_20261219')
CASES={f'z2-g109-{b}-{n}-{band}@0.1.0':(b,n,band) for b,n,band in product(('equal','10','20'),(180,210,252),(15,20,25))}
MAIN='z2-g109-equal-252-25@0.1.0'


def prepare(book,cost):
    end=book['sessions'].index('2026-11-25')+1
    start=book['sessions'].index(book['dates'][0])
    days=book['sessions'][:end]
    gold={a['date']:a for a in read_json(G1/f'full_{cost}_G1.09.json')['ledger']}
    marks=np.array(book['marks'])[:end]
    prices=np.column_stack((marks[:,:,0],[gold[d]['nav'] for d in days]))
    gross=np.column_stack((marks[:,:,1],[1-gold[d]['cash']/gold[d]['nav'] for d in days]))
    assert start>=253 and gross.min()>=-1e-10
    ret=prices[1:]/prices[:-1]-1
    checks=[i for i,v in enumerate(engine.clocks(days)) if i>start and '2month' in v]
    targets={}
    for i in [start-1,*checks]:
        targets[i]={}
        for n in (180,210,252):
            cov=np.cov(ret[i-n:i].T)
            for b in ('equal','10','20'):
                share=1/3 if b=='equal' else int(b)/100
                budget=np.array([(1-share)/2,(1-share)/2,share])
                w=erc(cov,budget)
                np.testing.assert_allclose(w*(cov@w)/(w@cov@w),budget,atol=1e-8)
                targets[i][b,n]=w
    ref=engine.outer(days,prices[:,:2],gross[:,:2],x.Z1.RULE,start=start,fee_rate=x.Z1.FEES[cost],
        seed=x.Z1.SEED,vol=old.ramp.parent.prev.targets(prices[:,:2])['vol252'],detail=True)
    np.testing.assert_allclose(ref['nav'],book['base'][:end-start],rtol=1e-11)
    return days[start:],ret[start:],gross[start:],{i-start:v for i,v in targets.items()},ref


def simulate(data,cost,name,lag=1,omit=None,choices=None):
    dates,ret,gross,targets,_=data
    fee=x.Z1.FEES[cost]
    capital=x.Z1.SEED*targets[-1][CASES[name][:2]]
    legs=[capital]
    pending=None
    trades=[]
    for i,change in enumerate(ret,1):
        capital=capital*(1+change)
        if pending and pending[0]==i:
            _,signal,goal=pending
            before=capital.sum()
            net=before
            for _ in range(12):
                volume=abs(net*goal-capital)@gross[i]
                net=before-fee*volume
            assert net>0 and abs(before-net-fee*(abs(net*goal-capital)@gross[i]))<before*1e-12
            capital=net*goal
            trades.append((dates[i],signal,float(volume/before),float(fee*volume)))
            pending=None
        legs.append(capital)
        if choices and i in choices:
            name=choices[i]
        if i in targets and dates[i]!=omit:
            b,n,band=CASES[name]
            goal=targets[i][b,n]
            if max(abs(capital/capital.sum()-goal))>band/100+1e-12:
                pending=i+lag,dates[i],goal
    legs=np.asarray(legs)
    nav=legs.sum(axis=1)
    weights=legs/nav[:,None]
    return dict(nav=nav,gross=(weights*gross).sum(axis=1),trades=trades,weights=weights)


def run():
    hashes=old.verified(SOURCE)
    g=read_json(G1/'results.json')
    x.Z1.verify_hashes({G1/k:v for k,v in g['artifact_sha256'].items()})
    books=read_json(SOURCE/'ledger.json')
    protocol=dict(strategy_id='z2-g109-risk-parity',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-11-25'],
        parameters=dict(primary=MAIN,budget='G1.09 equal / 10% / 20%, remaining split equally',bounds='unconstrained positive ERC',
            support='正式两仓31次历史检查，主压成本各5次超过25点。继承阈值，15和20点仅作敏感性。'),
        execution='冻结三仓净值，前一共同收盘预热。奇数月首个纽约共同收盘按简单收益协方差计算风险预算，任一仓偏差严格超带后下一共同收盘按扣费权益归位，另测延迟。原子仓净值包含内部成本，初始本金分账无额外建仓费用。',
        scoring='主方案等风险252日25点。双成本较低Calmar排序，轴向相邻，按126收益块归因。504训练后每126收益锁定新参数，按原账本连跑。主方案逐次撤销。等平均名义恒定缩放及原两仓同权重换现金对照。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(z2=hashes,g1=g['artifact_sha256'],code=x.Z1.digest(Path(__file__)),solver=x.Z1.digest(Path(erc.__code__.co_filename))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results,history,daily,inputs={},{},{},{}
        for c,book in books.items():
            inputs[c]=prepare(book,c)
            dates,ret,gross,targets,ref=inputs[c]
            base=ref['nav']
            results[c]={}
            history[c]=dict(dates=dates,base=base.tolist(),paths={})
            panel=[]
            for k in (BASE,*CASES):
                s=ref if k==BASE else simulate(inputs[c],c,k)
                v=s['nav']
                factor=s['gross'].mean()/ref['gross'].mean()
                flat=base[0]*np.r_[1.,np.cumprod(1+factor*(base[1:]/base[:-1]-1))]
                delta=np.diff(np.log(v/base))
                events={dates[i]:float(delta[i:i+126].sum()) for i in range(0,len(delta),126)}
                native=dates.index('2026-07-29')
                row=dict(full=old.ramp.summarize(s,dates,base),native=engine.nav_stats(v[native:],dates[native:]),
                    matched=engine.nav_stats(flat,dates),concentration=gate.concentration(events),trades=s['trades'],
                    windows={f'{n}-{a}':gate.windows(dates,v,base,n,a=='tail') for n in (126,252) for a in ('head','tail')})
                if k!=BASE:
                    panel.append(np.diff(v)/v[:-1])
                    row['delay']=engine.stats(simulate(inputs[c],c,k,lag=2),dates)
                    row['mean_weights']=s['weights'].mean(axis=0).tolist()
                    row['initial']=s['weights'][0].tolist()
                    history[c]['paths'][k]=dict(nav=v.tolist(),weights=s['weights'].tolist())
                if k==MAIN:
                    row['omissions']={d:engine.stats(simulate(inputs[c],c,k,omit=d),dates) for _,d,_,_ in s['trades']}
                    cash=base[0]*np.r_[1.,np.cumprod(1+(ret[:,:2]*s['weights'][:-1,:2]).sum(axis=1))]
                    row['same_two_sleeves_cash_before_outer_fees']=engine.nav_stats(cash,dates)
                results[c][k]=row
            daily[c]=np.column_stack(panel)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(h['paths'][k]['nav'][:i+1],dates[:i+1])['calmar'] for h in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,data in inputs.items():
            path=simulate(data,c,MAIN,choices=picks)['nav']
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',path),('base',data[-1]['nav'])]}
        def beats(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(b,n,h)) in enumerate(CASES.items()):
            order=['10','20','equal']
            near=[o for o,(a,m,j) in CASES.items() if abs(order.index(a)-order.index(b))+abs([180,210,252].index(n)-[180,210,252].index(m))+abs(h-j)/5==1]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[beats(o) for o in near],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),beats(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=near)
        lines=['# Z2 与 G1.09 三仓风险平价 v0.1.0','','2021-10-06 至 2026-11-25。版本依次标识金银风险预算、估计周期及调拨门槛。','',
            '|版本|成本|平均金银本金|年化|最大回撤|≥10%次数|Calmar|同敞口Calmar|夏普|上行捕获|原生段累计|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,MAIN,*[v for v in CASES if v!=MAIN]):
            for c,t in results.items():
                a=t[k]
                m=a['full']
                lines.append(f"|{k}|{c}|{a.get('mean_weights',[0,0,0])[2]:.2%}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['matched']['calmar']:.3f}|{m['sharpe']:.3f}|{m['capture']:.2%}|{a['native']['total']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
