"""Z3.58b. Separate close inventory from daily authorized crypto targets."""
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from . import z3_ledger as u,z3_ledger_signals as source
from .z3_ledger import d,x,p,s,inp,g,z,prev,prior,q,SEED,read_json,catalog_lock,BASE,OLD,MID,HIGH,CONTROLS

RUN=inp.ROOT/'z3-aligned_20261219'
SIGNAL=source.ROOT/'signal.json'
DEPTH={BASE:0.,OLD:0.,MID:.4,HIGH:.6}


def inputs(params,signal):
    (book,ctx,scores,ratio),fund=params
    dates=book['dates']
    clocks=x.PH.F.schedule(dates[0],dates[-1])
    targets=[]
    for day in dates:
        cutoff=day if clocks[day][1]>=x.r.closes(day) else (date.fromisoformat(day)-timedelta(days=1)).isoformat()
        assert x.r.closes(cutoff)<=clocks[day][1]
        targets.append(signal[cutoff]['signal'])
    goal=np.asarray(targets)*np.array(book['shares'])[:,0:1]
    assert goal.min()>=0
    return goal


def controls(params,signal,ledger):
    book,contexts,scores,ratio=params[0]
    goal=inputs(params,signal)
    ctx=contexts[1]
    sources={}
    for k in CONTROLS:
        result=np.array(ledger[k]['target'])
        if k==BASE:
            result[:,:4]=goal
        else:
            ref,sim,now=d.cap.replay(params[0],d.alias(k if k!=OLD else None))
            hedge=result[:,:4]-ref[1][:,:4]
            np.testing.assert_allclose(hedge[:,1:],0.,atol=1e-10)
            result[:,:4]=goal*1.05*now[:,0:1]*(1+ctx[1][:,:4])*ref[3][:,:4]+hedge
        sources[k]=dict(target=result.tolist(),semi=ledger[k]['semi'])
    return sources


def run():
    proto=d.protocol('expanded')
    proto.update(strategy_id='Z3.58-signal',strategy_version='0.1.0',baseline=OLD,controls=CONTROLS,
     variants={k+'-intent-v1':k for k in CONTROLS},parameters=dict(fixed=['2024-06-05','2025-04-21']),
     execution='只替换加密收盘时持有量为当时已完成的UTC20目标乘临时、周保护及分仓比例。保留原风险预算、17放行系数、独立空头和V7。08按新持仓重新检查20。共同收盘之外不新增决策。不是正式策略迁移。',
     scoring='同一账本比较原快照与授权目标。日级为收盘全额及成本，执行为08被动挂单，另列08全额及放行后全额。按双成本，独立前瞻不足。')
    proto['data_visibility'].update(ledger=z.pool.shared.old.verified(u.RUN),scripts2={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(u.__file__),Path(source.__file__),SIGNAL)})
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,args=d.prepare()
        signal=read_json(SIGNAL)
        arch=read_json(d.RUN/'ledger.json')['paths']
        sl,days,data=u.market('expanded',dates)
        i,j=[days.index(v) for v in proto['parameters']['fixed']]
        results={};ledger={}
        lines=['# Z3.58 目标时序复核 v0.1.0','','|原版本对应研究路径|成本|成交假设|累计收益|最大回撤|固定区间收益|','|---|---|---|---:|---:|---:|']
        for cost,v in args.items():
            src=controls(v,signal[cost],arch[cost])
            ledger[cost]=src;results[cost]={}
            for k,t in src.items():
                a=results[cost][k]={}
                t['paths']={}
                for mode in u.MODES:
                    stat,b=u.replay(data,days,np.array(t['target'])[sl],np.array(t['semi'])[sl][:-1],x.Z1.FEES[cost],k,mode)
                    stat['fixed']=b['nav'][j]/b['nav'][i]-1
                    a[mode]=stat
                    t['paths'][mode]=b['nav']
                    lines.append(f"|{k}|{cost}|{mode}|{stat['total']:.2%}|{stat['drawdown']:.2%}|{stat['fixed']:.2%}|")
                print(cost,k,a['passive']['drawdown'],flush=True)
        d.save(RUN,proto,dict(results=results),dict(dates=dates,days=days,paths=ledger),lines)


if __name__=='__main__':
    run()

