"""Explore a causal daily downside-pressure overlay on the V7 sleeve of Z2 v1.2.0."""

from collections import deque
from itertools import product
from pathlib import Path
from statistics import stdev

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_v12 as selected
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-v7-daily-pressure', '0.1.0'
STUDY, D = selected.study, selected.DAILY
Z1, CLOCK, ROUTE = D.Z1, D.CLOCK, D.ROUTE
RUN = D.RUN.parent/f'{ID}_20261206'
BASE, ANCHOR = D.BASE, f'z2@{selected.VERSION}'
NATIVE = '2026-07-29'
CAPS = (.12,.24,.36)
CASES = {f'z2-v7-pressure-{i:02d}@{VERSION}': dict(mode=mode,lookback=look,
         lower=.75 if look==1 else 1.25,memory=1 if look==1 else 2,cap=cap)
         for i,(mode,look,cap) in enumerate(product(('add','replace'),(1,3),CAPS),1)}


def pressure(days, marks, look):
    nav = [marks[d][0] for d in days]
    returns = [0.]*look+[y/x-1. for x,y in zip(nav,nav[look:])]
    return {d:-returns[i]/max(stdev(returns[i-60-look:i-look]),1e-6)
            for i,d in enumerate(days) if i>=60+2*look}


def risk_targets(days, clocks, scores, gross, spec, start):
    recent = deque(maxlen=spec['memory'])
    previous = target = 1.
    output = {}
    for signal,execution in zip(days,days[1:]):
        if signal>=start and gross.get(signal,0.)>=.25:
            risk = min(1.,max(0.,(scores.get(signal,0.)-spec['lower'])/(3.-spec['lower'])))
            recent.append(risk)
            target = min(1.-spec['cap']*max(recent),previous+.5*spec['cap'])
        else:
            recent.clear()
            target = min(1.,previous+.5*spec['cap'])
        if target!=previous:
            output[clocks[execution][0]] = target
        previous = target
    return output


def combine(a,b):
    first=second=old=1.
    result={}
    for t in sorted(set(a)|set(b)):
        first=a.get(t,first); second=b.get(t,second)
        state=min(first,second)
        if state!=old:
            result[t]=state
        old=state
    return result


def deviations(candidate, baseline):
    left=right=1.
    start=None
    for t in sorted(set(candidate)|set(baseline)):
        left=candidate.get(t,left); right=baseline.get(t,right)
        if start is None and left!=right:
            start=t
        elif start is not None and left==right:
            yield start,t
            start=None
    if start is not None:
        yield start,None


def restore(candidate,baseline,start,stop):
    left=right=last=1.
    result={}
    for t in sorted(set(candidate)|set(baseline)):
        left=candidate.get(t,left); right=baseline.get(t,right)
        value=right if t>=start and (stop is None or t<stop) else left
        if value!=last:
            result[t]=value
        last=value
    return result


def section(result,rows,parent,parent_rows):
    value=result['metrics']; p=parent['metrics']
    full=value['whole']['ending']/p['whole']['ending']-1.
    native={v['date']:v['equity'] for v in rows}; baseline={v['date']:v['equity'] for v in parent_rows}
    after=(rows[-1]['equity']/native[NATIVE])/(parent_rows[-1]['equity']/baseline[NATIVE])-1.
    return dict(result,vs_v12=full,vs_v12_native=after)


def render(bench, cases, review):
    lines=['# Z2 v1.2.0 的 V7 日线跌压研究','',
           '信号以未施加新保护的 V7 参考净值计算。跌压达到下限后线性增加保护，到 3 倍达到容量。'
           '仓位目标在下一常规开盘生效，恢复每个共同日最多半个保护容量。原加密路径和组合调拨口径延用。','',
           '| 版本 | 成本 | 常规终值比 v1.2.0 | 下一日线终值比 v1.2.0 | MaxDD | ≥10% 次数／收盘 | 原生段终值比 v1.2.0 | 新首段 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for c,q in bench.items():
        m=q['regular']['metrics']
        lines.append(f"| {ANCHOR} | {c} | — | — | {m['whole']['drawdown']:.3%} | {m['episodes']}／{m['deep_closes']} | — | — |")
    for n,row in cases.items():
        for c,q in row.items():
            r=q['regular']; m=r['metrics']
            lines.append(f"| {n} | {c} | {r['vs_v12']:+.3%} | {q['late']['vs_v12']:+.3%} | "
                         f"{m['whole']['drawdown']:.3%} | {m['episodes']}／{m['deep_closes']} | {r['vs_v12_native']:+.3%} | {q['pressure_entries']} |")
    lines += ['', '原生重叠段以 2026-07-29 的共同收盘归一，前段有估值代理。所有数据均为已见历史。', '',
              '## 参考版参数邻档与最大贡献段撤销', '',
              '| 版本 | 成本 | 剔除前终值比 v1.2.0 | 剔除后终值比 v1.2.0 | 阶段数 |', '|---|---|---:|---:|---:|']
    for n,costs in review.items():
        for c,item in costs.items():
            lines.append(f"| {n} | {c} | {cases[n][c]['regular']['vs_v12']:+.3%} | "
                         f"{item['worst']['vs_v12']:+.3%} | {len(item['omissions'])} |")
    atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())


