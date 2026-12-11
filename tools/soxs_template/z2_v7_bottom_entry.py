"""Replay V7-inspired staging of fresh crypto bottom entries on Z2 v1.3.0."""

from datetime import date, timedelta
from math import fsum
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import eth_sol_bollinger_reversal as indicator, jm8, jm8_v11

from . import z2_factor_strength_replay as x
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-v7-bottom-entry', '0.1.0'
RUN = x.RUN.parent / f'{ID}-reproduced_20261211'
CASES = {f'z2-bottom-{name}@{VERSION}':name for name in ('pace','breadth','v7','v7wait')}
FRACTIONS = (.25,.50,1.)
FLAT = 1e-12
SPOT = jm8.study.jm7.prior.btc.SPOT
SPOT_EXTENSION = x.PH.crash.SNAP/'spot.json'


def signals(tape, basket):
    # The certified archive has some shortened early sessions under the same daily bucket.
    candles = {int(k[0])+86400000:k for k in read_json(SPOT)['klines']+read_json(SPOT_EXTENSION)}
    daily=[]
    for day,_,close,low,volume,_ in tape:
        d=day.isoformat()
        bar=candles[x.r.closes(d)]
        high=float(bar[2])
        assert close==float(bar[4]) and low==float(bar[3]) and high>=close>=low>0
        daily.append((d,close,high,low,volume))
    info = indicator.features(daily)
    labels = {d:{'cycle':'normal'} for d in info}
    active, confirmed = indicator.reversals(labels,info,indicator.THRESHOLDS['relaxed'],sides=('low',))
    breadth = {}
    for d in info:
        prior=(date.fromisoformat(d)-timedelta(days=1)).isoformat()
        symbols=x.ALTS[:2] if d<=x.SEAM else x.ALTS
        if prior not in info or any(t not in basket[s] for s in symbols for t in (d,prior)):
            continue
        breadth[d]=(info[d].close>info[prior].close and sum(basket[s][d]>basket[s][prior] for s in symbols)>=2)
    return breadth,active,confirmed


def targets(original, states, calendar, flags, mode, delay=1):
    actual=original[0]|{d:w for d,w in original[1].items() if d>x.SEAM}
    breadth,active,confirmed=flags
    prior_days=[d for d in actual if d<calendar[0]]
    previous=fsum(actual[max(prior_days)].values()) if prior_days else 0.
    stage=2
    since=0
    events={}
    caps={}
    for index,d in enumerate(calendar):
        gross=fsum(actual[d].values())
        bottom=states[d] in x.PH.CORE.BOTTOM
        if not bottom or gross<=FLAT:
            stage=2
        elif previous<=FLAT:
            stage=-1 if mode=='v7wait' else 0
            since=index
            events[d]=states[d]
        elif stage<2:
            label=calendar[index-delay] if index>=delay else ''
            eligible=(mode=='pace' or (mode=='breadth' and breadth.get(label,False)))
            if mode in ('v7','v7wait'):
                recent=calendar[max(0,index-delay-4):index-delay+1]
                fresh=bool(active.get(label)) and any(t in confirmed for t in recent)
                eligible=fresh or (index-since>=5 and breadth.get(label,False))
            if eligible:
                stage+=1
        caps[d]=0. if stage<0 else FRACTIONS[stage]
        previous=gross
    return caps,events


def apply(original, caps):
    return tuple({d:({s:v*caps[d] for s,v in w.items()} if d in caps and (len(w)==3 or d>x.SEAM) else w)
                  for d,w in phase.items()} for phase in original)


def entry_metrics(events, days, actual, reference):
    curve,base=({r['date']:r['equity'] for r in item['crypto']} for item in (actual,reference))
    bounds={d:i for i,d in enumerate(days)}
    out=[]
    starts=list(events)
    for i,(d,kind) in enumerate(events.items()):
        begin=bounds[d]-1
        end=min(bounds[d]+5,bounds[starts[i+1]]-1 if i+1<len(starts) else len(days)-1)
        if begin<0 or end<=bounds[d]:
            continue
        u,v=days[begin],days[end]
        prior,new=base[v]/base[u]-1.,curve[v]/curve[u]-1.
        out.append(dict(start=d,stop=v,state=kind,baseline=prior,actual=new,increment=(1.+new)/(1.+prior)-1.,
                        repeated=i>0 and bounds[d]-bounds[starts[i-1]]<=7))
    losses=[r for r in out if r['baseline']<0.]
    gains=[r for r in out if r['baseline']>0.]
    stat=dict(samples=len(out),base_losses=len(losses),candidate_losses=sum(r['actual']<0. for r in out),
              repeated=sum(r['repeated'] for r in out),loss_improved=sum(r['increment']>0. for r in losses),
              rebound_missed=sum(r['increment']<0. for r in gains),base_positive=len(gains),
              mean_increment=fsum(r['increment'] for r in out)/len(out) if out else None)
    return stat,out


def prevented_entries(parent, states, caps, events, days):
    raw=parent[0]|{d:w for d,w in parent[1].items() if d>x.SEAM}
    index={d:i for i,d in enumerate(days)}
    blocked=0
    for d in events:
        entered=False
        for q in days[index[d]:]:
            if states[q] not in x.PH.CORE.BOTTOM or fsum(raw[q].values())<=FLAT:
                blocked+=not entered
                break
            if caps[q]>0.:
                entered=True
                break
    return blocked


