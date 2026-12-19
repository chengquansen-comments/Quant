"""Local-only evidence lock and manually fed research shadow. No live adapter."""
import argparse,hashlib,json
from datetime import datetime,date,timezone,timedelta
from pathlib import Path
import numpy as np
from . import z3_no_short_oracle as oracle,z3_no_short_gate as audit,z3_no_short_clock as clock
from .z3_b60_qualification import ROOT,REG,BASE,HIGH,OLD,g,x,read_json,digest
from .z3_btc_short_lots import OFF

HOME=ROOT/'z3-no-short-readiness_20261220'
LOCK=HOME/'candidate.json'
REPO=x.Z1.REPO
SOURCES=(audit.RUN,oracle.RUN,clock.RUN)
CODE=('z3_no_short_readiness','z3_no_short_oracle','z3_no_short_gate','z3_no_short_clock','z3_btc_short_lots','z3_b60_readiness','z3_b60_oracle_v2','z3_b60_qualification','z3_b60_direction','z3_b60_clock','z3_b60_quote_engine','z3_b60_marks',
      'z3_short_lots','z3_bear','z3_capital','z3_increment','z3_tier_guard','z3_split','z3_drift','z3_competition','z3_capacity_calendar',
      'z3_calendar_tape','z3_aligned','z3_ledger_signals','z3_realized','z3_pretrade','z3_orders','z2_robustness','z2_review_orders')


