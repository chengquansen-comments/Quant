"""Test a limited equal-notional BTC rotation during the early drawdown.""" 

from bisect import bisect_left
from hashlib import sha256
from itertools import product
from math import fsum,isclose
from pathlib import Path

from tools.data_center.storage import atomic_write,canonical
from tools.market import jm8_v11

from . import z2_incomplete_recovery_guard as parent
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-drawdown-btc-rotation','0.1.0'
RUN=parent.RUN.parent/f'{ID}_20261205'
CLOCK,BASE,PH,Z1,GOAL=parent.CLOCK,parent.BASE,parent.PH,parent.Z1,parent.GOAL
ANCHOR='z2-incomplete-recovery-16@0.1.0'
REF=CLOCK.REF
CASES={f'z2-drawdown-btc-{i:02d}@{VERSION}':dict(min_drawdown=depth,lookback=lookback,rotate=portion)
       for i,(depth,lookback,portion) in enumerate(product((.03,.045),(7,15),(.10,.20,.30)),1)}


def quotes_for(source,crypto,bars):
    prices={s:{d:v for d,v,*_ in crypto['daily'][s]} for s in (GOAL.pre.ETH,GOAL.pre.SOL)}
    prices[GOAL.CORE.BTC]={d.isoformat():v for d,_,v,*_ in source}
    prices['HYPEUSDT']={d:v for d,v,*_ in bars}
    out={}
    for n in (7,15):
        data={}
        for s,x in prices.items():
            days=sorted(x)
            data[s]={d:x[d]/x[before]-1. for before,d in zip(days,days[n:])}
        out[n]=data
    return out


def rotation(plan,quotes,history,closes,spec):
    btc=GOAL.CORE.BTC
    times=[]; depth=[]
    high=0.
    for r in history:
        high=max(high,r['equity'])
        times.append(closes[r['date']])
        depth.append(1.-r['equity']/high)
    signals=quotes[spec['lookback']]
    decisions=[]
    result=[]
    for phase_index,goals in enumerate(plan):
        rows={}
        for day,row in goals.items():
            rows[day]=row
            if (phase_index==1 and day<=CLOCK.SEAM) or row[btc]>0.:
                continue
            i=bisect_left(times,GOAL.CORE.utc_stamp(day))-1
            gross=fsum(row.values())
            if i<0 or gross<.75 or not spec['min_drawdown']<=depth[i]<.10:
                continue
            r=signals[btc].get(day)
            active={s:w for s,w in row.items() if s!=btc and w>0.}
            if r is None or r<=0 or any(day not in signals[s] for s in active):
                continue
            weak=fsum(w*signals[s][day] for s,w in active.items())/gross
            if r<=weak:
                continue
            change={s:v*(1.-spec['rotate']) for s,v in row.items()}
            change[btc]=gross*spec['rotate']
            assert isclose(fsum(change.values()),gross,abs_tol=1e-12)
            rows[day]=change
            decisions.append(day)
        result.append(rows)
    return tuple(result),decisions


