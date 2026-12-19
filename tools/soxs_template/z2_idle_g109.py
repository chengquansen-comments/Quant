"""G1.09 overlay feasibility on the frozen, unchanged Z2 shadow account."""
from pathlib import Path
from itertools import product
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11, aiyuan_gold as gold
from . import z2_g109_risk_parity as parent
from .backtest_catalog import catalog_lock, read_json

x,gate,engine,BASE=parent.x,parent.gate,parent.engine,parent.BASE
RUN=parent.RUN.with_name('z2-idle-g109_20261219')
PRICES=parent.G1.parents[1]/'aiyuan_gold/20261127T022006_105739Z/inputs.json'
CASES={f'z2-idle-{cap}-{reserve}@0.1.0':(cap,reserve) for cap,reserve in product((5,10,15),(20,30,40))}
MAIN='z2-idle-10-30@0.1.0'


def inputs(book,cost,market,signals):
    dates,_,_,_,ref=parent.prepare(book,cost)
    days=book['sessions']
    start=days.index(dates[0])
    prices=np.array(book['marks'])[:,:,0]
    ret=prices[1:]/prices[:-1]-1
    panel=np.array([[market[d][1][k] for k in ('GLD','SLV')] for d in days[:start+len(dates)]])
    change=panel[1:]/panel[:-1]-1
    def downside(r):
        return np.sqrt(np.mean(np.minimum(r,0)**2))
    risk=[]
    for i,d in enumerate(dates):
        j=start+i
        w=ref['leg'][i]/ref['nav'][i]
        history=ret[j-252:j]@w
        room=max(0.,downside(history)-downside(history[-60:]))
        asset,ratio=gold.TARGETS[signals[d]['state']]
        limit=0. if not asset else room/max(1e-6,downside(change[j-60:j,('GLD','SLV').index(asset)]))
        risk.append((asset,ratio,limit))
    return dates,ref,market,risk,x.Z1.FEES[cost]


def replay(data,cap,reserve,lag=1,constant=None,skip=None,selection=None):
    dates,ref,market,risk,fee=data
    nav=[x.Z1.SEED]
    weight=[0.]
    positions={'GLD':0.,'SLV':0.}
    planned=0.
    orders=[]
    for i in range(1,len(dates)):
        d=dates[i]
        prior=market[dates[i-1]][1]
        opening,closing=market[d]
        j=i-lag
        if selection and j in selection:
            cap,reserve=selection[j]
        if j>=0:
            asset,ratio,room=risk[j]
            if constant is None:
                available=max(0.,1-reserve/100-ref['gross'][j])
                target=min(cap/100,available,room)*ratio
                planned=min(planned+.05,target)
            else:
                planned=constant*ratio
            if skip and skip[0]<=j<=skip[1]:
                planned=0.
        else:
            asset=None
        value=nav[-1]*(ref['nav'][i]/ref['nav'][i-1])
        for k in positions:
            value+=positions[k]*(opening[k]-prior[k])
            desired=planned*nav[-1]/prior[k] if k==asset else 0.
            delta=desired-positions[k]
            notional=abs(delta)*opening[k]
            if notional>=gold.MIN_ORDER or (desired==0 and positions[k]>0):
                value-=fee*notional
                orders.append((d,k,float(delta),float(notional),float(notional/nav[-1])))
                positions[k]=desired
            value+=positions[k]*(closing[k]-opening[k])
        assert value>0
        nav.append(value)
        weight.append(sum(positions[k]*closing[k] for k in positions)/value)
    return np.array(nav),np.array(weight),orders


def stats(data,nav,weight,orders):
    dates,ref,_,_,fee=data
    base=ref['nav']
    m=engine.nav_stats(nav,dates)
    draw=1-nav/np.maximum.accumulate(nav)
    a,b=np.diff(np.log(nav)),np.diff(np.log(base))
    m.update(dd10=len(np.unique(np.cumsum(draw==0)[draw>=.10])),
        duration=int(np.diff(np.r_[np.flatnonzero(draw==0),len(nav)]).max()-1),
        capture=float(a[b>0].sum()/b[b>0].sum()),relative=float(nav[-1]/base[-1]-1),
        average=float(weight.mean()),peak_metal=float(weight.max()),held=int(sum(weight>0)),
        overrun=int(sum((weight>0)&(ref['gross']+weight>1))),
        turnover=float(sum(o[4] for o in orders)),fees=float(sum(o[3] for o in orders)*fee),fills=len(orders))
    return m


