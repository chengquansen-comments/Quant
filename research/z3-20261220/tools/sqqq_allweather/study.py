"""Predeclared multi-asset research, with explicit ex-date cash flows."""
import csv
import datetime as dt
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.sqqq_research.risk_search import schedule
from tools.sqqq_research.study import risk_flags, full_week_endpoints
from .fetch import OUT, SYMBOLS, START, END
from .sleeve import simulate

BASE = {'IEF': .20, 'TLT': .15, 'GLD': .20, 'DBC': .10}
WEIGHTS = (.10, .15, .20)


def load_inputs():
    folder = OUT / 'inputs'
    manifest = json.loads((folder / 'manifest.json').read_text())
    data = {}
    for name, sha in manifest['sha256'].items():
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError('INPUT_HASH_MISMATCH:'+name)
        data[name[:-5]] = json.loads(raw)
    import exchange_calendars as xc
    dates = [d.date() for d in xc.get_calendar('XNYS').sessions_in_range(START, END)]
    indexed = {}
    for adjustment in ('raw', 'split', 'all'):
        indexed[adjustment] = {}
        for symbol in SYMBOLS:
            rows = data[adjustment][symbol]
            days = [dt.date.fromisoformat(r['t'][:10]) for r in rows]
            if days != dates:
                raise ValueError('INCOMPLETE_OR_DUPLICATE_CALENDAR:'+symbol+':'+adjustment)
            for r in rows:
                if (not all(math.isfinite(r[k]) for k in ('o','h','l','c','v'))
                        or not 0 < r['l'] <= min(r['o'],r['c']) <= max(r['o'],r['c']) <= r['h']
                        or r['v'] < 0):
                    raise ValueError('BAD_OHLCV:'+symbol)
            indexed[adjustment][symbol] = dict(zip(dates, rows))
    dividends = {s: {} for s in SYMBOLS}
    ids, payment_dates, grouped = set(), {}, defaultdict(list)
    for event in data['dividends']:
        if event['id'] in ids:
            raise ValueError('DUPLICATE_CORPORATE_ACTION')
        ids.add(event['id'])
        key = (event['symbol'],event['ex_date'],event['rate'],event['special'])
        grouped[key].append(event)
    # Vendor has QQQ's 2022-09-19 ordinary dividend twice with different pay dates.
    # Count one entitlement; latest pay date conservatively delays spendability.
    actions = [max(events,key=lambda e:e.get('payable_date',e['ex_date'])) for events in grouped.values()]
    for event in actions:
        s, day = event['symbol'], dt.date.fromisoformat(event['ex_date'])
        if s not in dividends or day not in indexed['split'][s]:
            raise ValueError('UNMATCHED_CORPORATE_ACTION')
        factor = indexed['split'][s][day]['c'] / indexed['raw'][s][day]['c']
        rate = float(event['rate']) * factor
        if not math.isfinite(rate) or rate < 0:
            raise ValueError('BAD_DIVIDEND')
        dividends[s][day] = dividends[s].get(day, 0.) + rate
        # Earlier vendor records omit payment dates: delay spendability 30 days.
        payable = (dt.date.fromisoformat(event['payable_date']) if event.get('payable_date')
                   else day+dt.timedelta(days=30))
        if payable < day:
            raise ValueError('PAYABLE_BEFORE_EX_DATE')
        key = (s,day)
        if key in payment_dates and payment_dates[key] != payable:
            raise ValueError('AMBIGUOUS_PAYMENT_DATE')
        payment_dates[key] = payable
    bars = [dict(date=d, SQQQ=indexed['split']['SQQQ'][d]['o'],
                 SQQQ_close=indexed['split']['SQQQ'][d]['c'],
                 SQQQ_high=indexed['split']['SQQQ'][d]['h'],
                 QQQ=indexed['split']['QQQ'][d]['o'],
                 QQQ_close=indexed['split']['QQQ'][d]['c'],
                 dividend=dividends['SQQQ'].get(d, 0.)) for d in dates]
    manifest = {**manifest,'missing_payment_dates_delayed_30_days':sum(not e.get('payable_date') for e in actions),
                'duplicate_entitlement_records_removed':len(data['dividends'])-len(actions),
                'conflicting_payment_dates_use_latest':True}
    return dates, indexed['split'], dividends, bars, manifest, payment_dates


def sleeve_path(bars, borrow=5., fees=3.6, lag=False):
    flags = risk_flags(bars, full_week_endpoints(bars))
    guard = schedule(flags, 'W01_03', False, 2, .05, lag=lag)
    result = simulate(bars, target=1., borrow_pct=borrow, trade_bps=fees,
                      guard_schedule=guard, liquidate=False)
    if result[1]['ruin'] or len(result[5]) != len(bars):
        raise ValueError('SLEEVE_RUIN_OR_INCOMPLETE')
    return {r['date']: r for r in result[5]}, result[1]


