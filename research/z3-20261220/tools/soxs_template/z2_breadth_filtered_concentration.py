"""Require observable alt weakness before continuing a concentration reserve."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_concentration_persistence as extension, z2_fractional_bounce_release as fractional
from . import z2_preemptive_concentration as P
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-breadth-filtered-concentration','0.1.0'
RUN=extension.RUN.parent/f'{ID}_20261205'
CLOCK,BASE,REF,PH,Z1,GOAL=extension.CLOCK,extension.BASE,extension.REF,extension.PH,extension.Z1,extension.GOAL
CONTROL=extension.ANCHOR
CASES={f'z2-breadth-extension-{i:02d}@{VERSION}':dict(loss=loss,reserve=reserve,need=need,ratio=1.50,hold=2)
       for i,(loss,reserve,need) in enumerate(product((.0,.005,.01),(.30,.35,.40),(1,2)),1)}


def recent(prices):
    result={}
    for s,quotes in prices.items():
        days=sorted(quotes)
        result[s]={day:(quotes[day]/quotes[d1]-1.,quotes[day]/quotes[d3]-1.)
                   for d3,d1,day in zip(days,days[2:],days[3:])}
    return result


def filter_targets(days,base,targets,observed,case):
    original,expected=base[0],targets[0]
    out={}
    in_window=permit=False
    for d in days:
        first=original.get(d,1.)
        second=expected.get(d,1.)
        extra=second<first
        if extra and not in_window:
            alts=PH.CORE.ALTS if d>CLOCK.SEAM else GOAL.pre.SYMBOLS[1:]
            voters=[observed[s][d] for s in alts if d in observed[s]]
            permit=(len(voters)==len(alts) and any(one<0. for one,_ in voters)
                    and sum(three< -case['loss'] for _,three in voters)>=case['need'])
        out[d]=second if extra and permit else first
        in_window=extra
    return [out,base[1]]


def run():
    upstream=read_json(extension.RUN/'results.json')
    curve=read_json(fractional.RUN/'results.json')
    evidence={extension.RUN/'protocol.json':upstream['protocol_sha256'],
              fractional.RUN/'protocol.json':curve['protocol_sha256'],
              **{extension.RUN/n:h for n,h in upstream['artifacts_sha256'].items()},
              **{fractional.RUN/n:h for n,h in curve['artifacts_sha256'].items()}}
    Z1.verify_hashes(evidence)
    record,days,clocks,anchors,marks=P.anchors_from_sources()
    evidence.update(marks)
    evidence[Path(__file__)]=Z1.digest(Path(__file__))
    source=jm8_v11.source_tool()
    _,env,_,_,_,_,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=GOAL.CORE.BTC}
    prices['HYPEUSDT']={d:v for d,v,*_ in bars}
    observed=recent(prices)
    previous=read_json(extension.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=CONTROL,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='在原名义集中警报到期、且短期波动依旧扩张时，以到期时可见的一日和三日山寨价格弱势作为附加门槛。'
                            '只有满足门槛才按原方式延续两日。原 V7、迁仓和日线成交框架保留。',
                  scoring='四项双成本同窗验收；完整的延迟、事件与邻档复核在候选达到历史数值后展开。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()},
                                       input_sha256=Z1.digest(P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个弱势确认版本已冻结',flush=True)
        metrics,ledger,orders,schedules={},{},{},{}
        for c,a in anchors.items():
            m,l,t,s={},{},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[REF],l[REF],t[REF]=CLOCK.simulate(days,clocks,a,c,[{},{}])
            s[CONTROL]=previous[c][CONTROL]
            m[CONTROL],l[CONTROL],t[CONTROL]=CLOCK.simulate(days,clocks,a,c,s[CONTROL])
            for n in (BASE,REF,CONTROL):
                v=upstream['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],v['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(v['episodes'],v['deep_closes'])
            for n,spec in CASES.items():
                continuation=extension.extend(days,l[REF],a['crypto'],s[CONTROL],spec)
                s[n]=filter_targets(days,s[CONTROL],continuation,observed,spec)
                m[n],l[n],t[n]=CLOCK.simulate(days,clocks,a,c,s[n])
            metrics[c],ledger[c],orders[c],schedules[c]=m,l,t,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 有真实分腿弱势确认的集中保护延续','',
               '原集中保护只在一日和三日价格确认至少一部分山寨走弱时延续。'
               '防止把单边强势上涨造成的波动扩大直接视为尾部下跌信号。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|---:|']
        for n in (BASE,CONTROL,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gain=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史全门槛通过 {len(passes)} 个。已见历史；V7 为冻结开盘代理。','']
        atomic_write(RUN/'report.md',('\\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledger,orders=orders,schedule=schedules))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
