"""Requalify the temporary crypto reserve on the daily Z2 09 parent."""

from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_daily_defense_replay as daily
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-daily-overlay-filter', '0.1.0'
RUN = daily.RUN.parent / f'{ID}_20261205'
PARENT = 'z2-daily-defense-09@0.1.0'
Z1, PH, BASE, CLOCK, ROUTE = daily.Z1, daily.PH, daily.BASE, daily.CLOCK, daily.ROUTE
LAYS, DOSES = ('all', 'one_close', 'three_closes', 'three_below_mean'), (.40, .70, 1.)
CASES = {f'z2-daily-overlay-{i:02d}@{VERSION}': dict(gate=g, dose=d)
         for i,(g,d) in enumerate(product(LAYS,DOSES),1)}


def condition(days, marks):
    price = [marks[d][0] for d in days]
    return {d: dict(one_close=p<price[i-1], three_closes=p<price[i-3],
                    three_below_mean=p<price[i-3] and p<fsum(price[i-20:i])/20.)
            for i,(d,p) in enumerate(zip(days,price,strict=True)) if i>=20}


def restrict(days, schedule, observed, spec):
    result = {}
    active = allowed = False
    accepted, rejected = [], []
    for d in days:
        desired = schedule.get(d,1.)
        if desired < 1. and not active:
            allowed = spec['gate']=='all' or observed.get(d,{}).get(spec['gate'],False)
            (accepted if allowed else rejected).append(d)
        active = desired < 1.
        result[d] = 1.-spec['dose']*(1.-desired) if active and allowed else 1.
    return result, accepted, rejected


