"""Test short sleeve reserves on causally observed, concentrated portfolio declines."""

from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_pressure_release_recovery as parent
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-concentrated-drawdown-guard','0.1.0'
RUN=parent.RUN.parent/f'{ID}_20261205'
PH,BASE,SEAM,GOAL,Z1=parent.PH,parent.BASE,parent.SEAM,parent.GOAL,parent.Z1
CASH=parent.weighted.JOINT.cash
REFERENCE='z2-pressure-release-01@0.1.0'
CASES={f'z2-concentrated-{i:02d}@{VERSION}':dict(trigger=trigger,deep=deep,share=share,reserve=reserve,hold=hold)
       for i,((trigger,deep),share,reserve,hold) in enumerate(product(
           ((.03,.08),(.05,.08)),(.65,.8),(.12,.22),(2,4)),1)}


def load_anchors():
    record,sealed,btc,contexts,plans,_,evidence=parent.prepare()
    anchors={}
    control=parent.weighted.CASES[parent.ANCHOR]
    days=sorted(sealed['closes'])
    for c,context in contexts.items():
        cfg,c,slip,pre_env,pre_market,market,opts,closes,archive,build,sealed=context
        joined=PH.stitch({n:plans[c][n] for n in (BASE,REFERENCE)},pre_env,pre_market,cfg,market,opts,build(),closes,archive,c,slip,Z1.FEES[c])
        v7=sealed['v7'][c]
        crypto=joined[REFERENCE]['marks']
        _,screen,_=CASH.evaluate(days,crypto,v7,Z1.FEES[c])
        share={r['date']:r['v7_equity']/r['equity'] for r in screen}
        scaled={d:(v,g*share.get(d,0.)/control['threshold']) for d,(v,g) in v7.items()}
        state=parent.weighted.study.rules(days,crypto,scaled,btc,control)[1]
        adjusted,orders=CASH.overlay(days,v7,state,Z1.FEES[c])
        anchors[c]=dict(crypto=crypto,v7=v7,anchor_reserve=state,anchor_v7=adjusted,anchor_trades=orders,
                        raw_crypto=joined[BASE]['marks'])
    return record,days,anchors,evidence


def instructions(days,anchors,ledger,case):
    """Use only losses and actual capital observable at the reference close."""
    series={r['date']:r for r in ledger}
    scored=list(series)
    index={d:i for i,d in enumerate(scored)}
    price=(anchors['crypto'],anchors['anchor_v7'])
    schedule=[{},{}]
    high=0.
    active=None
    until=tier=0
    previous=False
    for i,d in enumerate(days):
        if d in series:
            total=series[d]['equity']
            high=max(high,total)
            depth=1.-total/high
            present=index[d]
            losses=[0.,0.]
            for j,k in enumerate(('crypto_equity','v7_equity')):
                path=price[j]
                losses[j]=-fsum(series[scored[u-1]][k]*(path[scored[u]][0]/path[scored[u-1]][0]-1.)
                                for u in range(max(1,present-2),present+1))
            positive=[max(0.,x) for x in losses]
            side=max(range(2),key=positive.__getitem__)
            gross=price[side][d][1]*series[d][('crypto_equity','v7_equity')[side]]/total
            focused=(positive[side]>0. and positive[side]>=case['share']*fsum(positive)
                     and price[side][d][0]<price[side][scored[present-1]][0] and gross>=.25)
            hit=depth>=case['trigger'] and focused
            if active is not None and (i>=until or depth<case['trigger']/2):
                active=None
            if hit and not previous and active is None:
                active,until,tier=side,i+case['hold'],1
            if active==side and hit and depth>=case['deep']:
                tier=2
            previous=hit
        for j in range(2):
            schedule[j][d]=1.-case['reserve']*tier/2. if active==j else 1.
    return schedule