def portfolio(dates, prices, dividends, fund, weights, *, fees=3.6, payment_dates=None):
    """Monthly close-frozen quantities; next-open sells finance capped buys."""
    if any(not math.isfinite(w) or w < 0 for w in weights.values()) or abs(sum(weights.values())-1)>1e-10:
        raise ValueError('INVALID_WEIGHTS')
    bps = fees / 10000
    holdings = dict.fromkeys(weights, 0.)
    cash, paid_fee, turnover = 1., 0., 0.
    rebalance_days, capped_buys = [], 0
    path, previous_close, previous_equity = [], None, 1.
    unpaid, receivable = {}, 0.

    def quote(symbol, day, field):
        return fund[day][field+'_nav'] if symbol == 'SHORT' else prices[symbol][day][{'open':'o','close':'c','low':'l'}[field]]

    def unit_fee(symbol, day):
        # Proportional fund subscription/redeem scales underlying short shares.
        return quote(symbol,day,'open')*bps*(fund[day]['exposure_open'] if symbol == 'SHORT' else 1.)

    def value(day, field):
        return cash + receivable + sum(q*quote(s,day,field) for s,q in holdings.items())

    for i, day in enumerate(dates):
        # Ex-date claims affect NAV immediately; only paid cash can fund purchases.
        for s,q in holdings.items():
            if s != 'SHORT' and day in dividends[s]:
                due = payment_dates[(s,day)] if payment_dates is not None else day
                unpaid[due] = unpaid.get(due,0.) + q*dividends[s][day]
        for due in [d for d in unpaid if d<=day]:
            cash += unpaid.pop(due)
        receivable = sum(unpaid.values())
        if i == 0:
            # SHORT unit NAV already includes its initial underlying trade cost.
            scale = 1/(1+bps*sum(w for s,w in weights.items() if s != 'SHORT'))
            for s,w in weights.items():
                holdings[s] = w*scale if s == 'SHORT' else w*scale/quote(s,day,'open')
                cost = 0. if s == 'SHORT' else w*scale*bps
                cash -= w*scale+cost
                paid_fee += cost
        elif (day.year,day.month) != (dates[i-1].year,dates[i-1].month):
            # Orders derive solely from the previous completed session close.
            targets = {s: weights[s]*previous_equity/previous_close[s] for s in weights}
            deltas = {s: targets[s]-holdings[s] for s in weights}
            for s,delta in deltas.items():
                if delta < 0:
                    cost = -delta*unit_fee(s,day)
                    cash += -delta*quote(s,day,'open')-cost
                    holdings[s] += delta
                    paid_fee += cost
                    turnover += -delta*quote(s,day,'open')
            required = sum(delta*(quote(s,day,'open')+unit_fee(s,day)) for s,delta in deltas.items() if delta>0)
            fill = min(1.,max(0.,cash)/required) if required else 1.
            capped_buys += int(fill < 1.-1e-10)
            for s,delta in deltas.items():
                if delta > 0:
                    qty = delta*fill
                    cost = qty*unit_fee(s,day)
                    cash -= qty*quote(s,day,'open')+cost
                    holdings[s] += qty
                    paid_fee += cost
                    turnover += qty*quote(s,day,'open')
            rebalance_days.append(day.isoformat())
        if cash < -1e-9:
            raise ValueError('UNFUNDED_PORTFOLIO')
        opened, closed, low = (value(day,f) for f in ('open','close','low'))
        if min(opened,closed,low) <= 0:
            raise ValueError('NONPOSITIVE_PORTFOLIO_EQUITY')
        path.append({'date':day,'open':opened,'close':closed,'conservative_low':low,
                     'short_notional_weight': (holdings['SHORT']*fund[day]['shares']*prices['SQQQ'][day]['c']/closed
                                               if 'SHORT' in holdings else 0.),
                     'cash':cash,'dividend_receivable':receivable})
        previous_close = {s:quote(s,day,'close') for s in weights}
        previous_equity = closed
    # Close-price liquidation costs are explicit; no future trade is fabricated.
    terminal_cost = sum(q*quote(s,dates[-1],'close')*bps*(fund[dates[-1]]['exposure_close'] if s=='SHORT' else 1.)
                        for s,q in holdings.items())
    path[-1]['close'] -= terminal_cost
    paid_fee += terminal_cost
    return path, {'external_transaction_cost':paid_fee,'turnover':turnover,
                  'monthly_rebalances':len(rebalance_days),'cash_capped_buy_days':capped_buys,
                  'max_short_notional_weight':max(p['short_notional_weight'] for p in path)}


