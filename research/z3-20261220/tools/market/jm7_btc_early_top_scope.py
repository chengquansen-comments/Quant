"""Retest early-top indicators with slower or no separate rally gate."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_early_top as early


def allowed(raw, states, closes, gate):
    days=set()
    for d,row in raw.items():
        if states[d]!='normal' or sum(row.values())<2.2:
            continue
        t=dt.date.fromisoformat(d)
        before=(t-dt.timedelta(days=1)).isoformat()
        if any(d not in closes[s] or before not in closes[s] or closes[s][d]/closes[s][before]<=.95 for s in early.ALTS):
            continue
        if gate=='rally20':
            start=(t-dt.timedelta(days=20)).isoformat()
            if any(start not in closes[s] for s in early.ALTS) or fmean(
                    math.log(closes[s][d]/closes[s][start]) for s in early.ALTS)<math.log1p(.15):
                continue
        days.add(d)
    return days


def run(folder):
    source=early.SOURCE
    reference,old=(json.loads((source/n).read_bytes()) for n in ('results.json','protocol.json'))
    if any(study.sha(source/n)!=h for n,h in reference['evidence_sha256'].items()):
        raise ValueError('Frozen daily study changed')
    _,parent,states,prices,hourly,opts,_,anchors,refs,funding=study.read_inputs()
    if old['btc_input_sha256']!=funding:
        raise ValueError('Frozen BTC prices changed')
    path=early.prior.SOURCE/'targets.json'
    if study.sha(path)!=old['source_sha256'][path.relative_to(study.jm7.ROOT).as_posix()]:
        raise ValueError('Frozen unprotected day targets changed')
    raw=json.loads(path.read_bytes())
    baseline=json.loads((source/'targets.json').read_bytes())
    book_source=early.tail.SOURCE
    ablation=json.loads((book_source/'results.json').read_bytes())
    signals=[('rsi',scope,t) for scope,t in product(('btc','alts'),(4.,6.))]
    signals += [('rsi','two',4.),('rejection','btc',.025),('rejection','two',.025)]
    cases={}
    for gate,signal,hold in product(('none','rally20'),signals,(1,3)):
        rule=early.Rule(*signal,1.7,hold)
        cases[f'{gate}-{rule.label()}']=(gate,rule)
    dates,costs=old['windows'],old['slippage']
    protocol=dict(id='jm7-btc-early-top-scope',baseline=reference['selected'],sample='Previously seen',
                  windows=dates,slippage=costs,**opts,execution=old['new_execution_settings'],
                  rules={n:dict(gate=g,**r._asdict()) for n,(g,r) in cases.items()},
                  selection='Prefer +0.10 full and positive all later windows. Order by the worst dual-cost improvement across four windows. Both phase audits use the unaltered late protection as control.',
                  source_sha256={**refs,**{p.relative_to(study.jm7.ROOT).as_posix():study.sha(p) for p in
                           (source/'results.json',source/'protocol.json',source/'targets.json',path,book_source/'results.json')}},
                  btc_input_sha256=funding,code_sha256={Path(p).name:study.sha(p) for p in
                       (__file__,early.__file__,study.__file__,early.prior.__file__,early.indicators.__file__,study.book.__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol)
    bars=early.daily_bars(prices)
    closes,_,features=early.observations(bars,raw,states)
    gates={g:(closes,allowed(raw,states,closes,g),features) for g in ('none','rally20')}
    limits={n:early.caps(raw,states,gates[g],r) for n,(g,r) in cases.items()}
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,t)) for w,t in dates.items()}
    frames={w:{s:[r for r in xs if a<=r[0]<b] for s,xs in hourly.items()} for w,(a,b) in intervals.items()}
    opts={**opts,**anchors,'drop':None}
    base=early.BASE
    stats={w:{c:{base:reference['evaluation'][w][c][reference['selected']]} for c in costs} for w in intervals}
    plans={w:{c:{n:early.overlay(baseline[w][c],p) for n,p in limits.items()} for c in costs} for w in intervals}
    shadows={w:{} for w in intervals}
    for w in intervals:
        for c in costs:
            file=f'{w}_{c}_ablation.json'
            if study.sha(book_source/file)!=ablation['evidence_sha256'][file]:
                raise ValueError('Frozen unprotected shadow changed')
            shadows[w][c]=json.loads((book_source/file).read_bytes())['account']['ledger']

    def delta(w,c,n):
        group=stats[w][c]
        return group[n].get('metrics',{}).get('calmar',float('-inf'))-group[base]['metrics']['calmar']

    def floor(w,n):
        return min(delta(w,c,n) for c in costs)

    def rank(n):
        return min(floor(w,n) for w in intervals),floor('since2025',n),floor('full',n)

    def submit(pool,w,c,entries):
        return pool.submit(early.prior.screen,frames[w],parent,entries,costs[c],opts,*intervals[w])

    with ProcessPoolExecutor(max_workers=5) as pool:
        jobs={(w,c):submit(pool,w,c,plans[w][c]) for w in intervals for c in costs}
        for (w,c),job in jobs.items():
            stats[w][c].update(job.result())
        viable=[n for n in cases if limits[n] and all(math.isfinite(floor(w,n)) for w in intervals)
                and any(plans['full'][c][n]!=baseline['full'][c] for c in costs)]
        eligible=sorted((n for n in viable if floor('full',n)>=.10 and
                         all(floor(w,n)>early.EPS for w in intervals if w!='full')),key=rank,reverse=True)
        family={k:max((n for n in viable if cases[n][1].signal==k),key=rank,default=None) for k in ('rsi','rejection')}
        full_best=max(viable,key=lambda n:floor('full',n))
        selected=(eligible or sorted(viable,key=rank,reverse=True))[0]
        groups,replay={},{}
        for c in costs:
            plan=plans['full'][c][selected]
            shadow=shadows['full'][c]
            groups[c]=early.changed_groups(baseline['full'][c],plan,shadow)
            omits={str(i):{d:baseline['full'][c][d] if d in span else row for d,row in plan.items()}
                   for i,span in enumerate(groups[c])}
            omits['january']={d:baseline['full'][c][d] if early.refine.EARLY[0]<=d<=early.refine.EARLY[1] else row
                              for d,row in plan.items()}
            replay[c]=submit(pool,'full',c,omits)
        audits={c:job.result() for c,job in replay.items()}

    timing={w:{c:{n:early.timing(early.changed_groups(baseline[w][c],plans[w][c][n],shadows[w][c]),
                      early.changed_groups(raw,baseline[w][c],shadows[w][c]),shadows[w][c]) for n in viable}
                      for c in costs} for w in intervals}
    engine=early.prior.make_daily_replay()
    cutoff=dates['since2022'][0][:10]
    before=lambda rows:{d:row for d,row in rows.items() if d<cutoff}
    a,b,d=early.observations({s:[row for row in xs if row[0]<cutoff] for s,xs in bars.items()},before(raw),states)
    gate,rule=cases[selected]
    prefix=early.caps(before(raw),states,(a,allowed(before(raw),states,a,gate),d),rule)
    if prefix!=before(limits[selected]):
        raise ValueError('Future candles changed historical signals')
    for w in intervals:
        for c,slip in costs.items():
            m,book,trace=early.prior.play(frames[w],parent,plans[w][c][selected],slip,opts,*intervals[w],engine)
            if m!=stats[w][c][selected]:
                raise ValueError(f'Broader signal ledger changed: {w}/{c}')
            if w=='full':
                cut=intervals['since2022'][0]
                clip={s:[r for r in xs if r[0]<cut] for s,xs in frames[w].items()}
                _,part,_=early.prior.play(clip,parent,before(plans[w][c][selected]),slip,opts,intervals[w][0],cut,engine)
                if (part['ledger']!=[r for r in book['ledger'] if r['date']<=cutoff] or
                        part['fills']!=[r for r in book['fills'] if r['timestamp']<cut]):
                    raise ValueError('Future candles changed earlier executions')
            save(f'{w}_{c}_selected.json',dict(account=book,risk=trace))
    save('targets.json',{w:{c:plans[w][c][selected] for c in costs} for w in intervals})
    save('signal_timing.json',timing)
    gains={w:{c:delta(w,c,selected) for c in costs} for w in intervals}
    save('results.json',dict(selected=selected,eligible=eligible,best_full=full_best,family_best=family,
                             gains=gains,evaluation=stats,stages=groups,stage_restorations=audits,
                             evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')}))
    print(folder,selected,gains,eligible,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('early_top_scope_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
