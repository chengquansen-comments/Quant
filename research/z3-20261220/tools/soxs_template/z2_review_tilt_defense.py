"""Apply a risk adjustment only at Z2's original scheduled capital reviews."""

from collections import deque
from itertools import product
from math import fsum, isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_sleeve_cash_defense as sleeve, z2_sleeve_fast_recovery as fast
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-review-tilt-defense', '0.1.0'
RUN = sleeve.RUN.parent / f'{ID}_20261205'
BASE, F, Z1, SEAM, PH = sleeve.BASE,sleeve.F,sleeve.Z1,sleeve.SEAM,sleeve.phase
CASES = {f'z2-review-tilt-{i:02d}@{VERSION}':dict(anchor=anchor, ma=ma, peak=peak, warning=warn, deep=deep, tilt=tilt)
         for i,(anchor,(ma,peak,warn,deep),tilt) in enumerate(product(
             (PH.RAMP,PH.PEAK,PH.MIX),((20,20,.06,.12),(30,63,.08,.16),(50,63,.10,.20)),(.05,.10,.15)),1)}


def warning(prices, ma, peak, warn, deep):
    ma_window, high = deque(maxlen=ma),deque(maxlen=peak)
    rank, healing = 0,0
    output=[]
    for price in prices:
        ma_window.append(float(price))
        if len(ma_window)==ma and len(high)==peak:
            steady = price>=fsum(ma_window)/ma
            loss=1.-price/max(high)
            if not steady and loss>=deep:
                rank,healing=2,0
            elif not steady and loss>=warn:
                rank,healing=max(rank,1),0
            elif steady:
                healing+=1
                if healing>=2:
                    rank,healing=max(0,rank-1),0
            else:
                healing=0
        output.append(rank)
        high.append(float(price))
    return np.array(output)


def evaluate(days, crypto, semi, fee, s, delay=1, restore=None):
    marks=np.array([[crypto[d],semi[d]] for d in days])
    prices,gross=marks[:,:,0],marks[:,:,1]
    base=F.z2.bounded_weights(prices,Z1.RULE.lookback)
    cut=sum(weight*warning(prices[:,i],s['ma'],s['peak'],s['warning'],s['deep']) for i,weight in ((0,-1),(1,1)))
    adjusted=np.clip(base+.5*s['tilt']*cut,.35,.65)
    start,stop=days.index(PH.OUTER_START),days.index(PH.OUTER_END)+1
    adjusted[:start+1]=base[:start+1]
    if restore:
        a=days.index(restore[0]); b=days.index(restore[-1])+1
        adjusted[a:b]=base[a:b]
    sim=F.engine.outer(days,prices,gross,Z1.RULE,start=start,stop=stop,vol=adjusted,seed=Z1.SEED,fee_rate=fee,delay=delay,detail=True)
    scored=days[start:stop]
    split=scored.index(SEAM)
    ledger=[dict(date=d,equity=float(v),crypto_equity=float(q[0]),v7_equity=float(q[1]))
            for d,v,q in zip(scored,sim['nav'],sim['leg'],strict=True)]
    dd=sleeve.dd.profile(ledger,SEAM)
    m=dict(whole=F.engine.stats(sim,scored),pre=F.engine.nav_stats(sim['nav'][:split+1],scored[:split+1]),
           post=F.engine.nav_stats(sim['nav'][split:],scored[split:]),episodes=dd['counts']['0.1'],deep_closes=dd['closes_at_10'])
    return m,ledger,dict(trades=sim['trades'],signals=sim['signals'],
                         desired={days[i]:float(adjusted[i]) for i in range(start,stop) if abs(adjusted[i]-base[i])>1e-12})


def run():
    _,evidence=PH.evidence()
    for folder in (PH.RUN,fast.RUN):
        r=read_json(folder/'results.json')
        evidence.update({folder/'protocol.json':r['protocol_sha256'],folder/'results.json':Z1.digest(folder/'results.json'),
                         **{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    Z1.verify_hashes(evidence)
    evidence[Path(__file__)]=Z1.digest(Path(__file__))
    sealed=read_json(Z1.MARKS); ledger=read_json(PH.RUN/'ledger.json'); anchor=read_json(PH.RUN/'results.json')['metrics']
    days=sorted(sealed['closes'])
    paths=sleeve.base_mark_inputs(sealed,ledger)
    for c,data in ledger['costs'].items():
        for label in (PH.PEAK,PH.MIX):
            q=data[label]
            paths[c][label]={d:(q['nav'][i],q['gross'][i]) if (i:=(t-ledger['first_hour'])//ledger['hour'])>=0 else sealed['jm8'][c][d]
                             for d,t in sealed['closes'].items()}
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=Z1.SEED,costs=Z1.FEES,
                  windows=(PH.OUTER_START,PH.OUTER_END),parameters=dict(cutover=SEAM,outer_band=Z1.RULE.band,weight_limits=[.35,.65]),
                  data_visibility=dict(evidence_class='已见历史', evidence_sha256={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()}),
                  execution='原奇数月复核、原 25 点门槛、下一共同收盘执行、原 35% 至 65% 目标区间及费用。'
                            '仅用当时可见的子仓均线和近高回撤调整原目标。弱势侧优先削减，收复均线两日后分步撤掉偏置。',
                  scoring='仅研究外层审查目标的边际影响。两档四项原目标门槛验收，记录触发调拨日期与两段盈亏。')
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,books,actions={},{},{}
        for c,quotes in paths.items():
            m,l,t={},{},{}
            for n in (BASE,PH.RAMP,PH.PEAK,PH.MIX):
                m[n],l[n],t[n]=sleeve.evaluate(days,quotes[n],sealed['v7'][c],Z1.FEES[c])
                assert isclose(m[n]['whole']['ending'],anchor[c][n]['whole']['ending'],rel_tol=1e-12)
            for n,s in CASES.items():
                m[n],l[n],t[n]=evaluate(days,quotes[s['anchor']],sealed['v7'][c],Z1.FEES[c],s)
                assert not any(day==SEAM for day,*_ in t[n]['trades'])
            metrics[c],books[c],actions[c]=m,l,t
        gates={n:{c:sleeve.prior.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passing=[n for n,g in gates.items() if all(all(x.values()) for x in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passing,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 原调拨窗口的风险偏置研究','',f'{len(CASES)} 个冻结版本沿用原检查、门槛、资金区间、费率与 HYPE 接管。'
               '研究只调整检查当天的目标份额。所有历史已见。','',
               '| 版本 | 期末净值对基准 主／压 | 最大回撤 主／压 | ≥10% 次数 主／压 | ≥10% 收盘数 主／压 | 过关 主／压 |',
               '|---|---:|---:|---:|---:|---:|']
        for n in (BASE,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            ret=[m['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,m in (('main',a),('stress',b))]
            passes='／'.join(str(sum(gates[n][c].values())) for c in ('main','stress')) if n in gates else '—'
            lines.append(f"| `{n}` | {ret[0]:+.3%}／{ret[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {passes} |")
        lines+=['',f'历史双成本全门槛通过 {len(passing)} 个。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(ledger=books,actions=actions))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
