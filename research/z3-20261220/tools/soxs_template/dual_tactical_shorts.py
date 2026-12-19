"""Independent intraday SOXL and SOXS short signals on archived Binance minutes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_capped_overnight as mark_inputs, weather_v3_two_stage_prices as trade_inputs
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_mix_study import measure

ASSETS = ('SOXL','SOXS')
ROOT = trade_inputs.v2.three.ROOT
MIN = trade_inputs.MINUTE
FIRST = mark_inputs.FIRST
LAST = '2026-11-20'
CASE = '2026-11-23'
CASE_SOURCE = 'weather_v5_chop_20261123T233752_968363Z'
GAP = .08
RUNUP = .06
REVERSAL = .02
STOP = .12
CLOSE_LEAD = 5
PER_ASSET = .50
GROSS = 1.
RULES = ('gap_open','gap_reversal','runup_reversal')
COSTS = {'main':dict(slip=.001,fee=.00036,exit_latency=1),
         'stress':dict(slip=.003,fee=.00036,exit_latency=3)}
WINDOWS = dict(full=(FIRST,LAST),train=(FIRST,'2026-09-30'),holdout=('2026-10-01',LAST))


def load_asset(asset, calendar):
    required = {t for d,(a,b) in calendar.items() if d>=FIRST for t in range(a,b,MIN)}
    marker_times = required | {b-MIN for a,b in calendar.values()}
    files = {}
    trades, quotes = {}, {}
    for directory in (trade_inputs.QUOTES/'raw',trade_inputs.ARCHIVES):
        for archive in sorted(directory.glob(f'{asset}USDT-1m-*.zip')):
            checksum = archive.with_name(archive.name+'.CHECKSUM')
            for row in trade_inputs.trades_with_volume([archive.read_bytes(),checksum.read_bytes()],archive.name):
                if row['time'] not in required:
                    continue
                if row['time'] in trades or not trade_inputs.valid_ohlc(row):
                    raise ValueError(f'Invalid {asset} trade minute {row["time"]}')
                trades[row['time']] = row
            files.update({str(p):sha(p) for p in (archive,checksum)})
    slots = [f'2026-{m:02d}' for m in range(7,11)] + [f'2026-11-{n:02d}' for n in range(1,21)]
    for slot in slots:
        _, rows, hashes = mark_inputs._archive(asset,slot,None)
        files.update(hashes)
        for row in rows:
            if row['time'] in marker_times:
                quotes[row['time']] = row
    if trades.keys()!=required or quotes.keys()!=marker_times:
        raise ValueError(f'Incomplete {asset} session minute coverage')
    funding_file = ROOT/'research'/mark_inputs.COHORT/'inputs'/'binance'/f'{asset}USDT_funding.json'
    files[str(funding_file)] = sha(funding_file)
    stream = {row['funding_time']:float(row['rate'])*float(row['settlement_mark'])
              for row in read_json(funding_file)}
    return dict(trades=trades,marks=quotes,funding=stream),files


def assemble(asset_data, calendar, case_path):
    sessions = {}
    previous = mark_inputs.PREVIOUS
    for day,(start,end) in calendar.items():
        if day<FIRST:
            continue
        markets = {}
        for asset,data in asset_data.items():
            markets[asset] = dict(previous_close=data['marks'][calendar[previous][1]-MIN]['close'],
                minutes=[{**data['marks'][t], 'trade_open':data['trades'][t]['open'],
                         'trades':data['trades'][t]['trades']} for t in range(start,end,MIN)],
                funding={t:amount for t,amount in data['funding'].items() if start<=t<end})
        sessions[day] = markets
        previous = day
    case = read_json(case_path)
    live = {}
    for asset in ASSETS:
        rows = []
        for mark,trade in zip(case['bars'][asset+'_markPriceKlines'],
                              case['bars'][asset+'_klines'],strict=True):
            assert mark[0]==trade[0]
            rows.append(dict(time=mark[0],open=float(mark[1]),high=float(mark[2]),low=float(mark[3]),
                             close=float(mark[4]),trade_open=float(trade[1]),trades=int(trade[8])))
        assert [b['time'] for b in rows]==list(range(rows[0]['time'],rows[-1]['time']+MIN,MIN))
        start,end = rows[0]['time'],rows[-1]['time']+MIN
        live[asset] = dict(previous_close=asset_data[asset]['marks'][calendar[LAST][1]-MIN]['close'],minutes=rows,
            funding={e['fundingTime']:float(e['fundingRate'])*float(e['markPrice']) for e in case['funding'][asset]
                     if start<=e['fundingTime']<end})
    return sessions,live


def entry_order(market, rule):
    bars = market['minutes']
    opening = bars[0]['open']
    gap = opening/market['previous_close']-1
    if rule=='gap_open':
        return 1 if gap>=GAP else None
    if rule=='gap_reversal' and gap<GAP:
        return None
    high = opening
    limit = min(60 if rule=='gap_reversal' else 90,len(bars)-CLOSE_LEAD)
    for i,bar in enumerate(bars[:limit]):
        high = max(high,bar['high'])
        can_fade = rule=='gap_reversal' or high>=opening*(1+RUNUP)
        if can_fade and bar['close']<=high*(1-REVERSAL):
            # The high and close of the signal minute become visible together at its end.
            return i+1
    return None


def scan_day(markets, rule, assets, initial, *, slip, fee, exit_latency):
    template = markets[assets[0]]['minutes']
    start = template[0]['time']
    closes_at = len(template)-CLOSE_LEAD
    orders = {a:entry_order(markets[a],rule) for a in assets}
    positions = {}
    cash, low_nav, peak_gross = initial,initial,0.
    fills = []
    funding = sorted((t,a,value) for a in assets for t,value in markets[a]['funding'].items())
    next_funding = 0

    def mark_risk():
        gross = math.fsum(p['quantity']*bars[a]['open'] for a,p in positions.items())
        adverse = math.fsum(p['quantity']*bars[a]['high'] for a,p in positions.items())
        nav = cash-gross
        if min(nav,cash-adverse)<=0:
            raise ValueError('Nonpositive independent tactical equity')
        return nav,gross,cash-adverse,adverse/(cash-adverse)

    for i, ref in enumerate(template):
        now = ref['time']
        bars = {a:markets[a]['minutes'][i] for a in assets}
        assert now==start+i*MIN and all(q['time']==now for q in bars.values())
        while next_funding < len(funding) and funding[next_funding][0]<=now:
            _,asset,amount = funding[next_funding]
            if asset in positions:
                value = positions[asset]['quantity']*amount
                positions[asset]['funding'] += value
                cash += value
            next_funding += 1
        for a,p in list(positions.items()):
            pending = p['exit']
            ready = pending and i>=pending[0]+exit_latency
            if not bars[a]['trades'] or (not ready and i<closes_at):
                continue
            price = bars[a]['trade_open']*(1+slip)
            debit = p['quantity']*price*(1+fee)
            cash -= debit
            pnl = p['quantity']*p['price']*(1-fee)-debit+p['funding']
            fills.append(dict(asset=a,side='cover',timestamp=now,entry_timestamp=p['stamp'],
                              price=price,quantity=p['quantity'],pnl=pnl,
                              reason=pending[1] if ready else 'time_exit'))
            del positions[a]
        if i<closes_at:
            candidates = {a:p for a,p in orders.items() if p is not None and p<=i and bars[a]['trades']}
            nav,gross,_,_ = mark_risk()
            new = {}
            for a in candidates:
                sell = bars[a]['trade_open']*(1-slip)
                mark = bars[a]['open']
                loss = max(0.,(mark-sell*(1-fee))/mark)
                new[a] = (sell,mark,loss,min(PER_ASSET*nav,max(0.,nav-gross)))
            wanted = math.fsum(nominal*(1+GROSS*loss) for _,_,loss,nominal in new.values())
            factor = min(1.,max(0.,GROSS*nav-gross)/wanted) if wanted else 0.
            for a,(price,mark,_,nominal) in new.items():
                quantity = factor*nominal/max(price,mark)
                orders[a] = None
                if quantity<=1e-12:
                    continue
                cash += quantity*price*(1-fee)
                gap = markets[a]['minutes'][0]['open']/markets[a]['previous_close']-1
                target = .08 if gap>=GAP else .12
                positions[a] = dict(price=price,quantity=quantity,stamp=now,target=target,funding=0.,exit=None)
                fills.append(dict(asset=a,side='short',timestamp=now,
                    signal_timestamp=start+(candidates[a]-1)*MIN,price=price,quantity=quantity,
                    signal_open_gap=gap,take_profit=target,nominal=quantity*mark))
            after,held,_,_ = mark_risk()
            if new and factor>0 and held>GROSS*after+1e-10:
                raise ValueError('Independent tactical opening exceeded gross limit')
        _,_,low,upper = mark_risk()
        low_nav,peak_gross = min(low_nav,low),max(peak_gross,upper)
        for a,p in positions.items():
            if p['exit'] is None:
                if bars[a]['high']>=p['price']*(1+STOP):
                    p['exit'] = i,'stop'
                elif bars[a]['low']<=p['price']*(1-p['target']):
                    p['exit'] = i,'take_profit'
    if positions:
        raise ValueError('Closing window lacks a trade for required buyback')
    return dict(close_equity=cash,intraday_low=low_nav,peak_gross=peak_gross),fills


def replay(sessions, rule, assets, costs):
    nav = 1.
    ledger, fills = [], []
    for day,markets in sessions.items():
        row, orders = scan_day(markets,rule,assets,nav,**costs)
        nav = row['close_equity']
        ledger.append(dict(date=day,nav=nav,**row))
        fills.extend(dict(date=day,**order) for order in orders)
    return ledger,fills


def stats(ledger, fills, previous):
    history = [{'date':previous,'nav':1.},*ledger]
    metrics = {key:measure(history,*window) for key,window in WINDOWS.items()}
    peak = 1.
    intraday_dd = 0.
    for row in ledger:
        intraday_dd = max(intraday_dd,1-row['intraday_low']/peak)
        peak = max(peak,row['nav'])
    closed = [f for f in fills if f['side']=='cover']
    contribution = {asset:dict(pnl=math.fsum(f['pnl'] for f in closed if f['asset']==asset),
                               trades=sum(f['asset']==asset for f in closed)) for asset in ASSETS}
    assert math.isclose(math.fsum(v['pnl'] for v in contribution.values()),ledger[-1]['nav']-1,
                        abs_tol=1e-10)
    return dict(metrics=metrics,peak_gross=max(r['peak_gross'] for r in ledger),
        intraday_bound_drawdown=intraday_dd,trades=len(closed),
        profitable=sum(f['pnl']>0 for f in closed),contribution=contribution,
        train_trade_days=len({f['date'] for f in closed if f['date']<=WINDOWS['train'][1]}))


def check():
    bars = [dict(time=i*MIN,open=109.,high=110.,low=106.,close=107.,trade_open=109.,trades=1)
            for i in range(10)]
    market = dict(previous_close=100.,minutes=bars,funding={})
    assert entry_order(market,'gap_open')==1 and entry_order(market,'gap_reversal')==1
    assert entry_order(market,'runup_reversal') is None
    bars[1].update(high=125.,low=90.)  # Both thresholds cross after filling.
    row,orders = scan_day({'SOXL':market},'gap_reversal',('SOXL',),1.,slip=0.,fee=0.,exit_latency=1)
    assert orders[0]['timestamp']==MIN and orders[1]['timestamp']==2*MIN
    assert orders[1]['reason']=='stop' and math.isclose(row['close_equity'],1.,abs_tol=1e-12)


def run():
    source = ROOT/'research'/CASE_SOURCE
    earlier = read_json(source/'protocol.json')
    case_path = source/'session_inputs.json'
    reference = {str(case_path):earlier['data_visibility']['hashes'][str(case_path)]}
    verify_hashes(reference)
    calendar = mark_inputs.schedule(mark_inputs.PREVIOUS,LAST)
    with ThreadPoolExecutor(max_workers=2) as pool:
        feeds = dict(zip(ASSETS,pool.map(lambda asset:load_asset(asset,calendar),ASSETS),strict=True))
    data = {a:pair[0] for a,pair in feeds.items()}
    hashes = {**reference,str(Path(__file__).resolve()):sha(__file__)}
    for _,evidence in feeds.values():
        hashes.update(evidence)
    sessions,live = assemble(data,calendar,case_path)
    folder = ROOT/'research'/datetime.now(UTC).strftime('dual_tactical_shorts_%Y%m%dT%H%M%S_%fZ')
    populations = {'both':ASSETS,'SOXL':('SOXL',),'SOXS':('SOXS',)}
    save(folder,'protocol.json',dict(strategy_id='soxl-soxs-independent-intraday-short', baseline='tactical_cash',
        initial_equity=1., costs=COSTS, windows=WINDOWS,
        parameters=dict(rules=RULES,universes=populations,opening_gap=GAP,intraday_runup=RUNUP,
                        reverse_from_session_high=REVERSAL,cutoffs=(60,90),close_minutes_before=CLOSE_LEAD,
                        stop=STOP,take_profit=(.08,.12),per_asset_nominal=PER_ASSET,total_entry_nominal=GROSS),
        data_visibility=dict(as_of=LAST,case=CASE,hashes=hashes),
        execution='两标的均做空，各自直接发信号。高开8%组从第二分钟起；高开回落组先观察前60分钟内标记收盘'
        '较已见最高回落2%；盘中冲高回落组用前90分钟内较开盘冲高至少6%再回落2%。'
        '后一有成交分钟开价模拟成交。独立账户每标的以净值50%为名义上限，新开仓后合计100%。'
        '12%分钟止损，高开8%用8%分钟止盈，否则12%。同分钟止盈止损均触及则止损优先。'
        '常规盘结束前5分钟起清仓；同分钟先结算资金费。采用原分钟成交及滑点，足额成交假设。',
        scoring='仅用7月29日到9月30日两个成本中较低的训练Calmar排双标的三条路径。'
        '需至少5个训练入场日且未见200%历史名义风险超限才参与选型，10月及以后独立审视。'
        '同样规则单列只做SOXL及只做SOXS，11月23日为另一次行情诊断。'))
    print('RUN',folder,flush=True)
    try:
        check()
        verify_hashes(hashes)
        outcomes, detail = {}, {}
        for scenario,costs in COSTS.items():
            outcomes[scenario] = {}
            for rule in RULES:
                for group,assets in populations.items():
                    ledger, fills = replay(sessions,rule,assets,costs)
                    live_nav, live_exec = scan_day(live,rule,assets,1.,**costs)
                    label = f'{rule}_{group}'
                    outcomes[scenario][label] = {**stats(ledger,fills,mark_inputs.PREVIOUS),
                        'case':dict(nav=live_nav,fills=live_exec)}
                    if scenario=='main':
                        detail[label] = dict(daily=ledger,trades=fills)
        possible = [rule for rule in RULES if all(s[rule+'_both']['train_trade_days']>=5
                   and s[rule+'_both']['peak_gross']<=2.
                   and s[rule+'_both']['metrics']['train']['calmar'] is not None for s in outcomes.values())]
        chosen = max(possible,key=lambda rule:min(s[rule+'_both']['metrics']['train']['calmar']
                                            for s in outcomes.values())) if possible else None
        if chosen:
            # A chronology check against the independently truncated training run.
            prefix = {d:v for d,v in sessions.items() if d<=WINDOWS['train'][1]}
            short_ledger,short_fills = replay(prefix,chosen,ASSETS,COSTS['main'])
            full = detail[chosen+'_both']
            assert short_ledger==full['daily'][:len(short_ledger)]
            assert short_fills==[f for f in full['trades'] if f['date']<=WINDOWS['train'][1]]
        lines = ['# SOXL 与 SOXS 独立日内做空','',
                 '|成本|规则和标的|全期收益|收盘最大回撤|全期 Calmar|10 月起收益|交易笔数|11 月 23 日收益|',
                 '|---|---|---:|---:|---:|---:|---:|---:|']
        for s,groups in outcomes.items():
            for label,o in groups.items():
                m=o['metrics']
                value=m['full']['calmar']
                calmar=f'{value:.3f}' if value is not None else '—'
                lines.append(f"|{s}|{label}|{m['full']['return_in_window']:.2%}|"
                             f"{m['full']['drawdown']:.2%}|{calmar}|{m['holdout']['return_in_window']:.2%}|"
                             f"{o['trades']}|{o['case']['nav']['close_equity']-1:.2%}|")
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'ledgers.json',detail)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),selected_by_training=chosen,
            results=outcomes,ledger_sha256=sha(folder/'ledgers.json')))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),error=type(exc).__name__,
                                             detail=str(exc)))
        raise


if __name__=='__main__':
    run()
