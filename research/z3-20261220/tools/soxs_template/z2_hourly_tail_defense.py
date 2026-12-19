"""Replay the documented supplemental hourly guard on both Z2 phases."""

from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm7_btc_book as book, jm7_full_drawdown_intraday as intraday, jm7_hourly_risk as hourly, jm8_v11

from . import z2_bear_recovery_probe as probe
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-hourly-tail-defense', '0.1.0'
GOAL, PH, Z1, BASE, SEAM = probe.GOAL,probe.PH,probe.Z1,probe.BASE,probe.SEAM
RUN=probe.RUN.parent/f'{ID}_20261205'
REFERENCE='z2-bear-probe-12@0.1.0'
CASES={f'z2-hour-tail-{i:02d}@{VERSION}':hourly.Rule('joint',loss,cap,6,gross)
       for i,(loss,gross,cap) in enumerate(product((.04,.045),(1.7,2.2),(1.2,1.4)),1)}


def hourly_pairs(market):
    alt=tuple(s for s in market if s!=GOAL.CORE.BTC)
    return {bars[0][0]+PH.HOUR:{s:b[5]/b[3]-1. for s,b in zip(alt,bars,strict=True)}
            for bars in zip(*(market[s] for s in alt),strict=True)}


def compile_guard(rule, symbols, pairs, first, last, omitted=()):
    class TwoLows(intraday.IntradayRisk):
        def step(self, stamp, daily, previous_returns):
            active=first<=stamp<last
            known=pairs.get(stamp) if active and previous_returns is not None else None
            selected=dict(sorted(known.items(),key=lambda v:(v[1],v[0]))[:2]) if known else None
            if not active:
                self.until=self.pending=None
            return super().step(stamp,daily,selected)

    risk=FunctionType(hourly.make_replay.__code__,{**hourly.make_replay.__globals__,'Risk':TwoLows})
    # jm7_btc_book binds its IntradayRisk at compile time and keeps the original sizing and funding logic.
    namespace={**book.make_replay.__globals__,'SYMBOLS':symbols,'IntradayRisk':TwoLows,
               'baseline':SimpleNamespace(hourly_risk=SimpleNamespace(make_replay=risk),RULE=rule)}
    if omitted:
        # The inner compiler receives the book's source substitutions before binding the omission list.
        class OmittedLows(TwoLows):
            def __init__(self,policy,_):
                super().__init__(policy,omitted)
        namespace['IntradayRisk']=OmittedLows
    return FunctionType(book.make_replay.__code__,namespace)()


def wrap_guard(execute,changes):
    def wrapped(*a,**kw):
        book,audit=execute(*a,**kw)
        events=audit['alerts']
        assert all(e['reasons']==['research_hour_cut'] for e in events)
        changes.extend(e for e in events if e['fills'])
        return book,{**audit,'alerts':[]}
    return wrapped


def context_for(context,rule,omitted=()):
    cfg,cost,slip,pre_env,pre_market,market,opts,closes,archive,original,sealed,prices=context
    pre_changes,post_changes=[],[]
    pre_pairs,post_pairs=prices
    first=GOAL.CORE.utc_stamp(PH.OUTER_START); seam=closes[SEAM]
    pre_fn=compile_guard(rule,tuple(s for s in pre_market),pre_pairs,first,seam,omitted)
    post_fn=compile_guard(rule,tuple(s for s in market),post_pairs,seam,PH.crash.END,omitted)
    replay=cfg,cost,slip,{**pre_env,'engine':wrap_guard(pre_fn,pre_changes)},pre_market,market,opts,closes,archive,(
        lambda:wrap_guard(post_fn,post_changes)),sealed
    return replay,(pre_changes,post_changes)


def last_episode(alerts, daily, reference):
    keys=set()
    date_index={r['date']:i for i,r in enumerate(daily)}
    ratio=[a['equity']/b['equity'] for a,b in zip(daily,reference,strict=True)]
    for row in alerts:
        timestamp=row['execution_timestamp']-20*PH.HOUR
        keys.add(datetime.fromtimestamp(timestamp/1000,timezone.utc).date().isoformat())
    blocks=PH.C.episode_blocks(sorted(keys))
    def impact(x):
        a=max((i for d,i in date_index.items() if d<x[0]),default=0)
        b=next((i for d,i in date_index.items() if d>x[-1]),len(daily)-1)
        return ratio[b]/ratio[a]-1.
    return max(blocks,key=impact,default=[])


