"""Test short cash reserves when both sleeves weaken and risk is concentrated."""

from collections import deque
from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_bear_recovery_probe as probe, z2_hourly_tail_defense as tail, z2_sleeve_cash_defense as cash
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-joint-pressure-reserve', '0.1.0'
GOAL, PH, Z1, BASE, SEAM = probe.GOAL,probe.PH,probe.Z1,probe.BASE,probe.SEAM
RUN=probe.RUN.parent/f'{ID}_20261205'
REFERENCE='z2-bear-probe-12@0.1.0'
CASES={f'z2-joint-pressure-{i:02d}@{VERSION}':dict(scope=scope,window=window,shallow=a,deep=b,reserve=reserve,limit=limit)
       for i,(scope,(window,a,b),reserve,limit) in enumerate(product(
           ('v7','both'),((5,.03,.06),(10,.04,.08)),(.07,.12),(3,5)),1)}


def anchor_context():
    source=jm8_v11.source_tool()
    record,pre_env,pre_market,_,evidence=GOAL.pre.inputs()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(source)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=probe.peak.study.BTC}
    prices[probe.peak.study.BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    q=probe.peak.study.readings({**prices,'HYPEUSDT':{d:v for d,v,*_ in bars}})[15,False]
    flags=probe.flags_for(env['tape'])
    sealed=read_json(Z1.MARKS)
    earlier=read_json(GOAL.pre.RUN/'ledger.json'); earlier['paired']=sealed['jm8']
    earlier_targets=read_json(GOAL.RUN/'ledger.json')['targets']
    quotes={}
    for cfg,c,slip,_ in groups:
        base=earlier_targets[c][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[c].items()})
        parent=probe.peak.study.targets_for(earlier_targets[c][probe.peak.study.ANCHOR],raw,q,1.)
        plan=probe.adapt(parent,cfg['states'],flags,probe.CASES[REFERENCE])
        joined=PH.stitch({BASE:base,REFERENCE:plan},pre_env,pre_market,cfg,market,opts,source.old.four_leg_engine(),
                         sealed['closes'],earlier,c,slip,Z1.FEES[c])
        quotes[c]={n:r['marks'] for n,r in joined.items()}
    return sealed,quotes,evidence


def rules_for(days, crypto, v7, anchor_capital, spec):
    pairs=(crypto,v7)
    longest=spec['window']+1
    change_windows=[deque(maxlen=longest) for _ in pairs]
    ma_windows=[deque(maxlen=20) for _ in pairs]
    schedule=[{},{}]
    active,remaining,last_hit=None,0,False
    for day in days:
        closes=[x[day][0] for x in pairs]
        gross=[x[day][1] for x in pairs]
        for i in range(2):
            change_windows[i].append(closes[i])
            ma_windows[i].append(closes[i])
        hit=False
        if day>=PH.OUTER_START and len(ma_windows[0])==20 and len(change_windows[0])==longest:
            returns=[closes[i]/change_windows[i][0]-1. for i in range(2)]
            weak=all(closes[i] < fsum(ma_windows[i])/20 for i in range(2))
            hit=weak and all(r<=-spec['shallow'] for r in returns)
            if active is not None and (not weak or remaining==0):
                active,remaining=None,0
            if hit and not last_hit and active is None:
                active=1 if spec['scope']=='v7' else max(range(2),key=lambda i:gross[i]*anchor_capital[day][i])
                if gross[active]>=1.0:
                    remaining=spec['limit']
                    tier=2 if min(returns)<=-spec['deep'] else 1
                else:
                    active=None
        level=0 if active is None else tier if remaining>1 else 1
        for i in range(2):
            schedule[i][day]=1.-spec['reserve']*level/2. if i==active else 1.
        if remaining:
            remaining-=1
        last_hit=hit
    return schedule


def evaluate(days, crypto, semi, fees, schedule, delay=1):
    c,a=cash.overlay(days,crypto,schedule[0],fees,delay)
    v,b=cash.overlay(days,semi,schedule[1],fees,delay)
    m,l,t=cash.evaluate(days,c,v,fees)
    return m,l,dict(crypto=a,v7=b,outer=t)


