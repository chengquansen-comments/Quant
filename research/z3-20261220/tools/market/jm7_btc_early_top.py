"""Test daily early exits before the frozen JM7-BTC equity-loss controls."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean, median
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger_reversal as indicators
from . import jm7_btc as study
from . import jm7_btc_daily_tail as tail
from . import jm7_btc_no_intraday as prior
from . import jm7_btc_refine as refine


SOURCE = study.ROOT / 'daily_tail_20261129T105541_527389Z'
BASE, RAW, BTC, ALTS = 'daily_tail', 'no_guards', study.BTC, study.ALTS
EPS = 1e-9


class Rule(NamedTuple):
    signal: str
    scope: str
    threshold: float
    cap: float
    hold: int

    def label(self):
        return f'{self.signal}-{self.scope}-{self.threshold:g}-{self.cap:g}-{self.hold}'


def grid():
    signals = [('rsi', k, t) for k,t in product(('btc','alts','two'),(4.,6.,8.))]
    signals += [('stall','btc',t) for t in (.04,.07,.10)]
    signals += [('rejection',k,t) for k,t in product(('btc','two'),(.025,.04))]
    cases = [Rule(*signal,cap,hold) for signal,cap,hold in product(signals,(1.4,1.9),(1,3))]
    cases += [Rule(*signal,0.,1) for signal in (('rsi','two',6.),('stall','btc',.07),('rejection','two',.04))]
    return {r.label():r for r in cases}


def daily_bars(prices):
    four,_=study.jm7.prior.inputs.load_market()
    out={s:list(study.jm7.jm6.bollinger.daily_bars(s,four[s])) for s in ALTS}
    tape=json.loads(study.jm7.prior.btc.SPOT.read_bytes())
    out[BTC]=[(d.isoformat(),close,float(raw[2]),low,volume) for (d,_,close,low,volume,_),raw in
              zip(study.jm7.jm6.anchors.tape(tape),tape['klines'],strict=True)]
    if any(prices[s].get(d)!=close for s,rows in out.items() for d,close,*_ in rows):
        raise ValueError('Daily observations differ from frozen close anchors')
    return out


def observations(bars, raw_targets, states):
    closes={s:{r[0]:r[1] for r in rows} for s,rows in bars.items()}
    rsi,wick,near_high={},{},{}
    for s,rows in bars.items():
        own=indicators.features(rows)
        rsi[s],wick[s],near_high[s]={},{},{}
        for i,(day,close,high,low,volume) in enumerate(rows):
            if i<20:
                continue
            recent=rows[i-20:i]
            near_high[s][day]=close>=.97*max(r[1] for r in recent)
            if (high>=.995*max(r[2] for r in recent) and volume>=1.2*median(r[4] for r in recent)
                    and close<=(high+low)/2.):
                wick[s][day]=1.-close/high
            if i<30 or day not in own or close<=rows[i-1][1] or close<.98*max(r[1] for r in recent):
                continue
            peak=max(rows[i-30:i-4],key=lambda r:r[1])
            if close>peak[1] and peak[0] in own and own[peak[0]].rsi>=65.:
                rsi[s][day]=own[peak[0]].rsi-own[day].rsi
    stall,allowed={},set()
    for d,weights in raw_targets.items():
        if states[d]!='normal' or sum(weights.values())<2.2:
            continue
        date=dt.date.fromisoformat(d)
        yesterday,three,five=((date-dt.timedelta(days=n)).isoformat() for n in (1,3,5))
        if not all(d in closes[s] and yesterday in closes[s] and five in closes[s] and three in closes[s] for s in (BTC,*ALTS)):
            continue
        if any(closes[s][d]/closes[s][five]<1.10 or closes[s][d]/closes[s][yesterday]<=.95 for s in ALTS):
            continue
        allowed.add(d)
        if near_high[BTC].get(d,False) and closes[BTC][d]/closes[BTC][yesterday]<=1.015:
            alt=fmean(math.log(closes[s][d]/closes[s][three]) for s in ALTS)
            stall[d]=math.expm1(alt-math.log(closes[BTC][d]/closes[BTC][three]))
    return closes, allowed, {'rsi':rsi,'rejection':wick,'stall':{BTC:stall}}


def caps(raw, states, data, rule):
    closes,allowed,readings=data
    picked=(BTC,) if rule.scope=='btc' else (ALTS if rule.scope=='alts' else (BTC,*ALTS))
    needed=2 if rule.scope=='two' else 1
    limits={}
    remaining,reference,previous=0,0.,False
    for d,row in sorted(raw.items()):
        if states[d]!='normal' or sum(row.values())<2.2 or d not in closes[BTC]:
            remaining,previous=0,False
            continue
        fires=d in allowed and sum(readings[rule.signal][s].get(d,-math.inf)>=rule.threshold for s in picked)>=needed
        close=closes[BTC][d]
        if remaining and close>reference*1.03:
            remaining=0
        if fires and not previous and not remaining:
            remaining,reference=rule.hold,close
        if remaining:
            limits[d]=rule.cap
            remaining-=1
        previous=fires
    return limits


def overlay(plan,limits):
    result=plan.copy()
    for day,cap in limits.items():
        gross=sum(plan[day].values())
        if gross>cap:
            result[day]={s:x*cap/gross for s,x in plan[day].items()}
    return result


def changed_groups(original,changed,ledger):
    return study.episodes({d:{BTC:float(row!=original[d])} for d,row in changed.items()},[r['date'] for r in ledger])


def timing(warnings,late,shadow):
    positions={row['date']:i for i,row in enumerate(shadow)}
    unused=[dt.date.fromisoformat(span[0]) for span in late]
    outcomes,leads=[],[]
    for span in warnings:
        d=span[0]
        i=positions[d]
        for j,t in enumerate(unused):
            interval=(t-dt.date.fromisoformat(d)).days
            if 1<=interval<=7:
                leads.append(dict(early=d,late=t.isoformat(),days=interval))
                unused.pop(j)
                break
        if i+3<len(shadow):
            path=[r['nav']/shadow[i]['nav']-1. for r in shadow[i+1:i+4]]
            outcomes.append(dict(date=d,minimum_return=min(path),end_return=path[-1],hit=min(path)<=-.08))
    return dict(episodes=len(warnings),late_episodes=len(late),matched=leads,three_day_paths=outcomes,
                evaluated=len(outcomes),hits=sum(r['hit'] for r in outcomes),
                median_minimum=median(r['minimum_return'] for r in outcomes) if outcomes else None)


def run(folder):
    reference,old=(json.loads((SOURCE/n).read_bytes()) for n in ('results.json','protocol.json'))
    bare=json.loads((tail.SOURCE/'results.json').read_bytes())
    for root,result in ((SOURCE,reference),(tail.SOURCE,bare)):
        for n,h in result['evidence_sha256'].items():
            if study.sha(root/n)!=h:
                raise ValueError(f'Frozen daily ledger changed: {root.name}/{n}')
    _,parent,states,prices,hourly,opts,_,anchors,inputs,btc_data=study.read_inputs()
    if btc_data!=old['btc_input_sha256']:
        raise ValueError('Price input differs from the frozen study')
    untouched_path=prior.SOURCE/'targets.json'
    if study.sha(untouched_path)!=old['source_sha256'][untouched_path.relative_to(study.jm7.ROOT).as_posix()]:
        raise ValueError('Unprotected daily targets changed')
    untouched=json.loads(untouched_path.read_bytes())
    frozen=json.loads((SOURCE/'targets.json').read_bytes())
    dates,costs=old['windows'],old['slippage']
    validation=json.loads((prior.SOURCE/'validation_protocol.json').read_bytes())
    if dt.datetime.fromisoformat(dates['full'][1]+'+00:00')>=dt.datetime.fromisoformat(validation['first_decision_utc']):
        raise ValueError('Research overlaps the registered validation window')
    cases=grid()
    protocol=dict(id='jm7-btc-early-top',baseline=reference['selected'],sample='Previously seen',
                  windows=dates,slippage=costs,**opts,execution=old['new_execution_settings'],
                  rules={n:p._asdict() for n,p in cases.items()},fixed_omission=refine.EARLY,
                  diagnostic='Next 3 daily unprotected closes, 8% barrier. Match one early stage to one later stage within 7 days.',
                  selection='Require +0.10 in both full-cost ledgers, positive gains in each later window and after January restoration. Compare family leaders and all changing stages.',
                  source_sha256={**inputs,**{(r/n).relative_to(study.jm7.ROOT).as_posix():study.sha(r/n)
                                  for r,n in ((SOURCE,'results.json'),(SOURCE,'protocol.json'),(SOURCE,'targets.json'),
                                               (tail.SOURCE,'results.json'),(prior.SOURCE,'targets.json'))}},
                  btc_input_sha256=btc_data,code_sha256={Path(p).name:study.sha(p) for p in (__file__,study.__file__,prior.__file__,
                         tail.__file__,refine.__file__,indicators.__file__,study.jm7.jm6.bollinger.__file__,study.book.__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol)
    bars=daily_bars(prices)
    data=observations(bars,untouched,states)
    limits={n:caps(untouched,states,data,r) for n,r in cases.items()}
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,span)) for w,span in dates.items()}
    frames={w:{s:[r for r in rows if start<=r[0]<stop] for s,rows in hourly.items()} for w,(start,stop) in intervals.items()}
    opts={**opts,**anchors,'drop':None}
    engine=prior.make_daily_replay()
    evaluation,plans,shadows={},{},{}
    for w in intervals:
        evaluation[w],plans[w],shadows[w]={},{},{}
        for c,slip in costs.items():
            stats,book,trace=prior.play(frames[w],parent,frozen[w][c],slip,opts,*intervals[w],engine)
            if canonical(dict(account=book,risk=trace))!=(SOURCE/f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'Daily reference differs: {w}/{c}')
            shadows[w][c]=json.loads((tail.SOURCE/f'{w}_{c}_ablation.json').read_bytes())['account']['ledger']
            evaluation[w][c]={BASE:stats,RAW:bare['evaluation'][w][c][prior.DAILY]}
            plans[w][c]={n:overlay(frozen[w][c],lim) for n,lim in limits.items()}
    print('Replayed all eight frozen daily controls',flush=True)

    def gain(w,c,n):
        group=evaluation[w][c]
        return group[n].get('metrics',{}).get('calmar',float('-inf'))-group[BASE]['metrics']['calmar']

    def floor(w,n):
        return min(gain(w,c,n) for c in costs)

    def order(n):
        return min(floor(w,n) for w in intervals),floor('since2025',n),floor('full',n)

    def submit(pool,w,c,entries):
        return pool.submit(prior.screen,frames[w],parent,entries,costs[c],opts,*intervals[w])

    with ProcessPoolExecutor(max_workers=5) as pool:
        jobs={(w,c):submit(pool,w,c,plans[w][c]) for w in intervals for c in costs}
        for (w,c),job in jobs.items():
            evaluation[w][c].update(job.result())
            print(w,c,len(cases),'early-exit configurations replayed',flush=True)
        active=[n for n in cases if limits[n] and all(math.isfinite(floor(w,n)) for w in intervals)
                and any(plans['full'][c][n]!=frozen['full'][c] for c in costs)]
        eligible=sorted((n for n in active if floor('full',n)>=.10 and all(floor(w,n)>EPS for w in intervals if w!='full')),
                        key=order,reverse=True)
        best_full=max(active,key=lambda n:floor('full',n))
        family={k:max((n for n in active if cases[n].signal==k),key=order,default=None)
                for k in ('rsi','stall','rejection')}
        finalists=list(dict.fromkeys([*eligible,*[n for n in family.values() if n],best_full]))
        jan={c:{n:{d:frozen['full'][c][d] if refine.EARLY[0]<=d<=refine.EARLY[1] else row
                   for d,row in plans['full'][c][n].items()} for n in finalists} for c in costs}
        jobs={c:submit(pool,'full',c,jan[c]) for c in costs}
        january={c:job.result() for c,job in jobs.items()}
        robust=[n for n in eligible if all(january[c][n].get('metrics',{}).get('calmar',float('-inf'))
                    > evaluation['full'][c][BASE]['metrics']['calmar']+EPS for c in costs)]
        picked=(robust or eligible or sorted(finalists,key=order,reverse=True))[0]
        groups={c:changed_groups(frozen['full'][c],plans['full'][c][picked],shadows['full'][c]) for c in costs}
        jobs={c:submit(pool,'full',c,{str(i):{d:frozen['full'][c][d] if d in span else row
                  for d,row in plans['full'][c][picked].items()} for i,span in enumerate(groups[c])}) for c in costs}
        audit={c:job.result() for c,job in jobs.items()}
        alone=list(dict.fromkeys([picked,*[n for n in family.values() if n]]))
        jobs={(w,c):submit(pool,w,c,{n:overlay(untouched,limits[n]) for n in alone}) for w in intervals for c in costs}
        standalone={w:{c:jobs[w,c].result() for c in costs} for w in intervals}

    diagnostics={}
    for w in intervals:
        diagnostics[w]={}
        for c in costs:
            shadow=shadows[w][c]
            late=changed_groups(untouched,frozen[w][c],shadow)
            diagnostics[w][c]={n:timing(changed_groups(frozen[w][c],plans[w][c][n],shadow),late,shadow) for n in active}
    cutoff=dates['since2022'][0][:10]
    early=lambda p:{d:v for d,v in p.items() if d<cutoff}
    prefix_data=observations({s:[r for r in xs if r[0]<cutoff] for s,xs in bars.items()},early(untouched),states)
    if caps(early(untouched),states,prefix_data,cases[picked])!=early(limits[picked]):
        raise ValueError('Future observations changed a historical exit')
    start,_=intervals['full']
    cut=intervals['since2022'][0]
    clipped={s:[r for r in xs if r[0]<cut] for s,xs in frames['full'].items()}
    for c,slip in costs.items():
        _,part,_=prior.play(clipped,parent,early(plans['full'][c][picked]),slip,opts,start,cut,engine)
        for w in intervals:
            stats,book,trace=prior.play(frames[w],parent,plans[w][c][picked],slip,opts,*intervals[w],engine)
            if stats!=evaluation[w][c][picked]:
                raise ValueError(f'Early-exit replay changed: {w}/{c}')
            if w=='full' and (part['ledger']!=[r for r in book['ledger'] if r['date']<=cutoff] or
                             part['fills']!=[r for r in book['fills'] if r['timestamp']<cut]):
                raise ValueError(f'Future bars changed historical execution: {c}')
            save(f'{w}_{c}_selected.json',dict(account=book,risk=trace))
    save('targets.json',{w:{c:plans[w][c][picked] for c in costs} for w in intervals})
    save('signal_timing.json',diagnostics)
    result=dict(selected=picked,parameters=cases[picked]._asdict(),best_full=best_full,family_best=family,
                eligible=eligible,january_robust=robust,evaluation=evaluation,standalone=standalone,january_restoration=january,
                stages=groups,stage_restorations=audit,gains={w:{c:gain(w,c,picked) for c in costs} for w in intervals},
                evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')})
    save('results.json',result)
    print(folder,picked,result['gains'],'Jan robust',robust,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('early_top_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
