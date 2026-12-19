"""Compare any-two-of-four bottom-shock rules with Z2 v1.1.0."""
from itertools import product
import math
import json

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z1_audit_engine as engine
from . import z2, z2_crypto_bottom_defense as core, z2_v11
from .backtest_catalog import read_json
from .candidate_perp_study import schedule
from .outer_research_study import save

ID = 'z2-crypto-shock-quorum'
VERSION = '0.2.0'
RUN = core.ROOT / 'research' / f'{ID}_20261205'
CONTROL = z2_v11.CASE
BASE = core.BASE
BTC = core.BTC
ALTS = core.ALTS
SYMBOLS = (BTC, *ALTS)
COSTS = core.COSTS
VOTES = {f'z2-shock-any2-b{b}-a{a}@{VERSION}': (b/100, a/100, 'any2')
         for b,a in product((6,8,10,12),(8,10,12,15))}
DEFAULT = f'z2-shock-any2-b8-a10@{VERSION}'
MANDATORY = f'z2-shock-btc-plus1-b8-a10@{VERSION}'
VOTES[MANDATORY] = (.08,.10,'btc_plus_one')
PROTECTION = core.Rule('shock',0.,10,2)


def three_day_changes(env, hype):
    prices = {s:{d:c for d,c,*_ in r} for s,r in {**env['daily'],'HYPEUSDT':hype}.items()}
    prices[BTC] = {d.isoformat(): c for d,_,c,*_ in env['tape']}
    days = sorted(set.intersection(*(set(prices[s]) for s in SYMBOLS)))
    return {d:{s:prices[s][d]/prices[s][days[i-3]]-1 for s in SYMBOLS}
            for i,d in enumerate(days) if i>=3}


def votes_for(changes, btc_cut, alt_cut):
    return {s:r <= -(btc_cut if s==BTC else alt_cut)+1e-12 for s,r in changes.items()}


def patch_flags(flags, moves, spec):
    btc_cut, alt_cut, kind=spec
    out={}
    for day, values in flags.items():
        vote=votes_for(moves[day],btc_cut,alt_cut)
        if kind=='btc_or_two':
            active=vote[BTC] or sum(vote[s] for s in ALTS)>=2
        elif kind in ('any2','btc_plus_one'):
            active=sum(vote.values())>=2 and (kind=='any2' or vote[BTC])
        else:
            raise ValueError(f'未知急跌投票逻辑 {kind}')
        out[day]={**values,'shock':active}
    return out


def result_metrics(book, events, target, base):
    return dict(windows=core.score(book['ledger']),events=len(events),
                days_cut=sum(row!=base[d] for d,row in target.items()),
                fees=book['fees'],funding=book['net_funding_paid'])


