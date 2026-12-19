"""Diagnostic-only direction-aware morning short admission; no registry or order I/O."""
from pathlib import Path
from types import SimpleNamespace,FunctionType
import numpy as np
from . import z3_b60_qualification as qa
from .z3_b60_qualification import last,p,g,d,z,x,HIGH,ROOT,SEED,engine,read_json,catalog_lock,digest

RUN=ROOT/'z3-b60-direction_20261219'
KEY='Z3.51-b60-direction@0.1.0'


def adverse(weights,shock,size,table):
    if len(weights)!=1 or not np.isfinite(weights).all() or not np.isfinite(size) or size<=0:
        raise ValueError('invalid single-batch exposure')
    move=-np.sign(weights[0])*np.abs(shock)
    if np.any(np.abs(weights[0]*(1+move))*size>np.array([t[0][-1] for t in table])):
        return np.array([np.inf])
    return g.stress(weights,move,size,table)


def replay():
    # Inject only the candidate's admission stress; do not patch the historical module.
    guard=SimpleNamespace(SEVERE=g.SEVERE,SYMS=g.SYMS,stress=adverse,overview=g.overview)
    return FunctionType(engine.replay.__code__,dict(vars(engine),g=guard),'direction_replay',engine.replay.__defaults__)


def risk_example(data,b,w,day,i,fee):
    a,funding,terms,tick,lot,*_=data
    t,m,_,_,_=terms[i]
    row=next(y for y in b['ledger'] if y[0]==day)
    qty=np.array(row[5]);cash=row[3];last=t
    for _,j,ts,price,amount in b['fills']:
        if t<=ts<=m:
            cash-=qty@funding[last:ts].sum(axis=0)
            last=ts
            qty[j]=round((qty[j]+amount)/lot[j])*lot[j]
            cash-=amount*price+abs(amount*price)*fee
    cash-=qty@funding[last:m].sum(axis=0)
    px=a[m,:,0]
    eq=cash+qty@px
    before=qty*px/eq
    before[4:]=w[i,4:]*b['nav'][i]/eq
    diff=np.zeros(7)
    for order in b['orders']:
        if order[0]==day and not order[3]:diff[order[2]]=order[4]*px[order[2]]/eq
    post=before+diff
    return dict(signal=day,order_time_utc_ms=int(data[-1]+m*60000),held=before.tolist(),add=diff.tolist(),
           before=float(adverse(before[None],g.SEVERE,eq,engine.TABLE)[0]),old=float(g.stress(post[None],g.SEVERE,eq,engine.TABLE)[0]),
           after=float(adverse(post[None],g.SEVERE,eq,engine.TABLE)[0]),fraction=b['events'][i][2])


def run():
    evidence=z.pool.shared.old.verified(qa.RUN)
    meta=dict(strategy_id='z3-b60-direction',strategy_version='0.1.0',baseline=HIGH,variants=[KEY],controls=[qa.BASE,qa.OLD],
      capital=SEED,costs=x.Z1.FEES,windows=read_json(qa.RUN/'protocol.json')['windows'],
      parameters=dict(limit=.85,steps=[1,.75,.5,.25,0],trigger='2026-02-23',support='原始新增超线主成本1次、压力0次。只检验风控方向，不从该事件选择阈值。'),
      execution='原b60信号、盘前时钟、费用和报价冻结，仅08新增压力按各腿不利方向重算，超过最高档不放该档。无交易接口。',
      scoring='正常及原生检查新增后超85%数量，比较同目标下的终值、回撤、延迟与规模。风险修复诊断不能作为收益候选晋级，前瞻不足。',
      robustness=qa.gate.ID,data_visibility=dict(qualification=evidence,script=digest(Path(__file__)),engine=digest(Path(engine.__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',meta)
        target=read_json(qa.src.TARGETS/'ledger.json')
        dates=target['dates']
        _,ds,data=qa.tape.load(dates);assert ds==dates
        sl,native,mins=engine.calendar('native',target)
        original=read_json(qa.RUN/'results.json')['results']
        curves=read_json(qa.RUN/'ledger.json')['paths']
        sim=replay()
        results={};ledger={}
        lines=['# Z3.51-b60-direction@0.1.0 风控反证','','对照 Z3.51-b60@0.1.0。只改开仓压力方向。','','|成本|情景|累计收益|逐日回撤|终值相对原版|','|---|---|---:|---:|---:|']
        for cost,t in target['paths'].items():
            w,v=np.array(t[HIGH]['target']),np.array(t[HIGH]['semi'])
            fee=x.Z1.FEES[cost]
            a=results[cost]={};l=ledger[cost]={}
            day='2026-02-23'
            raw,b=engine.replay(data,dates,w,v,fee,HIGH,full=True)
            np.testing.assert_allclose(b['nav'],curves[cost][HIGH]['nav'],rtol=1e-10)
            a['example_before']=risk_example(data,b,w,day,dates.index(day),fee)
            for tag in (*qa.TAGS,'native'):
                if tag=='native':stat,b=sim(mins,native,w[sl],None,fee,KEY,full=True,risk=True)
                else:
                    stat,b=sim(data,dates,w,v,fee,KEY,tag='normal' if tag=='small' else tag,seed=10000. if tag=='small' else SEED,full=tag=='normal',risk=tag=='normal')
                if tag in ('native','normal'):
                    stat['check']=qa.certify_orders(mins,b,w[sl],native,False,fee) if tag=='native' else qa.certify_orders(data,b,w,dates,True,fee)
                if tag=='normal':
                    a['example_after']=risk_example(data,b,w,day,dates.index(day),fee)
                    a['windows']={f'{n}-{side}':qa.gate.windows(dates[126:],np.asarray(b['nav'][126:]),np.asarray(curves[cost][HIGH]['nav'][126:]),n,side=='tail') for n in (126,252) for side in ('head','tail')}
                stat['vs_base']=stat['ending']/original[cost][HIGH][tag]['ending']-1
                a[tag]=stat
                l[tag]=b['nav']
                lines.append(f"|{cost}|{tag}|{stat['total']:.2%}|{stat['calendar_dd']:.2%}|{stat['vs_base']:+.2%}|")
            print(cost,a['example_before'],a['example_after'],flush=True)
        d.save(RUN,meta,dict(results=results),ledger,lines)


if __name__=='__main__':run()

