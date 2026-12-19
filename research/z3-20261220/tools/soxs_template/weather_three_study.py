"""Three independently managed SOXS sleeves using the accepted price rule."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from .breadth_study import inputs, ETF, PANEL
from .decade_credit_study import verify_hashes
from .decade_inputs import load_inputs
from .decade_study import START, END, DELAYS, relative_features, period_metrics
from .macro_study import ROOT
from .outer_research_study import save, sha
from .soxx_duration_policy import total_return, export_account
from .soxx_duration_study import FUNDING
from .soxx_pullback_inputs import prepare
from .strong_baseline import replay as baseline_replay
from .tail_state_study import read, digest, CURRENT, PRIOR
from . import weather_policy, weather_signals
from .weather_study import STATE as SINGLE_STATE, cells
from .weather_three_inputs import SMH, OUT, prepare_sleeve, verify_issuer

SYMBOLS = ('SOXX', 'XSD', 'SMH')
XSD = OUT/'20261106T060406_326839Z/manifest.json'
STATE = ROOT/'research_states/weather_three_v1.json'
MONEY_FIELDS = ('cash', 'short_shares', 'nav', 'fee', 'borrow_charge',
                'distribution_charge', 'cash_interest', 'intraday_low_nav')
LABELS = dict(CURRENT='CURRENT', SOXX='SOXX 单尺', XSD='XSD 单尺', SMH='SMH 单尺', THREE='三尺独立')


def scale_order(order, weight):
    return {**order, 'quantity':order['quantity']*weight} if order else None


def sleeve_account(account):
    return dict(status=account['status'],
        ledger=[{key:value/3 if key in MONEY_FIELDS else value for key,value in row.items()}
                for row in account['ledger']],
        fills=[{**scale_order(fill,1/3),'fee':fill['fee']/3} for fill in account['fills']],
        pending=scale_order(account['pending'],1/3))


def combine(accounts):
    failure_dates = [a['ledger'][-1]['date'] for a in accounts.values() if a['status']!='PASS_PRICE_PROXY']
    failed = min(failure_dates, default=None)
    ledger = []
    for rows in zip(*(accounts[s]['ledger'] for s in SYMBOLS)):
        day = rows[0]['date']
        if failed and day>=failed:
            break
        price = rows[0]['close']
        if any(r['date']!=day or r['close']!=price for r in rows):
            raise ValueError('WEATHER_THREE_ACCOUNT_ALIGNMENT')
        row = {key:math.fsum(r[key] for r in rows) for key in MONEY_FIELDS}
        if not math.isclose(row['nav'],row['cash']-row['short_shares']*price,rel_tol=1e-12,abs_tol=1e-7):
            raise ValueError('WEATHER_THREE_NAV_RECONCILIATION')
        row.update(date=day,close=price,exposure=row['short_shares']*price/row['nav'],
                   sleeve_nav={s:r['nav'] for s,r in zip(SYMBOLS,rows)})
        ledger.append(row)
    if not failed and any(len(a['ledger'])!=len(ledger) for a in accounts.values()):
        raise ValueError('WEATHER_THREE_TRUNCATED_ACCOUNT')
    fills = [{**f,'sleeve':s} for s,a in accounts.items() for f in a['fills']
             if not failed or f['execution_date']<failed]
    return dict(status='SLEEVE_FAILED' if failed else 'PASS_PRICE_PROXY', failure_date=failed,
        failure_sleeves=[s for s,a in accounts.items() if a['status']!='PASS_PRICE_PROXY' and a['ledger'][-1]['date']==failed],
        ledger=ledger,fills=sorted(fills,key=lambda f:(f['execution_date'],f['sleeve'])),
        pending={s:a['pending'] for s,a in accounts.items()} if not failed else None)


def summarize(account, ends, ready):
    failed = account.get('failure_date') or (account['ledger'][-1]['date'] if account['status']!='PASS_PRICE_PROXY' else None)

    def period(left,right):
        if failed and failed<=right:
            return dict(status='UNAVAILABLE_ACCOUNT_FAILED',failure_date=failed)
        m = period_metrics({**account,'status':'PASS_PRICE_PROXY'},ends,left,right)
        if 'borrow_charges' in m:
            m['funding_proxy_charges'] = m.pop('borrow_charges')
        return m

    return dict(status=account['status'],failure_date=failed,full=period(START,END),ready=period(ready,END),
        annual={str(y):period(max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)},
        fills=len(account['fills']),minimum_intraday_nav=min((r['intraday_low_nav'] for r in account['ledger']
            if 'intraday_low_nav' in r and r['date']>=START),default=None))


def drawdown_dates(account, start):
    peak = 20000.
    peak_day = start
    worst = dict(drawdown=0.)
    for row in account['ledger']:
        day = row['date']
        if day<start or row['nav']>=peak:
            peak,peak_day = row['nav'],day
        elif row['nav']/peak-1<worst['drawdown']:
            worst = dict(drawdown=row['nav']/peak-1,peak=peak_day,trough=day,
                         sleeve_nav=row.get('sleeve_nav'))
    return worst


def markdown(result):
    main = result['scenarios']['neutralized']['0']['main']
    lines = ['# SOXS 晴雨三把尺子独立风控', '',
        'SOXX、XSD、SMH 各用同一价格规则控制自己的 SOXS 空头。初始各占三分之一，独立复利。入险回补 25%，月首解除后按原完整周规则恢复。逐日汇总净值计算组合指标。',
        'XSD 补齐全窗 SIP 原始价、拆股价和公司行动，并补入发行方记录的 2016-03-18 每股 0.051945 美元分配款。SMH 复用冻结行情，分配款与发行方对照。',
        '主成本按名义计年化资金费 4.8783508%、单边额外滑点 10bp、手续费 3.6bp、原恢复额外 25bp。SOXS 价格及资金费为历史代理。',
        '', '|策略|十年年化|十年回撤|十年 Calmar|预热后年化|预热后回撤|预热后 Calmar|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name in LABELS:
        lines.append('|'+ '|'.join([LABELS[name],*cells(main[name]['full']),*cells(main[name]['ready'])])+'|')
    lines += ['', f'完整窗口为 {START} 至 {END}。共同预热后窗口为 {result["ready_start"]} 至 {END}，承接各账户当时的仓位及权益。',
        '', '|年份|CURRENT|SOXX 单尺|XSD 单尺|SMH 单尺|三尺独立|', '|---|---:|---:|---:|---:|---:|']
    for year in main['CURRENT']['annual']:
        values = [main[name]['annual'][year].get('total_return') for name in LABELS]
        lines.append('|'+year+'|'+'|'.join(f'{v:.2%}' if v is not None else '不可用' for v in values)+'|')
    lines += ['', '|公司行动|原 ML 额外延迟|成本|CURRENT 年化/回撤/Calmar|三尺年化/回撤/Calmar|',
        '|---|---:|---|---|---|']
    for adj,lags in result['scenarios'].items():
        for lag,costs in lags.items():
            for cost,summary in costs.items():
                for period,label in [('full','十年'),('ready','预热后')]:
                    lines.append('|'+ '|'.join([adj+' '+label,lag,cost,
                        ' / '.join(cells(summary['CURRENT'][period])),' / '.join(cells(summary['THREE'][period]))])+'|')
    lines += ['', '压力场景使用双倍资金费及 30bp 额外滑点。原 ML 延迟不改变三尺的价格信号。',
        '各尺的独立入险日期、持仓权重、失败门禁和资金轨迹见 JSON 产物。公司行动为当前来源快照，真实合约保证金及成交容量仍待验证。']
    return '\n'.join(lines)+'\n'


def run():
    days,bars,ends,prices,dividends,audit,_,frozen = inputs(ETF,PANEL)
    _,raw = load_inputs(ETF)
    funds = {'SOXX':prepare(raw,days)}
    issuer_path = XSD.parent/'issuer_dividends.json'
    issuer = read(issuer_path)
    issuer_xlsx = XSD.parent/issuer['XSD']['evidence']
    if sha(issuer_xlsx)!=issuer['XSD']['sha256']:
        raise ValueError('WEATHER_THREE_ISSUER_EVIDENCE_HASH')
    for symbol,path in [('XSD',XSD),('SMH',SMH)]:
        funds[symbol],hashes = prepare_sleeve(path,symbol,days)
        verify_issuer(funds[symbol],issuer[symbol],days)
        frozen.update(hashes)
    single = read(SINGLE_STATE)
    old_results = Path(single['report']).parent/'results.json'
    frozen[str(old_results)] = single['artifacts'][str(old_results)]
    verify_hashes({str(old_results):frozen[str(old_results)]})
    old = read(old_results)['cases']
    for name in ('CURRENT','price_combined_monthly_cut25'):
        for lags in old[name].values():
            for costs_by_lag in lags.values():
                for previous in costs_by_lag.values():
                    path = str(Path(previous['account_path']))
                    frozen[path] = single['artifacts'][path]
    for path in (FUNDING,PRIOR/'predictions.json',SINGLE_STATE,issuer_path,issuer_xlsx):
        frozen[str(path)] = sha(path)
    rate = float(read(FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    costs = dict(main=(rate,.001),stress=(rate*2,.003))
    sources = {str(p):sha(p) for p in Path(__file__).parent.glob('*.py')}
    protocol = dict(version='weather-three-v1',start=START,end=END,symbols=SYMBOLS,
        source_hashes=sources,inputs=frozen,rule='price_combined',cut=.25,release='monthly',
        initial_weights=[1/3]*3,inter_sleeve_rebalancing=False,costs=costs,delays=DELAYS)
    pid = digest(protocol)
    if STATE.exists():
        state = read(STATE)
        stored = read(Path(state['report']).parent/'protocol.json')
        # Historical dependencies are checked against their sealed set.
        verify_hashes({**stored['inputs'],**stored['source_hashes'],**state['artifacts']})
        if digest({**protocol,'source_hashes':stored['source_hashes']})!=state['protocol_id']:
            raise ValueError('WEATHER_THREE_PROTOCOL_CHANGED_REQUIRES_NEW_VERSION')
        print('ALREADY_COMPLETED '+state['report'],flush=True)
        return
    folder = ROOT/'research'/('weather_three_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',protocol)
    save(folder,'input_audit.json',dict(core=audit,symbols={s:v['audit'] for s,v in funds.items()}))
    qqq,spy = (total_return(days,prices[s],dividends[s]) for s in ('QQQ','SPY'))
    signals = {s:weather_signals.build(days,f['total_return'],qqq,spy,[]) for s,f in funds.items()}
    ready = max(v['audit']['first_bubble_ready'] for v in signals.values())
    risk = {s:v['risks']['price_combined'] for s,v in signals.items()}
    schedules = {s:weather_policy.schedule(days,r,'monthly') for s,r in risk.items()}
    for s in SYMBOLS:
        save(folder,'signals/'+s+'.json',dict(total_return=funds[s]['total_return'],
            rows=signals[s]['rows'],schedule=schedules[s]))
    active_counts = [sum(schedules[s][d]['active'] for s in SYMBOLS) for d in days if d>=START]
    signal_stats = dict(active_sleeves_days={str(n):active_counts.count(n) for n in range(4)},
        sleeves={s:dict(active_days=sum(r['active'] for d,r in schedules[s].items() if d>=START),
            entries=[d for d,r in schedules[s].items() if d>=START and r['entering']],
            bubble_entries=signals[s]['audit']['bubble_entries']) for s in SYMBOLS})
    price = relative_features(days,prices,ends)
    forecasts = read(PRIOR/'predictions.json')[CURRENT]
    scenarios = {}
    parity = 0
    for adj in ('neutralized','raw_price'):
        neutral = adj=='neutralized'
        dv = dividends['SOXS'] if neutral else {}
        scenarios[adj] = {}
        for lag in map(str,DELAYS):
            scenarios[adj][lag] = {}
            for cost,(fund,slip) in costs.items():
                current,_ = baseline_replay('CURRENT_ML',bars,ends,price,dv,forecasts[lag],(fund*365.25/365,slip))
                unit = {s:weather_policy.replay(bars,ends,price,dv,forecasts[lag],risk[s],fund,slip,
                    cut=.25,release='monthly')[0] for s in SYMBOLS}
                sleeve = {s:sleeve_account(a) for s,a in unit.items()}
                combined = combine(sleeve)
                clone = combine(dict.fromkeys(SYMBOLS,sleeve_account(current)))
                assert clone['status']==current['status'] and len(clone['ledger'])==len(current['ledger'])
                assert all(math.isclose(x['nav'],y['nav'],rel_tol=1e-13) and
                    math.isclose(x['short_shares'],y['short_shares'],rel_tol=1e-13)
                    for x,y in zip(clone['ledger'],current['ledger']))
                for name,old_name,a in [('CURRENT','CURRENT',current),('SOXX','price_combined_monthly_cut25',unit['SOXX'])]:
                    previous = Path(old[old_name][adj][lag][cost]['account_path'])
                    verify_hashes({str(previous):frozen[str(previous)]})
                    if export_account(a,neutral,fund)!=read(previous):
                        raise ValueError('WEATHER_THREE_PRIOR_PARITY:'+name)
                    parity+=1
                cases = {'CURRENT':current, **unit, 'THREE':combined}
                summary = {name:summarize(a,ends,ready) for name,a in cases.items()}
                for name,a in {'CURRENT':current, **sleeve, 'THREE':combined}.items():
                    path = f'accounts/{adj}_{lag}_{cost}_{name}.json'
                    save(folder,path,export_account(a,neutral,fund))
                    summary[name]['account_path'] = path
                scenarios[adj][lag][cost] = summary
                if neutral and lag=='0' and cost=='main':
                    signal_stats['drawdowns'] = {n:{w:drawdown_dates(cases[n],d) for w,d in
                        [('full',START),('ready',ready)]} for n in ('CURRENT','THREE')}
                    signal_stats['end_weights'] = {s:sleeve[s]['ledger'][-1]['nav']/combined['ledger'][-1]['nav']
                        for s in SYMBOLS} if combined['status']=='PASS_PRICE_PROXY' else None
                print(f'{adj} lag={lag} {cost} complete',flush=True)
    verify_hashes({**frozen,**sources})
    result = dict(scenarios=scenarios,ready_start=ready,signal_stats=signal_stats)
    save(folder,'results.json',result)
    save(folder,'verification.json',dict(prior_account_parities=parity,identical_sleeve_checks=parity//2,
        paired_scenarios=parity//2,source_and_input_hashes_verified=True))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    artifacts = {str(p):sha(p) for p in folder.rglob('*') if p.is_file()}
    atomic_write(STATE,canonical(dict(protocol_id=pid,report=str(folder/'report.md'),artifacts=artifacts)))
    print('COMPLETE '+str(folder),flush=True)


if __name__ == '__main__':
    run()
