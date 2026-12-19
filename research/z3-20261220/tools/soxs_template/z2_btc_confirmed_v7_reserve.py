"""Check whether BTC market trend can confirm equity risk while crypto is idle."""

from collections import deque
from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import canonical
from tools.market import jm8_v11

from . import z2_joint_pressure_reserve as joint
from .backtest_catalog import catalog_lock, read_json

ID, VERSION='z2-btc-confirmed-v7-reserve','0.1.0'
RUN=joint.RUN.parent/f'{ID}_20261205'
BASE,REFERENCE,PH,Z1=joint.BASE,joint.REFERENCE,joint.PH,joint.Z1
CASES={f'z2-btc-v7-reserve-{i:02d}@{VERSION}':dict(cash_only=cash,window=w,shallow=lo,deep=hi,reserve=size,hold=hold)
       for i,(cash,(w,lo,hi),size,hold) in enumerate(product(
           (True,False),((5,.02,.04),(10,.03,.06)),(.07,.12),(3,5)),1)}


def bitcoin_daily():
    # The archived BTC spot daily candles end at UTC 20:00, before or at each NY close used here.
    source=jm8_v11.source_tool()
    loader=source.old.load_jm8
    snapshot=PH.crash.SNAP
    load=FunctionType(loader.__code__,{**loader.__globals__,'SNAP':snapshot,'STOP':PH.CORE.utc_stamp(PH.crash.LAST_SIGNAL)})
    env,_,_,_=next(load())
    return {d.isoformat():price for d,_,price,*_ in env['tape']}


def rules(days, crypto, v7, btc, spec):
    history=[deque(maxlen=spec['window']+1) for _ in range(2)]
    average=[deque(maxlen=20) for _ in range(2)]
    schedule=[{},{}]
    remaining,tier,previous=0,0,False
    for d in days:
        px=btc[d],v7[d][0]
        for i in range(2):
            history[i].append(px[i]); average[i].append(px[i])
        hit=False
        if d>=PH.OUTER_START and len(average[0])==20:
            active=(not spec['cash_only'] or crypto[d][1]<=.05) and v7[d][1]>=1.
            weak=all(px[i]<fsum(average[i])/20 for i in range(2))
            gains=[px[i]/history[i][0]-1. for i in range(2)]
            hit=active and weak and all(x<=-spec['shallow'] for x in gains)
            if not active or not weak:
                remaining,tier=0,0
            if hit and not previous and not remaining:
                tier=2 if min(gains)<=-spec['deep'] else 1
                remaining=spec['hold']
        schedule[0][d]=1.
        schedule[1][d]=1.-spec['reserve']*(tier if remaining>1 else 1)/2. if remaining else 1.
        remaining=max(remaining-1,0)
        previous=hit
    return schedule


def run():
    frozen=read_json(joint.RUN/'results.json')
    hashes={joint.RUN/'protocol.json':frozen['protocol_sha256'],**{joint.RUN/n:h for n,h in frozen['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    sealed,quotes,sources=joint.anchor_context()
    btc=bitcoin_daily()
    hashes.update(sources)
    hashes.update({Path(__file__):Z1.digest(Path(__file__)),Path(joint.__file__):Z1.digest(Path(joint.__file__))})
    days=sorted(sealed['closes'])
    assert all(d in btc for d in days)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                  capital=Z1.SEED,windows=(PH.OUTER_START,PH.OUTER_END),costs=Z1.FEES,
                  execution='BTC 20:00 日线已知后判断市场风险。BTC 与 V7 净值均低于 20 日均线且短窗下跌时，'
                            '仅在 V7 高名义敞口暂留现金；一组限定原加密在现金，另一组不限定。按下一共同收盘估算。',
                  parameters=dict(anchor=REFERENCE,cutover=joint.SEAM,limits=joint.GOAL.LIMITS),
                  scoring='保留原四项硬门槛，附更晚一个共同收盘和最大阶段恢复敏感性。',
                  data_visibility=dict(evidence_class='已见历史，收盘成交代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       btc_prices_sha256=sha256(canonical(btc)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,trades,cache={},{},{},{}
        for c,data in quotes.items():
            v7=sealed['v7'][c]
            m,l,f,s={},{},{},{}
            for n in (BASE,REFERENCE):
                m[n],l[n],f[n]=joint.cash.evaluate(days,data[n],v7,Z1.FEES[c])
                original=frozen['metrics'][c][n]
                assert all(isclose(m[n]['whole'][x],original['whole'][x],rel_tol=1e-12) for x in ('ending','drawdown'))
            for n,spec in CASES.items():
                s[n]=rules(days,data[REFERENCE],v7,btc,spec)
                m[n],l[n],f[n]=joint.evaluate(days,data[REFERENCE],v7,Z1.FEES[c],s[n])
            metrics[c],ledgers[c],trades[c],cache[c]=m,l,f,s
        gates={n:{c:joint.GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        def rank(n):
            return sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        passing=sorted((n for n,g in gates.items() if all(all(v.values()) for v in g.values())),key=rank,reverse=True)
        returners=[n for n,g in gates.items() if all(x['ending'] for x in g.values())]
        focus=passing or [max(returners or list(CASES),key=rank)]
        review=FunctionType(joint.reviews.__code__,{**joint.reviews.__globals__,'CASES':CASES})
        notes,stages={},{}
        for n in focus:
            notes[n],stages[n]=review(n,{c:s[n] for c,s in cache.items()},days,quotes,sealed,ledgers,metrics)
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passing,
                    diagnostic=notes,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        render=FunctionType(joint.render.__code__,{**joint.render.__globals__,'CASES':CASES,'RUN':RUN})
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,trades=trades,review=stages))
        render(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