def put_new(path,record):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x',encoding='utf8') as f:
        json.dump(record,f,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')


def freeze():
    if LOCK.exists():raise FileExistsError('New version required for replacement')
    paths=[Path(__file__).with_name(n+'.py') for n in CODE]
    paths.extend((REG/'active_z2.json',REG/'active_z2_review_execution.json',REG/'Z2-v1.3.0.json',
                  g.TIERS,clock.MARKS,audit.qa.src.TARGETS/'ledger.json',audit.qa.src.align.SIGNAL))
    for folder in SOURCES:
        result=read_json(folder/'results.json')
        for n,h in {**result['artifacts_sha256'],'protocol.json':result['protocol_sha256']}.items():
            if digest(folder/n)!=h:raise ValueError(folder/n)
            paths.append(folder/n)
        paths.append(folder/'results.json')
    qa=read_json(audit.RUN/'results.json')
    parity=read_json(oracle.RUN/'results.json')['results']

    checks=dict(target_parity=all(v['passed'] for v in parity.values()),
       no_excess=all(not v[OFF]['normal']['check']['exceptions'] for v in qa['results'].values()),
       no_short=all(min(row[0] for row in t)>=0 for t in read_json(audit.RUN/'ledger.json')['targets'].values()),
       standard=all(v['decision']['status']=='通过' for v in qa['audits'].values()),
       independent_forward=False,same_step=False,live_orders=False)
    meta=dict(schema='z3-no-short-lock@0.1.0',strategy=OFF,execution='Z3.62.2',reference=BASE,
       audit_controls=[OLD,HIGH,audit.TR],diagnostics_only=[audit.LEFT,audit.RIGHT,clock.KEY],checks=checks,
       status='research_only_blocked',orders_enabled=False,active=False,auto_promote=False,
       frozen_at_utc=datetime.now(timezone.utc).isoformat(),through='2026-12-10',symbols=list(g.SYMS),
       settings=dict(crypto_only=True,up_down=.60,daily_budget_step=.05,downside_windows=[21,252],
         btc_short_enabled=False,btc_long_enabled=True,v7_short_enabled=True,gate=.85,quote_bjt='08:00',fees=x.Z1.FEES),
       tests={ctrl:q['decision']['gates'] for ctrl,q in qa['audits'].items()},
       reopen=['独立前瞻时段可核对目标、成交和在途单','需通过跨期稳健性与正式报价时钟验收',
               '正式检阅版本变更由用户确认；实际运行另须同一Step及平台验收'],
       hashes={f.relative_to(REPO).as_posix():digest(f) for f in paths})
    put_new(LOCK,meta)
    with (HOME/'candidate.sha256').open('x') as f:f.write(digest(LOCK)+'\n')


def verify():
    if digest(LOCK)!=(HOME/'candidate.sha256').read_text().strip():raise ValueError('lock changed')
    info=read_json(LOCK)
    if info['strategy']!=OFF or info['active'] or info['orders_enabled'] or info['auto_promote']:
        raise ValueError('not a shadow candidate')
    for n,h in info['hashes'].items():
        if digest(REPO/n)!=h:raise ValueError('frozen dependency changed: '+n)
    return info


def check_packet(frame,previous):
    day=frame['day']
    if previous!=frame['previous'] or day<=previous:raise ValueError('not the next session')
    sessions=x.PH.F.schedule(previous,day)
    if sorted(sessions)!=[previous,day] or sessions[day][1]!=frame['close']:raise ValueError('calendar discontinuity')
    latest=day if x.r.closes(day)<=frame['close'] else (date.fromisoformat(day)-timedelta(days=1)).isoformat()
    if x.r.closes(latest)!=frame['crypto_cut']:raise ValueError('wrong crypto bar')
    for n,dim in dict(share=(2,),position=(8,7),plan=(7,),protected=(4,),part=(8,),ratio=(7,),sleeve_returns=(2,),crypto_return=(),base_growth=()).items():
        v=np.asarray(frame[n],dtype=float)
        if v.shape!=dim or not np.all(np.isfinite(v)):raise ValueError('input invalid: '+n)
    if np.min(frame['ratio'])<=0 or frame['base_growth']<=0 or min(frame['protected'])<0:
        raise ValueError('invalid price, growth or long target')


def append(packet):
    info=verify()
    prior=oracle.RUN/'ledger.json'
    states={c:v['checkpoint'] for c,v in read_json(prior).items()}
    day=info['through']
    folder=HOME/'shadow'
    for f in sorted(folder.glob('*.json')):
        value=read_json(f)
        if value['parent']!=digest(prior) or value['lock']!=digest(LOCK) or value['previous']!=day:
            raise ValueError('chain broken')
        if value['day']!=f.stem:raise ValueError('wrong date')
        for cost,state in states.items():
            frame=value['inputs'][cost]
            check_packet(frame,day)
            if frame['day']!=value['day'] or oracle.advance(state,frame,g.tiers(),info['settings']['fees'][cost])!=value['rows'][cost]:
                raise ValueError('shadow replay mismatch')
        if states!=value['states'] or value['orders_enabled'] or value['independent_evidence']:
            raise ValueError('shadow state changed')
        prior=f;day=value['day']
    batch=read_json(packet)
    if batch['strategy']!=OFF or batch['previous']!=day:raise ValueError('wrong candidate or duplicate date')
    rows={}
    for cost,state in states.items():
        frame=batch['inputs'][cost]
        if frame['day']!=batch['day']:raise ValueError('misaligned costs')
        check_packet(frame,day)
        if not frame['close']<=batch['observed_ms']<=int(datetime.now(timezone.utc).timestamp()*1000):
            raise ValueError('unavailable observation time')
        rows[cost]=oracle.advance(state,frame,g.tiers(),info['settings']['fees'][cost])
    # External inputs are not independently attested; never count self-submitted data as a pass.
    put_new(folder/(batch['day']+'.json'),dict(previous=day,day=batch['day'],lock=digest(LOCK),parent=digest(prior),
        observed_ms=batch['observed_ms'],packet_sha256=digest(packet),inputs=batch['inputs'],states=states,rows=rows,
        orders_enabled=False,independent_evidence=False))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['freeze','verify','append'])
    cli.add_argument('--packet',type=Path)
    args=cli.parse_args()
    if args.action=='freeze':freeze()
    if args.action=='append':
        if args.packet is None:cli.error('--packet required')
        append(args.packet)
    print(verify()['status'])