def replay(*, run=RUN, variants=VOTES, default=DEFAULT, extra=MANDATORY, study_id=ID, version=VERSION):
    run.mkdir(parents=True,exist_ok=True)
    or_mode = any(rule[2]=='btc_or_two' for rule in variants.values())
    vote_rule = {'alt_votes_if_btc_not_triggered': 2} if or_mode else {'minimum_votes': 2}
    _, old_result, _ = z2_v11.frozen_evidence()
    studies = {BASE:None, CONTROL:(.08,.10,'btc_plus_two'), **variants}
    protocol = dict(strategy_id=study_id,strategy_version=version,baseline='z2 v1.1.0',
        variants=studies,windows=dict(crypto=[core.START,core.END],selection=[core.START,core.SPLIT],
                                     temporal_check=[core.SPLIT,core.END],outer=[core.OUTER_START,core.OUTER_END]),
        data_visibility=dict(at_decision='finalized 20:00 UTC bars',scope='已见历史',
                             outer_scope='代理预热，组合评分用原生合约重叠期',
                             predecessor_sha256=core.digest(core.RUN/'results.json')),
        parameters=dict(lookback=3,regimes=sorted(core.BOTTOM),**vote_rule,
                        retention=0.,expiry=10,exit_sma=10,exit_confirmations=2,rearm='NEW_RISING_EDGE'),
        capital=dict(crypto=52000,outer=z2.parent.SEED),costs=dict(fee=.0005,slip={'main':.0005,'stress':.0025},
                                                              outer=z2.parent.FEES),
        execution='由日收盘确认，随后小时开盘模拟成交。另以独立账本模拟晚一小时成交。',
        scoring='沿用底部研究的门槛。候选至少三次启动，两档成本回撤较无保护版均少至少一点，最差周不变坏，年化下滑不超过两点。与已登记保护对照另行披露。只以前段相对已登记规则的双成本最小 Calmar 变化排序。')
    if (run/'protocol.json').is_file():
        if read_json(run/'protocol.json')!=json.loads(canonical(protocol)):
            raise ValueError('回测协议与冻结记录不符')
    else:
        save(run,'protocol.json',protocol)

    source = jm8_v11.source_tool()
    model, old = source.model, source.old
    hype, candles, _, _, group = model.prior.fetch_all()
    env=group[0][0]
    flags=core.signals(env,candles)
    moves=three_day_changes(env,candles)
    specs={CONTROL:flags,**{k:patch_flags(flags,moves,v) for k,v in variants.items()}}
    frame, opts=model.prior.input_frames(env,hype)
    begin=core.utc_stamp(core.START)
    end=core.utc_stamp(core.END)
    hours={s:[b for b in bars if begin<=b[0]<end] for s,bars in frame.items()}
    replay_engine=old.four_leg_engine()
    archived=read_json(core.RUN/'daily_targets.json')
    crypto,events,targets,ledgers={},{},{},{}
    for cfg,c,slip,_ in group:
        crypto[c]={}; events[c]={};targets[c]={};ledgers[c]={}
        baseline=archived[c][BASE]
        replay_opts=dict(opts)
        for name, info in ((BASE,None),*specs.items()):
            row, activity=core.overlay(baseline,cfg['states'],info,PROTECTION) if info else (baseline,[])
            if name in (BASE,CONTROL) and row!=archived[c][name]:
                raise ValueError(f'冻结母版目标未复现 {c}/{name}')
            if info:
                left={d:r for d,r in baseline.items() if d<core.SPLIT}
                past,_=core.overlay(left,cfg['states'],info,PROTECTION)
                assert past=={d:r for d,r in row.items() if d<core.SPLIT}
            book,audit=replay_engine(hours,row,slip,parent_targets=cfg['parent'],**replay_opts)
            assert book['status']=='complete' and not audit['alerts']
            metrics=result_metrics(book,activity,row,baseline)
            if name in (BASE,CONTROL):
                assert metrics['windows']==old_result['crypto'][c][name]['windows']
            delayed=engine.crypto(hours,row,begin,end,opts,seed=52000,fee=opts['fee'],slip=slip,
                                  drift=opts['drift'],maintenance=opts['maintenance'],delay_hours=1)
            assert delayed['limit_event'] is None
            metrics['delay_1h']=core.score([dict(date=core.old_day(t),nav=equity/52000,gross_leverage=0.)
                                            for t,equity,_,_ in delayed['records']])['full']
            if name in (BASE,CONTROL):
                old=old_result['crypto'][c][name]['delay_1h']
                assert all(metrics['delay_1h'][k]==v for k,v in old.items() if k!='fills')
            crypto[c][name]=metrics; events[c][name]=activity; targets[c][name]=row; ledgers[c][name]=book['ledger']
        print(c,'加密子仓与延迟一小时回放通过',flush=True)

    def score(name, window, against=CONTROL):
        return min(crypto[c][name]['windows'][window]['calmar']-crypto[c][against]['windows'][window]['calmar']
                   for c in COSTS)

    rank=sorted((k for k in variants if k!=extra),key=lambda k:(-score(k,'early'),k))
    first=rank[0]
    historical_best=max(rank,key=lambda k:score(k,'full'))
    short_list=list(dict.fromkeys([BASE,CONTROL,default,extra,first,historical_best]))
    # Outer evaluation uses the predecessor's registered proxy initialization and native scoring slice.
    official=read_json(z2.RUN/'results.json')
    outer_market,outer_opts,start,outer_base=core.marks_for_outer(env,source,jm8_v11.verify_selection(),hype,candles,group)
    p=read_json(z2.parent.MARKS)
    cal=schedule('2025-08-01',core.OUTER_END)
    closes={d:t for d,t in p['closes'].items() if d in cal}
    assert all(cal[d][1]==v for d,v in closes.items())
    outer={}
    failures={}
    for cfg,c,slip,_ in group:
        outer[c]={}; failures[c]={}
        last=closes[core.OUTER_END]
        outer_hours={s:[r for r in b if r[0]<last] for s,b in outer_market.items()}
        for name in short_list:
            trial,_=core.overlay(outer_base[c],cfg['states'],specs[name],PROTECTION) if name in specs else (outer_base[c],[])
            book,audit=replay_engine(outer_hours,trial,slip,parent_targets=cfg['parent'],
                    audit_start=start,audit_stop=last,**outer_opts)
            assert book['status']=='complete' and not audit['alerts']
            points={r['timestamp']+core.HOUR:r['closing'] for r in audit['audit']}
            days=sorted(d for d,t in closes.items() if t in points)
            arr=np.array([(points[closes[d]]['nav'],p['v7'][c][d][0],
                           points[closes[d]]['gross_leverage'],p['v7'][c][d][1]) for d in days])
            i=days.index(core.OUTER_START)
            sim=engine.outer(days,arr[:,:2],arr[:,2:],z2.parent.RULE,start=i,vol=z2.bounded_weights(arr[:,:2],252),
                  seed=z2.parent.SEED,fee_rate=z2.parent.FEES[c],detail=True)
            assert np.allclose(sim['leg'].sum(axis=1),sim['nav'],rtol=1e-12)
            outer[c][name]=engine.stats(sim,days[i:])
            if name in (BASE,CONTROL):
                original=official['metrics'][c]['z2'] if name==BASE else old_result['outer'][c][name]
                assert all(math.isclose(outer[c][name][k],original[k],rel_tol=1e-10,abs_tol=1e-10)
                            for k in ('total','drawdown','trades'))
        for name in short_list[1:]:
            trials=[]
            for event in events[c][name]:
                opened=event['start'];closed=event['released'] or core.END
                t={d:archived[c][BASE][d] if opened<=d<closed else q for d,q in targets[c][name].items()}
                book,audit=replay_engine(hours,t,slip,parent_targets=cfg['parent'],**opts)
                assert book['status']=='complete' and not audit['alerts']
                w=core.score(book['ledger'])['full']
                trials.append(dict(start=opened,release=closed,calmar=w['calmar'],
                    delta_to_original_shock=w['calmar']-crypto[c][CONTROL]['windows']['full']['calmar'],
                    drawdown=w['drawdown']))
            failures[c][name]=trials
        print(c,'组合对照与逐次剔除完成',flush=True)
    def pass_screen(k):
        for c in COSTS:
            a=crypto[c][k];x=a['windows']['full'];b=crypto[c][BASE]['windows']['full']
            if (a['events']<3 or x['drawdown']>b['drawdown']-.01 or x['worst_7d']<b['worst_7d'] or x['cagr']<b['cagr']-.02):
                return False
        return True
    admitted=[k for k in rank if pass_screen(k)]
    positive_late=[k for k in rank if score(k,'late')>0 and score(k,'full')>0]
    for name,v in [('daily_ledgers',ledgers),('daily_targets',targets),('guard_events',events),('ablation',failures)]:
        save(run,name+'.json',v)
    detail=dict(strategy_id=study_id,strategy_version=version,crypto=crypto,outer=outer,ablation=failures,rank=rank,
                presets=dict(plain=BASE,original=CONTROL,default=default,btc_plus_one=extra,
                             early=first,descriptive_full=historical_best),
                screened=admitted,improves_both_full_and_late=positive_late,
                protocol_sha256=core.digest(run/'protocol.json'))
    heading = 'BTC 单独或三币两票急跌研究' if or_mode else '底部三日急跌判定票数与阈值研究'
    wording = ('BTC 达标即可，BTC 未达标时需 ETH、SOL、HYPE 中任两币达标。'
               if or_mode else '四币任两票达标即可，BTC 计一票。')
    candidate_label = 'BTC 或三币两票' if or_mode else '任两票'
    report=[f'# Z2 {heading} v{version}','',
       wording+'另对照 BTC 必须达标并且任一另类币达标。只在冻结底部档清仓。'
       '清仓现金留原加密分账，离档、连续两日收复 BTC 均线或到期恢复。','',
       f'原始阈值 8%／10%，前段首选 {first}，全期描述性最高 {historical_best}。',
       f'{len(rank)} 个{candidate_label}候选中，{len(admitted)} 个通过旧底部研究门槛，{len(positive_late)} 个全期与后段双成本 Calmar 均高于已登记规则。',
       '加密评分期 2026-02-08 至 12-03，组合评分 08-05 至 11-18（代理预热诊断）；皆为已见历史。','',
       '| 版本 | 事件数 主／压 | 年化 主／压 | 最大回撤 主／压 | 最差周 主／压 | 前段 Calmar 主／压 | 后段 Calmar 主／压 | 晚一小时回撤 主／压 | Z2 回撤 主／压 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    fmt=lambda rows,key,f='.2%':'／'.join(format(r[key],f) for r in rows)
    for name in (BASE,CONTROL,default,extra,*[k for k in rank if k!=default]):
        m=[crypto[c][name] for c in COSTS]
        w=[r['windows']['full'] for r in m]
        row=[name,fmt(m,'events','d'),fmt(w,'cagr'),fmt(w,'drawdown'),fmt(w,'worst_7d'),
             fmt([r['windows']['early'] for r in m],'calmar','.3f'),fmt([r['windows']['late'] for r in m],'calmar','.3f'),
             fmt([r['delay_1h'] for r in m],'drawdown'),fmt([outer[c][name] for c in COSTS],'drawdown') if name in short_list else '—']
        report.append('| '+' | '.join(row)+' |')
    atomic_write(run/'report.md',('\n'.join(report)+'\n').encode())
    detail['artifacts_sha256']={n:core.digest(run/n) for n in ('daily_ledgers.json','daily_targets.json','guard_events.json','ablation.json','report.md')}
    save(run,'results.json',detail)
    print(run/'results.json',flush=True)


if __name__=='__main__':
    try:
        replay()
    except Exception as error:
        save(RUN,'failed_run.json',dict(error=repr(error)))
        raise

