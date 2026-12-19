"""Compare daily, fortnight and conditional-weekly cut clocks with identical daily restoration."""

from datetime import date
from pathlib import Path
from statistics import median

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_week_close_daily_restore as weekly
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-multiframe-wait','0.1.0'
RUN=weekly.RUN.parent/f'{ID}_20261206'
daily,w,D,Z1,prior=weekly.daily,weekly.w,weekly.D,weekly.Z1,weekly.prior
PARENT='z2-crypto-weekclose-03@0.1.0'
WEEK=w.BANDS
RESERVE=w.DOSES[0]
RECOVERY='bounce15-3-ma10'
GROUPS=(
    dict(kind='week'),
    dict(kind='month',bands=(.15,.30,.45)),
    dict(kind='month',bands=(.20,.35,.50)),
    dict(kind='fortnight',bands=(.08,.14,.20)),
    dict(kind='fortnight',bands=(.10,.16,.24)),
    dict(kind='fortnight_peak',bands=(.08,.14,.20)),
    dict(kind='hybrid',minimum_month=.15,minimum_loss=.10),
    dict(kind='hybrid',minimum_month=.15,minimum_loss=.16),
    dict(kind='hybrid',minimum_month=.30,minimum_loss=.10),
    dict(kind='hybrid',minimum_month=.30,minimum_loss=.16),
    dict(kind='hybrid_sudden',minimum_loss=.14),
    dict(kind='hybrid_sudden',minimum_loss=.20),
    dict(kind='week_touch',bands=WEEK),
)
CASES={f'z2-crypto-wait-{i:02d}@{VERSION}':s for i,s in enumerate(GROUPS,1)}


def mark_inputs(days, basket, levels):
    r={}
    for i,q in enumerate(days):
        if i<14 or not all(n in levels[q] for n in ('周','月')): continue
        p=basket[q]
        r[q]=dict(week=levels[q]['周']['drawdown'],month=levels[q]['月']['drawdown'],
                  fortnight=max(0.,1.-p/basket[days[i-14]]),
                  fortnight_peak=max(0.,1.-p/max(basket[t] for t in days[i-13:i+1])))
    return r


def choices(days, observations, gross, spec):
    thresholds=spec.get('bands',WEEK); kind=spec['kind']
    calendar_mode=kind in ('week','hybrid','hybrid_sudden')
    prev=closed=used_in_week=0
    deadline=-1
    old_tier=0
    points,log={},[]
    for i,d in enumerate(days):
        a=observations[d]
        weekly_tier=sum(a['week']>=b for b in WEEK)
        is_close=date.fromisoformat(d).weekday()==6
        pre=0
        if calendar_mode:
            tier=weekly_tier
            if is_close:
                flag=tier>max(closed,used_in_week)
                closed=tier; used_in_week=0
                why='周收盘'
            else:
                rapid=(a['month']>=spec['minimum_month'] and a['fortnight']>=spec['minimum_loss']
                       if kind=='hybrid' else tier>=2 and a['fortnight']>=spec['minimum_loss']
                       if kind=='hybrid_sudden' else False)
                pre=tier if rapid and tier>max(closed,used_in_week) else 0
                flag=pre>prev
                why='日线跳过等待'
            prev=pre
        else:
            key='week' if kind=='week_touch' else kind
            tier=sum(a[key]>=x for x in thresholds)
            flag=tier>prev
            prev=tier
            why='日线门槛'
        if flag and gross[d]>=.50 and (calendar_mode or i>=deadline or tier>old_tier):
            deadline=i+6 if i>=deadline or calendar_mode else deadline
            points[d]=(tier,deadline)
            old_tier=tier
            if why=='日线跳过等待': used_in_week=tier
            log.append(dict(date=d,reason=why,tier=tier,deadline_index=deadline,**a))
    return points,log


def early_summary(log, days, observations):
    idx={d:i for i,d in enumerate(days)}
    early=[e for e in log if e['reason']=='日线跳过等待']
    known=[]
    for row in early:
        d=row['date']; future=days[idx[d]+1:idx[d]+7]
        ending=next((t for t in future if date.fromisoformat(t).weekday()==6),None)
        if ending:
            item=observations[ending]
            known.append(dict(**row,weekly_close=ending,lead=idx[ending]-idx[d],
                              confirmed=sum(item['week']>=x for x in WEEK)>=row['tier']))
    return dict(count=len(early),known=len(known),confirmed=sum(x['confirmed'] for x in known),
                lead=None if not known else median(x['lead'] for x in known),events=known)


