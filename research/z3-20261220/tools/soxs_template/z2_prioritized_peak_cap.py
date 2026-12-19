"""Tighten the priority-cut candidate only during high-exposure peak breaks."""

from hashlib import sha256
from itertools import product
from math import fsum
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_prioritized_cut_defense as study
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-prioritized-peak-cap', '0.1.0'
GOAL, PH, Z1, BASE, SEAM = study.GOAL,study.PH,study.Z1,study.BASE,study.SEAM
RUN=study.RUN.parent/f'{ID}_20261205'
REFERENCE='z2-prioritized-04@0.1.0'
CASES={f'z2-priority-peak-{i:02d}@{VERSION}':dict(min_gross=g,cut=cut)
       for i,(g,cut) in enumerate(product((1.4,1.8,2.2),(.15,.20,.25)),1)}


def paths(base,reference,raw,flags,quotes,spec):
    combined=raw[0]|{d:w for d,w in raw[1].items() if d>SEAM}
    rules={d:{'peak':flags[d]['peak'] and fsum(w.values())>=spec['min_gross']} for d,w in combined.items() if d>=GOAL.pre.START}
    retained=GOAL.pre.ema_retention(combined,rules,'peak',1.-spec['cut'])
    planned=reference[0]|{d:w for d,w in reference[1].items() if d>SEAM}
    limited={}
    for d,w in planned.items():
        if fsum(w.values()) <= fsum(combined[d].values())*retained[d]+1e-12:
            limited[d]=w
        else:
            capped={s:x*retained[d] for s,x in combined[d].items()}
            limited[d]=study.assign(combined[d],capped,quotes,d,1.)
    return ({d:limited[d] for d in reference[0]},
            {d:base[1][d] if d<=SEAM else limited[d] for d in reference[1]})


def neighbors(label):
    p=CASES[label]
    return [n for n,s in CASES.items() if n!=label and (s['min_gross']==p['min_gross'] or s['cut']==p['cut'])]


def run():
    prior=read_json(study.RUN/'results.json')
    evidence=study.leg.inputs()
    evidence.update({study.RUN/'protocol.json':prior['protocol_sha256'],
                     **{study.RUN/n:h for n,h in prior['artifacts_sha256'].items()}})
    Z1.verify_hashes(evidence)
    record,pre_env,pre_market,_,saved=GOAL.pre.inputs()
    evidence.update(saved)
    evidence[Path(__file__)]=Z1.digest(Path(__file__))
    source=jm8_v11.source_tool()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=study.BTC}
    prices[study.BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    flags=GOAL.pre.indicators(prices)
    quotes=study.readings({**prices,'HYPEUSDT':{d:v for d,v,*_ in bars}})[15,False]
    sealed=read_json(Z1.MARKS)
    earlier=read_json(GOAL.pre.RUN/'ledger.json'); earlier['paired']=sealed['jm8']
    initial=read_json(GOAL.RUN/'ledger.json')['targets']
    table,contexts={},{}
    for cfg,c,slip,_ in groups:
        base=initial[c][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[c].items()})
        parent=study.targets_for(initial[c][study.ANCHOR],raw,quotes,1.)
        table[c]={BASE:base,REFERENCE:parent}|{n:paths(base,parent,raw,flags,quotes,v) for n,v in CASES.items()}
        contexts[c]=cfg,c,slip,pre_env,pre_market,market,opts,sealed['closes'],earlier,source.old.four_leg_engine,sealed
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=REFERENCE,cutover=SEAM,limits=GOAL.LIMITS),
                  execution='延续 04 号结构。只在原加密总名义达到相应档且出现高位跌破时，对已有优先减仓加深。'
                            '警戒解除两日恢复到原目标结构，同一时点总名义取较低值，不扩大任何腿的原目标。',
                  scoring='四项双成本门槛原样验收。已有证据是 04 号保住收益并缩短深回撤主成本天数，压力成本仍偏长。'
                          '检验高敞口阶段增加预警能否补足风险门槛。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()},
                                       targets_sha256=sha256(canonical(table)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'高敞口预警 {len(CASES)} 个版本已冻结',flush=True)
        profiles,records={},{}
        for c,ctx in contexts.items():
            profiles[c],records[c]=GOAL.simulate(table[c],ctx)
            assert all(profiles[c][n]==prior['metrics'][c][n] for n in (BASE,REFERENCE))
            print(f'{c}：04 与原基准已核对',flush=True)
        review=FunctionType(GOAL.check_candidates.__code__,{**GOAL.check_candidates.__globals__,'CASES':CASES,'neighbors':neighbors})
        gates,passed,diagnostics,books,accepted=review(profiles,records,contexts,table)
        output=dict(strategy_id=ID,strategy_version=VERSION,metrics=profiles,gates=gates,history_pass=passed,
                    diagnostics=diagnostics,robust_pass=accepted,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 优先减弱腿与高敞口预警复核','', '从保住两档收益的 04 号出发，仅对高敞口期间的高位跌破加深防守。', '',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,REFERENCE,*CASES):
            x,y=(profiles[c][n] for c in ['main','stress'])
            gain=[q['whole']['ending']/profiles[c][BASE]['whole']['ending']-1 for c,q in (('main',x),('stress',y))]
            lines.append(f"| `{n}` | {gain[0]:+.3%}／{gain[1]:+.3%} | {x['whole']['drawdown']:.3%}／{y['whole']['drawdown']:.3%} | "
                         f"{x['episodes']}／{y['episodes']} | {x['deep_closes']}／{y['deep_closes']} |")
        lines+=['',f'历史达标 {len(passed)} 个，稳健性达标 {len(accepted)} 个。均为已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=records,review=books))
        output['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',output)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
