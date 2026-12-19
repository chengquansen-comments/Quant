"""Audit continuous Z2 transfer sizing using immutable post-protection joint marks."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_baseline_transfer_audit as parent
from .backtest_catalog import catalog_lock, read_json

gate,engine,x = parent.gate,parent.engine,parent.x
RUN = parent.RUN.with_name('z2-transfer-ramp-clock-checked_20261219')
BASE = x.BASE
CASES = {f'z2-ramp-w{width}-n{steps}@0.1.0':(width,steps)
         for width in (0,5,10,15) for steps in (2,3)}
CONFIG = {BASE:(0,1),**CASES}


def simulate(data, name, lag=1, offset=0, omit=None, single=None, selection=None):
    dates,prices,gross,target,fee,init = data
    a = x.Z1.SEED*init
    b = x.Z1.SEED-a
    nav,exp,weights,trades,checks = [a+b],[],[],[],[]
    weights.append(init)
    exp.append(float(gross[0]@[init,1-init]))
    pending = None
    current = name
    for i,d in enumerate(dates[1:],1):
        a *= prices[i,0]/prices[i-1,0]
        b *= prices[i,1]/prices[i-1,1]
        if selection and i in selection:
            current = selection[i]
        if pending and i==pending[0]:
            _,signal,goal,direction,left = pending
            before = a+b
            w = a/before
            pending = None
            if direction*(goal-w)>1e-12 or current==BASE:
                step = w+(goal-w)/left
                a,b,charge,volume = engine.settle((a,b),(step,1-step),gross[i],fee)
                trades.append((d,signal,float(volume/before),float(charge)))
                if left>1:
                    pending = (i+1,signal,goal,direction,left-1)
        w = a/(a+b)
        nav.append(a+b)
        weights.append(w)
        exp.append(float(gross[i]@[w,1-w]))
        if d[:7]==dates[i-1][:7] or int(d[5:7])%2==offset:
            continue
        width,steps = CONFIG[current]
        delta = target[i]-w
        gap = abs(delta)
        fraction = np.clip((gap-.25)*50/width+.5,0.,1.) if width else float(gap>.25+1e-12)
        checks.append((d,float(w),float(target[i]),float(fraction)))
        if fraction>0 and d!=omit:
            goal = w+delta*fraction
            pending = (i+lag+int(single==d),d,goal,np.sign(delta),steps)
    return dict(nav=np.array(nav),gross=np.array(exp),weights=weights,trades=trades,checks=checks)


def summarize(sim, dates, base):
    nav = sim['nav']
    m = engine.stats(sim,dates)

    draw = 1-nav/np.maximum.accumulate(nav)
    m['dd10'] = len(np.unique(np.cumsum(draw==0)[draw>=.10]))
    m['duration'] = int(np.diff(np.r_[np.flatnonzero(draw==0),len(nav)]).max()-1)
    m['mean_gross'] = float(sim['gross'].mean())
    r,s = np.diff(np.log(nav)),np.diff(np.log(base))
    m['capture'] = float(r[s>0].sum()/s[s>0].sum())
    m['relative'] = float(nav[-1]/base[-1]-1)
    return m


def run():
    source = read_json(parent.RUN/'results.json')
    hashes = {'protocol.json':source['protocol_sha256'],**source['artifacts_sha256']}
    x.Z1.verify_hashes({parent.RUN/k:v for k,v in hashes.items()})
    inputs = read_json(parent.RUN/'ledger.json')
    protocol = dict(strategy_id='z2-transfer-ramp',strategy_version='0.1.0',baseline=BASE,variants=CONFIG,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-12-10'],
        parameters=dict(center=.25,width_points=[0,5,10,15],stages=[2,3],lag=[1,2],offset=['odd','even'],
            support='31次双月检查，正式两成本各5次超过25点，主成本20至25点4次，压力成本2次。'),
        execution='奇数月首个纽约共同收盘冻结目标，偏离在中心上下各w点范围线性映射0至1。下一收盘按剩余份额差除以剩余步数执行，后续每日仍在同方向才继续。保留原两仓净值、资金费及调拨费用。',
        scoring='同窗双成本较低Calmar。邻域为同档相邻宽度及同宽另一分步。按信号日逐笔撤销和延迟，按固定126收益块归因，跨段独立性待核。前504收益训练，每126收益用当时双成本较低Calmar最高的配置决定后续新指令，已锁定指令延续。固定比例敞口匹配为事后诊断。',
        robustness=dict(standard=gate.ID,history_only=True,forward=False,blocks=[6,8],complete_search=False),
        data_visibility=dict(source=parent.RUN.name,hashes=hashes,code=x.Z1.digest(Path(__file__)),
            dependencies={p.name:x.Z1.digest(p) for p in (Path(gate.__file__),Path(engine.__file__),Path(parent.prev.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        data,records,ledger,daily = {},{},{},{}
        for cost,book in inputs.items():
            dates = book['dates']
            marks = np.array(book['marks'])
            start = book['sessions'].index(dates[0])
            targets = parent.prev.targets(marks[:,:,0])['vol252']
            data[cost] = dates,marks[start:,:,0],marks[start:,:,1],targets[start:],x.Z1.FEES[cost],targets[start-1]
            ref = simulate(data[cost],BASE)
            base = ref['nav']
            np.testing.assert_allclose(base,book['base'],rtol=1e-11)
            np.testing.assert_allclose(simulate(data[cost],BASE,lag=2)['nav'],book['paths']['z2-audit-delay-all@0.1.0'],rtol=1e-11)
            records[cost],ledger[cost] = {},{}
            for name in CONFIG:
                sim = simulate(data[cost],name)
                nav = sim['nav']
                sig = sorted({row[1] for row in sim['trades']})
                shifts = {d:float(simulate(data[cost],name,single=d)['nav'][-1]/nav[-1]-1) for d in sig}
                omissions = {d:float(simulate(data[cost],name,omit=d)['nav'][-1]/nav[-1]-1) for d in sig}
                ratio = sim['gross'].mean()/ref['gross'].mean()
                flat = base[0]*np.r_[1.,np.cumprod(1+ratio*(base[1:]/base[:-1]-1))]
                diff = np.diff(np.log(nav/base))
                blocks = {dates[i]:float(diff[i:i+126].sum()) for i in range(0,len(diff),126)}
                records[cost][name] = dict(full=summarize(sim,dates,base),matched=engine.nav_stats(flat,dates),
                    delay=summarize(simulate(data[cost],name,lag=2),dates,base),
                    even=summarize(simulate(data[cost],name,offset=1),dates,base),
                    native=engine.nav_stats(nav[-95:],dates[-95:]),single_delay=shifts,omit=omissions,
                    concentration=gate.concentration(blocks),periods={f'{n}-{side}':gate.windows(dates,nav,base,n,side=='tail')
                        for n in (126,252) for side in ('head','tail')})
                ledger[cost][name] = {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in sim.items()}
            daily[cost] = np.column_stack([np.diff(ledger[cost][n]['nav'])/ledger[cost][n]['nav'][:-1] for n in CASES])
        pbo = {str(k):gate.audit.pbo(daily,k,list(CASES)) for k in (6,8)}
        selection = {}
        for i in range(504,len(dates)-1,126):
            def score(n):
                return min(engine.nav_stats(ledger[c][n]['nav'][:i+1],dates[:i+1])['calmar'] for c in data)
            selection[i] = max(CASES,key=score)
        walk = {}
        for c,inputs_c in data.items():
            test = simulate(inputs_c,BASE,selection=selection)
            walk[c] = {k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',test['nav']),('base',ledger[c][BASE]['nav'])]}
        def better(n):
            return all(records[c][n]['full']['calmar']>records[c][BASE]['full']['calmar'] for c in data)
        audit = {}
        for i,(name,(w,n)) in enumerate(CASES.items()):
            rows = {c:records[c][name] for c in data}
            neighbors = [better(k) for k,(a,b) in CASES.items() if (a==w and n!=b) or (b==n and abs(a-w)==5)]
            dsr = {c:gate.dsr(daily[c],i,len(CASES)) for c in data}
            audit[name] = gate.decide({c:v['periods'] for c,v in rows.items()},dsr,pbo['8']['pbo'],neighbors,
                all(v['full']['calmar']>v['matched']['calmar'] for v in rows.values()),
                all(v['delay']['calmar']>records[c][BASE]['full']['calmar'] for c,v in rows.items()),better(name),
                original_limits=all(v['full']['relative']>=0 for v in rows.values()))
            audit[name].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z2 渐进调拨与执行时点审计 v0.1.0','','2021-10-06 至 2026-12-10，历史含代理。w 表示 25 点上下各扩展的百分点，n 为分步次数。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|指令数|结算笔数|单次晚一天最差终值差|全部晚一天Calmar|偶数月Calmar|同敞口Calmar|原生段收益|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name in CONFIG:
            for c,rows in records.items():
                a = rows[name]
                m = a['full']
                lines.append(f"|{name}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{len(a['single_delay'])}|{m['trades']}|{min(a['single_delay'].values()):+.2%}|{a['delay']['calmar']:.3f}|{a['even']['calmar']:.3f}|{a['matched']['calmar']:.3f}|{a['native']['total']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=records,audit=audit,pbo=pbo,walk=walk,selection=selection))


if __name__=='__main__':
    run()
