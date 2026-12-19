"""Independent delay and exhaustive cash-event omission audit for passing Z2 cases."""

from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_breadth_release_reserve_calibration as primary
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-release-reserve-robustness','0.1.0'
RUN=primary.RUN.parent/f'{ID}_20261205'
CLOCK,BASE,PH,Z1,GOAL=primary.CLOCK,primary.BASE,primary.PH,primary.Z1,primary.GOAL
HOUR=PH.HOUR


def times_for(days,clocks,orders,delay=False):
    crypto={r['timestamp']+(HOUR if delay else 0):r['target'] for r in orders['crypto']}
    opened={t[0]:d for d,t in clocks.items()}
    closed={t[1]:d for d,t in clocks.items()}
    if not delay:
        return crypto,{r['timestamp']:r['target'] for r in orders['v7']}
    next_day={d:days[i+1] for i,d in enumerate(days[:-1])}
    v7={}
    for order in orders['v7']:
        t=order['timestamp']
        if t in opened:
            # Conservative later same-session frozen observation, not an exact 10:30 mark.
            stamped=clocks[opened[t]][1]
        else:
            assert t in closed
            if closed[t] not in next_day:
                continue
            stamped=clocks[next_day[closed[t]]][0]
        v7[stamped]=order['target']
    return crypto,v7


def evaluate(days,clocks,a,c,times):
    at_close={t[1]:d for d,t in clocks.items()}
    crypto={t:a['crypto'][d] for t,d in at_close.items()}
    for stamp in times[0]:
        i=(stamp-PH.CRYPTO_START)//HOUR
        assert 0<=i<len(a['crypto_hour'])
        if stamp not in crypto:
            crypto[stamp]=tuple(a['crypto_hour'][i])
    v7={t:a['v7'][d] for t,d in at_close.items()}
    opens={t[0]:d for d,t in clocks.items()}
    for stamp in times[1]:
        if stamp not in v7:
            v7[stamp]=a['v7_open'][opens[stamp]]
    cp,_=CLOCK.overlay(crypto,times[0],at_close,Z1.FEES[c])
    vp,_=CLOCK.overlay(v7,times[1],at_close,Z1.FEES[c])
    m,ledger,_=CLOCK.prior.CASH.evaluate(days,cp,vp,Z1.FEES[c])
    return m,ledger


def intervals(times):
    states=[1.,1.]
    result=[]
    start=None
    for t in sorted(set(times[0])|set(times[1])):
        for j in (0,1):
            states[j]=times[j].get(t,states[j])
        if min(states)<1. and start is None:
            start=t
        elif min(states)==1. and start is not None:
            result.append((start,t))
            start=None
    if start is not None:
        result.append((start,None))
    return result


def without(times,a,b):
    return [{t:w for t,w in table.items() if t<a or (b is not None and t>=b)} for table in times]


