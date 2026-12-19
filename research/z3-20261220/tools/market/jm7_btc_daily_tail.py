"""Combine one-day and three-day risk controls without hourly trading."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_no_intraday as prior
from . import jm7_btc_refine as refine


SOURCE = study.ROOT / 'no_intraday_20261129T105201_105115Z'
HOURLY, DAILY = prior.HOURLY, prior.DAILY


class Rule(NamedTuple):
    one_day_loss: float
    one_day_cap: float
    three_day_cap: float
    priority: str

    def label(self):
        return f'one-{self.one_day_loss:g}-{self.one_day_cap:g}-three-{self.three_day_cap:g}-{self.priority}'


def grid():
    single = [Rule(loss,cap,0.,'single') for loss,cap in product((.075,.08,.085,.09),(1.7,1.9,2.1))]
    pairs = [Rule(.08,one,three,mode) for one,three,mode in product((1.7,1.9,2.1),(1.,1.4,1.7),('minimum','one_day_first'))]
    return {p.label():p for p in (*single,*pairs)}


def build_targets(base, measures, shadow, rule):
    one=prior.apply_rule(base,measures,shadow,prior.Rule('shadow',2.2,rule.one_day_cap,1,rule.one_day_loss,True))
    if rule.priority=='single':
        return one
    three=prior.apply_rule(base,measures,shadow,prior.Rule('shadow',2.2,rule.three_day_cap,3,.09,True))
    combined={}
    last=dt.date.min
    for day,row in sorted(base.items()):
        t=dt.date.fromisoformat(day)
        if one[day]!=row:
            last=t
        combined[day]=one[day] if rule.priority=='one_day_first' and (t-last).days<=3 else min(
            (one[day],three[day]),key=lambda r:sum(r.values()))
    return combined


def run(folder):
    source=json.loads((SOURCE/'results.json').read_bytes())
    copied=json.loads((SOURCE/'protocol.json').read_bytes())
    if any(study.sha(SOURCE/n)!=h for n,h in source['evidence_sha256'].items()):
        raise ValueError('Frozen daily comparison changed')
    if any(study.sha(Path(__file__).with_name(n))!=h for n,h in copied['code_sha256'].items()):
        raise ValueError('Frozen daily comparison code changed')
    _,parent,_,prices,hourly,opts,_,anchors,inputs,btc=study.read_inputs()
    if btc!=copied['btc_input_sha256']:
        raise ValueError('BTC market input changed')
    base_path=prior.SOURCE/'targets.json'
    base=json.loads(base_path.read_bytes())
    if study.sha(base_path)!=copied['source_sha256'][base_path.relative_to(study.jm7.ROOT).as_posix()]:
        raise ValueError('Frozen day targets changed')
    cases=grid()
    dates,costs=copied['windows'],copied['slippage']
    protocol=dict(id='jm7-btc-daily-tail',controls=[HOURLY,DAILY],sample='Previously seen',windows=dates,slippage=costs,
                  **opts,new_execution_settings=copied['new_execution_settings'],rules={n:r._asdict() for n,r in cases.items()},
                  omission=refine.EARLY,selection='Full +0.10 at both costs and positive all later windows versus ablation. Prefer remaining gains after January restoration, then full gains against hourly.',
                  source_sha256={**copied['source_sha256'],**{(SOURCE/n).relative_to(study.jm7.ROOT).as_posix():study.sha(SOURCE/n)
                                  for n in ('protocol.json','results.json')}},btc_input_sha256=btc,
                  code_sha256={**copied['code_sha256'],Path(__file__).name:study.sha(__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda name,value:atomic_write(folder/name,canonical(value))
    save('protocol.json',protocol)
    intervals={w:tuple(map(study.jm7.jm6.bollinger.to_stamp,z)) for w,z in dates.items()}
    frames={w:{s:[r for r in rs if i<=r[0]<j] for s,rs in hourly.items()} for w,(i,j) in intervals.items()}
    replay_opts={**opts,**anchors,'drop':None}
    measures=prior.readings(base,prices)
    shadows,plans,evaluation={},{},{}
    for w in intervals:
        shadows[w],plans[w],evaluation[w]={},{},{}
        for c in costs:
            shadow=json.loads((SOURCE/f'{w}_{c}_ablation.json').read_bytes())['account']['ledger']
            shadows[w][c]=shadow
            plans[w][c]={n:build_targets(base,measures,shadow,rule) for n,rule in cases.items()}
            evaluation[w][c]={n:source['evaluation'][w][c][n] for n in (DAILY,HOURLY)}

    def delta(w,c,n,ref):
        group=evaluation[w][c]
        return group[n].get('metrics',{}).get('calmar',float('-inf'))-group[ref]['metrics']['calmar']

    def minimum(w,n,ref):
        return min(delta(w,c,n,ref) for c in costs)

    def submit(pool,w,c,entries):
        return pool.submit(prior.screen,frames[w],parent,entries,costs[c],replay_opts,*intervals[w])

    with ProcessPoolExecutor(max_workers=5) as pool:
        futures={(w,c):submit(pool,w,c,plans[w][c]) for w in intervals for c in costs}
        for (w,c),job in futures.items():
            evaluation[w][c].update(job.result())
        tested=[n for n in cases if all(math.isfinite(minimum(w,n,DAILY)) for w in intervals)]
        eligible=sorted((n for n in tested if minimum('full',n,DAILY)>=.10 and all(minimum(w,n,DAILY)>0.
                         for w in intervals if w!='full')),key=lambda n:minimum('full',n,HOURLY),reverse=True)
        full_best=max(tested,key=lambda n:minimum('full',n,HOURLY))
        finalists=eligible or [full_best]
        audit_jobs={c:submit(pool,'full',c,{n:{d:base[d] if refine.EARLY[0]<=d<=refine.EARLY[1] else row
                     for d,row in plans['full'][c][n].items()} for n in finalists}) for c in costs}
        early={c:job.result() for c,job in audit_jobs.items()}
        robust=[n for n in eligible if all(early[c][n]['metrics']['calmar']>evaluation['full'][c][DAILY]['metrics']['calmar']
                                        for c in costs)]
        selected=(robust or finalists)[0]
        groups,revert={},{}
        for c in costs:
            plan=plans['full'][c][selected]
            groups[c]=study.episodes({d:{study.BTC:float(row!=base[d])} for d,row in plan.items()},
                                      [r['date'] for r in shadows['full'][c]])
            revert[c]=submit(pool,'full',c,{str(i):{d:base[d] if d in stage else row for d,row in plan.items()}
                         for i,stage in enumerate(groups[c])})
        stage={c:job.result() for c,job in revert.items()}

    engine=prior.make_daily_replay()
    cutoff=dates['since2022'][0][:10]
    cut=intervals['since2022'][0]
    start,_=intervals['full']
    clipped={s:[r for r in series if r[0]<cut] for s,series in frames['full'].items()}
    before=lambda rows:{d:v for d,v in rows.items() if d<cutoff}
    early_measures=prior.readings(before(base),{s:before(p) for s,p in prices.items()})
    for c,slip in costs.items():
        _,shadow,_=prior.play(clipped,parent,base,slip,replay_opts,start,cut,engine)
        target=build_targets(before(base),early_measures,shadow['ledger'],cases[selected])
        if target!=before(plans['full'][c][selected]):
            raise ValueError(f'Later prices changed the selected plan: {c}')
        _,part,_=prior.play(clipped,parent,target,slip,replay_opts,start,cut,engine)
        for w in intervals:
            measured,book,trace=prior.play(frames[w],parent,plans[w][c][selected],slip,replay_opts,*intervals[w],engine)
            if measured!=evaluation[w][c][selected]:
                raise ValueError(f'Combined daily ledger did not reproduce: {w}/{c}')
            if w=='full' and (part['ledger']!=[r for r in book['ledger'] if r['date']<=cutoff] or
                             part['fills']!=[r for r in book['fills'] if r['timestamp']<cut]):
                raise ValueError(f'Later prices changed the historical ledger: {c}')
            save(f'{w}_{c}_selected.json',dict(account=book,risk=trace))
    save('targets.json',{w:{c:plans[w][c][selected] for c in costs} for w in intervals})
    gains=lambda ref:{w:{c:delta(w,c,selected,ref) for c in costs} for w in intervals}
    result=dict(selected=selected,parameters=cases[selected]._asdict(),eligible=eligible,january_robust=robust,best_full=full_best,
                gains_against_ablation=gains(DAILY),gains_against_hourly=gains(HOURLY),evaluation=evaluation,
                january_restoration=early,stages=groups,stage_restorations=stage,
                evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')})
    save('results.json',result)
    print(folder, selected, result['gains_against_hourly'], 'Jan robust',robust,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('daily_tail_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
