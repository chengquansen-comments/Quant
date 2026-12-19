"""Test targeted cuts and mid-exposure RSI warnings against the frozen RSI exit."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_early_top as early
from . import jm7_btc_early_top_scope as scope
from . import jm7_btc_rsi_exit as rsi


SOURCE = study.ROOT / 'rsi_early_exit_20261129T111246_100754Z'
BASE = 'frozen-rsi5'


def redistribute(original, limited, donors, bias):
    """Keep the limited gross while changing which assets pay for the cut."""
    gross, cap = sum(original.values()), sum(limited.values())
    cut = gross-cap
    if cut <= 0. or not donors:
        return limited
    donor_size = sum(original[s] for s in donors)
    if donor_size <= 0.:
        return limited
    primary = min(cut,donor_size)
    secondary = cut-primary
    result = {}
    for s,x in original.items():
        removed = x*primary/donor_size if s in donors else (x*secondary/(gross-donor_size) if secondary else 0.)
        result[s] = (1.-bias)*limited[s]+bias*max(0.,x-removed)
    return result


def mid_events(raw, states, closes, rsi_values, minimum):
    previous, firings = False, []
    for d,row in sorted(raw.items()):
        gross=sum(row.values())
        if states[d]!='normal' or not minimum<=gross<2.2:
            previous=False
            continue
        before=(dt.date.fromisoformat(d)-dt.timedelta(days=1)).isoformat()
        if any(d not in closes[s] or before not in closes[s] or closes[s][d]/closes[s][before]<=.95 for s in early.ALTS):
            previous=False
            continue
        fires=any(rsi_values[s].get(d,-math.inf)>=rsi.RULE.threshold for s in early.ALTS)
        if fires and not previous:
            firings.append(d)
        previous=fires
    return firings


def features(bars, raw, states, starts):
    closes,_,values=early.observations(bars,raw,states)
    allowed=scope.allowed(raw,states,closes,'none')
    high=early.caps(raw,states,(closes,allowed,values),rsi.RULE)
    donors={d:{s for s in early.ALTS if values['rsi'][s].get(d,-math.inf)>=rsi.RULE.threshold} for d in high}
    mid={x:mid_events(raw,states,closes,values['rsi'],x) for x in starts}
    return high,donors,mid


def build(frozen, tail, signals, rule):
    bias, minimum, trim = rule
    _,donors,mid=signals
    target=frozen.copy()
    if bias:
        for d,selected in donors.items():
            target[d]=redistribute(tail[d],frozen[d],selected,bias)
            if not math.isclose(sum(target[d].values()),sum(frozen[d].values()),abs_tol=1e-12):
                raise ValueError(f'Unequal gross in the targeted-leg comparison on {d}')
    if minimum:
        for d in mid[minimum]:
            target[d]={s:x*(1.-trim) for s,x in target[d].items()}
    return target


def run(folder):
    record,archived,prior_protocol,validation=(json.loads((SOURCE/n).read_bytes()) for n in
                        ('candidate.json','results.json','protocol.json','validation_protocol.json'))
    if any(study.sha(SOURCE/n)!=h for n,h in {**record['evidence_sha256'],**archived['evidence_sha256']}.items()):
        raise ValueError('Frozen RSI evidence changed')
    old_raw=early.prior.SOURCE/'targets.json'
    old_tail=early.SOURCE/'targets.json'
    for p in (old_raw,old_tail):
        if study.sha(p)!=prior_protocol['source_sha256'][p.relative_to(study.jm7.ROOT).as_posix()]:
            raise ValueError(f'Frozen base weights changed: {p}')
    raw, tail, frozen=(json.loads(p.read_bytes()) for p in (old_raw,old_tail,SOURCE/'targets.json'))
    _,parent,states,prices,hourly,opts,_,anchors,inputs,btc=study.read_inputs()
    if btc!=prior_protocol['btc_input_sha256']:
        raise ValueError('Frozen market inputs changed')
    dates,costs=prior_protocol['windows'],prior_protocol['slippage']
    if dt.datetime.fromisoformat(dates['full'][1]+'+00:00')>=dt.datetime.fromisoformat(validation['first_decision_utc']):
        raise ValueError('Research overlaps the registered validation')
    starts=(1.4,1.7,1.9)
    a={f'targeted-{bias:g}':(bias,0.,0.) for bias in (.5,1.)}
    b={f'mid-{g:g}-{cut:g}':(0.,g,cut) for g,cut in product(starts,(.125,.2,.25))}
    cases={**a,**b}
    protocol=dict(id='jm7-btc-rsi-allocation',baseline=record['id'],sample='Previously seen',windows=dates,slippage=costs,
        **opts,execution=prior_protocol['execution'],rules=cases,fields=('bias','minimum','trim'),
        selection='At least +0.10 full, no regression in other windows and a strictly positive 2025 gain at both costs. Rank by smallest gain across all windows. Combine two best distinct paths per branch.',
        btc_input_sha256=btc,source_sha256={**inputs,**{p.relative_to(study.jm7.ROOT).as_posix():study.sha(p) for p in
            (old_raw,old_tail,SOURCE/'candidate.json',SOURCE/'results.json',SOURCE/'targets.json',SOURCE/'protocol.json')}},
        code_sha256={**prior_protocol['code_sha256'],Path(__file__).name:study.sha(__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol)
    bars=early.daily_bars(prices)
    signals=features(bars,raw,states,starts)
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,ds)) for w,ds in dates.items()}
    frames={w:{s:[r for r in xs if lo<=r[0]<hi] for s,xs in hourly.items()} for w,(lo,hi) in intervals.items()}
    opts={**opts,**anchors,'drop':None}
    engine=early.prior.make_daily_replay()

    def play(w,c,target):
        return early.prior.play(frames[w],parent,target,costs[c],opts,*intervals[w],engine)

    def submit(pool,w,c,plans):
        return pool.submit(early.prior.screen,frames[w],parent,plans,costs[c],opts,*intervals[w])

    evaluation={}
    for w in intervals:
        evaluation[w]={}
        for c in costs:
            m,account,trace=play(w,c,frozen[w][c])
            if canonical(dict(account=account,risk=trace))!=(SOURCE/f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'Direct RSI benchmark failed to reproduce: {w}/{c}')
            if early.overlay(tail[w][c],signals[0])!=frozen[w][c]:
                raise ValueError(f'RSI event path changed: {w}/{c}')
            evaluation[w][c]={BASE:m}

    def gain(w,c,n):
        group=evaluation[w][c]
        return group[n].get('metrics',{}).get('calmar',float('-inf'))-group[BASE]['metrics']['calmar']

    def worst(w,n):
        return min(gain(w,c,n) for c in costs)

    def rank(n):
        return min(worst(w,n) for w in intervals),worst('since2025',n),worst('full',n)

    with ProcessPoolExecutor(max_workers=5) as pool:
        def screen(entries):
            jobs={(w,c):submit(pool,w,c,{n:build(frozen[w][c],tail[w][c],signals,r) for n,r in entries.items()})
                  for w in intervals for c in costs}
            for (w,c),job in jobs.items():
                evaluation[w][c].update(job.result())

        screen(cases)
        pair_choices=[]
        for group in (a,b):
            paths={}
            for n in sorted(group,key=rank,reverse=True):
                plan=build(frozen['full']['main'],tail['full']['main'],signals,group[n])
                key=canonical(plan)
                if plan!=frozen['full']['main'] and all(math.isfinite(worst(w,n)) for w in intervals):
                    paths.setdefault(key,n)
            pair_choices.append(list(paths.values())[:2])
        combined={f'{n}+{m}':(a[n][0],*b[m][1:]) for n,m in product(*pair_choices)}
        save('combined_selection.json',combined)
        if combined:
            screen(combined)
            cases.update(combined)
        viable=[n for n,p in cases.items() if all(math.isfinite(worst(w,n)) for w in intervals)
                and build(frozen['full']['main'],tail['full']['main'],signals,p)!=frozen['full']['main']]
        eligible=sorted((n for n in viable if worst('full',n)>=.10 and worst('since2025',n)>early.EPS
                         and all(worst(w,n)>=-early.EPS for w in ('since2022','since2024'))),key=rank,reverse=True)
        best={label:max((n for n in group if n in viable),key=rank,default=None) for label,group in
              (('targeted',a),('mid',b),('combined',combined))}
        selected=(eligible or sorted(viable,key=rank,reverse=True))[0]
        checks,stages={},{}
        old_engine=early.prior.make_daily_replay()
        for c in costs:
            _,account,_=early.prior.play(frames['full'],parent,raw,costs[c],opts,*intervals['full'],old_engine)
            plan=build(frozen['full'][c],tail['full'][c],signals,cases[selected])
            stages[c]=early.changed_groups(frozen['full'][c],plan,account['ledger'])
            checks[c]=submit(pool,'full',c,{str(i):{d:frozen['full'][c][d] if d in span else row for d,row in plan.items()}
                                           for i,span in enumerate(stages[c])})
        audits={c:job.result() for c,job in checks.items()}

    cutoff=dates['since2022'][0][:10]
    before=lambda x:{d:v for d,v in x.items() if d<cutoff}
    short=features({s:[r for r in rows if r[0]<cutoff] for s,rows in bars.items()},before(raw),states,starts)
    for c in costs:
        base=frozen['full'][c]; parent_plan=tail['full'][c]
        if build(before(base),before(parent_plan),short,cases[selected])!=before(build(base,parent_plan,signals,cases[selected])):
            raise ValueError('Historical allocation changed on a truncated candle prefix')
    chosen,diagnostics={},{}
    for w in intervals:
        chosen[w],diagnostics[w]={},{}
        for c in costs:
            plan=build(frozen[w][c],tail[w][c],signals,cases[selected])
            m,account,trace=play(w,c,plan)
            if m!=evaluation[w][c][selected]:
                raise ValueError(f'Allocation replay changed: {w}/{c}')
            if w=='full':
                stop=intervals['since2022'][0]
                first=intervals[w][0]
                rows={s:[r for r in seq if r[0]<stop] for s,seq in frames[w].items()}
                _,prefix,_=early.prior.play(rows,parent,before(plan),costs[c],opts,first,stop,engine)
                if (prefix['ledger']!=[r for r in account['ledger'] if r['date']<=cutoff]
                        or prefix['fills']!=[r for r in account['fills'] if r['timestamp']<stop]):
                    raise ValueError(f'Future inputs changed earlier executions: {c}')
            chosen[w][c]=plan
            save(f'{w}_{c}_selected.json',dict(account=account,risk=trace))
            _,shadow,_=play(w,c,raw)
            diagnostics[w][c]={n:early.timing(early.changed_groups(frozen[w][c],build(frozen[w][c],tail[w][c],signals,cases[n]),shadow['ledger']),
                    early.changed_groups(raw,frozen[w][c],shadow['ledger']),shadow['ledger'])
                    for n in dict.fromkeys([selected,*[v for v in best.values() if v]])}
    save('targets.json',chosen)
    save('signal_timing.json',diagnostics)
    result=dict(selected=selected,parameters=cases[selected],eligible=eligible,family_best=best,
                evaluation=evaluation,stages=stages,stage_restorations=audits,
                gains={w:{c:gain(w,c,selected) for c in costs} for w in intervals},
                evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')})
    save('results.json',result)
    print(folder,selected,result['gains'],'eligible',eligible,'best',best,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('rsi_allocation_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