def research(n,days,clocks,anchors,witness,baseline):
    protocols=primary.CASES
    local=protocols[n]
    nearby=[p for p,s in protocols.items() if p!=n and s['anchor']==local['anchor']]
    by_cost={}; ledgers={}
    for c,a in anchors.items():
        official=witness['orders'][c][n]
        ordinary=times_for(days,clocks,official)
        m,_=evaluate(days,clocks,a,c,ordinary)
        reference=baseline['metrics'][c][n]
        assert all(isclose(m['whole'][k],reference['whole'][k],rel_tol=1e-12) for k in ('ending','drawdown'))
        assert (m['episodes'],m['deep_closes'])==(reference['episodes'],reference['deep_closes'])
        delayed_crypto,delayed_v7=times_for(days,clocks,official,delay=True)
        base=baseline['metrics'][c][BASE]
        scenarios,curves={},{}
        for label,events in (('delay_crypto', (delayed_crypto,ordinary[1])),('delay_v7_proxy',(ordinary[0],delayed_v7)),
                             ('delay_joint_proxy',(delayed_crypto,delayed_v7))):
            m,rows=evaluate(days,clocks,a,c,events)
            scenarios[label]=dict(metrics=m,gates=GOAL.risk_gates(m,base,c))
            curves[label]=rows
        omissions=[]
        recorded_interval=None
        worst=None
        for start,end in intervals(ordinary):
            m,rows=evaluate(days,clocks,a,c,without(ordinary,start,end))
            admitted=GOAL.risk_gates(m,base,c)
            impact=(m['whole']['ending']/reference['whole']['ending']-1.)
            omissions.append(dict(start=start,through=end,terminal_impact=impact,metrics=m,gates=admitted))
            if worst is None or impact < worst:
                worst=impact
                recorded_interval=(start,end)
                curves['max_contribution_omitted']=rows
        worst_record=min(omissions,key=lambda r:r['terminal_impact'])
        print(f"{n} {c}：{len(omissions)} 个保护区间全部重算，最大贡献段 {PH.crash.cn(recorded_interval[0])}",flush=True)
        by_cost[c]=dict(scenarios=scenarios,maximum_contribution=worst_record,all_ommited_intervals=omissions)
        ledgers[c]=curves
    return dict(costs=by_cost,neighbors={n:baseline['gates'][n] for n in nearby}),ledgers


def report(result):
    lines=['# Z2 历史过线版本的时钟、邻档及保护段复核','',
           '加密成交从原小时标记延后一小时。V7 收盘动作延后一小时后已经离开常规盘，因此按次一常规开盘估值；'
           'V7 开盘动作的更晚分支用同日收盘估值。该分支是代理敏感性，不能替代 V7 开盘后一小时的标记。'
           '所有短现金保护相连阶段逐次单独恢复，按期末净值下降最大者记录最大贡献。','',
           '| 版本 | 成本 | 加密晚一小时 | V7 晚执行代理 | 双侧晚执行代理 | 最大贡献段撤销 | 撤销后净值对基准 | 撤销后 ≥10% 收盘 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,v in result['candidates'].items():
        for c,rows in v['costs'].items():
            removed=rows['maximum_contribution']
            m=removed['metrics']
            z=m['whole']['ending']/result['baseline'][c]['whole']['ending']-1.
            tests=[sum(rows['scenarios'][s]['gates'].values()) for s in ('delay_crypto','delay_v7_proxy','delay_joint_proxy')]
            lines.append(f"| {n} | {c} | {tests[0]}/4 | {tests[1]}/4 | {tests[2]}/4 | "
                         f"{sum(removed['gates'].values())}/4 | {z:+.3%} | {m['deep_closes']} |")
    lines+=['','邻档由同一加密恢复支路的相邻减仓比例组成，见结构化结果。全部为已见历史。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    old=read_json(primary.RUN/'results.json')
    hashes={primary.RUN/'protocol.json':old['protocol_sha256'],
            **{primary.RUN/n:h for n,h in old['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    witness=read_json(primary.RUN/'ledger.json')
    record,days,clocks,anchors,known=primary.P.anchors_from_sources()
    hashes.update(known);hashes[Path(__file__)]=Z1.digest(Path(__file__))
    passed=old['history_pass']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants={n:primary.CASES[n] for n in passed},
                  capital=record['seed'],costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  windows=(PH.OUTER_START,PH.OUTER_END),parameters=dict(limits=GOAL.LIMITS,cutover=CLOCK.SEAM),
                  execution='加密晚一小时；V7 收盘延迟后用下次可用开盘，V7 开盘延迟用同日晚收盘代理。',
                  scoring='逐个取消现金保护区间，按期末净值变化确定贡献最高区间，输出原四项门槛与邻档。',
                  data_visibility=dict(evidence_class='已见历史，V7 晚执行为估值代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results,ledgers={},{}
        for n in passed:
            results[n],ledgers[n]=research(n,days,clocks,anchors,witness,old)
        result=dict(strategy_id=ID,strategy_version=VERSION,baseline={c:x[BASE] for c,x in old['metrics'].items()},
                    candidates=results,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        report(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