def simulate(days,anchors,fee,schedule,delay=1):
    # Both layers reserve capital from the same risk sleeve. The smaller permitted fraction is sent once.
    v7_limits={d: min(anchors['anchor_reserve'][days[i-1]] if i else 1.,schedule[1][days[i-delay]] if i>=delay else 1.)
               for i,d in enumerate(days)}
    crypto,cfills=CASH.overlay(days,anchors['crypto'],schedule[0],fee,delay)
    semi,vfills=CASH.overlay(days,anchors['v7'],v7_limits,fee,0)
    metrics,ledger,fills=CASH.evaluate(days,crypto,semi,fee)
    return metrics,ledger,dict(crypto=cfills,v7=vfills,outer=fills)


def render(r):
    lines=['# Z2 集中回撤的短保护','',
           '沿用已复核的反弹恢复版本，只在组合进入回撤且近三次共同收盘的负收益集中于一侧时，'
           '释放该袖套少量风险资金到同侧现金。按下一共同收盘估算。两层对 V7 的同时保护只执行较紧目标。','',
           '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
           '|---|---:|---:|---:|---:|']
    for n in (BASE,REFERENCE,*CASES):
        a,b=(r['metrics'][c][n] for c in ('main','stress'))
        gains=[x['whole']['ending']/r['metrics'][c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
        lines.append(f"| `{n}` | {gains[0]:+.3%}／{gains[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
    lines+=['',f"历史通过 {len(r['history_pass'])} 个；暂留现金成交采用共同收盘代理。已见历史。",'']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    old=read_json(parent.RUN/'results.json')
    hashes={parent.RUN/'protocol.json':old['protocol_sha256'],**{parent.RUN/n:h for n,h in old['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,anchors,saved=load_anchors()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=REFERENCE,cutover=SEAM,limits=GOAL.LIMITS,loss_contribution_closes=3,minimum_nominal_ratio=.25),
                  execution='已完成共同收盘上，使用参考路径的实际组合回撤、前收盘资本与最新子仓收益。'
                            '只对近三日负收益主导方暂留同侧现金，费用沿用同档原名义费率。',
                  scoring='全程同四项双成本门槛；更晚共同收盘作为收盘代理敏感性，不替代一小时验证。',
                  data_visibility=dict(evidence_class='已见历史，收盘代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=sha256(canonical(anchors)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个集中回撤版本已冻结',flush=True)
        metrics,ledgers,trades,schedules={},{},{},{}
        for c,data in anchors.items():
            m,l,o,s={},{},{},{}
            m[BASE],l[BASE],o[BASE]=CASH.evaluate(days,data['raw_crypto'],data['v7'],Z1.FEES[c])
            inert=[dict.fromkeys(days,1.) for _ in range(2)]
            m[REFERENCE],l[REFERENCE],o[REFERENCE]=simulate(days,data,Z1.FEES[c],inert)
            for n in (BASE,REFERENCE):
                verified=old['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],verified['whole']['ending'],rel_tol=1e-12)
                assert m[n]['episodes']==verified['episodes'] and m[n]['deep_closes']==verified['deep_closes']
            for n,v in CASES.items():
                s[n]=instructions(days,data,l[REFERENCE],v)
                m[n],l[n],o[n]=simulate(days,data,Z1.FEES[c],s[n])
            metrics[c],ledgers[c],trades[c],schedules[c]=m,l,o,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        def rank(n):
            return sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        keep=[n for n,g in gates.items() if all(x['ending'] for x in g.values())]
        candidates=sorted(passes,key=rank,reverse=True) or [max(keep or list(CASES),key=rank)]
        diagnostic={}
        for n in candidates:
            diagnostic[n]={}
            for c,a in anchors.items():
                m,rows,_=simulate(days,a,Z1.FEES[c],schedules[c][n],delay=2)
                diagnostic[n][c]=dict(next_common_close=m,gates=GOAL.risk_gates(m,metrics[c][BASE],c),ledger=rows)
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    diagnostic=diagnostic,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,trades=trades,schedules=schedules))
        render(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