def run():
    b=x.b
    evidence=b.D.ROUTE.source_files((b.RUN,x.RUN,b.D.CLOCK.AUDIT,b.D.RESEARCH.P.RUN,x.pressure.RUN))
    for module in (x,indicator):
        src=Path(module.__file__)
        evidence[src]=x.Z1.digest(src)
    evidence[Path(__file__)]=x.Z1.digest(Path(__file__))
    for path in (SPOT,SPOT_EXTENSION):
        evidence[path]=x.Z1.digest(path)
    original=read_json(x.RUN/'protocol.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,variants=CASES,
                  capital=original['capital'],costs=original['costs'],windows=original['windows'],
                  parameters=dict(states=sorted(x.PH.CORE.BOTTOM),caps=FRACTIONS,lookback=5,fallback_days=5,
                                  breadth=2,repeat_window_days=7,v7=indicator.THRESHOLDS['relaxed']),
                  execution='新开或归零后重开只取正式同日名义的25%，确认后50%，再次确认恢复目标。'
                            '只在原目标由零变正的底部阶段前部限额，减仓及离开适用状态跟随原规则。'
                            '等确认版先留现金，获得确认才建立25%试仓。新增确认读上一根已完成UTC20日线，另延迟一根。原周及临时排程冻结，组合调资重算。',
                  scoring='两成本基准复算，组合与加密终值、回撤、近五日新开阶段损失、亏损缓解与反弹机会。',
                  data_visibility=dict(evidence_class='已见历史重建',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        snap=read_json(b.RUN/'ledger.json')
        days=snap['days']; dates=days,snap['clocks'],snap['portfolio_start']
        reference=read_json(x.RUN/'ledger.json')[x.BASE]
        _,_,btc,contexts,plans,_,_=x.pressure.prepare()
        assets={s:snap['baskets'][s] for s in (x.BTC,*x.ALTS)}
        prices={**assets,x.BTC:btc}
        flags=signals(contexts['main'][3]['tape'],assets)
        anchors=read_json(b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        v7=read_json(b.D.CLOCK.AUDIT/'v7_input_export.json')
        rebound=x.scoring.w.rebound_windows(days,snap['baskets']['原山寨'],snap['waves'])
        results={n:{} for n in (x.BASE,*CASES)}; ledger={}
        for cost,book in snap['books'].items():
            states=contexts[cost][0]['states']; parent=plans[cost][x.PARENT]
            old=x.official_pair(cost,anchors[cost],prices,book,dates,v7[cost]); week=dict(book['schedule'])
            expected=reference[cost]
            base=x.evaluate(x.replay(contexts[cost],parent,x.BASE),book,dates,old,week,cost,anchors[cost])
            assert b.matches(base['crypto'],expected['crypto']) and b.matches(base['portfolio'],expected['portfolio'])
            _,event=targets(parent,states,days,flags,'pace')
            prior5,base_entries=entry_metrics(event,days,base,base)
            results[x.BASE][cost]=dict(metrics=x.scoring.performance(base,base,dates,rebound,True),entry=prior5,blocked_entries=0)
            ledger[cost]={'baseline':base_entries}
            for n,mode in CASES.items():
                caps,events=targets(parent,states,days,flags,mode)
                assert event==events and all(0.<=k<=1. for k in caps.values())
                assert caps==targets(parent,states,days[:-20],flags,mode)[0]|{d:caps[d] for d in days[-20:]}
                actual=x.evaluate(x.replay(contexts[cost],apply(parent,caps),n),book,dates,old,week,cost,anchors[cost])
                stat,rows=entry_metrics(events,days,actual,base)
                data=dict(metrics=x.scoring.performance(actual,base,dates,rebound,True),entry=stat,
                          limited_days=sum(v<1. for v in caps.values()),
                          blocked_entries=prevented_entries(parent,states,caps,events,days))
                if mode!='pace':
                    late=targets(parent,states,days,flags,mode,2)[0]
                    slower=x.evaluate(x.replay(contexts[cost],apply(parent,late),n),book,dates,old,week,cost,anchors[cost])
                    data['late']=x.scoring.metric(slower['portfolio'],base['portfolio'],252.,dates[-1],days[-1])
                results[n][cost]=data
                ledger[cost][n]=dict(entries=rows,caps={d:v for d,v in caps.items() if v<1.},portfolio=actual['portfolio'],crypto=actual['crypto'])
                print(cost,n,'已对账',flush=True)
        lines=[f'# Z2 底部试仓分档 `{ID}@{VERSION}`','',
               '正式基准为 `z2@1.3.0`。仅限制熊市保底和深坑反弹原目标由零转正后的加密仓位。'
               '首笔25%，确认再给50%，再次确认恢复原目标。定日对照按时间推进，广度版按BTC与至少两币收涨推进。'
               'V7版沿用布林下轨、ADX与RSI两日反转确认，未达到时前五日保持试仓，之后允许按广度分步恢复。等确认版推迟首笔试仓。', '',
               '| 方案 | 成本 | 组合期末差 | 组合最大回撤 | 加密期末差 | 加密最大回撤 | 五日内亏损段／总段 | 跳过原重开 | 缓解原亏损段 | 少赚原盈利段 | 日线加迟终值差 |',
               '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for n,by in results.items():
            for c,q in by.items():
                m=q['metrics']['full']; a=m['portfolio']; v=m['crypto']; e=q['entry']
                late=f"{q['late']['relative']:+.2%}" if 'late' in q else '—'
                lines.append(f"| {n} | {c} | {a['relative']:+.2%} | {a['drawdown']:.2%} | {v['relative']:+.2%} | {v['drawdown']:.2%} | "
                             f"{e['candidate_losses']}／{e['samples']} | {q['blocked_entries']} | {e['loss_improved']} | {e['rebound_missed']} | {late} |")
        lines+=['','五日阶段从新开前一日收盘起，以第五个后续日线或下次重开前较早者截断。'
                 '原组合现金层沿用正式排程，完整组合调拨动态重算。区间全部是已见历史，原生及无HYPE／含HYPE见结构化账本。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,results=results,
                protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={n:x.Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
