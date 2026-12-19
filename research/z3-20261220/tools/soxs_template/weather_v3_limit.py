"""Replay V3 with prior-close DAY limits and explicit unfilled orders."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_leg_reset3_champion as champion
from . import weather_v3_limit_long as long_leg, weather_v3_limit_short as short_leg
from . import weather_v3_limit_prices as price_source
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v3_extreme_soxl import metrics


GAUGES = champion.parent.two.GAUGES
TARGETS = (.3, .3, .2, .2)
CASES = {
    'close_order_open': (0, False, 'market'),
    'internal_close_limit': (0, False, 'internal'),
    'close_limit': (0, False, 'joint'),
    'passive_50bp': (50, False, 'joint'),
    'passive_100bp': (100, False, 'joint'),
    'close_limit_touch': (0, True, 'joint'),
}
LABELS = {
    'v3': '原 V3 开盘成交',
    'close_order_open': '收盘定数量／次开盘成交',
    'internal_close_limit': '收盘价挂单／内部调资',
    'close_limit': '收盘价挂单',
    'passive_50bp': '被动偏移 0.5%',
    'passive_100bp': '被动偏移 1.0%',
    'close_limit_touch': '收盘价触价即成交',
}


class Execution:
    def __init__(self, bars, prior_native, offsets, touch=False, market=False):
        self.bars, self.prior_native = bars, prior_native
        self.offset, self.touch, self.market = offsets / 10_000, touch, market

    def limit_price(self, asset, quantity, signal_day, day=None):
        close = (self.prior_native[asset] if day == champion.full.FIRST
                 else self.bars[asset][signal_day]['close'])
        return close * (1 - math.copysign(self.offset, quantity))

    def __call__(self, asset, quantity, signal_day, day):
        assert quantity and signal_day < day
        bar = self.bars[asset][day]
        if self.market:
            return None, bar['open'], True
        limit = self.limit_price(asset, quantity, signal_day, day)
        side = math.copysign(1., quantity)
        def crosses(price):
            distance = side * (price - limit)
            return distance < 0 or self.touch and distance == 0
        if crosses(bar['open']):
            return limit, bar['open'], True
        if crosses(bar['low' if quantity > 0 else 'high']):
            return limit, limit, False
        return limit, None, False


def pack(short, long):
    indices = [champion.v2.three.SYMBOLS.index(s) for s in GAUGES]
    sleeves = [short['short_series'][i] for i in indices] + [long['new_long'][s]['ledger'] for s in GAUGES]
    positions = [{d: ('SOXS', row['quantity'], row['mark'])
                  for d,row in short['positions'][s].items()} for s in GAUGES]
    positions.extend({d: (r['asset'], r['signed_quantity'], r['close_mark'])
                      for d,r in long['new_long'][s]['ledger'].items()} for s in GAUGES)
    return sleeves, positions


def package(old, target, positions, quote, signal, day):
    net = {}
    for u, v, (asset, quantity, _) in zip(old, target, positions, strict=True):
        if asset and quantity and u != v:
            net[asset] = net.get(asset, 0.) + (v-u) * quantity
    return [(asset, shares, *quote(asset, shares, signal, day)) for asset, shares in net.items()
            if abs(shares) > 1e-12]


def paired_portfolio(days, sleeves, positions, blocked, deploy, fees, quote, marks):
    units, reserves = list(TARGETS), [0.] * 4
    book, events = [], []
    pending = None
    for day in days:
        rows = [s[day] for s in sleeves]
        opening = [r['before_open'] for r in rows]
        previous_equity = math.fsum(u*p+c for u,p,c in zip(units, opening, reserves, strict=True))
        low = math.fsum(u*r['low_nav']+c for u,r,c in zip(units, rows, reserves, strict=True))
        if pending:
            signal, target, cash, deploy_only, prior_positions = pending
            requests = package(units, target, prior_positions, quote, signal, day)
            filled = not deploy_only or all(not needs or actual
                                            for needs,actual in zip(deploy_only,deploy[day],strict=True))
            filled = filled and all(at_open for _,_,_,_,at_open in requests)
            fee = sum(abs(q)*price*max(fees) for _,q,_,price,_ in requests) if filled else 0.
            if filled:
                # The close-fixed quantities change equity by marked execution improvement less cost.
                adjustment = sum(q*(marks[a][day]['open']-price) for a,q,_,price,_ in requests) - fee
                residue = previous_equity + adjustment - math.fsum(
                    u*p+c for u,p,c in zip(target,opening,cash,strict=True))
                filled = residue >= -1e-12
                if filled:
                    units = target
                    reserves = [c+max(0.,residue)*w for c,w in zip(cash,TARGETS,strict=True)]
                    post = math.fsum(u*p+c for u,p,c in zip(units,opening,reserves,strict=True))
                    assert math.isclose(post, previous_equity+adjustment, abs_tol=1e-10, rel_tol=1e-12)
                    low = math.fsum(u*r['low_nav']+c for u,r,c in zip(units,rows,reserves,strict=True))
            events.append(dict(date=day, signal_date=signal, filled=filled, fee=fee if filled else 0.,
                               requests=requests, kind='reserve_deploy' if deploy_only else 'rebalance'))
        values = [u*r['nav']+c for u,r,c in zip(units,rows,reserves,strict=True)]
        nav = math.fsum(values)
        low = min(low, nav, previous_equity)
        if not (math.isfinite(nav) and 0 < low <= nav):
            raise ValueError(f'V3_LIMIT_PORTFOLIO_EQUITY:{day}')
        book.append(dict(date=day, nav=nav, intraday_lower_bound=low, sleeve_nav=values,
                         reserve=math.fsum(reserves)))
        pending = None
        if day == days[-1]:
            continue
        closing = [r['nav'] for r in rows]
        exposure = [abs(q)*p for _,q,p in (s[day] for s in positions)]
        next_units, next_cash = units[:], reserves[:]
        # Only an accepted order is known at this close. Actual open fills are checked on the next day.
        deploy_signal = blocked[day][1]
        for i, allowed in enumerate(deploy_signal):
            if allowed and reserves[i] > 0:
                invested = reserves[i] / (1+fees[i]*exposure[i]/closing[i])
                next_units[i] += invested/closing[i]
                next_cash[i] = 0.
        if abs(math.fsum(values[:2])/nav-.60) > champion.PARAMETERS['rebalance_band'] + 1e-12:
            stopped = blocked[day][0]+[False,False]
            next_units, next_cash, _ = champion.v2.engine.allocate(
                units,reserves,closing,exposure,TARGETS,stopped,fees)
            pending = day,next_units,next_cash,None,[s[day] for s in positions]
        elif next_units != units:
            changed = [v>u for u,v in zip(units,next_units,strict=True)][:2]
            pending = day,next_units,next_cash,changed,[s[day] for s in positions]
    return dict(ledger=book, transfers=events)


def replay(bundle, scenario, quote, capital, marks):
    days = bundle['sample']
    short = short_leg.short_replay(bundle, scenario, quote)
    long = long_leg.long_replay(bundle, scenario, quote)
    sleeves, positions = pack(short,long)
    statuses = short['native_status']
    prior = bundle['previous']
    fees = champion.v2.base.SCENARIOS[scenario][1]
    fees = [champion.v2.base.SHORT_FEE+fees]*2 + [champion.v2.base.SPOT_FEE+fees]*2
    short_orders = {s: short['execution_orders'][s] for s in GAUGES}
    open_additions = {s: {r['date'] for r in orders if r['price'] is not None and r['at_open']
                         and r['quantity'] < 0} for s,orders in short_orders.items()}
    filled_deploy = {d: [d in open_additions[s] for s in GAUGES] for d in days}
    allowed = {d: [not statuses[s][prior[d]]['new_allowed'] for s in GAUGES] for d in days}
    if capital == 'joint':
        close_policy = {d: ([not statuses[s][d]['close_new_allowed'] for s in GAUGES],
                            [bool(statuses[s][d]['pending'] and statuses[s][d]['pending']['quantity']>0)
                             for s in GAUGES]) for d in days}
        book = paired_portfolio(days,sleeves,positions,close_policy,filled_deploy,fees,quote,marks)
    else:
        book = champion.portfolio()(days,sleeves,allowed,filled_deploy,fees)
    orders = [dict(r, leg='short',gauge=s) for s,rows in short_orders.items() for r in rows]
    orders += [r for r in long['execution_orders'] if r['gauge'] in GAUGES]
    return book, orders


def execution_stats(orders, transfers, window):
    lo, hi = window
    attempts = [r for r in orders if lo<=r['date']<=hi]
    filled = [r for r in attempts if r['price'] is not None]
    protective = [r for r in attempts if r['leg']=='short' and r['quantity']>0]
    capital = [r for r in transfers if lo<=r['date']<=hi and 'filled' in r]
    return dict(submitted=len(attempts), filled=len(filled), skipped=len(attempts)-len(filled),
        at_open=sum(r['at_open'] for r in filled), fill_rate=len(filled)/len(attempts) if attempts else None,
        cover_submitted=len(protective), cover_misses=sum(r['price'] is None for r in protective),
        capital_submitted=len(capital), capital_filled=sum(r['filled'] for r in capital),
        short_max_wait=max((dt.date.fromisoformat(r['date'])-dt.date.fromisoformat(
            r.get('first_signal',r['signal_date']))).days for r in protective) if protective else 0)


def check_execution():
    long_leg.check()
    bars = {'SOXS': {'a':dict(close=100.), 'b':dict(open=105.,low=99.,high=107.,close=101.),
                    'c':dict(open=101.,low=100.,high=105.,close=102.),
                    'd':dict(open=98.,low=95.,high=105.,close=96.)}}
    strict, touch = (Execution(bars,{},0,allow) for allow in (False,True))
    assert strict('SOXS',1.,'a','b') == (100.,100.,False)
    assert strict('SOXS',-1.,'a','b') == (100.,105.,True)
    assert strict('SOXS',1.,'a','c') == (100.,None,False)
    assert touch('SOXS',1.,'a','c') == (100.,100.,False)
    assert strict('SOXS',1.,'a','d') == (100.,98.,True)
    pos = [('SOXS',-.1,100.),('SOXS',-.1,100.),('SOXS',-.1,100.),(None,0.,0.)]
    assert package([1.,1.,1.,1.],[1.5,.5,1.,1.],pos,strict,'a','b')==[]


def run():
    v2, full = champion.v2, champion.full
    record, _, record_path = load_active(champion.ACTIVE, version=champion.VERSION)
    bundle = champion.load_bundle()
    trade, evidence, before = price_source.load_trade_bars(bundle)
    days = bundle['sample']
    marks = {s: {**base, **bundle['native_marks'][s]} for s,base in
             {'SOXS':bundle['etf_soxs'], 'SOXL':bundle['etf_soxl'], 'SPY':bundle['market']['SPY']}.items()}
    assert (days[0],days[-1])==(record['from_date'],record['through_date'])
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_limit_%Y%m%dT%H%M%S_%fZ')
    windows = dict(full=(days[0],days[-1]), through2023=(days[0],'2023-12-29'),
        since2024=('2024-01-01',days[-1]), covid=('2020-02-19','2020-04-30'),
        bear2022=('2022-01-01','2022-12-31'), native=(full.FIRST,days[-1]), recent=('2026-10-05',days[-1]))
    save(folder,'protocol.json',dict(baseline=record['id'], baseline_sha256=sha(record_path),
        strategy_id=f"{record['id']}-prior-close-day-limit", initial_equity=1.,
        parameters=dict(v3=record['parameters'], cases=CASES), costs=v2.base.SCENARIOS, windows=windows,
        data_visibility=dict(as_of=days[-1], actual_contract_from=full.FIRST,
            trade='美股常规盘 ETF SIP 日 OHLC 或 Binance 合约实际 1 分钟成交聚合',
            marks='沿用 V3 ETF 或合约标记价及资金费',
            hashes={**bundle['hashes'], **bundle['native_hashes'], **record['evidence'], **evidence,
                    **{m.__file__:sha(m.__file__) for m in (long_leg,short_leg)}, str(Path(__file__)):sha(__file__)}),
        execution=dict(
            day_orders='收盘定数量和限价，下一美股常规盘严格越价才按成交代理记账。开盘越价按成交开盘，'
                       '盘中越价按限价，未成交当日失效，下一收盘更新。触价组单列。成交分支按成交后的真实模拟仓位计算。',
            cash='长腿先平旧标的，再以下一次收盘的最新信号准备换仓。未成交继续计旧仓盈亏与融资。',
            resize='完全限价组按前收盘判断 3 点归位，冻结需要变动的四份基金单位及同标的净份额。'
                   '在下一开盘仅当所有净单越价且结算现金足够才一起模拟成交，否则继续持原比例、次收盘重算。'
                   '普通标的单的份额分别按归位成功／失败预锁，开盘先清算归位净单，再用所对应的份额执行。'
                   '这是研究的联合开盘约束，未假设多个盘中触价发生在同一时刻。',
            frictions='维持 V3 四成本档，限价成交价不越限价；费用及场景摩擦计入账本。'
                      '盘中模拟成交与资金费先后不明时取较不利的库存结算。不估排队或部分成交。'),
        scoring='同窗复利年化、最大收盘与日内不利价回撤、Calmar、触价后模拟成交比例、回补挂单未成交、四份归位完成率。'))
    print('RUN',folder,flush=True)
    try:
        check_execution()
        original = v2.three.read(record['ledger'])
        results = {}
        for scenario in v2.base.SCENARIOS:
            base = champion.fixed_replay(bundle,champion.scenario_inputs(bundle,scenario))
            assert full.score(base['ledger'],{k:windows[k] for k in record['scenarios'][scenario]})==record['scenarios'][scenario]
            if scenario=='main':
                assert base==original
            cases = {'v3':dict(metrics=metrics(base['ledger'],windows))}
            for key,(offset,touch,capital) in CASES.items():
                model = Execution(trade,before,offset,touch,capital=='market')
                try:
                    book, orders = replay(bundle,scenario,model,capital,marks)
                except ValueError as exc:
                    if str(exc).startswith(('V3_LIMIT_PORTFOLIO_EQUITY:', 'V3_LIMIT_LONG_EQUITY:')):
                        cases[key] = dict(status='FAIL_EQUITY', reason=str(exc))
                        continue
                    raise
                except AssertionError as exc:
                    if exc.args and isinstance(exc.args[0],tuple) and exc.args[0][0] in (
                            'LIMIT_SHORT_OPEN_EQUITY','LIMIT_SHORT_EQUITY'):
                        cases[key] = dict(status='FAIL_EQUITY', reason=str(exc))
                        continue
                    raise
                assert all(r['signal_date']<r['date'] for r in orders)
                cases[key] = dict(metrics=metrics(book['ledger'],windows),execution={
                    k:execution_stats(orders,book['transfers'],windows[k]) for k in ('full','native','recent')})
                if scenario=='main' and key in ('close_limit','passive_50bp','close_order_open'):
                    cutoff = windows['through2023'][1]
                    prefix = [d for d in days if d<=cutoff]
                    partial = {**bundle,'sample':prefix,
                        'bars':[r for r in bundle['bars'] if r['date']<=cutoff],
                        'ends':{d for d in bundle['ends'] if d<=cutoff}}
                    check, check_orders = replay(partial,scenario,model,capital,marks)
                    assert check['ledger']==book['ledger'][:len(prefix)]
                    assert check_orders==[r for r in orders if r['date']<=cutoff]
                    save(folder,f'{key}_ledger.json',dict(book=book,orders=orders))
                print(scenario,key,flush=True)
            results[scenario] = cases
        report(folder,results)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(error=type(exc).__name__,detail=str(exc),
                                          protocol_sha256=sha(folder/'protocol.json')))
        raise


def report(folder,results):
    lines = ['# 半导体晴雨 V3 前收盘限价调仓', '',
        '挂单仅覆盖次一交易日美股常规盘。严格组须越过限价，盘中按限价估算成交；触价组为乐观对照。',
        '累计订单包含每天更新的未成交订单。联合调资只在共同开盘满足条件时成交。', '',
        '| 成本 | 方案 | 全期年化 | 全期回撤 | Calmar | 实际合约段收益 | 模拟成交率 | 未成交回补 | 调资完成 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for key,row in cases.items():
            if 'metrics' not in row:
                lines.append(f"| {scenario} | {LABELS[key]} | {row['reason']} | — | — | — | — | — | — |")
                continue
            m, fills = row['metrics'], row.get('execution',{}).get('full')
            full = m['full']
            orders = (f"{fills['fill_rate']:.1%} | {fills['cover_misses']}/{fills['cover_submitted']} | "
                      f"{fills['capital_filled']}/{fills['capital_submitted']}" if fills else '— | — | —')
            lines.append(f"| {scenario} | {LABELS[key]} | {full['cagr']:.2%} | {full['drawdown']:.2%} | "
                         f"{full['calmar']:.3f} | {m['native']['return_in_window']:.2%} | {orders} |")
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
