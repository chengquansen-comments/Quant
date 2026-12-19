"""Research a causal cash reserve inside either of Z2's existing sleeves."""

from collections import deque
from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_deep_drawdown_attribution as attribution, z2_two_phase_defense as phase
from . import z2_two_phase_drawdown as dd, z2_two_phase_goal as prior
from .backtest_catalog import catalog_lock, read_json
from .z1_risk_budget_study import fund

ID, VERSION = 'z2-sleeve-cash-defense', '0.1.0'
RUN = phase.RUN.parent / f'{ID}_20261205'
BASE, F, Z1, SEAM = phase.BASE, phase.F, phase.Z1, phase.SEAM
CASES = {f'z2-cash-guard-{i:02d}@{VERSION}': dict(sleeve=sleeve, anchor=anchor, lookback=peak,
            warning=warn, deep=deep, ma=ma, reserve=reserve)
         for i,(sleeve,anchor,(peak,warn,deep,ma),reserve) in enumerate(product(
             ('v7','crypto'),(BASE,phase.RAMP),((20,.06,.12,20),(63,.08,.16,50),(63,.10,.20,50)),
             (.15,.25,.35)),1)}


def stages(days, quotes, s):
    peak_window = deque(maxlen=s['lookback'])
    ma_window = deque(maxlen=s['ma'])
    phase_now, stable = 0, 0
    series = {}
    for day in days:
        price = quotes[day][0]
        ma_window.append(price)
        if day >= phase.OUTER_START and len(peak_window) == s['lookback'] and len(ma_window) == s['ma']:
            ma = fsum(ma_window) / len(ma_window)
            loss = 1.-price/max(peak_window)
            if price < ma and loss >= s['deep']:
                phase_now,stable = 2,0
            elif price < ma and loss >= s['warning']:
                phase_now,stable = max(phase_now,1),0
            elif price >= ma:
                stable += 1
                if stable >= 2:
                    phase_now,stable = max(0,phase_now-1),0
            else:
                stable=0
        peak_window.append(price)
        series[day] = 1. - s['reserve'] * phase_now / 2.
    return series


def overlay(days, marks, targets, fee_rate, delay=1):
    old_target = 1.
    units, idle = 1., 0.
    result, fills = {}, []
    for i,d in enumerate(days):
        nav,gross = marks[d]
        owned = units*nav
        requested = targets[days[i-delay]] if i >= delay else 1.
        if requested != old_target:
            owned,idle,volume,fee = fund(owned,idle,requested,gross,fee_rate)
            units = owned/nav
            fills.append(dict(date=d,signal=days[i-delay],target=requested,fee=fee,notional=volume))
            old_target = requested
        equity = owned + idle
        result[d]=(equity,owned/equity*gross)
    return result,fills


def base_mark_inputs(sealed, ledger):
    closes=sealed['closes']
    values={}
    for cost,record in ledger['costs'].items():
        values[cost]={}
        for n in (BASE,phase.RAMP):
            daily=record[n]
            path={}
            for d,t in closes.items():
                if t<ledger['first_hour']:
                    path[d]=sealed['jm8'][cost][d]
                else:
                    i=(t-ledger['first_hour'])//ledger['hour']
                    path[d]=(daily['nav'][i],daily['gross'][i])
            values[cost][n]=path
    return values


def evaluate(days, crypto, v7, fee):
    sim,whole=F.evaluate(days,phase.OUTER_START,phase.OUTER_END,crypto,v7,fee)
    dates=[d for d in days if phase.OUTER_START<=d<=phase.OUTER_END]
    s=dates.index(SEAM)
    assert not any(d==SEAM for d,*_ in sim['trades'])
    rows=[dict(date=d,equity=float(x),crypto_equity=float(leg[0]),v7_equity=float(leg[1]))
          for d,x,leg in zip(dates,sim['nav'],sim['leg'],strict=True)]
    risk=dd.profile(rows,SEAM)
    pre=F.engine.nav_stats(sim['nav'][:s+1],dates[:s+1]); post=F.engine.nav_stats(sim['nav'][s:],dates[s:])
    m=dict(whole=whole,pre=pre,post=post,episodes=risk['counts']['0.1'],deep_closes=risk['closes_at_10'],
           ulcer=risk['ulcer_index'],recovery_days=risk['median_full_recovery_10_days'])
    return m,rows,sim['trades']


def neighbors(label):
    case=CASES[label]
    opt=[n for n,p in CASES.items() if n!=label and all(p[k]==v for k,v in case.items() if k!='reserve')]
    return opt


def profiles(cost, label, dates, crypto, v7, delay=1, override=None):
    c=CASES[label]
    marks=crypto if c['sleeve']=='crypto' else v7
    weights=stages(dates,marks,c) if override is None else override
    path,fills=overlay(dates,marks,weights,Z1.FEES[cost],delay)
    m,l,transfers=evaluate(dates,path if c['sleeve']=='crypto' else crypto,path if c['sleeve']=='v7' else v7,Z1.FEES[cost])
    return m,l,dict(overlay=fills,outer=transfers),weights


