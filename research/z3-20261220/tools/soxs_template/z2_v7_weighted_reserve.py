"""Size the V7 recovery envelope by portfolio notional, not sleeve leverage."""

from hashlib import sha256
from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_btc_confirmed_v7_reserve as study
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-v7-weighted-reserve','0.1.0'
RUN=study.RUN.parent/f'{ID}_20261205'
JOINT=study.joint
BASE,REFERENCE,PH,Z1=study.BASE,study.REFERENCE,study.PH,study.Z1
CONTROL='z2-btc-v7-reserve-11@0.1.0'
CASES={f'z2-v7-weighted-{i:02d}@{VERSION}':dict(threshold=t,reserve=q,hold=3,cash_only=False,window=5,shallow=.02,deep=.04)
       for i,(t,q) in enumerate(product((.35,.40,.45,.50),(.08,.12,.16)),1)}


def run():
    original=read_json(study.RUN/'results.json')
    hashes={study.RUN/'protocol.json':original['protocol_sha256'],**{study.RUN/n:h for n,h in original['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    sealed,quotes,sources=JOINT.anchor_context()
    hashes.update(sources)
    for p in (Path(__file__),Path(study.__file__)):
        hashes[p]=Z1.digest(p)
    btc=study.bitcoin_daily(); days=sorted(sealed['closes'])
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                  capital=Z1.SEED,windows=(PH.OUTER_START,PH.OUTER_END),costs=Z1.FEES,
                  parameters=dict(control=CONTROL,anchor=REFERENCE,cutover=JOINT.SEAM,limits=JOINT.GOAL.LIMITS),
                  execution='沿用 BTC 确认 V7 转弱、三日分步恢复和下一共同收盘成交代理。'
                            '敞口门槛以冻结参考路径当时的 V7 市值乘名义倍数，再除以当时组合权益。成本按真实候选目标估算。',
                  scoring='核对 11 号，比较组合口径阈值的四项门槛。达到历史门槛后仍需小时级执行复核。',
                  data_visibility=dict(evidence_class='已见历史，收盘成交代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       btc_prices_sha256=sha256(canonical(btc)).hexdigest(),marks_sha256=sha256(canonical(quotes)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,trades,signals={},{},{},{}
        for c,data in quotes.items():
            v7=sealed['v7'][c]
            m,l,t,s={},{},{},{}
            for n in (BASE,REFERENCE):
                m[n],l[n],t[n]=JOINT.cash.evaluate(days,data[n],v7,Z1.FEES[c])
                assert isclose(m[n]['whole']['ending'],original['metrics'][c][n]['whole']['ending'],rel_tol=1e-12)
            shares={x['date']:x['v7_equity']/x['equity'] for x in l[REFERENCE]}
            s[CONTROL]=study.rules(days,data[REFERENCE],v7,btc,study.CASES[CONTROL])
            m[CONTROL],l[CONTROL],t[CONTROL]=JOINT.evaluate(days,data[REFERENCE],v7,Z1.FEES[c],s[CONTROL])
            assert isclose(m[CONTROL]['whole']['ending'],original['metrics'][c][CONTROL]['whole']['ending'],rel_tol=1e-12)
            assert m[CONTROL]['deep_closes']==original['metrics'][c][CONTROL]['deep_closes']
            for n,spec in CASES.items():
                scaled={d:(v,g*shares.get(d,0.)/spec['threshold']) for d,(v,g) in v7.items()}
                s[n]=study.rules(days,data[REFERENCE],scaled,btc,spec)
                m[n],l[n],t[n]=JOINT.evaluate(days,data[REFERENCE],v7,Z1.FEES[c],s[n])
            metrics[c],ledgers[c],trades[c],signals[c]=m,l,t,s
        gates={n:{c:JOINT.GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 按组合名义敞口触发 V7 短保护','',
               '11 号把主成本深回撤收盘降至 422。在最大回撤原段，V7 一度低于自身净值 1 倍，仍占组合约六成资本。'
               '本轮用参考路径当时可见的 V7 名义敞口除以总权益，代替只看该子仓自身倍数。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 | 通过项 主／压 |',
               '|---|---:|---:|---:|---:|---:|']
        for n in (BASE,REFERENCE,CONTROL,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gain=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            gate='／'.join(str(sum(gates[n][c].values())) for c in ('main','stress')) if n in gates else '—'
            lines.append(f"| `{n}` | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {gate} |")
        lines+=['',f'历史全门槛通过 {len(passes)} 个。已见历史，收盘代理。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,trades=trades,signals=signals))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
