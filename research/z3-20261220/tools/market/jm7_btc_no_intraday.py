"""Ablate both hourly guards and compare close-to-close alternatives on the three-leg book."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean, stdev
from types import FunctionType, SimpleNamespace
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_refine as refine


SOURCE = study.ROOT / 'percentile_20261129T103942_967188Z'
HOURLY, DAILY = 'percentile-hourly', 'percentile-daily'
DAY, OFFSET = study.book.original.DAY, study.book.original.OFFSET
BTC, ALTS = study.BTC, study.ALTS


class Rule(NamedTuple):
    family: str
    minimum: float
    cap: float
    lookback: int = 0
    threshold: float = 0.
    rally: bool = False

    def label(self):
        return f'{self.family}-{self.minimum:g}-{self.cap:g}-{self.lookback}-{self.threshold:g}-{int(self.rally)}'


def grid():
    caps = [Rule('cap', minimum, cap) for minimum, cap in product((0.,2.5), (1.7,2.,2.2,2.5))]
    trend = [Rule('trend', 2.2, cap, days) for cap,days in product((1.7,2.2), (10,20,40))]
    vol = [Rule('volatility', 2.2, 1., days, budget) for days,budget in product((10,20), (.10,.12,.14))]
    tail = [(1,x) for x in (.08,.10,.12)] + [(3,x) for x in (.09,.12,.15)]
    shadow = [Rule('shadow', 2.2, cap, days, loss, True) for (days,loss),cap in product(tail,(1.,1.4,1.7))]
    shadow += [Rule('shadow', 2.2, cap, days, loss) for (days,loss),cap in product(((1,.10),(3,.12)),(1.4,1.7))]
    return {p.label():p for p in (*caps,*trend,*vol,*shadow)}


def make_daily_replay():
    build = study.book.make_replay
    baseline = SimpleNamespace(hourly_risk=study.jm7.hourly_risk, RULE=None)
    return FunctionType(build.__code__, {**build.__globals__, 'baseline':baseline})()


def frequency(account,start,stop):
    timestamps = {r['timestamp'] for r in account['fills']}
    regular = sum(t%DAY==OFFSET for t in timestamps)
    groups = {'total':len(timestamps), 'regular':regular,'intraday_risk':len(timestamps)-regular}
    per_year = {n:x*365.25*DAY/(stop-start) for n,x in groups.items()} if account['status']=='complete' else None
    return dict(count=groups, annualized=per_year)


def play(rows, parent, targets, slip, opts, start, stop, engine, *, daily=True):
    stats,account,trace = study.play(rows,parent,targets,slip,opts,start,stop,engine)
    stats['rebalance'] = frequency(account,start,stop)
    if daily and (trace['alerts'] or stats['rebalance']['count']['intraday_risk']):
        raise ValueError('The daily strategy issued a protection alert or traded off schedule')
    return stats,account,trace


def screen(rows,parent,plans,slip,opts,start,stop):
    engine=make_daily_replay()
    return {n:play(rows,parent,p,slip,opts,start,stop,engine)[0] for n,p in plans.items()}


def readings(plan, prices):
    log_close = {s:{d:math.log(v) for d,v in seq.items()} for s,seq in prices.items()}
    trend,vol,rally = {},{},{}
    for day,raw in plan.items():
        if sum(raw.values()) < 2.2:
            continue
        t=dt.date.fromisoformat(day)
        dates=[(t-dt.timedelta(days=i)).isoformat() for i in range(40)]
        for n in (10,20,40):
            if all(d in prices[BTC] for d in dates[:n]):
                trend[day,n]=prices[BTC][day] < fmean(prices[BTC][d] for d in dates[:n])
        for n in (10,20):
            active=[s for s,x in raw.items() if x>0.]
            if all(d in log_close[s] for s,d in product(active,dates[:n+1])):
                values=[sum(raw[s]*(log_close[s][a]-log_close[s][b]) for s in active)
                        for a,b in zip(dates[:n],dates[1:n+1])]
                vol[day,n]=stdev(values)
        for n in (1,3):
            before,then=dates[n],dates[n+5]
            rally[day,n]=all(then in log_close[s] and before in log_close[s] and
                            log_close[s][before]-log_close[s][then]>=math.log1p(.10) for s in ALTS)
    return trend,vol,rally


def apply_rule(plan, measures, shadow, rule):
    trends,volatilities,rallies = measures
    nav = [r['nav'] for r in shadow]
    index = {r['date']:i for i,r in enumerate(shadow)}
    proposed = plan.copy()
    for d,row in plan.items():
        gross=sum(row.values())
        if gross==0. or gross<rule.minimum:
            continue
        cap=rule.cap
        key=d,rule.lookback
        if rule.family=='trend' and not trends.get(key):
            continue
        if rule.family=='volatility':
            vol=volatilities.get(key,0.)
            if vol<=rule.threshold:
                continue
            cap=max(rule.cap, math.floor(4*gross*rule.threshold/vol)/4.)
        if rule.family=='shadow':
            i=index.get(d,-1)
            if i<rule.lookback or nav[i]/nav[i-rule.lookback]>1.-rule.threshold:
                continue
            if rule.rally and not rallies.get(key):
                continue
        if gross>cap:
            proposed[d]={s:x*cap/gross for s,x in row.items()}
    return proposed


def run(folder):
    frozen,references,validation = (json.loads((SOURCE/n).read_bytes()) for n in
                                    ('candidate.json','results.json','validation_protocol.json'))
    for n,h in {**references['evidence_sha256'],**frozen['evidence_sha256']}.items():
        if study.sha(SOURCE/n)!=h:
            raise ValueError(f'Frozen percentile evidence changed: {n}')
    original,parent,_,prices,hourly,opts,_,anchors,inputs,btc_data=study.read_inputs()
    dates,costs=original['windows'],original['slippage']
    if dt.datetime.fromisoformat(dates['full'][1]+'+00:00')>=dt.datetime.fromisoformat(validation['first_decision_utc']):
        raise ValueError('Research overlaps the registered validation window')
    base=json.loads((SOURCE/'targets.json').read_bytes())
    config=grid()
    saved=[SOURCE/n for n in ('candidate.json','results.json','validation_protocol.json','targets.json')]
    protocol=dict(id='jm7-btc-no-intraday', baseline=frozen['id'], controls=[HOURLY,DAILY], sample='Previously seen',
                  windows=dates,slippage=costs,**opts, new_execution_settings=dict(hourly_guards=False, daily_close_utc='20:00',
                  marks_and_margin='hourly',funding='actual timestamps'), rules={n:p._asdict() for n,p in config.items()},
                  omission=refine.EARLY, selection='Full daily benchmark +0.10 both costs and positive gains in each later window; prefer positive January-restored gain and then worst-cost 2022 gain.',
                  btc_input_sha256=btc_data,source_sha256={**inputs,**{p.relative_to(study.jm7.ROOT).as_posix():study.sha(p) for p in saved}},
                  code_sha256={Path(p).name:study.sha(p) for p in (__file__,study.__file__,refine.__file__,study.book.__file__,
                             study.book.original.__file__,study.jm7.hourly_risk.__file__,study.jm7.intraday.__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol)
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,x)) for w,x in dates.items()}
    frames={w:{s:[r for r in rs if start<=r[0]<stop] for s,rs in hourly.items()} for w,(start,stop) in intervals.items()}
    observed = readings(base,prices)
    original_opts={**opts,**anchors}
    daily_opts={**original_opts,'drop':None}
    hour_engine,daily_engine=study.book.make_replay(),make_daily_replay()
    metrics,plans,shadows={},{},{}

    def do(w,c,plan,engine=daily_engine,daily=True):
        return play(frames[w],parent,plan,costs[c],daily_opts if daily else original_opts,*intervals[w],engine,daily=daily)

    for w in intervals:
        metrics[w],plans[w],shadows[w]={},{},{}
        for c in costs:
            hours,book,trace=do(w,c,base,hour_engine,False)
            if canonical(dict(account=book,risk=trace))!=(SOURCE/f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'Hourly benchmark differs: {w}/{c}')
            bare,book,trace=do(w,c,base)
            if book['status']!='complete':
                save(f'{w}_{c}_ablation.json',dict(account=book,risk=trace))
                raise ValueError(f'Unprotected ledger ended early: {w}/{c}')
            save(f'{w}_{c}_ablation.json',dict(account=book,risk=trace))
            metrics[w][c]={HOURLY:hours,DAILY:bare}
            shadows[w][c]=book['ledger']
            plans[w][c]={n:apply_rule(base,observed,book['ledger'],p) for n,p in config.items()}
    print('Isolated ablation finished; full Calmar', {c:metrics['full'][c][DAILY]['metrics']['calmar'] for c in costs},flush=True)

    def gain(w,c,n,reference=DAILY):
        group=metrics[w][c]
        return group[n].get('metrics',{}).get('calmar',float('-inf'))-group[reference]['metrics']['calmar']

    def worst(w,n,reference=DAILY):
        return min(gain(w,c,n,reference) for c in costs)

    def submit(pool,w,c,group):
        return pool.submit(screen,frames[w],parent,group,costs[c],daily_opts,*intervals[w])

    with ProcessPoolExecutor(max_workers=5) as pool:
        jobs={(w,c):submit(pool,w,c,plans[w][c]) for w in intervals for c in costs}
        for (w,c),job in jobs.items():
            metrics[w][c].update(job.result())
        viable=[n for n in config if all(math.isfinite(worst(w,n)) for w in intervals)]
        ranked=sorted(viable,key=lambda n:(worst('since2022',n),worst('full',n)),reverse=True)
        candidates=[n for n in ranked if worst('full',n)>=study.jm7.jm7.MIN_GAIN
                    and all(worst(w,n)>0. for w in intervals if w!='full')]
        maximum=max(viable,key=lambda n:worst('full',n))
        low_risk=min(viable,key=lambda n:max(metrics['full'][c][n]['metrics']['drawdown'] for c in costs))
        restored={c:{n:{d:base[d] if refine.EARLY[0]<=d<=refine.EARLY[1] else row for d,row in plans['full'][c][n].items()}
                   for n in dict.fromkeys([*candidates,maximum,low_risk])} for c in costs}
        jobs={c:submit(pool,'full',c,restored[c]) for c in costs}
        january={c:job.result() for c,job in jobs.items()}
        robust=[n for n in candidates if all(january[c][n].get('metrics',{}).get('calmar',float('-inf'))
                    > metrics['full'][c][DAILY]['metrics']['calmar'] for c in costs)]
        beats_hourly=[n for n in robust if worst('full',n,HOURLY)>=study.jm7.jm7.MIN_GAIN
                      and all(worst(w,n,HOURLY)>0. for w in intervals if w!='full')]
        selected=(beats_hourly or robust or candidates or [maximum])[0]
        print('Selected',selected,'of',len(viable),'completed',flush=True)
        checks,episodes={},{}
        for c in costs:
            plan=plans['full'][c][selected]
            days=[r['date'] for r in shadows['full'][c]]
            episodes[c]=study.episodes({d:{BTC:float(row!=base[d])} for d,row in plan.items()},days)
            omissions={str(i):{d:base[d] if d in stage else row for d,row in plan.items()}
                       for i,stage in enumerate(episodes[c])}
            checks[c]=submit(pool,'full',c,omissions)
        audit={c:job.result() for c,job in checks.items()}

    cutoff=dates['since2022'][0][:10]
    early=lambda items:{d:row for d,row in items.items() if d<cutoff}
    prior_base=early(base)
    prior_measures=readings(prior_base,{s:early(p) for s,p in prices.items()})
    start,stop=intervals['full']
    cut=intervals['since2022'][0]
    clipped={s:[r for r in rows if r[0]<cut] for s,rows in frames['full'].items()}
    for c,slip in costs.items():
        _,shadow,_=play(clipped,parent,base,slip,daily_opts,start,cut,daily_engine)
        phase_prefix=apply_rule(prior_base,prior_measures,shadow['ledger'],config[selected])
        if phase_prefix!=early(plans['full'][c][selected]):
            raise ValueError(f'Future data changed historical targets: {c}')
        _,prefix,_=play(clipped,parent,phase_prefix,slip,daily_opts,start,cut,daily_engine)
        for w in intervals:
            targets=plans[w][c][selected]
            result,book,trace=do(w,c,targets)
            if result!=metrics[w][c][selected]:
                raise ValueError(f'Daily replay did not reproduce: {w}/{c}')
            if w=='full' and (prefix['ledger']!=[r for r in book['ledger'] if r['date']<=cutoff] or
                             prefix['fills']!=[r for r in book['fills'] if r['timestamp']<cut]):
                raise ValueError(f'Future data changed earlier daily executions: {c}')
            save(f'{w}_{c}_selected.json',dict(account=book,risk=trace))
    save('targets.json',{w:{c:plans[w][c][selected] for c in costs} for w in intervals})
    delta=lambda ref:{w:{c:gain(w,c,selected,ref) for c in costs} for w in intervals}
    result=dict(selected=selected,parameters=config[selected]._asdict(),best_full=maximum,lowest_drawdown=low_risk,
                daily_candidates=candidates,january_robust=robust,above_hourly=beats_hourly,evaluation=metrics,
                january_retained_no_guards=january,stages=episodes,stage_restorations=audit,
                gains_against_hourly=delta(HOURLY),gains_against_ablation=delta(DAILY),
                evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')})
    save('results.json',result)
    print(folder,result['gains_against_hourly'],result['gains_against_ablation'],flush=True)


if __name__=='__main__':
    folder=study.ROOT/('no_intraday_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
