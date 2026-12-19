"""Sweep BTC in bull substitutions and bear trend sleeves with causal daily risk replay."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_bear as bear
from . import jm7_btc_daily_tail as tail
from . import jm7_btc_early_top as early
from . import jm7_btc_early_top_scope as scope
from . import jm7_btc_rsi_allocation as allocation
from . import jm7_btc_rsi_exit as rsi
from . import jm7_btc_trend as trend


BASE, BTC, ALTS = 'rsi5-current-btc', study.BTC, study.ALTS
BULL, BEAR = .05, .75


def raw_plan(raw, parent, states, btc_prices, blocked, rule, bull_share, bear_cap):
    proposed=raw.copy()
    if bear_cap!=BEAR:
        sleeve=bear.build_targets(parent,states,{BTC:btc_prices},rule._replace(cap=bear_cap),blocked=blocked)
        for d,row in sleeve.items():
            if states[d]=='bear':
                proposed[d]=row
    if bull_share!=BULL:
        for d,row in raw.items():
            if states[d]!='normal' or row[BTC]<=0.:
                continue
            total=sum(parent[d].values())
            proposed[d]={**{s:parent[d][s]*(.85-bull_share) for s in ALTS},BTC:total*bull_share}
            if not math.isclose(sum(proposed[d].values()),sum(row.values()),abs_tol=1e-12):
                raise ValueError(f'Bull composition changed target gross: {d}')
    return proposed


def apply_absolute_caps(raw, reference, protected):
    adjusted=raw.copy()
    for day,row in protected.items():
        if row==reference[day]:
            continue
        if raw[day]==reference[day]:
            adjusted[day]=row
        else:
            cap, gross=sum(row.values()),sum(raw[day].values())
            if gross>cap:
                adjusted[day]={s:x*cap/gross for s,x in raw[day].items()}
    return adjusted


def exposure(account):
    days=account['ledger'][1:]
    held=[row for row in days if row['leverage'].get(BTC,0.)>1e-12]
    return dict(days_with_btc=len(held), days_observed=len(days),
                mean_nav_weight=fmean(row['leverage'].get(BTC,0.) for row in days) if days else None,
                mean_nav_weight_when_held=fmean(row['leverage'][BTC] for row in held) if held else None,
                mean_gross_share_when_held=fmean(row['leverage'][BTC]/row['gross_leverage'] for row in held) if held else None,
                maximum_nav_weight=max((row['leverage'][BTC] for row in held), default=0.))


def replay(rows,parent,raw,reference,measures,tail_rule,rsi_limits,slip,opts,start,stop,engine):
    shadow,book,_=early.prior.play(rows,parent,raw,slip,opts,start,stop,engine)
    if book['status']!='complete':
        return dict(status='shadow_margin_limit',shadow=shadow),None,None,None
    cap=tail.build_targets(reference,measures,book['ledger'],tail_rule)
    targets=early.overlay(apply_absolute_caps(raw,reference,cap),rsi_limits)
    stats,account,trace=early.prior.play(rows,parent,targets,slip,opts,start,stop,engine)
    stats['btc_exposure']=exposure(account)
    return stats,account,trace,targets


def screen(rows,parent,schemes,reference,measures,tail_rule,rsi_limits,slip,opts,start,stop):
    engine=early.prior.make_daily_replay()
    return {n:replay(rows,parent,p,reference,measures,tail_rule,rsi_limits,slip,opts,start,stop,engine)[0]
            for n,p in schemes.items()}


def run(folder):
    path=allocation.SOURCE
    record,history,history_protocol,validation=(json.loads((path/n).read_bytes()) for n in
                                   ('candidate.json','results.json','protocol.json','validation_protocol.json'))
    if any(study.sha(path/n)!=h for n,h in {**record['evidence_sha256'],**history['evidence_sha256']}.items()):
        raise ValueError('Frozen RSI baseline changed')
    rotation_path=early.prior.SOURCE
    raw_path=rotation_path/'targets.json'
    raw=json.loads(raw_path.read_bytes())
    if study.sha(raw_path)!=history_protocol['source_sha256'][raw_path.relative_to(study.jm7.ROOT).as_posix()]:
        raise ValueError('Frozen BTC targets changed')
    rotation_candidate=json.loads((rotation_path/'candidate.json').read_bytes())
    tail_result=json.loads((early.SOURCE/'results.json').read_bytes())
    tail_rule=tail.Rule(**tail_result['parameters'])
    bear_rule=bear.Rule(**rotation_candidate['parameters']['bear'])
    if bear_rule.cap!=BEAR:
        raise ValueError('Unexpected frozen bear maximum')
    expected=json.loads((path/'targets.json').read_bytes())
    _,parent,states,prices,hourly,opts,_,anchors,inputs,btc=study.read_inputs()
    if btc!=history_protocol['btc_input_sha256']:
        raise ValueError('Frozen market input has changed')
    blocked,more=trend.top_protection()
    dates,costs=history_protocol['windows'],history_protocol['slippage']
    if dt.datetime.fromisoformat(dates['full'][1]+'+00:00')>=dt.datetime.fromisoformat(validation['first_decision_utc']):
        raise ValueError('Exploration would overlap registered validation')
    bull={f'bull-{x:g}':(x,BEAR) for x in (0.,.025,.075,.10,.125,.15)}
    bear_choices={f'bear-{x:g}':(BULL,x) for x in (0.,.25,.375,.5,.625,.875,1.)}
    configs={BASE:(BULL,BEAR),**bull,**bear_choices}
    protocol=dict(id='jm7-btc-ratio',baseline=record['id'],sample='Previously seen',windows=dates,slippage=costs,
        **opts,execution=history_protocol['execution'],axes=('bull_share_of_original_gross','bear_cap_of_nav'),
        standalone=configs,baseline_daily_tail=tail_rule._asdict(),baseline_rsi=rsi.RULE._asdict(),
        selection='Full +0.10 at both costs, no 2022/2024 regression and positive 2025 gain. Rank by smallest difference across 4 windows; top 2 independently selected per branch for pairing.',
        restoration='Restore original BTC proportions to one contiguous raw target stage, recompute shadow NAV and rerun real account.',
        source_sha256={**inputs,**more,**{p.relative_to(study.jm7.ROOT).as_posix():study.sha(p) for p in
            (path/'candidate.json',path/'results.json',path/'targets.json',path/'validation_protocol.json',raw_path,
             early.SOURCE/'results.json',rotation_path/'candidate.json')}},btc_input_sha256=btc,
        code_sha256={**history_protocol['code_sha256'],**{Path(p).name:study.sha(p) for p in
                       (__file__,allocation.__file__,tail.__file__,bear.__file__,trend.__file__)}})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol)
    bars=early.daily_bars(prices)
    signals=allocation.features(bars,raw,states,())[0]
    measures=early.prior.readings(raw,prices)
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,period)) for w,period in dates.items()}
    frames={w:{s:[r for r in xs if lo<=r[0]<hi] for s,xs in hourly.items()} for w,(lo,hi) in intervals.items()}
    opts={**opts,**anchors,'drop':None}
    plans={n:raw_plan(raw,parent,states,prices[BTC],blocked,bear_rule,*r) for n,r in configs.items()}
    engine=early.prior.make_daily_replay()

    def submit(pool,w,c,mix):
        return pool.submit(screen,frames[w],parent,mix,raw,measures,tail_rule,signals,costs[c],opts,*intervals[w])

    def play(w,c,plan):
        return replay(frames[w],parent,plan,raw,measures,tail_rule,signals,costs[c],opts,*intervals[w],engine)

    evaluation={}
    for w in intervals:
        evaluation[w]={}
        for c in costs:
            stats,account,trace,targets=play(w,c,raw)
            if targets!=expected[w][c] or canonical(dict(account=account,risk=trace))!=(path/f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'Direct benchmark differs after recomputing the shadow book: {w}/{c}')
            evaluation[w][c]={BASE:stats}
    print('All eight RSI baselines reproduced with rebuilt shadow books',flush=True)

    def gain(w,c,n):
        row=evaluation[w][c]
        return row[n].get('metrics',{}).get('calmar',float('-inf'))-row[BASE]['metrics']['calmar']

    def worst(w,n):
        return min(gain(w,c,n) for c in costs)

    def rank(n):
        return min(worst(w,n) for w in intervals),worst('since2025',n),worst('full',n)

    def complete(n):
        return all(math.isfinite(worst(w,n)) for w in intervals)

    with ProcessPoolExecutor(max_workers=5) as pool:
        def evaluate(batch):
            tickets={(w,c):submit(pool,w,c,batch) for w in intervals for c in costs}
            for (w,c),task in tickets.items():
                evaluation[w][c].update(task.result())

        evaluate({n:p for n,p in plans.items() if n!=BASE})
        candidates=[sorted((n for n in group if complete(n)),key=rank,reverse=True) for group in (bull,bear_choices)]
        combined={f'{x}+{y}':(bull[x][0],bear_choices[y][1]) for x,y in product(candidates[0][:2],candidates[1][:2])}
        save('combination_selection.json',combined)
        cross={n:raw_plan(raw,parent,states,prices[BTC],blocked,bear_rule,*p) for n,p in combined.items()}
        if cross:
            evaluate(cross)
            plans.update(cross)
            configs.update(combined)
        viable=[n for n in configs if n!=BASE and complete(n)]
        eligible=sorted((n for n in viable if worst('full',n)>=.10 and worst('since2025',n)>early.EPS and
                        min(worst(w,n) for w in ('since2022','since2024'))>=-early.EPS),key=rank,reverse=True)
        best={k:max((n for n in group if complete(n)),key=rank,default=None) for k,group in
              (('bull',bull),('bear',bear_choices),('combined',combined))}
        chosen=(eligible or sorted(viable,key=rank,reverse=True))[0]
        days=sorted(d for d in prices[BTC] if dates['full'][0][:10]<=d<=dates['full'][1][:10])
        stages=study.episodes({d:{BTC:float(row!=raw[d])} for d,row in plans[chosen].items()},days)
        records={str(i):{d:raw[d] if d in span else row for d,row in plans[chosen].items()} for i,span in enumerate(stages)}
        tasks={c:submit(pool,'full',c,records) for c in costs}
        audits={c:task.result() for c,task in tasks.items()}

    start,_=intervals['full']; stop=intervals['since2022'][0]
    cutoff=dates['since2022'][0][:10]
    before=lambda x:{d:v for d,v in x.items() if d<cutoff}
    clipped={s:[r for r in xs if r[0]<stop] for s,xs in frames['full'].items()}
    prior_raw=before(raw)
    prior_parent=before(parent)
    prefix_raw=raw_plan(prior_raw,prior_parent,states,before(prices[BTC]),blocked,bear_rule,*configs[chosen])
    if prefix_raw!=before(plans[chosen]):
        raise ValueError('Future candles changed the historical BTC allocation')
    measures_short=early.prior.readings(prior_raw,{s:before(series) for s,series in prices.items()})
    earlier={}
    for c,slip in costs.items():
        _,book,_,target=replay(clipped,prior_parent,prefix_raw,prior_raw,measures_short,tail_rule,before(signals),
                              slip,opts,start,stop,engine)
        earlier[c]=(book,target)
    fixed_date_checks,targets={},{}
    for w in intervals:
        fixed_date_checks[w],targets[w]={},{}
        for c in costs:
            measured,account,trace,target=play(w,c,plans[chosen])
            if measured!=evaluation[w][c][chosen]:
                raise ValueError(f'BTC ratio ledger changed on rerun: {w}/{c}')
            if w=='full':
                short_book,short_targets=earlier[c]
                if (short_targets!=before(target) or short_book['ledger']!=[r for r in account['ledger'] if r['date']<=cutoff]
                        or short_book['fills']!=[r for r in account['fills'] if r['timestamp']<stop]):
                    raise ValueError('Future candles changed the daily protection or prior fills')
            targets[w][c]=target
            save(f'{w}_{c}_selected.json',dict(account=account,risk=trace))
            fixed=apply_absolute_caps(plans[chosen],raw,expected[w][c])
            metrics,book,_=early.prior.play(frames[w],parent,fixed,costs[c],opts,*intervals[w],engine)
            metrics['btc_exposure']=exposure(book)
            fixed_date_checks[w][c]=metrics
    save('targets.json',targets)
    save('raw_targets.json',plans[chosen])
    result=dict(selected=chosen,parameters=configs[chosen],family_best=best,eligible=eligible,evaluation=evaluation,
                fixed_risk_dates=fixed_date_checks,stages=stages,stage_restorations=audits,
                gains={w:{c:gain(w,c,chosen) for c in costs} for w in intervals},
                evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')})
    save('results.json',result)
    print(folder,chosen,result['gains'],'eligible',eligible,'best',best,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('btc_ratio_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