def report(results,lead,audits):
    names={'week':'等周收盘','month':'日线触月档','fortnight':'14 日累计跌幅','fortnight_peak':'14 日前高回撤',
           'hybrid':'月跌深且双周急跌时提前','hybrid_sudden':'双周急跌且周档至少二级时提前',
           'week_touch':'日线触周档'}
    lines=['# Z2 加密仓何时等待周线收盘','',
           '日线回补固定为从已见低点反弹1.5%回补一半，反弹3%且 BTC 与至少两币收复 SMA10 再补余量。'
           '各分支只改减仓确认条件，容量为原加密名义的2.5%、5%与10%，最多六日。','',
           '双周累计跌幅为当日相对14日前收盘的跌幅，另测距近14日高点的回撤。'
           '月档用已完成月收盘锚定前高，所有普通与提前分支都以已完成日线确认价格。','',
           '| 版本 | 规则 | 成本 | 终值对 v1.2.0 | 最大回撤 | 再晚一天终值 | 五日少赚 | 减仓／其中提前 |',
           '|---|---|---|---:|---:|---:|---:|---:|']
    for n,x in results.items():
        for c,y in x.items():
            m=y['regular']; b=y['missed']['5']
            lines.append(f"| {n} | {names[CASES[n]['kind']]} | {c} | {m['relative']:+.2%} | {m['drawdown']:.2%} | "
                         f"{y['late']['relative']:+.2%} | {b['worse_windows']}／{b['positive_windows']} | {y['count']}／{y['early']['count']} |")
    lines+=['',f'首选为 {lead}。移除最高贡献阶段后，终值相对 v1.2.0 '
                  +'／'.join(f"{audits[lead][c]['worst']['relative']:+.2%}" for c in ('main','stress'))+'。',
             '提前警报在本周最终是否确认属于事后统计。全部样本已见。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    hashes=D.ROUTE.source_files((weekly.RUN,daily.RUN,w.RUN,prior.RUN,w.context.RUN))
    for f in (Path(__file__),Path(daily.__file__),Path(w.__file__)):
        hashes[f]=Z1.digest(f)
    old=read_json(w.RUN/'ledger.json')['baseline']; days=[r['date'] for r in old['main']['rows']]
    market_days,assets,sector,_=prior.markets(hashes)
    _,basket=w.context.market_history(market_days,assets,sector)
    levels=mark_inputs(market_days,basket,w.context.contexts(basket))
    checks=daily.daily_checks(market_days,assets)
    waves=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']; rebound=w.rebound_windows(days,basket,waves)
    baseline=read_json(weekly.RUN/'results.json')['candidates'][PARENT]
    data={c:{r['date']:(r['equity'],r['gross']) for r in v['rows']} for c,v in old.items()}
    params=dict(strategy_id=ID,strategy_version=VERSION,baseline=w.BASE,comparison_candidate=PARENT,variants=CASES,
                windows=(days[0],days[-1]),capital=dict(reference='v1.2.0 加密净值同起点'),costs=Z1.FEES,
                parameters=dict(weekly=WEEK,dose=RESERVE,recovery=daily.TRANCHES[RECOVERY],expiry=6,week_end='Sunday UTC20'),
                execution='周线收盘以 UTC20 周日为准；日线分支只在已完成日线观察月前高回撤、14日累计跌幅或近14日前高。'
                          '提前分支要求当前周级档位高于最近已完成周档。当周已提前的档位，完整周收盘不重复触发。',
                scoring='双成本同窗、延迟一根日线、错过反弹，以及逐段撤销与等周收盘比较。',
                data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():v for p,v in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',params)
        print(len(CASES),'个是否等周收盘版本已冻结',flush=True)
        results,ledgers,targets={},{},{}
        for n,s in CASES.items():
            results[n],ledgers[n],targets[n]={},{},{}
            spec=dict(mode=RECOVERY,reserve=RESERVE)
            for c,a in data.items():
                v12=old[c]['rows']; gross={d:v[1] for d,v in a.items()}
                start,signals=choices(days,levels,gross,s)
                prefix,_=choices(days[:-20],levels,gross,s)
                assert prefix=={d:v for d,v in start.items() if d<=days[-21]}
                target,stages=daily.restore_daily(days,basket,checks,gross,start,spec)
                t=w.schedule(days,target,1); targets[n][c]=t
                rows,orders=w.replay(days,a,Z1.FEES[c],t)
                late,transactions=w.replay(days,a,Z1.FEES[c],w.schedule(days,target,2))
                regular,delayed=w.metrics(rows,v12),w.metrics(late,v12)
                if s['kind']=='week':
                    assert regular==baseline[c]['regular'] and delayed==baseline[c]['late']
                results[n][c]=dict(regular=regular,late=delayed,missed=w.missed(rows,v12,rebound),
                                    count=len(start),early=early_summary(signals,days,levels))
                ledgers[n][c]=dict(regular=rows,late=late,orders=orders,delayed_orders=transactions,
                                    triggers=signals,restoration=stages)
        def score(n):
            by_cost=results[n]
            earn=all(v['regular']['relative']>=0. for v in by_cost.values())
            drop=all(v['regular']['drawdown']<old[c]['metrics']['drawdown'] for c,v in by_cost.items())
            return earn and drop,earn,min(v['regular']['relative'] for v in by_cost.values())
        lead=max(CASES,key=score)
        alternative=max((n for n,s in CASES.items() if s['kind'].startswith('hybrid')),key=score)
        audits={}
        for n in dict.fromkeys((lead,alternative)):
            audits[n]={}
            for c,a in data.items():
                hold=targets[n][c]; tests=[]
                for start,through in w.ablation.deviations(hold,{}):
                    test=w.ablation.restore(hold,{},start,through)
                    rows,_=w.replay(days,a,Z1.FEES[c],test)
                    tests.append(dict(start=start,through=through,**w.metrics(rows,old[c]['rows'])))
                assert tests
                audits[n][c]=dict(worst=min(tests,key=lambda e:e['relative']),omissions=tests)
        report(results,lead,audits)
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,candidates=results,
             lead=lead,adaptive_lead=alternative,audits=audits,protocol_sha256=Z1.digest(RUN/'protocol.json'),
             artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
