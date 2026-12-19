"""Reproduce the five-point RSI early exit and its adjacent exposure limits."""
import datetime as dt
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_early_top as early
from . import jm7_btc_early_top_scope as scope


SOURCE = study.ROOT / 'early_top_scope_20261129T110703_934445Z'
RULE = early.Rule('rsi','alts',5.,1.7,1)


def run(folder):
    archived,observed,protocol = (json.loads((SOURCE/n).read_bytes()) for n in
                                  ('results.json','rsi5_results.json','protocol.json'))
    if not observed['qualifies'] or any(study.sha(SOURCE/n)!=h for n,h in archived['evidence_sha256'].items()):
        raise ValueError('Frozen RSI source changed')
    _,parent,states,prices,hourly,opts,_,anchors,inputs,btc=study.read_inputs()
    if btc!=protocol['btc_input_sha256']:
        raise ValueError('BTC candles changed')
    raw_path=early.prior.SOURCE/'targets.json'
    if study.sha(raw_path)!=protocol['source_sha256'][raw_path.relative_to(study.jm7.ROOT).as_posix()]:
        raise ValueError('Frozen day targets changed')
    raw=json.loads(raw_path.read_bytes())
    base=json.loads((early.SOURCE/'targets.json').read_bytes())
    expected=json.loads((SOURCE/'rsi5_targets.json').read_bytes())
    dates,costs=protocol['windows'],protocol['slippage']
    protocol_new=dict(id='jm7-btc-rsi-early-exit',rule=RULE._asdict(),rally_gate='none',
        baseline=protocol['baseline'],sample='Previously seen',windows=dates,slippage=costs,**opts,
        execution=protocol['execution'],neighbor_caps=(1.6,1.8),btc_input_sha256=btc,
        source_sha256={**inputs,**{p.relative_to(study.jm7.ROOT).as_posix():study.sha(p) for p in
            (raw_path,early.SOURCE/'targets.json',SOURCE/'protocol.json',SOURCE/'results.json',SOURCE/'rsi5_protocol.json',
             SOURCE/'rsi5_results.json',SOURCE/'rsi5_targets.json',SOURCE/'focused_results.json')}},
        code_sha256={**protocol['code_sha256'],Path(__file__).name:study.sha(__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    save=lambda n,x:atomic_write(folder/n,canonical(x))
    save('protocol.json',protocol_new)
    bars=early.daily_bars(prices)

    def observations(series,daily):
        closes,_,values=early.observations(series,daily,states)
        return closes,scope.allowed(daily,states,closes,'none'),values

    data=observations(bars,raw)
    targets=early.caps(raw,states,data,RULE)
    neighbors={str(cap):early.caps(raw,states,data,RULE._replace(cap=cap)) for cap in (1.6,1.8)}
    cutoff=dates['since2022'][0][:10]
    before=lambda rows:{d:v for d,v in rows.items() if d<cutoff}
    short=observations({s:[row for row in xs if row[0]<cutoff] for s,xs in bars.items()},before(raw))
    if early.caps(before(raw),states,short,RULE)!=before(targets):
        raise ValueError('Future candles changed a historical signal')
    opts={**opts,**anchors,'drop':None}
    engine=early.prior.make_daily_replay()
    evaluation,nearby={},{}
    for w,limits in dates.items():
        start,stop=map(study.jm7.jm6.bollinger.to_stamp,limits)
        rows={s:[r for r in xs if start<=r[0]<stop] for s,xs in hourly.items()}
        evaluation[w]={}
        for c,slip in costs.items():
            plan=early.overlay(base[w][c],targets)
            if plan!=expected[w][c]:
                raise ValueError(f'Frozen RSI5 day target changed: {w}/{c}')
            m,book,trace=early.prior.play(rows,parent,plan,slip,opts,start,stop,engine)
            if m!=observed['evaluation'][w][c]['rsi5']['stats'] or canonical(dict(account=book,risk=trace))!=(SOURCE/f'rsi5_{w}_{c}.json').read_bytes():
                raise ValueError(f'RSI5 ledger changed: {w}/{c}')
            evaluation[w][c]=m
            save(f'{w}_{c}_selected.json',dict(account=book,risk=trace))
            if w=='full':
                nearby[c]=early.prior.screen(rows,parent,{n:early.overlay(base[w][c],x) for n,x in neighbors.items()},
                                            slip,opts,start,stop)
    save('targets.json',expected)
    delta=lambda w,c,m:m['metrics']['calmar']-archived['evaluation'][w][c][early.BASE]['metrics']['calmar']
    gains={w:{c:delta(w,c,m) for c,m in row.items()} for w,row in evaluation.items()}
    neighbor_gains={c:{n:delta('full',c,m) for n,m in row.items()} for c,row in nearby.items()}
    worst_stage={c:min(rows,key=lambda r:r['delta']) for c,rows in observed['audit'].items()}
    save('results.json',dict(evaluation=evaluation,gains=gains,neighbor_cap_gains=neighbor_gains,worst_stage=worst_stage,
                             trigger_assets=observed['trigger_assets'],timing={w:{c:entry['rsi5']['timing'] for c,entry in row.items()}
                             for w,row in observed['evaluation'].items()},
                             evidence_sha256={p.name:study.sha(p) for p in folder.glob('*.json')}))
    print(folder,gains,'cap neighbors',neighbor_gains,flush=True)


if __name__=='__main__':
    folder=study.ROOT/('rsi_early_exit_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder/'failed_run.json',canonical(dict(error=repr(error))))
        raise