def report(cases, checks, history, robust):
    lines = ['# Z2 日线 09 临时加密保护的启动复核','',
             '维持 09 底部减仓、V7 防守、组合调拨与日线执行。只改变外加临时减仓的强度或建立条件。', '',
             '## 原 09 的分项归因','',
             '| 成本 | 场景 | 期末对基准 | ≥10% 次数／收盘 |', '|---|---|---:|---:|']
    for c,items in checks.items():
        for n,r in items.items():
            m=r['metrics']
            lines.append(f"| {c} | {n} | {r['relative']:+.3%} | {m['episodes']}／{m['deep_closes']} |")
    lines += ['', '## 新版本', '',
              '每格依次为期末相对基准、深回撤次数／收盘数、四项通过数。', '',
              '| 版本 | 成本 | 接受／跳过 | 常规 | 下一日线估值 | 最大贡献段撤销 |',
              '|---|---|---:|---|---|---|']
    for n,costs in cases.items():
        for c,x in costs.items():
            cells = [daily.tier.mark_label(x[k]) if k in x else '前置未达标' for k in ('regular','late','worst')]
            lines.append(f"| {n} | {c} | {len(x['accepted'])}／{len(x['rejected'])} | " + ' | '.join(cells) + ' |')
    lines += ['',f'常规双成本同时达标 {len(history)} 个，全部复核达标 {len(robust)} 个。已见历史。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    evidence = ROUTE.source_files((daily.RUN,daily.BREADTH.RUN,ROUTE.asym.RUN))
    evidence[Path(__file__)] = Z1.digest(Path(__file__))
    manifest = read_json(daily.RUN/'protocol.json')
    exact = read_json(daily.RUN/'results.json')['candidates'][PARENT]
    source = read_json(daily.RUN/'daily_inputs.json')
    days,clocks,marks = sorted(source['clocks']),source['clocks'],source['marks']
    parent = daily.CASES[PARENT]
    old = read_json(daily.BREADTH.RUN/'ledger.json')['schedule']
    official = read_json(ROUTE.asym.RUN/'results.json')['metrics']
    protocol = dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                    capital=manifest['capital'],windows=manifest['windows'],costs=manifest['costs'],
                    parameters=dict(parent=PARENT,limits=daily.tier.GOAL.LIMITS,cutover=CLOCK.SEAM),
                    execution='沿用 09 日线底座和 V7 现金保护。外加加密层只在原保护开始的共同收盘确认条件，'
                              '以冻结加密子仓的 1 日或 3 日收益、此前 20 根共同收盘均值做对照；或只缩放原现金比例。'
                              '通过者保持同段的原恢复节奏，并在下一共同收盘执行。',
                    scoring='逐腿数值归因。双成本四项目标、下一日线估值、所有连通保护区间择最大贡献撤销及邻档。',
                    data_visibility=dict(evidence_class='已见历史',
                       sources={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个临时加密保护配置已冻结',flush=True)
        checks, inputs = {}, {}
        for c,a in marks.items():
            raw = old[c][parent['layer']]
            normal = daily.schedules(days,clocks,a,Z1.FEES[c],raw,parent)
            shifted = daily.daily_delay(days,clocks,normal)
            attribution = {'原09':normal,'底座':({},{}),'只加外层加密保护':(normal[0],{}),
                           '只加V7保护':({},normal[1]),'仅推迟加密':(shifted[0],normal[1]),
                           '仅推迟V7':(normal[0],shifted[1]),'双侧推迟':shifted}
            checks[c] = {k:daily.evaluate(days,clocks,a,c,t,official[c][BASE])[0] for k,t in attribution.items()}
            for label,k in (('原09','regular'),('双侧推迟','late')):
                assert isclose(checks[c][label]['relative'],exact[c][k]['relative'],abs_tol=1e-12)
            inputs[c] = (raw,normal,condition(days,a['crypto']))
        cases, ledgers, history, passed = {}, {}, [], []
        for n,spec in CASES.items():
            cases[n],ledgers[n],active = {},{},{}
            for c,a in marks.items():
                raw,pristine,observed = inputs[c]
                filtered,yes,no = restrict(days,raw[0],observed,spec)
                times = daily.schedules(days,clocks,a,Z1.FEES[c],(filtered,raw[1]),parent)
                assert times[1]==pristine[1]
                ref = official[c][BASE]
                m,rows,fills = daily.evaluate(days,clocks,a,c,times,ref)
                delay,late,orders = daily.evaluate(days,clocks,a,c,daily.daily_delay(days,clocks,times),ref)
                if spec==dict(gate='all',dose=1.):
                    assert isclose(m['relative'],exact[c]['regular']['relative'],abs_tol=1e-12)
                cases[n][c] = dict(regular=m,late=delay,accepted=yes,rejected=no,transfers=fills['outer'])
                ledgers[n][c] = dict(regular=rows,late=late,normal_orders=fills,delayed_orders=orders)
                active[c] = times
            if not daily.tier.passes({c:x['regular']['gates'] for c,x in cases[n].items()}):
                continue
            history.append(n)
            if not daily.tier.passes({c:x['late']['gates'] for c,x in cases[n].items()}):
                continue
            for c,a in marks.items():
                outcomes, worst = [],None
                for start,stop in daily.tier.HOUR.robust.intervals(active[c]):
                    omit = daily.tier.HOUR.robust.without(active[c],start,stop)
                    m,rows,orders = daily.evaluate(days,clocks,a,c,omit,official[c][BASE])
                    entry = dict(start=start,through=stop,transfers=orders['outer'],**m)
                    outcomes.append(entry)
                    if worst is None or entry['relative']<worst['relative']:
                        worst=entry
                        ledgers[n][c]['omitted']=rows
                cases[n][c].update(worst=worst,omissions=outcomes)
            if daily.tier.passes({c:x['worst']['gates'] for c,x in cases[n].items()}):
                passed.append(n)
        neighbors = {n:[k for k,t in CASES.items() if t['gate']==s['gate'] and
                     abs(DOSES.index(s['dose'])-DOSES.index(t['dose']))==1] for n,s in CASES.items()}
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        report(cases,checks,history,passed)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,
                   protocol_sha256=Z1.digest(RUN/'protocol.json'),attribution=checks,candidates=cases,
                   history_pass=history,admitted=passed,neighbors=neighbors,
                   artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