def run():
    hashes = ROUTE.source_files((STUDY.RUN,D.RUN,D.BREADTH.RUN,ROUTE.asym.RUN))
    pointer=read_json(selected.z2.SERIES_ACTIVE)
    assert pointer['version']==selected.VERSION and pointer['sha256']==Z1.digest(selected.REGISTRATION)
    for p in (selected.REGISTRATION,Path(__file__),Path(D.__file__)):
        hashes[p]=Z1.digest(p)
    protocol = read_json(D.RUN/'protocol.json')
    source=read_json(D.RUN/'daily_inputs.json'); clocks, marks=source['clocks'],source['marks']; days=sorted(clocks)
    history=read_json(STUDY.RUN/'results.json')['candidates'][selected.CASE]
    book=read_json(STUDY.RUN/'ledger.json')[selected.CASE]
    official=read_json(ROUTE.asym.RUN/'results.json')['metrics']
    parent=D.CASES[STUDY.PARENT]
    raw=read_json(D.BREADTH.RUN/'ledger.json')['schedule']
    spec=dict(strategy_id=ID,strategy_version=VERSION,baseline=ANCHOR,comparison_reference=BASE,variants=CASES,
              capital=protocol['capital'],windows=protocol['windows'],costs=protocol['costs'],
              parameters=dict(native_start=NATIVE,floor_gross_portfolio=.25,volatility_history=60,pressure_full=3.,
                              recovery_in_cap_units=.5,cutover=CLOCK.SEAM,targets=D.tier.GOAL.LIMITS),
              execution='以当日已见 V7 参考净值及组合份额生成信号。剔除重叠历史，用过去60个同期限收益率标准差。'
                        '下一常规开盘执行新增防守。叠加取较低目标；替代仅替换原核心短保护，保留附加保护。',
              scoring='双成本全窗与原生段，另做下一可用日线估值。按常规收益与风险排序，首选与相邻容量档逐段撤销。',
              data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',spec)
        print(len(CASES),'个日线 V7 跌压版本已冻结',flush=True)
        controls,extras,ledgers,bench,indicators={},{},{},{},{}
        for c,a in marks.items():
            normal,delayed=(tuple({f['timestamp']:f['target'] for f in book[c][k][s]} for s in ('crypto','v7'))
                            for k in ('normal_orders','delayed_orders'))
            controls[c]=normal
            no_core={**a,'v7_existing':{}}
            extras[c]=D.schedules(days,clocks,no_core,Z1.FEES[c],raw[c][parent['layer']],parent)[1]
            gross={r['date']:a['v7'][r['date']][1]*r['v7_equity']/r['equity'] for r in book[c]['regular']}
            indicators[c]=(gross,{n:pressure(days,a['v7'],n) for n in (1,3)})
            bench[c]={}
            for k,t in (('regular',normal),('late',delayed)):
                m,rows,_=D.evaluate(days,clocks,a,c,t,official[c][BASE])
                assert m==history[c][k] and rows==book[c][k]
                bench[c][k]=m
        results, targets, reviews={},{},{}
        for n,s in CASES.items():
            results[n],targets[n],ledgers[n]={},{},{}
            for c,a in marks.items():
                v7base=controls[c][1] if s['mode']=='add' else extras[c]
                gross,score=indicators[c]
                added=risk_targets(days,clocks,score[s['lookback']],gross,s,protocol['windows'][0])
                assert all(t in {x[0] for x in clocks.values()} for t in added)
                normal=(controls[c][0],combine(v7base,added))
                targets[n][c]=normal[1]
                alerts=sum(previous==1. and current<1. for previous,current in zip([1.,*added.values()],added.values()))
                results[n][c]=dict(pressure_entries=alerts)
                ledgers[n][c]={}
                for k,t in (('regular',normal),('late',D.daily_delay(days,clocks,normal))):
                    q,rows,orders=D.evaluate(days,clocks,a,c,t,official[c][BASE])
                    results[n][c][k]=section(q,rows,bench[c][k],book[c][k])
                    ledgers[n][c][k]=dict(rows=rows,orders=orders)
        def ranking(n):
            q=[v['regular'] for v in results[n].values()]
            return (all(r['vs_v12']>=0 for r in q),sum(sum(r['gates'].values()) for r in q),min(r['vs_v12'] for r in q))
        lead=max(CASES,key=ranking)
        near=[n for n,s in CASES.items() if s['mode']==CASES[lead]['mode'] and s['lookback']==CASES[lead]['lookback'] and
              abs(CAPS.index(s['cap'])-CAPS.index(CASES[lead]['cap']))==1]
        for n in (lead,*near):
            reviews[n]={}
            for c,a in marks.items():
                alt,control=targets[n][c],controls[c][1]
                checks=[]
                for start,stop in deviations(alt,control):
                    t=restore(alt,control,start,stop)
                    q,rows,orders=D.evaluate(days,clocks,a,c,(controls[c][0],t),official[c][BASE])
                    checks.append(dict(start=start,through=stop,outer=orders['outer'],**section(q,rows,bench[c]['regular'],book[c]['regular'])))
                assert checks
                reviews[n][c]=dict(worst=min(checks,key=lambda x:x['vs_v12']),omissions=checks)
            print(n,'双成本逐段撤销完成',flush=True)
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        render(bench,results,reviews)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=bench,candidates=results,
            lead=lead,neighbors=near,reviews=reviews,protocol_sha256=Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