def write_report(result):
    m=result['metrics']
    lines=['# Z2 连续三腿接四腿的小时双跌保护','',f'研究 `{ID}@{VERSION}`。日线母版为 `{REFERENCE}`。'
           '只在日调仓以外检查上一根已完成小时的山寨币双跌，按自身实际总名义触发。'
           '四腿期观察三币中跌幅最深的两币，限仓在持有满六小时后恢复到下一次正常日线目标。组合窗口和迁仓日沿用冻结基准。','',
           '| 版本 | 期末增量 主／压 | 最大回撤 主／压 | 10% 次数 主／压 | 10% 收盘数 主／压 | 新成交小时 主／压 |',
           '|---|---:|---:|---:|---:|---:|']
    for label in (BASE,REFERENCE,*CASES):
        a,b=(m[c][label] for c in ('main','stress'))
        gain=[q['whole']['ending']/m[c][BASE]['whole']['ending']-1. for c,q in (('main',a),('stress',b))]
        fill='／'.join(str(result['guard_fills'][c][label]) for c in ('main','stress')) if label in CASES else '—'
        lines.append(f"| `{label}` | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {fill} |")
    lines+=['',f"历史四项同时通过 {len(result['history_pass'])} 个，稳健性通过 {len(result['robust_pass'])} 个。已见历史。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    frozen=read_json(probe.RUN/'results.json')
    hashes={probe.RUN/'protocol.json':frozen['protocol_sha256'],**{probe.RUN/n:h for n,h in frozen['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,pre_env,pre_market,_,saved=GOAL.pre.inputs()
    hashes.update(saved)
    hashes.update({Path(m.__file__):Z1.digest(Path(m.__file__)) for m in (book,intraday,hourly,probe)})
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    source=jm8_v11.source_tool()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=probe.peak.study.BTC}
    prices[probe.peak.study.BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    quotes=probe.peak.study.readings({**prices,'HYPEUSDT':{d:v for d,v,*_ in bars}})[15,False]
    signals=probe.flags_for(env['tape'])
    sealed=read_json(Z1.MARKS)
    earlier=read_json(GOAL.pre.RUN/'ledger.json'); earlier['paired']=sealed['jm8']
    wagers=read_json(GOAL.RUN/'ledger.json')['targets']
    pair=hourly_pairs(pre_market),hourly_pairs(market)
    contexts,plans={},{}
    for cfg,c,slip,_ in groups:
        base=wagers[c][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[c].items()})
        parent=probe.peak.study.targets_for(wagers[c][probe.peak.study.ANCHOR],raw,quotes,1.)
        plans[c]={BASE:base,REFERENCE:probe.adapt(parent,cfg['states'],signals,probe.CASES[REFERENCE])}
        contexts[c]=(cfg,c,slip,pre_env,pre_market,market,opts,sealed['closes'],earlier,source.old.four_leg_engine,sealed,pair)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants={n:r._asdict() for n,r in CASES.items()},
                  capital=record['seed'],windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(parent=REFERENCE,cutover=SEAM,limits=GOAL.LIMITS),
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       parent_target_sha256=sha256(canonical(plans)).hexdigest()),
                  execution='使用已完成小时的两币同跌与实际名义门槛。下一小时开盘按原引擎减仓，常规日线点不开新小时保护。六小时后恢复正常日线目标。',
                  scoring='同四项双成本门槛。复核延后一小时、去掉最大贡献风险段、阈值或敞口相邻档。')
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个小时保护版本已冻结',flush=True)
        metrics,ledger,events={}, {}, {}
        for c,ctx in contexts.items():
            metrics[c],ledger[c]=GOAL.simulate(plans[c],ctx[:-1]); events[c]={}
            assert all(metrics[c][n]==frozen['metrics'][c][n] for n in (BASE,REFERENCE))
            for n,r in CASES.items():
                altered,changes=context_for(ctx,r)
                m,l=GOAL.simulate({n:plans[c][REFERENCE]},altered)
                metrics[c].update(m);ledger[c].update(l);events[c][n]=[e for batch in changes for e in batch]
            print(f'{c} 原基准及恢复版已复现，小时候选已复算',flush=True)
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        score=lambda n:min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        passing=sorted((n for n,g in gates.items() if all(all(x.values()) for x in g.values())),key=score,reverse=True)
        retained=[n for n in CASES if all(g['ending'] for g in gates[n].values())]
        fallback=max(retained or list(CASES),key=lambda n:(sum(sum(x.values()) for x in gates[n].values()),score(n)))
        checks,accepted,diagnostic={},{},{}
        for n in passing or [fallback]:
            rule=CASES[n]
            near=[k for k,v in CASES.items() if k!=n and sum(x!=y for x,y in zip(rule,v,strict=True))==1]
            out={}; diagnostic[n]={}
            for c,ctx in contexts.items():
                delayed,_=context_for(ctx,rule._replace(delay=1))
                md,ld=GOAL.simulate({n:plans[c][REFERENCE]},delayed)
                omitted=last_episode(events[c][n],ledger[c][n],ledger[c][REFERENCE])
                restored,_=context_for(ctx,rule,omitted)
                mr,lr=GOAL.simulate({n:plans[c][REFERENCE]},restored)
                out[c]=dict(delay=md[n],restored=mr[n],omitted=omitted,
                            delay_gates=GOAL.risk_gates(md[n],metrics[c][BASE],c),
                            restored_gates=GOAL.risk_gates(mr[n],metrics[c][BASE],c))
                diagnostic[n][c]=dict(delay=ld[n],restored=lr[n])
            good=(n in passing and any(k in passing for k in near) and all(
                 all(x['delay_gates'].values()) and all(x['restored_gates'].values()) and x['omitted']
                 and x['restored']['whole']['calmar']>metrics[c][BASE]['whole']['calmar']
                 for c,x in out.items()))
            checks[n]=dict(neighbors={k:gates[k] for k in near},costs=out,robust_pass=good)
            if good:
                accepted.append(n)
                break
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passing,
                    robust_pass=accepted,guard_fills={c:{n:len(x) for n,x in rows.items()} for c,rows in events.items()},
                    diagnostics=checks,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledger,review=diagnostic,events=events))
        write_report(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
