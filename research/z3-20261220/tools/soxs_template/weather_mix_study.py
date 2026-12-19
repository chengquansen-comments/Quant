"""Fully funded SOXL/SOXS capital mixes and causal strength attribution."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_mix_long as long, weather_soxs_targets_90_95 as targets
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account

three, recent, sizes = targets.three,targets.recent,targets.sizes
SOURCE = three.ROOT/'research/weather_soxs_targets_90_95_20261106T120439_747041Z'
LABELS = dict(short95='SOXS 95% 单腿',short100='SOXS 100% 单腿',long='MD近似多头',
    shared='共用强防守多头',fixed75='固定75%空腿＋25%长腿',fixed_shared='固定75/25＋共用防守',
    monthly50_independent='月度50/50，各腿独立',monthly75_independent='月度75/25，各腿独立',
    monthly50='月度50/50＋共用防守',monthly75='月度75/25＋共用防守',
    trend='趋势切换＋共用防守',relative='63日相对强弱切换＋共用防守')


def short_marks(account, bars, days):
    by_date = {r['date']:r for r in account['ledger']}
    open_price = {b['date']:b['open'] for b in bars}
    first = days[0]
    before = [r for r in account['ledger'] if r['date']<first][-1]
    initial = before['nav']
    marks = {}
    for d in days:
        row = by_date[d]
        notional = before['short_shares']*open_price[d]
        nav = before['cash']+row['cash_interest']-row['borrow_charge']-row['distribution_charge']-notional
        if nav<=0:
            raise ValueError('WEATHER_MIX_SHORT_OPEN_NONPOSITIVE')
        marks[d] = dict(nav=row['nav']/initial,before_open=nav/initial,
            low_nav=row['intraday_low_nav']/initial,pre_notional=notional/initial)
        before=row
    return marks


def aggregate_long(sleeves, days):
    return {d:{k:math.fsum(a[d][k] for a in sleeves.values())/3
               for k in ('nav','before_open','low_nav','pre_notional')} for d in days}


def net_transfer(values, desired, exposure, fee):
    gross = math.fsum(values)
    low,high = 0.,gross
    for _ in range(55):
        net = (low+high)/2
        expense = fee*math.fsum(abs(net*w-v)*e for w,v,e in zip(desired,values,exposure))
        if net+expense>gross:
            high=net
        else:
            low=net
    net = (low+high)/2
    expense = fee*math.fsum(abs(net*w-v)*e for w,v,e in zip(desired,values,exposure))
    assert math.isclose(net+expense,gross,rel_tol=1e-12,abs_tol=1e-14)
    return net,expense


def mix(days, legs, initial_weights, targets, fee):
    units = list(initial_weights)
    pending = None
    rows,events = [],[]
    for d in days:
        marks = [leg[d] for leg in legs]
        values = [u*r['before_open'] for u,r in zip(units,marks)]
        pre_nav = math.fsum(values)
        if pending is not None:
            previous,weights = pending
            ratio = [r['pre_notional']/r['before_open'] for r in marks]
            net,cost = net_transfer(values,weights,ratio,fee)
            units = [net*w/r['before_open'] for w,r in zip(weights,marks)]
            events.append(dict(signal_date=previous,execution_date=d,weights=weights,fee=cost))
        nav = math.fsum(u*r['nav'] for u,r in zip(units,marks))
        low = min(pre_nav,math.fsum(u*r['low_nav'] for u,r in zip(units,marks)))
        if min(nav,low)<=0:
            raise ValueError('WEATHER_MIX_PORTFOLIO_NONPOSITIVE')
        rows.append(dict(date=d,nav=nav,intraday_lower_bound=low,
                         short_weight=units[0]*marks[0]['nav']/nav))
        pending = (d,targets[d]) if d in targets else None
    assert all(x['signal_date']<x['execution_date'] for x in events)
    return rows,events


def measure(rows, left, right):
    subset = [r for r in rows if left<=r['date']<=right]
    before = [r for r in rows if r['date']<left]
    start,initial = (before[-1]['date'],before[-1]['nav']) if before else (subset[0]['date'],1.)
    peak = initial
    peak_day = start
    worst = 0.
    dates = None
    for r in subset:
        if r['nav']>peak:
            peak,peak_day = r['nav'],r['date']
        dd = 1-r['nav']/peak
        if dd>worst:
            worst,dates = dd,[peak_day,r['date']]
    last = subset[-1]
    span = (dt.date.fromisoformat(last['date'])-dt.date.fromisoformat(start)).days
    growth = last['nav']/initial
    cagr = math.expm1(math.log(growth)*365.25/span)
    return dict(cagr=cagr,return_in_window=growth-1,drawdown=worst,calmar=cagr/worst if worst else None,
                peak_trough=dates,latest_drawdown=1-last['nav']/peak)


def regimes(days, signals, prices):
    close = [r['close'] for r in prices['SOXX']]
    states = {}
    for i,d in enumerate(days):
        if d not in signals:
            continue
        r = signals[d]['SOXX']
        path = [math.log(close[j]/close[j-1]) for j in range(i-19,i+1)]
        travel = math.fsum(abs(v) for v in path)
        efficiency = math.fsum(path)/travel if travel else 0.
        states[d] = '弱势' if not r['bull'] or not r['above200'] else '持续上涨' if efficiency>=.5 else '温和或震荡'
    return states


def strengths(days, states, short, long_leg, market, distributions, prices, funding):
    soxs = {r['session']:r['close'] for r in prices['SOXS']}
    groups = {}
    for p,d in zip(days,days[1:]):
        group = groups.setdefault(states[p],[])
        g = (dt.date.fromisoformat(d)-dt.date.fromisoformat(p)).days
        short_unit = 1-(soxs[d]+distributions['SOXS'].get(d,0.))/soxs[p]-funding*g/365
        long_unit = (market['SOXL'][d]['close']+distributions['SOXL'].get(d,0.))/market['SOXL'][p]['close']-1
        group.append((short_unit,long_unit,short[d]['nav']/short[p]['nav']-1,
                      long_leg[d]['nav']/long_leg[p]['nav']-1))
    return {name:dict(days=len(rows),average_daily=[math.fsum(col)/len(rows) for col in zip(*rows)],
                      long_leg_wins=sum(r[3]>r[2] for r in rows)) for name,rows in groups.items()}


def run():
    source = three.read(SOURCE/'protocol.json')['inputs']
    verify_hashes(source)
    days,bars,ends,prices,dividends,pred,_,strict,hashes,_ = sizes.previous.inputs()
    market,distributions,signals,carry,new_hashes,audit = long.long_inputs(days,prices,dividends)
    hashes.update(new_hashes)
    sample = list(signals)
    first = sample[0]
    active_path = sizes.SOURCE/'signals.json'
    active = three.read(active_path)['active']
    levels = {s:{d:max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                       .75 if active[d] else 0.) for d,v in rows.items()} for s,rows in strict.items()}
    states = regimes(days,signals,prices)
    last_month_days = {d for d,e in zip(sample,sample[1:]) if d[:7]!=e[:7]}
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    folder = three.ROOT/'research'/('weather_mix_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    hashes.update({str(p):sha(p) for p in (Path(__file__),Path(long.__file__),active_path,
                    SOURCE/'accounts/95.json',SOURCE/'accounts/100.json')})
    save(folder,'protocol.json',dict(inputs={**source,**hashes},start=first,end=sample[-1],cash='3m_lagged',
        score_attribution='prior_close_regime',relative_lookback=63,trend_efficiency=.5,routing_weights=[.25,.75]))
    save(folder,'input_audit.json',audit)
    save(folder,'signals.json',signals)
    output = {}
    attribution = {}
    windows = {'full':(first,recent.END),'wave':('2026-06-23',recent.END),
               'covid':('2020-02-19','2020-04-30'),'2022':('2022-01-01','2022-12-31'),
               '2025':('2025-01-01','2025-12-31')}
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for cost,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+cost
            main = scenario=='neutralized_main'
            fee = slip+.00036
            short = {}
            for n in (95,100):
                sleeves = {s:three.sleeve_account(targets.direct.replay(
                    bars,ends,price,dv,pred,levels[s],n/100,fund,slip)) for s in three.SYMBOLS}
                account = three.combine(sleeves)
                if main:
                    assert export_account(account,neutral,fund)==three.read(SOURCE/'accounts'/f'{n}.json')
                short[n] = short_marks(account,bars,sample)
            long_legs = {}
            for n in ('long','shared'):
                sleeves = {}
                for s in three.SYMBOLS:
                    guard = {d:levels[s][d]>=.75 for d in sample} if n=='shared' else {}
                    sleeves[s],fills = long.replay(s,signals,market,distributions,carry,fee,guard)
                    if main:
                        save(folder,f'long_sleeves/{n}_{s}.json',dict(ledger=sleeves[s],fills=fills))
                long_legs[n] = aggregate_long(sleeves,sample)
            leg = long_legs['shared']
            trend_weights = {d:(.25,.75) if states[d]=='持续上涨' else (.75,.25) for d in last_month_days}
            relative_weights = {}
            for i,d in enumerate(sample):
                if d in last_month_days and i>=63:
                    p = sample[i-63]
                    sg,lg = short[100][d]['nav']/short[100][p]['nav'],leg[d]['nav']/leg[p]['nav']
                    relative_weights[d] = (.25,.75) if lg>sg else (.75,.25)
            cases = {
                'short95':(short[95],leg,(1.,0.),{}),'short100':(short[100],leg,(1.,0.),{}),
                'long':(short[100],long_legs['long'],(0.,1.),{}),'shared':(short[100],leg,(0.,1.),{}),
                'fixed75':(short[100],long_legs['long'],(.75,.25),{}),'fixed_shared':(short[100],leg,(.75,.25),{}),
                'monthly50_independent':(short[100],long_legs['long'],(.5,.5),dict.fromkeys(last_month_days,(.5,.5))),
                'monthly75_independent':(short[100],long_legs['long'],(.75,.25),dict.fromkeys(last_month_days,(.75,.25))),
                'monthly50':(short[100],leg,(.5,.5),dict.fromkeys(last_month_days,(.5,.5))),
                'monthly75':(short[100],leg,(.75,.25),dict.fromkeys(last_month_days,(.75,.25))),
                'trend':(short[100],leg,(.75,.25),trend_weights),
                'relative':(short[100],leg,(.75,.25),relative_weights)}
            output[scenario] = {}
            for n,(s,l,weights,changes) in cases.items():
                rows,events = mix(sample,(s,l),weights,changes,fee)
                values = {k:measure(rows,left,right) for k,(left,right) in windows.items()}
                values['annual'] = {str(y):measure(rows,max(first,f'{y}-01-01'),min(recent.END,f'{y}-12-31'))
                                    for y in range(2017,2027)}
                output[scenario][n] = values
                if main:
                    save(folder,f'accounts/{n}.json',dict(ledger=rows,allocations=events))
            if main:
                attribution = strengths(sample,states,short[100],long_legs['long'],market,
                                        {**distributions,'SOXS':dv},prices,fund)
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=output,strength_by_prior_regime=attribution))
    main = output['neutralized_main']
    lines = ['# SOXL 多头与 SOXS 空头混合比较','',
        f'同窗 {first} 至 {recent.END}。短腿使用 75% 晴雨防守，长腿根据原文公开规则近似构建。',
        '组合使用各自资本。月度切换基于上一收盘信息，按开盘比例调整并计摩擦。共用防守时长腿暂停 SOXL。',
        '趋势路线在 QQQ 强、SOXX 年线上方且近20日路径效率≥0.5 时偏多头，其余偏空头。相对路线看过去63个收盘的策略净值增长。',
        '', '|策略|年化|最大收盘回撤|Calmar|最近波段收益|最近波段回撤|', '|---|---:|---:|---:|---:|---:|']
    for n,x in main.items():
        f,w = x['full'],x['wave']
        lines.append(f'|{LABELS[n]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{w["return_in_window"]:.2%}|{w["drawdown"]:.2%}|')
    lines += ['', '|前一日状态|日数|单位 SOXS 空头 bp/日|SOXL bp/日|实际空腿 bp/日|实际长腿 bp/日|',
              '|---|---:|---:|---:|---:|---:|']
    for name,x in attribution.items():
        lines.append('|'+ '|'.join([name,str(x['days']),*[f'{v*10000:.2f}' for v in x['average_daily']]])+'|')
    lines += ['', '|年份|SOXS 空腿100%|MD近似长腿|领先腿|', '|---|---:|---:|---|']
    for year,x in main['short100']['annual'].items():
        s,l = x['return_in_window'],main['long']['annual'][year]['return_in_window']
        lines.append(f'|{year}|{s:.2%}|{l:.2%}|'+('SOXL 长腿' if l>s else 'SOXS 空腿')+'|')
    lines += ['', '单位标的列用于识别强势期，按各日相同名义比较含分配款日收益，实际策略另列。',
        '各年、2020/2022/2025 与压力情景见 results.json。所有长腿使用真实 ETF 日线与三月国债利率代理现金。',
        '原作者执行细节有近似，组合不是原作者逐笔复刻；真实保证金和资金费另待验证。',
        '[原晴雨公开说明](https://aiyuan.ai/signals/guide/semis-qingyu) · [Direxion 日杠杆说明](https://www.direxion.com/uploads/SOXL-SOXS-Fact-Sheet.pdf)']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