def analyze(data):
    dates,ref,_,risk,fee=data
    base=ref['nav']
    results={BASE:dict(full=stats(data,base,np.zeros(len(base)),[]))}
    history={}
    panel=[]
    for key,(cap,reserve) in CASES.items():
        nav,w,orders=replay(data,cap,reserve)
        panel.append(np.diff(nav)/nav[:-1])
        lo,hi=0.,.25
        for _ in range(16):
            mid=(lo+hi)/2
            trial=replay(data,cap,reserve,constant=mid)
            if trial[1].mean()<w.mean():
                lo=mid
            else:
                hi=mid
        groups=gate.event_groups(nav,base,w[:,None],dates)
        active=w>0
        omitted={}
        for a,b in np.flatnonzero(np.diff(np.r_[False,active,False].astype(int))).reshape(-1,2):
            alt=replay(data,cap,reserve,skip=(a-1,b-1))
            omitted[dates[a]]=engine.nav_stats(alt[0],dates)['calmar']
        start=dates.index('2026-07-29')
        results[key]=dict(full=stats(data,nav,w,orders),matched=stats(data,*trial),delay=stats(data,*replay(data,cap,reserve,lag=2)),
            native=engine.nav_stats(nav[start:],dates[start:]),concentration=groups,omit=omitted,
            windows={f'{n}-{side}':gate.windows(dates,nav,base,n,side=='tail') for n in (126,252) for side in ('head','tail')})
        history[key]=dict(nav=nav.tolist(),weights=w.tolist(),orders=orders)
        print(key,results[key]['full']['relative'],flush=True)
    return results,history,np.column_stack(panel)


def run():
    hashes=parent.old.verified(parent.SOURCE)
    old=parent.old.verified(parent.RUN)
    g=read_json(parent.G1/'results.json')
    x.Z1.verify_hashes({parent.G1/k:v for k,v in g['artifact_sha256'].items()})
    assert x.Z1.digest(PRICES)==read_json(parent.G1/'protocol.json')['evidence_sha256']['inputs.json']
    protocol=dict(strategy_id='z2-idle-g109',strategy_version='0.1.0',baseline=BASE,variants=CASES,capital=x.Z1.SEED,
        costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-11-25'],
        parameters=dict(primary=MAIN,step=.05,minimum=gold.MIN_ORDER,support='主成本总名义低于60/80/100%且G1有效分别567/813/1028天。原两仓名义增加日P95约28点。'),
        execution='纽约共同收盘以两仓当期本金比例合成历史净收益，252日下行均方根减60日同指标，正差除以GLD或SLV近60日下行均方根。取风险余量、1减缓冲减原组合总名义、金银上限的最小值，再乘G1档位。每日加仓最多5点，缩减直接跟随。前收股数下一开盘成交，低于500跳过，清仓除外。按组合净值复利，冻结原Z2收益路径。可用现金充分、无融资和转账成本的条件模拟。',
        scoring='双成本较低Calmar，轴向相邻两档，逐持仓段撤销，恒定G1额度匹配平均名义。504日训练后每126日重选。已见历史。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(z2=hashes,previous=old,g1=g['artifact_sha256'],prices=x.Z1.digest(PRICES),code=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        market={d:(o,c) for d,o,c in gold.load_daily(read_json(PRICES))}
        signals=read_json(parent.G1/'signals.json')
        books=read_json(parent.SOURCE/'ledger.json')
        results,ledger,daily,context={},{},{},{}
        for c,book in books.items():
            context[c]=inputs(book,c,market,signals)
            results[c],ledger[c],daily[c]=analyze(context[c])
        dates=context['main'][0]
        pbo={str(k):gate.audit.pbo(daily,k,list(CASES)) for k in (6,8)}
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=CASES[max(CASES,key=score)]
        walk={}
        for c,data in context.items():
            selected=replay(data,*CASES[MAIN],selection=picks)[0]
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',selected),('base',data[1]['nav'])]}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(a,b)) in enumerate(CASES.items()):
            neighbors=[v for v,(m,n) in CASES.items() if abs(a-m)/5+abs(b-n)/10==1]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z2 闲置风险额度配置 G1.09 v0.1.0','','版本数字依次为金银上限与回补缓冲百分比。已见历史，现金充分假设。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|平均金银|期末差|持仓日|合计名义超100%日|成交笔数|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,MAIN,*[v for v in CASES if v!=MAIN]):
            for c,t in results.items():
                m=t[k]['full']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{m['average']:.2%}|{m['relative']:+.2%}|{m['held']}|{m['overrun']}|{m['fills']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
