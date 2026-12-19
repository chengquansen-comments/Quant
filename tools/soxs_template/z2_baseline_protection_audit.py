"""Factorial ablation of Z2 crypto protection with a frozen V7 and shadow schedules."""
from itertools import product
from pathlib import Path
from math import fsum
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_baseline_transfer_audit as transfer
from .backtest_catalog import catalog_lock,read_json

x,src,gate = transfer.x,transfer.src,transfer.gate
RUN = transfer.RUN.with_name('z2-baseline-protection-audit_20261219')
CASES = {x.BASE if all(bits) else 'z2-abl-'+''.join(map(str,bits))+'@0.1.0':bits for bits in product((0,1),repeat=3)}


def without_pressure(ctx, parent, raw_post, bars, prices, cost):
    p = x.pressure
    env = ctx[0]
    three = read_json(p.GOAL.RUN/'ledger.json')['targets'][cost][p.BASE][0]
    four = {d:{s:2*w for s,w in row.items()} for d,row in raw_post[cost].items()}
    raw = three | {d:w for d,w in four.items() if d>x.SEAM}
    quotes = {s:{d:a[0] for d,a in series.items()} for s,series in prices.items()}
    early = x.PH.pre.indicators({s:quotes[s] for s in (x.BTC,*x.ALTS[:2])})
    broad = x.PH.ema_flags(env,bars,early)
    flags = {d:dict(warning=early[d]['peak'] and broad[d] and fsum(w.values())>=.75)
             for d,w in raw.items() if d>=x.PH.pre.START}
    retained = x.PH.pre.ema_retention(raw,flags,'warning',.90)
    scores = p.probe.peak.study.readings(quotes)[15,False]
    changes = {}
    for d,w in raw.items():
        if d<x.PH.pre.START or env['states'][d] not in x.PH.CORE.BOTTOM:
            continue
        current = parent[int(d>x.SEAM)][d]
        if fsum(w.values())*retained[d] > fsum(current.values())+1e-10:
            changes[d] = p.probe.peak.study.assign(w,{s:v*retained[d] for s,v in w.items()},scores,d,1.)
    return tuple({d:changes[d] if d in changes and (d>x.SEAM)==bool(i) else w for d,w in rows.items()}
                 for i,rows in enumerate(parent)),sorted(changes)


def run():
    orig=read_json(src.RUN/'results.json')
    evidence={'protocol.json':orig['protocol_sha256'],**orig['artifacts_sha256']}
    x.Z1.verify_hashes({src.RUN/k:v for k,v in evidence.items()})
    snap=read_json(x.b.RUN/'ledger.json')
    anchors=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive=read_json(src.RUN/'ledger.json')
    ext=read_json(src.RUN/'v7_extension.json')['books']
    days=x.r.days_between(x.r.FIRST,src.LAST)
    clocks=x.PH.F.schedule(min(snap['clocks']),src.LAST)
    dates=days,clocks,snap['portfolio_start']
    protocol=dict(strategy_id='z2-baseline-protection-audit',strategy_version='0.1.0',baseline=x.BASE,variants=CASES,
        capital=x.Z1.SEED,costs=read_json(src.RUN/'protocol.json')['costs'],windows=[dates[-1],src.LAST],
        parameters=dict(bits=['底部跌压','加密临时保护','周收盘保护'],one='启用'),
        execution='冻结正式 V7 和原加密保护信号日历。去跌压只解除超出原均线约束的底部额外限额。按原日线成交、费用和复利重算外层。记录各组合调拨日期与次数。',
        scoring='完整三因子组合，逐项移除，分窗和调拨路径对照。历史审计不选优。',
        robustness=dict(standard=gate.ID,complete_family=False,forward=False),
        data_visibility=dict(source=src.RUN.name,hashes=evidence,inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p)
            for p in (Path(__file__),Path(src.__file__),Path(x.pressure.__file__),x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json')}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        extra={}
        def capture(model,hype):
            values=src.crypto_inputs(model,hype)
            extra.update(raw=values[5],bars=values[6])
            return values
        ctx,plans,prices,_=src.rebind(src.targets_and_prices,crypto_inputs=capture)(read_json(src.RUN/'hype_extension.json'))
        basket,checks,levels=src.setup_week(prices,days)
        results,history={},{}
        for cost in x.Z1.FEES:
            parent=plans[cost][x.PARENT]
            native=src.replay(ctx[cost],parent,x.BASE)
            raw=anchors[cost]|{'crypto_hour':native['hourly']}
            pair=src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sorted(clocks),clocks,ext[cost],prices,raw['v7_existing'])
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
            unprotected,changed=without_pressure(ctx[cost],parent,extra['raw'],extra['bars'],prices,cost)
            books={1:native,0:src.replay(ctx[cost],unprotected,'z2-abl-011@0.1.0')}
            results[cost]={}
            history[cost]={'pressure_dates':changed}
            ref=archive[cost][x.BASE]
            for key,(bottom,temp,weekly) in CASES.items():
                a=x.evaluate(books[bottom],{'semi':pair['semi']},dates,cash if temp else {},week if weekly else {},cost,raw)
                if key==x.BASE:
                    assert all(x.b.matches(a[k],ref[k]) for k in ('crypto','portfolio'))
                rows=a['portfolio']
                ds=[v['date'] for v in rows]
                nav=np.array([v['equity'] for v in rows])
                base=np.array([v['equity'] for v in ref['portfolio']])
                metrics=transfer.gate.engine.nav_stats(nav,ds)
                results[cost][key]=dict(full=metrics,relative=float(nav[-1]/base[-1]-1),trades=a['outer'],
                    crypto=x.scoring.metric(a['crypto'],ref['crypto'],365.,ds[0],ds[-1]),
                    windows={f'{width}-{side}':gate.windows(ds,nav,base,width,side=='tail')
                             for width in (126,252) for side in ('head','tail')})
                history[cost][key]=rows
                print(cost,key,results[cost][key]['relative'],flush=True)
        lines=['# Z2 v1.3.0 加密三层保护审计 v0.1.0','','依次为底部跌压、加密临时保护、周收盘保护。1 为启用。原保护时钟固定，外层重新调拨。','',
            '|方案|成本|年化|最大回撤|Calmar|组合期末差|加密期末差|调拨次数|','|---|---|---:|---:|---:|---:|---:|---:|']
        for key in reversed(CASES):
            for cost,table in results.items():
                a=table[key]
                m=a['full']
                lines.append(f"|{key}|{cost}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{a['relative']:+.2%}|{a['crypto']['relative']:+.2%}|{len(a['trades'])}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__=='__main__':
    run()
