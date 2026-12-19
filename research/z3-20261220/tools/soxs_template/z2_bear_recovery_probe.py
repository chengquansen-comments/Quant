"""Test a small BTC recovery position when the ordinary-bear crypto book is idle."""

from hashlib import sha256
from itertools import product
from math import fsum
from pathlib import Path
from statistics import fmean
from types import FunctionType

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm5_bear_cash, jm8_v11

from . import z2_prioritized_peak_cap as peak
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-bear-recovery-probe', '0.1.0'
GOAL, PH, Z1, BASE, SEAM = peak.GOAL,peak.PH,peak.Z1,peak.BASE,peak.SEAM
RUN=peak.RUN.parent/f'{ID}_20261205'
REFERENCE=peak.REFERENCE
CASES={f'z2-bear-probe-{i:02d}@{VERSION}':dict(gap=gap,confirmation=confirmation,gross=gross)
       for i,(gap,confirmation,gross) in enumerate(product((.03,.06,.10),(1,2),(.25,.50)),1)}


def flags_for(tape):
    anchors=jm5_bear_cash.anchors
    bands=anchors.levels(tape)[jm5_bear_cash.sizing.QUANTILE]
    cycle=jm5_bear_cash.cycle_for(tape,bands,jm5_bear_cash.Case())
    closes=[r[2] for r in tape]
    result={}
    for i,(day,_,close,*_) in enumerate(tape):
        d=day.isoformat()
        if i<20 or d not in cycle:
            continue
        b=cycle[d]['band']
        result[d]=dict(rising=close>closes[i-20] and close>fmean(closes[i-19:i+1]),
                      support_ratio=close/b if b else 0.)
    return result


def adapt(reference, state, flags, spec):
    pre,post=reference
    combined=pre|{d:w for d,w in post.items() if d>SEAM}
    out,streak={},0
    for d,w in combined.items():
        f=flags.get(d)
        allowed=(d>=GOAL.pre.START and state[d]=='bear' and fsum(w.values())==0.
                 and f and f['rising'] and f['support_ratio']>=1.-spec['gap'])
        streak=streak+1 if allowed else 0
        out[d]=w if streak<spec['confirmation'] else {**w,peak.study.BTC:spec['gross']}
    return ({d:out[d] for d in pre},{d:w if d<=SEAM else out[d] for d,w in post.items()})


def neighbors(label):
    case=CASES[label]
    return [n for n,s in CASES.items() if n!=label and sum(s[k]!=v for k,v in case.items())==1]


def run():
    evidence=peak.study.leg.inputs()
    for folder in (peak.study.RUN,peak.RUN):
        r=read_json(folder/'results.json')
        evidence.update({folder/'protocol.json':r['protocol_sha256'],**{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    Z1.verify_hashes(evidence)
    record,pre_env,pre_market,_,saved=GOAL.pre.inputs()
    evidence.update(saved)
    for p in (Path(__file__),Path(jm5_bear_cash.__file__),Path(peak.study.__file__)):
        evidence[p]=Z1.digest(p)
    source=jm8_v11.source_tool()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=peak.study.BTC}
    prices[peak.study.BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    quotes=peak.study.readings({**prices,'HYPEUSDT':{d:v for d,v,*_ in bars}})[15,False]
    signals=flags_for(env['tape'])
    prefix=flags_for([row for row in env['tape'] if row[0].isoformat()<'2024-01-01'])
    assert prefix=={d:f for d,f in signals.items() if d<'2024-01-01'}
    sealed=read_json(Z1.MARKS)
    earlier=read_json(GOAL.pre.RUN/'ledger.json'); earlier['paired']=sealed['jm8']
    original=read_json(GOAL.RUN/'ledger.json')['targets']
    table,contexts,participation={},{},{}
    for cfg,c,slip,_ in groups:
        base=original[c][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[c].items()})
        parent=peak.study.targets_for(original[c][peak.study.ANCHOR],raw,quotes,1.)
        table[c]={BASE:base,REFERENCE:parent}|{n:adapt(parent,cfg['states'],signals,spec) for n,spec in CASES.items()}
        contexts[c]=cfg,c,slip,pre_env,pre_market,market,opts,sealed['closes'],earlier,source.old.four_leg_engine,sealed
        participation[c]={n:sum(w!=old[d] for old,new in zip(parent,table[c][n],strict=True)
                                 for d,w in new.items()) for n in CASES}
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(reference=REFERENCE,cutover=SEAM,limits=GOAL.LIMITS),
                  execution='沿用 04 号防守。仅普通熊市、其原目标完全空仓时，使用 20 日均线恢复与支撑带距离确认启用小额 BTC 仓。'
                            '完成 UTC 20 点日线后按原小时撮合，条件失效恢复原目标。冷静期和深坑等状态沿用原账本。',
                  scoring='验证 04 号深回撤期间的空仓段，使用原四条双成本门槛。达标复核延迟、最大贡献事件与邻档。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()},
                                       target_sha256=sha256(canonical(table)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个恢复试仓版本已冻结；非零变化日 {min(participation["main"].values())}–{max(participation["main"].values())}',flush=True)
        metrics,books={},{}
        old=read_json(peak.study.RUN/'results.json')['metrics']
        for c,ctx in contexts.items():
            metrics[c],books[c]=GOAL.simulate(table[c],ctx)
            assert all(metrics[c][n]==old[c][n] for n in (BASE,REFERENCE))
            print(f'{c} 基准已复现，BTC 恢复候选已回放',flush=True)
        review=FunctionType(GOAL.check_candidates.__code__,{**GOAL.check_candidates.__globals__,'CASES':CASES,'neighbors':neighbors})
        gates,passed,diagnostics,review_books,accepted=review(metrics,books,contexts,table)
        results=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
                     diagnostics=diagnostics,robust_pass=accepted,participation=participation,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 普通熊市空仓恢复试验','','04 号在部分深回撤段已空仓。只在价格接近支撑带并确认恢复时，用小额 BTC 参与恢复。','',
               '| 版本 | 改仓日 主／压 | 期末增量 主／压 | MaxDD 主／压 | 10% 次数 主／压 | 10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|---:|']
        for n in (BASE,REFERENCE,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gains=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            changed='／'.join(str(participation[c][n]) for c in ('main','stress')) if n in CASES else '—'
            lines.append(f"| `{n}` | {changed} | {gains[0]:+.3%}／{gains[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史四项通过 {len(passed)} 个，稳健性通过 {len(accepted)} 个。样本为已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=books,review=review_books))
        results['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',results)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