def metrics(path, start=None, end=None):
    subset = [p for p in path if (start is None or p['date'].isoformat()>=start) and (end is None or p['date'].isoformat()<=end)]
    if not subset:
        return None
    first = path.index(subset[0])
    baseline = path[first-1]['close'] if first else 1.
    peak_close = peak_observed = peak_low = baseline
    mdd_close = mdd_observed = low_stress = 0.
    returns, last = [], baseline
    for p in subset:
        returns.append(p['close']/last-1)
        last = p['close']
        peak_close = max(peak_close,last)
        mdd_close = min(mdd_close,last/peak_close-1)
        peak_observed=max(peak_observed,p['open'],last)
        # Chronological open followed by close, rather than same-day look-ahead.
        for v in (p['open'],last):
            peak_low=max(peak_low,v)
            mdd_observed=min(mdd_observed,v/peak_low-1)
        low_stress=min(low_stress,p['conservative_low']/peak_observed-1)
    years = ((subset[-1]['date']-(path[first-1]['date'] if first else subset[0]['date'])).days or 1)/365.25
    total = subset[-1]['close']/baseline-1
    cagr = (1+total)**(1/years)-1
    return {'total_return':total,'cagr':cagr,'mdd_close':mdd_close,'mdd_open_close':mdd_observed,
            'calmar_close':cagr/abs(mdd_close) if mdd_close<0 else None,
            'volatility':statistics.stdev(returns)*math.sqrt(252) if len(returns)>1 else 0.,
            'conservative_same_day_low_vs_observed_peak':low_stress,
            'terminal_nav':subset[-1]['close']/baseline}


def summarize(path, audit):
    return {'full':metrics(path), 'pre2024_seen':metrics(path,end='2023-12-31'),
            'post2024_seen':metrics(path,start='2024-01-01'),
            'covid':metrics(path,start='2020-02-03',end='2020-06-30'),
            'year2022':metrics(path,start='2022-01-01',end='2022-12-31'),
            'years':{str(y):metrics(path,start=f'{y}-01-01',end=f'{y}-12-31') for y in range(2016,2027)},
            'audit':audit}