def reviews(n,campaign,days,quotes,sealed,ledgers,metrics):
    spec=CASES[n]
    out,trail={},{}
    for c,schedule in campaign.items():
        crypto,semi=quotes[c][REFERENCE],sealed['v7'][c]
        m,l,_=evaluate(days,crypto,semi,Z1.FEES[c],schedule,delay=2)
        active=[]; previous=None
        for d in days:
            if any(f[d]<1. for f in schedule):
                if not active or active[-1][-1]!=previous:
                    active.append([])
                active[-1].append(d)
            previous=d
        rows=ledgers[c][n]
        ratio={r['date']:r['equity']/b['equity'] for r,b in zip(rows,ledgers[c][REFERENCE],strict=True)}
        score_days=list(ratio)
        def impact(block):
            i=max((i for i,d in enumerate(score_days) if d<block[0]),default=0)
            j=next((i for i,d in enumerate(score_days) if d>block[-1]),len(score_days)-1)
            return ratio[score_days[j]]/ratio[score_days[i]]-1.
        block=max(active,key=impact,default=[])
        restored=[x|dict.fromkeys(block,1.) for x in schedule]
        mr,lr,_=evaluate(days,crypto,semi,Z1.FEES[c],restored)
        out[c]=dict(delay_next_common_close=m,restored=mr,omitted=block,
                    delay_gates=GOAL.risk_gates(m,metrics[c][BASE],c),
                    restored_gates=GOAL.risk_gates(mr,metrics[c][BASE],c))
        trail[c]=dict(delay=l,restored=lr)
    adjacent=[k for k,p in CASES.items() if k!=n and sum(p[x]!=v for x,v in spec.items())==1]
    return dict(costs=out,neighbors=adjacent),trail


def render(result):
    m=result['metrics']; g=result['gates']
    lines=['# Z2 两袖套同时转弱时的短现金保护','',
           '保持子仓各自分账、V7 原策略、共同收盘、双成本和迁仓时点。只有两侧同时转弱才触发，'
           '且仅在所选侧名义敞口足够时按阶段暂留现金，最迟按固定交易日上限释放。'
           '成交用下一共同收盘作为财务代理，记录额外摩擦，延迟复核是更晚一共同收盘。','',
           '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 | 通过项 主／压 |',
           '|---|---:|---:|---:|---:|---:|']
    for n in (BASE,REFERENCE,*CASES):
        a,b=(m[c][n] for c in ('main','stress'))
        gain=[x['whole']['ending']/m[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
        gate='／'.join(str(sum(g[n][c].values())) for c in ('main','stress')) if n in g else '—'
        lines.append(f"| `{n}` | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {gate} |")
    lines+=['',f"历史全门槛通过 {len(result['history_pass'])} 个。诊断只针对本轮最接近方案，所有区间已见。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    historical=read_json(probe.RUN/'results.json')
    hashes={}
    for d in (probe.RUN,tail.RUN):
        h=read_json(d/'results.json')
        hashes.update({d/'protocol.json':h['protocol_sha256'],**{d/n:v for n,v in h['artifacts_sha256'].items()}})
    Z1.verify_hashes(hashes)
    sealed,quotes,evidence=anchor_context()
    hashes.update(evidence)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    days=sorted(sealed['closes'])
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                  capital=Z1.SEED,costs=Z1.FEES,windows=(PH.OUTER_START,PH.OUTER_END),
                  parameters=dict(anchor=REFERENCE,cutover=SEAM,limits=GOAL.LIMITS,minimum_gross=1.0,sleeve_ma=20,
                                  both_scope='选择原参考路径当日市值乘本侧总名义倍数较高者'),
                  execution='两侧子账本最近收益和净值趋势同步转弱时，仅对所选高名义子仓暂留现金。'
                            '下一共同收盘费率与原外层相同，保留同一子仓资本、调拨和接管。',
                  scoring='保持原四项硬门槛。撤掉最大贡献段和更晚一共同收盘只做数值敏感性。',
                  data_visibility=dict(evidence_class='已见历史，收盘成交代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       source_prices_sha256=sha256(canonical(quotes)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,actions,cache={},{},{},{}
        for c,prices in quotes.items():
            m,l,f,s={},{},{},{}
            semi=sealed['v7'][c]
            for label in (BASE,REFERENCE):
                m[label],l[label],f[label]=cash.evaluate(days,prices[label],semi,Z1.FEES[c])
                original=historical['metrics'][c][label]
                assert isclose(m[label]['whole']['ending'],original['whole']['ending'],rel_tol=1e-12)
                assert isclose(m[label]['whole']['drawdown'],original['whole']['drawdown'],rel_tol=1e-12)
                assert m[label]['deep_closes']==original['deep_closes']
            capital={r['date']:(r['crypto_equity'],r['v7_equity']) for r in l[REFERENCE]}
            for n,r in CASES.items():
                s[n]=rules_for(days,prices[REFERENCE],semi,capital,r)
                m[n],l[n],f[n]=evaluate(days,prices[REFERENCE],semi,Z1.FEES[c],s[n])
            metrics[c],ledgers[c],actions[c],cache[c]=m,l,f,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        def rank(n):
            return sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        passes=sorted((n for n,g in gates.items() if all(all(x.values()) for x in g.values())),key=rank,reverse=True)
        returning=[n for n,g in gates.items() if all(x['ending'] for x in g.values())]
        focus=passes or [max(returning or list(CASES),key=rank)]
        diagnostic,stages={},{}
        for n in focus:
            diagnostic[n],stages[n]=reviews(n,{c:s[n] for c,s in cache.items()},days,quotes,sealed,ledgers,metrics)
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    diagnostic=diagnostic,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,trades=actions,review=stages))
        render(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