def write_report(data):
    m=data['metrics']; g=data['gates']
    lines=['# Z2 分账现金保护研究','',f'研究 `{ID}@{VERSION}`。保留同一共同收盘、资本、调拨规则与 HYPE 接管。'
           '在一个子仓内部挂起部分策略名义、保留现金，按下一共同收盘模拟增减仓，并按原外层名义费率另扣该动作费用。'
           '未重新估算各标的逐笔成交价。现金层的第二共同收盘检查用于观察更晚执行，第一小时级验证另需实际成交数据。','',
           '| 版本 | 期末净值增量 主／压 | 最大回撤 主／压 | ≥10% 回撤 次／收盘 主 | ≥10% 回撤 次／收盘 压 | 通过项 主／压 |',
           '|---|---:|---:|---:|---:|---:|']
    for n in (BASE,phase.RAMP,*CASES):
        a,b=m['main'][n],m['stress'][n]
        ret=[r['whole']['ending']/m[c][BASE]['whole']['ending']-1 for c,r in (('main',a),('stress',b))]
        p='／'.join(str(sum(g[n][c].values())) for c in ('main','stress')) if n in g else '—'
        lines.append(f"| `{n}` | {ret[0]:+.2%}／{ret[1]:+.2%} | {a['whole']['drawdown']:.2%}／{b['whole']['drawdown']:.2%} | "
                     f"{a['episodes']}／{a['deep_closes']} | {b['episodes']}／{b['deep_closes']} | {p} |")
    lines+=['',f"历史原时钟通过 {len(data['history_pass'])} 个。复核见结构化结果。所有样本为已见历史。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    _,evidence=phase.evidence()
    for folder in (phase.RUN,attribution.RUN):
        r=read_json(folder/'results.json')
        evidence.update({folder/'protocol.json':r['protocol_sha256'],folder/'results.json':Z1.digest(folder/'results.json'),
                         **{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    Z1.verify_hashes(evidence)
    evidence[Path(__file__)]=Z1.digest(Path(__file__))
    sealed=read_json(Z1.MARKS)
    bases=base_mark_inputs(sealed,read_json(phase.RUN/'ledger.json'))
    days=sorted(sealed['closes'])
    frozen=read_json(phase.RUN/'results.json')['metrics']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=Z1.SEED,
                  windows=(phase.OUTER_START,phase.OUTER_END),costs=Z1.FEES,
                  parameters=dict(cutover=SEAM,recovery_above_ma_closes=2,risk_limits=prior.LIMITS),
                  data_visibility=dict(evidence_class='已见历史',evidence_sha256={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()}),
                  execution='保持两侧自有资本和外层原规则。子仓资金从风险名义移到同一分账的零息现金，按下一共同收盘使用原名义费率计额外摩擦。',
                  scoring='沿用四项双成本历史门槛，阶段恢复为撤掉最高贡献的一段现金保护。额外一个共同收盘作保守延迟代理。')
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledger,settlement,schedules={}, {}, {}, {}
        for c, data in bases.items():
            metrics[c],ledger[c],settlement[c],schedules[c]={},{},{},{}
            for label in (BASE,phase.RAMP):
                m,l,o=evaluate(days,data[label],sealed['v7'][c],Z1.FEES[c]); ref=frozen[c][label]['whole']
                assert isclose(m['whole']['ending'],ref['ending'],rel_tol=1e-12)
                assert isclose(m['whole']['drawdown'],ref['drawdown'],rel_tol=1e-12)
                metrics[c][label],ledger[c][label],settlement[c][label]=m,l,o
            for n,spec in CASES.items():
                metrics[c][n],ledger[c][n],settlement[c][n],schedules[c][n]=profiles(c,n,days,data[spec['anchor']],sealed['v7'][c])
        gates={n:{c:prior.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        def score(name):
            return min(1-m[name]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        passed=sorted((n for n,g in gates.items() if all(all(x.values()) for x in g.values())),key=score,reverse=True)
        keep=[n for n,g in gates.items() if all(x['ending'] for x in g.values())]
        fallback=max(keep or list(CASES),key=lambda n:(sum(sum(x.values()) for x in gates[n].values()),score(n)))
        diagnostic={}
        for label in passed or [fallback]:
            spec=CASES[label]
            item=dict(neighbors={n:gates[n] for n in neighbors(label)},costs={})
            for c,data in bases.items():
                book,base=ledger[c][label],ledger[c][spec['anchor']]
                values=schedules[c][label]
                blocks=[]
                active=False
                for d in days:
                    if phase.OUTER_START<=d and values[d]<1.:
                        if not active:
                            blocks.append([])
                        blocks[-1].append(d)
                        active=True
                    else:
                        active=False
                timeline=[r['date'] for r in book]
                relative=[r['equity']/b['equity'] for r,b in zip(book,base,strict=True)]
                def impact(stage):
                    a=max(0,next(i for i,d in enumerate(timeline) if d>=stage[0])-1)
                    z=next((i for i,d in enumerate(timeline) if d>stage[-1]),len(timeline)-1)
                    return relative[z]/relative[a]-1.
                strongest=max(blocks,key=impact,default=[])
                delayed,*_=profiles(c,label,days,data[spec['anchor']],sealed['v7'][c],2)
                restored,*_=profiles(c,label,days,data[spec['anchor']],sealed['v7'][c],override=values|dict.fromkeys(strongest,1.))
                item['costs'][c]=dict(delay=delayed,restored=restored,omitted=strongest,
                                      delay_gates=prior.risk_gates(delayed,metrics[c][BASE],c),
                                      restored_gates=prior.risk_gates(restored,metrics[c][BASE],c))
            diagnostic[label]=item
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,diagnostic=diagnostic,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(ledger=ledger,settlement=settlement))
        write_report(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