def main():
    plan = {'weights':WEIGHTS,'fixed':BASE,'growth_sleeve':'CURRENT_SHORT_SQQQ_RESEARCH',
            'rebalance':'MONTH_END_CLOSE_QUANTITIES_NEXT_OPEN','borrow_pct':5.,'trade_bps':3.6,
            'collateral_interest':0.,'short_proceeds_reinvested':False,'dividend_accounting':'EX_DATE_ACCRUAL_PAYABLE_CASH',
            'missing_dividend_payment_date':'EX_DATE_PLUS_30_CALENDAR_DAYS',
            'automatic_orders_enabled':False,'independent_oos':False}
    atomic_write(OUT/'plan.json',canonical(plan))
    dates,prices,dividends,bars,manifest,payment_dates=load_inputs()
    fund,fund_audit=sleeve_path(bars)
    results,curves={},{}
    for kind in ('SHORT','QQQ'):
        for w in WEIGHTS:
            name=f'{kind}_{int(w*100)}'
            weights={**BASE,kind:w,'BIL':.35-w}
            path,audit=portfolio(dates,prices,dividends,fund,weights,payment_dates=payment_dates)
            results[name]=summarize(path,audit)
            curves[name]=path
    for name,weights in [('NO_GROWTH',{**BASE,'BIL':.35}),('SHORT_STANDALONE',{'SHORT':1.}),('QQQ_STANDALONE',{'QQQ':1.})]:
        path,audit=portfolio(dates,prices,dividends,fund,weights,payment_dates=payment_dates)
        results[name]=summarize(path,audit)
        curves[name]=path
    stress={}
    for label,kwargs in [('borrow10',{'borrow':10.}),('fee30bps',{'fees':30.}),('guard_lag1week',{'lag':True})]:
        stressed,sa=sleeve_path(bars,**kwargs)
        stress[label]={'sleeve':sa,'portfolios':{}}
        for w in WEIGHTS:
            weights={**BASE,'SHORT':w,'BIL':.35-w}
            path,audit=portfolio(dates,prices,dividends,stressed,weights,fees=kwargs.get('fees',3.6),payment_dates=payment_dates)
            stress[label]['portfolios'][str(w)]=summarize(path,audit)
    # Keep the original missing-distribution proxy as an explicitly separate diagnostic.
    proxy_bars=[{**b,'dividend':0.} for b in bars]
    proxy,proxy_audit=sleeve_path(proxy_bars)
    pp,pa=portfolio(dates,prices,dividends,proxy,{'SHORT':1.},payment_dates=payment_dates)
    results['SHORT_NO_DISTRIBUTIONS_DIAGNOSTIC']=summarize(pp,pa)
    report={'status':'RETROSPECTIVE_ETF_CASHFLOW_RESEARCH','plan':plan,'inputs':manifest,
            'first':str(dates[0]),'last':str(dates[-1]),'sessions':len(dates),
            'cash_distribution_events':{s:len(d) for s,d in dividends.items()},
            'sleeve_audit':fund_audit,'results':results,'stress':stress,
            'economic_implementation_verified':False,'broker_margin_verified':False,
            'binance_contract_performance':False,'independent_oos':False,'automatic_orders_enabled':False}
    source_files=[Path(__file__),Path(__file__).with_name('sleeve.py'),Path(__file__).with_name('fetch.py'),
                  Path(__file__).parents[1]/'sqqq_research/upstream/sqqq_v12_weekly.py',
                  Path(__file__).parents[1]/'sqqq_research/risk_search.py']
    report['source_sha256']={str(p.relative_to(Path(__file__).parents[2])):hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in source_files}
    atomic_write(OUT/'result.json',canonical(report))
    with (OUT/'equity.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow(['date']+list(curves))
        for i,d in enumerate(dates):
            writer.writerow([str(d)]+[v[i]['close'] for v in curves.values()])
    lines=['# SQQQ 全天候组合现金流回测','',f'样本：{dates[0]}—{dates[-1]}，{len(dates)}个交易日。',
           '按月再平衡，月末收盘冻结数量、次日开盘成交；无注资、净值复利。',
           '含官方现金分配款、借券年费5%、单边3.6基点、恢复额外25基点；抵押现金及卖空所得利息为零。',
           '历史已观察，非独立样本外。分配款除息日计提，支付日到账后才可投入；141条早期记录缺支付日期，按除息后30天允许投入。',
           'QQQ于2022-09-19同金额普通分配记录重复一条，去重并保守采用较晚支付日；保留原始响应与哈希。', '',
           '|方案|年化收益|收盘最大回撤|开收盘最大回撤|Calmar|年化波动|期末净值倍数|2022收益|',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,row in results.items():
        m=row['full']
        lines.append(f"|{name}|{m['cagr']:.2%}|{m['mdd_close']:.2%}|{m['mdd_open_close']:.2%}|{m['calmar_close']:.2f}|{m['volatility']:.2%}|{m['terminal_nav']:.3f}|{row['year2022']['total_return']:.2%}|")
    lines += ['', '## 2024年以来已观察历史', '',
              '|方案|年化收益|收盘最大回撤|','|---|---:|---:|']
    for name in ('SHORT_10','SHORT_15','SHORT_20','QQQ_10','QQQ_15','QQQ_20','NO_GROWTH','SHORT_STANDALONE'):
        m=results[name]['post2024_seen']
        lines.append(f"|{name}|{m['cagr']:.2%}|{m['mdd_close']:.2%}|")
    lines += ['', '提高SQQQ配置改善全期指标，但2024年以来反而降低组合收益、增加回撤。固定资本权重不等于已实现风险平价。',
              'QQQ替代组合按相同净资本比例比较，未匹配SQQQ隐含纳指敞口与波动率，不能据此将收益差全部归因为衰减收益。']
    lines += ['','## 压力情景','', '|情景|SQQQ子组合资金比例|年化收益|收盘最大回撤|','|---|---:|---:|---:|']
    for label,s in stress.items():
        for w,row in s['portfolios'].items():
            m=row['full']; lines.append(f"|{label}|{float(w):.0%}|{m['cagr']:.2%}|{m['mdd_close']:.2%}|")
    lines += ['','## 口径边界','',
              '这是研究单位净值的组合回放。子组合申赎同比例缩放内部持仓并计敞口交易成本；不能保证券商保证金和可借券条件。',
              '每日最高价空头权益与同日各多头最低价合成值仅为不同时发生极值的保守压力，不能当成实际盘中回撤。',
              '未模拟召回、强平、税费及盘中成交；Binance映射合约需独立计资金费和基差。',
              '固定资本权重不等于风险平价，未声称复刻桥水。原SQQQ策略与交易入口未修改。',
              '逐年、事件及压力明细见 result.json；每日收盘曲线见 equity.csv。']
    lines += ['', '## 复现', '', '```powershell',
              "& 'data/local/data_center/.venv/Scripts/python.exe' -B -m tools.sqqq_allweather.study",
              "& 'data/local/data_center/.venv/Scripts/python.exe' -B -m unittest tools.sqqq_allweather.test_study",'```',
              '原始快照保存在 inputs/，manifest.json保存数据哈希。fetch入口重新采集会替换本轮研究快照，复算现有结果无需重新采集。']
    atomic_write(OUT/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print(json.dumps({n:r['full'] for n,r in results.items()},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