def run():
    previous=read_json(parent.RUN/'results.json')
    facts=read_json(parent.RUN/'ledger.json')
    hashes={parent.RUN/'protocol.json':previous['protocol_sha256'],**{parent.RUN/n:h for n,h in previous['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    ref=CLOCK.prior.parent
    record,sealed,btc,contexts,plans,_,evidence=ref.prepare()
    snapshot=PH.crash.SNAP
    source_hash=snapshot/'state.json'
    hashes.update(evidence)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    hashes[source_hash]=Z1.digest(source_hash)
    model=jm8_v11.source_tool()
    _,env,_,_,_,_,bars,_=PH.crash.prepare(model)
    q=quotes_for(env['tape'],env,bars)
    days=sorted(sealed['closes'])
    calendar=PH.F.schedule(days[0],days[-1])
    clocks={d:calendar[d] for d in days}
    assert all(clocks[d][1]==sealed['closes'][d] for d in days)
    v7source=CLOCK.AUDIT/'v7_input_export.json'
    v7_protocol=read_json(CLOCK.AUDIT/'results.json')
    expected=v7_protocol['artifacts_sha256']['v7_input_export.json']
    Z1.verify_hashes({v7source:expected})
    hashes[v7source]=expected
    executions=read_json(v7source)
    changes={}
    candidates={}
    for c in contexts:
        table={n:plans[c][n] for n in (BASE,REF)}
        c_flags={}
        for n,spec in CASES.items():
            table[n],c_flags[n]=rotation(table[REF],q,facts['regular'][c][ANCHOR],sealed['closes'],spec)
        changes[c],candidates[c]=c_flags,table
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(reference=ANCHOR,cutover=CLOCK.SEAM,limits=GOAL.LIMITS,min_crypto_gross=.75),
                  execution='两段共同使用。按决策前已完成的组合收盘回撤，只在初段且原目标没有 BTC 时，'
                            '如 BTC 正收益并领先原加密活跃腿，把部分山寨名义等额转到 BTC。'
                            '保留原警报、恢复机制、资金费和三腿四腿切换。原 16 号风险日历以其因果参考路径产生。',
                  scoring='原四门槛。若通过，再复核时钟、最大贡献段和邻档；原 V7 留有执行代理限制。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       target_sha256=sha256(canonical(candidates)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个回撤初段等名义 BTC 转配版本已冻结',flush=True)
        metrics,ledgers,orders={},{},{}
        for c,ctx in contexts.items():
            cfg,c,slip,pre_env,pre_market,market,opts,closes,archive,build,_=ctx
            joined=PH.stitch(candidates[c],pre_env,pre_market,cfg,market,opts,build(),closes,archive,c,slip,Z1.FEES[c])
            v7=sealed['v7'][c]; marks=joined[REF]['marks']
            _,screen,_=CLOCK.prior.CASH.evaluate(days,marks,v7,Z1.FEES[c])
            share={r['date']:r['v7_equity']/r['equity'] for r in screen}
            spec=ref.weighted.CASES[ref.ANCHOR]
            scaled={d:(v,g*share.get(d,0.)/spec['threshold']) for d,(v,g) in v7.items()}
            state=ref.weighted.study.rules(days,marks,scaled,btc,spec)[1]
            rows={r['date']:r for r in executions[c]['book']['ledger']}
            assert all(tuple(v7[d])==(rows[d]['nav'],rows[d]['gross_close']) for d in days)
            open_marks={d:(rows[d]['before_open'],rows[d]['gross_open_before']) for d in days}
            m,l,t={},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,joined[BASE]['marks'],v7,Z1.FEES[c])
            for label,item in joined.items():
                if label==BASE:continue
                key=ANCHOR if label==REF else label
                q=dict(crypto=item['marks'],crypto_hour=item['hourly'],v7=v7,v7_open=open_marks,v7_existing=state)
                m[key],l[key],t[key]=CLOCK.simulate(days,clocks,q,c,facts['schedule'][c][ANCHOR])
            for n in (BASE,ANCHOR):
                old=previous['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],old['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(old['episodes'],old['deep_closes'])
            metrics[c],ledgers[c],orders[c]=m,l,t
            print(f'{c}：双成本参考路径已核对，转配候选已复算',flush=True)
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passed=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
                    changed_target_days={c:{n:len(v) for n,v in table.items()} for c,table in changes.items()},
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 回撤初段的小比例等名义 BTC 转配','',
               '在明确观测到组合回撤初段、BTC 正收益且领先原活跃腿时，才从已有山寨名义中调出部分到 BTC。'
               '加密总名义保持不变。原风险信号和 V7 路径保持为冻结参考。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,ANCHOR,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            ret=[v['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,v in (('main',a),('stress',b))]
            lines.append(f"| {n} | {ret[0]:+.3%}／{ret[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史四项同时通过 {len(passed)} 个。全部为已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders,changes=changes,crypto_targets=candidates))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
