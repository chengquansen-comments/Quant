"""Test staging only positive increments in daily Z2 crypto leg targets."""
from bisect import bisect_right
from math import fsum, log
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_bottom_entry_through_latest as src, z2_asymmetric_budget as risk
from .backtest_catalog import catalog_lock, read_json

x = src.x
RUN = src.RUN.parent / 'z2-increment-budget_20261219'
CASES = {f'z2-add-{mode}-{dose}@0.1.0':(mode,dose/100)
         for mode in ('always','asset','joint','v7only') for dose in (25,50)}


def stress(series):
    dates = sorted(series)
    values = np.diff(np.log([series[d] for d in dates]))
    squares = np.minimum(values,0)**2
    return {dates[i]:bool(squares[i-20:i].mean()>squares[i-60:i].mean())
            for i in range(60,len(dates))}


def stage(parent, days, flags, semi, mode, dose, lag=1):
    original = parent[0] | {d:v for d,v in parent[1].items() if d>x.SEAM}
    dates = sorted(semi)
    updates, changes = {}, {}
    for i in range(lag,len(days)):
        day, signal = days[i],days[i-lag]
        before, target = original[days[i-1]], original[day]
        if set(before)!=set(target):
            continue
        index = bisect_right(dates,x.r.closes(signal))-1
        if index<0:
            continue
        weak = semi[dates[index]]
        for symbol, amount in target.items():
            add = amount-before[symbol]
            if add<=1e-12 or symbol not in flags or signal not in flags[symbol]:
                continue
            own = flags[symbol][signal]
            applies = {'always':True,'asset':own,'joint':own and weak,'v7only':weak}[mode]
            if applies:
                updates.setdefault(day,target.copy())[symbol] = amount-dose*add
                changes.setdefault(day,{})[symbol] = dose*add
                assert before[symbol]<=updates[day][symbol]<=amount
    plans = tuple({d:updates[d] if d in updates and (idx==1)==(d>x.SEAM) else row
                   for d,row in part.items()} for idx,part in enumerate(parent))
    return plans,changes


def measure(actual, base):
    a,b = actual['portfolio'],base['portfolio']
    dates = [v['date'] for v in a]
    nav, benchmark = [np.array([v['equity'] for v in path]) for path in (a,b)]
    gross = np.array([v['gross'] for v in a])
    base_gross = np.array([v['gross'] for v in b])
    ratio = gross.mean()/base_gross.mean()
    constant = benchmark[0]*np.r_[1.,np.cumprod(1+ratio*(benchmark[1:]/benchmark[:-1]-1))]
    diff = np.diff(np.log(nav/benchmark))
    phases = {label:risk.metrics(nav[i:j],dates[i:j],benchmark[i:j]) for label,i,j in (
        ('early',0,dates.index('2023-12-29')+1),('late',dates.index('2023-12-29'),len(nav)),
        ('native',dates.index('2026-07-29'),len(nav)))}
    return dict(full=risk.metrics(nav,dates,benchmark),matched=risk.metrics(constant,dates,benchmark),
        gross=float(gross.mean()),relative=float(nav[-1]/benchmark[-1]-1),
        omit_best_day=float(np.expm1(diff.sum()-max(diff))), transfers=actual['outer'], phases=phases,
        crypto=x.scoring.metric(actual['crypto'],base['crypto'],365.,dates[0],dates[-1]))


def run():
    source = read_json(src.RUN/'results.json')
    evidence = {'protocol.json':source['protocol_sha256'], **source['artifacts_sha256']}
    x.Z1.verify_hashes({src.RUN/k:v for k,v in evidence.items()})
    snap = read_json(x.b.RUN/'ledger.json')
    anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive = read_json(src.RUN/'ledger.json')
    ext = read_json(src.RUN/'v7_extension.json')['books']
    days = x.r.days_between(x.r.FIRST,src.LAST)
    clocks = x.PH.F.schedule(min(snap['clocks']),src.LAST)
    dates = days,clocks,snap['portfolio_start']
    protocol = dict(strategy_id='z2-increment-budget',strategy_version='0.1.0',baseline=x.BASE,variants=CASES,
        capital=x.Z1.SEED,costs=read_json(src.RUN/'protocol.json')['costs'],
        windows=[dates[-1],'2023-12-29','2026-07-29',src.LAST],
        parameters=dict(downside='20 versus 60 completed log returns, zero-target downside RMS',lags=[1,2]),
        execution='只延后加密原目标较前日增加部分的25%或50%，一根日线后按最新目标释放。原目标下调优先，换篮日跳过。使用前一UTC20已完成日线及当时已完成的纽约收盘，额外延迟只对风险信息生效。沿用正式资金费、周保护、临时保护和外层复利。',
        scoring='双成本，前后窗、原生窗、10%回撤次数、去最佳日和等平均敞口恒定缩放。已见历史。',
        data_visibility=dict(source=src.RUN.name,hashes=evidence,code=x.Z1.digest(Path(__file__)),
            inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p) for p in (x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',Path(risk.__file__),Path(src.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,prices,_ = src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        flags = {s:stress({d:v[0] for d,v in series.items()}) for s,series in prices.items()}
        basket,checks,levels = src.setup_week(prices,days)
        results,history = {},{}
        for cost in x.Z1.FEES:
            parent = plans[cost][x.PARENT]
            native = src.replay(ctx[cost],parent,x.BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sorted(clocks),clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            cash = {f['timestamp']:f['target'] for f in pair['crypto_orders']}
            semi = stress({clocks[d][1]:v[0] for d,v in pair['semi'].items()})
            def evaluate(book):
                return x.evaluate(book,{'semi':pair['semi']},dates,cash,week,cost,raw)
            base = evaluate(native)
            assert all(x.b.matches(base[k],archive[cost][x.BASE][k]) for k in ('crypto','portfolio'))
            results[cost] = {x.BASE:measure(base,base)}
            history[cost] = {x.BASE:base['portfolio']}
            for key,(mode,dose) in CASES.items():
                candidate,changes = stage(parent,days,flags,semi,mode,dose)
                actual = evaluate(src.replay(ctx[cost],candidate,key))
                info = measure(actual,base)
                if mode!='always':
                    late,_ = stage(parent,days,flags,semi,mode,dose,2)
                    info['late_signal'] = measure(evaluate(src.replay(ctx[cost],late,key)),base)['full']
                info['affected_days'] = sum(d>=dates[-1] for d in changes)
                info['by_year'] = {year:sum(d.startswith(year) and d>=dates[-1] for d in changes)
                                   for year in sorted({d[:4] for d in days})}
                results[cost][key] = info
                history[cost][key] = dict(changes=changes,portfolio=actual['portfolio'])
                print(cost,key,info['affected_days'],round(info['full']['calmar'],3),flush=True)
        lines = ['# Z2 加密新增目标分步执行 v0.1.0','',f'{dates[-1]} 至 {src.LAST}，含代理预热。','',
            '|版本|成本|涉及日|年化|最大回撤|≥10%次数|Calmar|同敞口Calmar|上行捕获|相对终值|去最佳日|原生段收益|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in (x.BASE,*CASES):
            for cost,table in results.items():
                a = table[key]
                m = a['full']
                lines.append(f"|{key}|{cost}|{a.get('affected_days',0)}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['matched']['calmar']:.3f}|{m['capture']:.2%}|{a['relative']:+.2%}|{a['omit_best_day']:+.2%}|{a['phases']['native']['total']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__ == '__main__':
    run()
