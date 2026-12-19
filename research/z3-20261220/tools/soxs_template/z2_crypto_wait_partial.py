"""Check partial early protection while keeping the ordinary weekly confirmation layer."""

from datetime import date
from itertools import product
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_multiframe_wait as m
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-wait-partial','0.1.0'
RUN=m.RUN.parent/f'{ID}-retry_20261206'
EARLY,WEEK='z2-crypto-wait-07@0.1.0','z2-crypto-wait-01@0.1.0'
SIZES,EXPIRIES=(.25,.50,.75),('week','six_days')
CASES={f'z2-crypto-wait-partial-{i:02d}@{VERSION}':dict(fraction=k,expiry=d)
       for i,(k,d) in enumerate(product(SIZES,EXPIRIES),1)}


def ahead(days,log,until):
    ix={d:i for i,d in enumerate(days)}
    output={}
    for r in log:
        if r['reason']!='日线跳过等待': continue
        d=r['date']; i=ix[d]
        if until=='week':
            remaining=6-date.fromisoformat(d).weekday()
            deadline=i+remaining
        else:
            deadline=min(i+6,r['deadline_index'])
        output[d]=(r['tier'],deadline)
    return output


def run():
    w,D,Z1,prior=m.w,m.D,m.Z1,m.prior
    hashes=D.ROUTE.source_files((m.RUN,m.daily.RUN,w.RUN,prior.RUN,w.context.RUN))
    for p in (Path(__file__),Path(m.__file__),Path(m.daily.__file__)):
        hashes[p]=Z1.digest(p)
    old=read_json(w.RUN/'ledger.json')['baseline']; days=[r['date'] for r in old['main']['rows']]
    archive=read_json(m.RUN/'ledger.json'); basis=read_json(m.RUN/'results.json')['candidates']
    td,assets,basket,_=prior.markets(hashes); scores=m.daily.daily_checks(td,assets)
    waves=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']; rebound=w.rebound_windows(days,basket,waves)
    marks={c:{r['date']:(r['equity'],r['gross']) for r in v['rows']} for c,v in old.items()}
    control={c:{r['timestamp']:r['target'] for r in archive[WEEK][c]['orders']} for c in marks}
    late_control={c:{r['timestamp']:r['target'] for r in archive[WEEK][c]['delayed_orders']} for c in marks}
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=w.BASE,comparison_candidates=(WEEK,EARLY),variants=CASES,
                  windows=(days[0],days[-1]),capital=dict(reference='v1.2.0 加密同一起点'),costs=Z1.FEES,
                  parameters=dict(early=EARLY,week=WEEK,restore=m.RECOVERY,weekly_timing='Sunday UTC20'),
                  execution='固定原提前信号，提前只执行周档减仓量的四分之一、二分之一或四分之三。'
                            '按日线分步回补，提前层到周收盘或六日结束。周收盘层独立复核，两层同时生效取更低敞口。',
                  scoring='主压力成本同窗、额外延迟一日、反弹和最强贡献时段撤销。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():v for p,v in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个提前减一部分版本已冻结',flush=True)
        for c,a in marks.items():
            rows,_=w.replay(days,a,Z1.FEES[c],control[c])
            assert w.metrics(rows,old[c]['rows'])==basis[WEEK][c]['regular']
            rows,_=w.replay(days,a,Z1.FEES[c],late_control[c])
            assert w.metrics(rows,old[c]['rows'])==basis[WEEK][c]['late']
        all_results,ledger,active={},{},{}
        for n,s in CASES.items():
            spec=dict(mode=m.RECOVERY,reserve=tuple(s['fraction']*v for v in m.RESERVE))
            all_results[n],ledger[n],active[n]={},{},{}
            for c,a in marks.items():
                early=ahead(days,archive[EARLY][c]['triggers'],s['expiry'])
                obs,notes=m.daily.restore_daily(days,basket,scores,{k:v[1] for k,v in a.items()},early,spec)
                t=w.ablation.combine(control[c],w.schedule(days,obs,1)); active[n][c]=t
                lag=w.ablation.combine(late_control[c],w.schedule(days,obs,2))
                rows,orders=w.replay(days,a,Z1.FEES[c],t)
                late,transactions=w.replay(days,a,Z1.FEES[c],lag)
                r=old[c]['rows']
                all_results[n][c]=dict(regular=w.metrics(rows,r),late=w.metrics(late,r),missed=w.missed(rows,r,rebound))
                ledger[n][c]=dict(regular=rows,late=late,orders=orders,delayed_orders=transactions,early_signals=notes)
        def key(n):
            r=all_results[n]; earns=all(q['regular']['relative']>=0. for q in r.values())
            down=all(q['regular']['drawdown']<old[c]['metrics']['drawdown'] for c,q in r.items())
            return earns and down,earns,min(q['regular']['relative'] for q in r.values())
        lead=max(CASES,key=key); audit={}
        for c,a in marks.items():
            t=active[lead][c]; trials=[]
            for start,stop in w.ablation.deviations(t,{}):
                mark,_=w.replay(days,a,Z1.FEES[c],w.ablation.restore(t,{},start,stop))
                trials.append(dict(start=start,through=stop,**w.metrics(mark,old[c]['rows'])))
            audit[c]=dict(worst=min(trials,key=lambda q:q['relative']),omissions=trials)
        lines=['# Z2 日线先减少量，周收盘再确认','',
               '提前信号沿用月回撤至少15%且14日累计跌至少10%的条件。只先减周级额度的一部分，周线层照原规则判定。','',
               '| 版本 | 成本 | 提前比例 | 提前保护到期 | 终值比 v1.2.0 | 最大回撤 | 晚一日终值差 | 五日反弹少赚 |',
               '|---|---|---:|---|---:|---:|---:|---:|']
        for n,scenarios in all_results.items():
            for c,v in scenarios.items():
                k=CASES[n]; t=v['regular']; f=v['missed']['5']
                deadline='周收盘' if k['expiry']=='week' else '六日'
                lines.append(f"| {n} | {c} | {k['fraction']:.0%} | {deadline} | {t['relative']:+.2%} | {t['drawdown']:.2%} | "
                             f"{v['late']['relative']:+.2%} | {f['worse_windows']}／{f['positive_windows']} |")
        lines+=['',f'首选 {lead}。逐段撤销最大贡献后相对终值为 '
                 +'／'.join(f"{audit[c]['worst']['relative']:+.2%}" for c in ('main','stress'))+'。均为已见历史。','']
        atomic_write(RUN/'report.md','\n'.join(lines).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,candidates=all_results,lead=lead,
             audits=audit,protocol_sha256=Z1.digest(RUN/'protocol.json'),
             artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
