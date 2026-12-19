"""Review a volatile SOXL session and test V5 sizing, confirmation and profit exits."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import inspect
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v5 as v5
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .register_weather_independent_v4 import load_run
from .register_weather_independent_v5 import SELECTED, SOURCE, SOURCE_HASH
from .weather_v2_long_search import local_variant

minute, first = v5.minute, v5.minute.first
MIN = minute.MINUTE
SHOCK = .08
WAIT = 15
CONFIRMATION = .03
SOXX_WINDOW = 10
SOXX_EFFICIENCY = .45
SOXX_PATH_MEAN = .015
CASE_DAY = '2026-11-23'
GROSS_CAP = v5.v4.PARAMETERS['open_gross_cap']
VARIANTS = {
    'v5': (False,False,False,0.),
    'volatile_half': (True,False,False,0.),
    'gap_half': (False,True,False,0.),
    'gap_confirm15': (False,False,True,0.),
    'profit8': (False,False,False,.08),
    'profit12': (False,False,False,.12),
    'gap_profit8': (False,False,False,.08),
}


def two_sided_path(days, closes):
    result = {}
    for i,day in enumerate(days):
        if i < SOXX_WINDOW:
            continue
        returns = [math.log(closes[days[j]]/closes[days[j-1]]) for j in range(i-SOXX_WINDOW+1,i+1)]
        travel = math.fsum(abs(x) for x in returns)
        efficiency = abs(math.fsum(returns))/travel if travel else 0.
        result[day] = dict(mean_path=travel/SOXX_WINDOW,efficiency=efficiency,
                           chop=travel/SOXX_WINDOW>=SOXX_PATH_MEAN and efficiency<=SOXX_EFFICIENCY)
    return result


def add_mark_fields(clock, end):
    _, quotes, _ = clock
    slots = ['2026-07','2026-08','2026-09','2026-10'] + [f'2026-11-{d:02d}' for d in range(1,int(end[-2:])+1)]
    hashes = {}
    for slot in slots:
        _, rows, evidence = minute.audit.marks._archive('SOXL',slot,None)
        hashes.update(evidence)
        for r in rows:
            q = quotes.get(r['time'])
            if q is not None:
                assert q['mark_high']==r['high']
                q.update(mark_low=r['low'],mark_close=r['close'])
    start, end_time = clock[0][minute.NATIVE][0],clock[0][end][1]
    assert all('mark_low' in quotes[t] for t in range(start,end_time,MIN))
    return hashes


def hit(bars,start,end,threshold,delay,pending=None,*,include_end_fill=False,profit=0.):
    if pending is None and not profit:
        triggered, execution = minute.scan(bars,start,end,threshold,delay,
                                           include_end_fill=include_end_fill)
        return ((triggered,'minute_stop') if triggered is not None else None),execution
    for stamp in range(start,end,MIN):
        bar = bars[stamp]
        if pending is None:
            if bar['mark_high']>=threshold:
                pending = stamp,'minute_stop'
            elif profit and bar['mark_low']<=threshold/(1+v5.STOP)*(1-profit):
                pending = stamp,'minute_profit'
        if pending and stamp>=pending[0]+delay*MIN and bar['trades']>0:
            return pending,stamp
    if (include_end_fill and pending is not None and end>=pending[0]+delay*MIN and bars[end]['trades']>0):
        return pending,end
    return pending,None


def confirmation(day, calendar, bars, opening):
    start,end = calendar[day]
    first_allowed = start+WAIT*MIN
    if first_allowed>=end or bars[first_allowed-MIN]['mark_close']>opening*(1-CONFIRMATION):
        return None
    return next((t for t in range(first_allowed,end,MIN) if bars[t]['trades']>0),None)


def sleeve_factory(name, scales, high_gap):
    _, _, wait, target = VARIANTS[name]
    original = minute.simulate_sleeve
    source = inspect.getsource(original)
    changed = source
    for old,new in (
        ('    pending = None\n    rows, fills', '    pending = None\n    active_profit = 0.\n    rows, fills'),
        ("        night_fill = None", "        night_fill = None\n        deferred_entry = None"),
        ('pending, night_time = scan(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending,\n'
         '                                       include_end_fill=True)',
         'pending, night_time = hit(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending,\n'
         '                                      include_end_fill=True,profit=active_profit)'),
        ("cover(day,prior,'minute_stop',bars[night_time]['open'],night_time,pending)",
         "cover(day,prior,pending[1],bars[night_time]['open'],night_time,pending[0])"),
        ("            budget = min(SIZE*units*row['nav'],release[day]*units)\n"
         "            if budget > 1e-12:\n"
         "                entry_price = trades.get(day,opening)*(1-slip)\n"
         "                quantity = budget/max(opening,entry_price)",
         "            budget = min(SIZE*units*row['nav'],release[day]*units)*scales.get(day,1.)\n"
         "            if budget > 1e-12 and wait and day in high_gap and day >= NATIVE:\n"
         "                deferred_entry = confirmation(day, calendar, bars, opening)\n"
         "                if deferred_entry is None:\n"
         "                    budget = 0.\n"
         "            if budget > 1e-12:\n"
         "                raw_entry = (bars[deferred_entry]['open'] if deferred_entry is not None\n"
         "                             else trades.get(day,opening))\n"
         "                entry_price = raw_entry*(1-slip)\n"
         "                size_mark = max(raw_entry,opening) if deferred_entry is not None else opening\n"
         "                quantity = budget/max(size_mark,entry_price)\n"
         "                active_profit = target if (not gap_profit or day in high_gap) else 0."),
        ("        regular_fill = None", """        if deferred_entry is not None:
            fills[-1]['deferred_entry'] = deferred_entry
            deferred_open_equity = units*row['nav']
        regular_fill = None
        session_events = funding.get(day,(0.,0.))[1]
        if deferred_entry is not None:
            incoming = funding_events[day][1]
            session_events = math.fsum(value for ts,value in incoming if ts>=deferred_entry)"""),
        ("            pending, execution = scan(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending)",
         "            start = deferred_entry if deferred_entry is not None else start\n"
         "            pending, execution = hit(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending,\n"
         "                                     profit=active_profit)"),
        ("                credit, adverse_funding = native_credit(funding_events[day][1],quantity,execution)",
         "                events = [event for event in funding_events[day][1] if event[0]>=start]\n"
         "                credit, adverse_funding = native_credit(events,quantity,execution)"),
        ("cover(day,prior,'minute_stop',bars[execution]['open'],execution,pending)",
         "cover(day,prior,pending[1],bars[execution]['open'],execution,pending[0])"),
        ("            credit = quantity*funding.get(day,(0.,0.))[1]",
         "            credit = quantity*session_events"),
        ("        if night_fill is not None:",
         """        if deferred_entry is not None:
            result.update(post_open_position=(None,0.),after_open_equity=deferred_open_equity,
                          low_nav=min(result['low_nav'],deferred_open_equity))
        if night_fill is not None:"""),
    ):
        assert changed.count(old)==1,old
        changed = changed.replace(old,new)
    return local_variant(original,source,changed,dict(hit=hit,confirmation=confirmation,scales=scales,
                         high_gap=high_gap,wait=wait,target=target,gap_profit=name=='gap_profit8'))


def replay(name,bundle,inputs,plans,targets,feed,costs,scales,high_gap):
    days, longs = bundle['sample'],inputs['new_long']
    if name=='v5':
        return minute.replay(bundle,inputs,plans,targets,feed,bundle['v5_clock'],v5.DELAY,costs)
    run = sleeve_factory(name,scales,high_gap)
    allow = {d:all(longs[g]['ledger'][d]['asset']!='SOXL' for g in first.SLEEVES) for d in days}
    variants, fills = {}, {}
    for g in first.SLEEVES:
        rows, fills[g] = run(days,bundle['previous'],longs[g]['ledger'],allow,plans[g],feed,bundle['v5_clock'],
                             v5.DELAY,costs['soxl'])
        variants[g] = {**longs[g],'ledger':rows}
    alt = {**inputs,'new_long':{**longs,**variants}}
    market = minute.session_bounds(bundle,minute.market_inventory()(bundle,alt))
    night_fills = {}
    indexes = {g:i for i,g in enumerate(first.SLEEVES,2)}
    for g,i in indexes.items():
        for fill in fills[g]:
            if 'deferred_entry' in fill:
                d = fill['date']
                market[d]['session_gross_upper_notional'] += fill['quantity']*market[d]['units_after_transfers'][i]*feed[0][d]['high']
        for d in days:
            event = variants[g]['ledger'][d].get('overnight_cover')
            if event:
                qty = event['quantity']*market[d]['units_open'][i]
                night_fills.setdefault(d,[]).append((event['timestamp'],qty,event['price'],event['fee']/event['quantity']))
    book = first.cap.replay(days,market,targets,gross_cap=GROSS_CAP,**costs['outer'])
    by_date = {r['date']:r for r in book['ledger']}
    for events in fills.values():
        for event in events:
            if 'deferred_entry' in event and by_date[event['date']]['gross_intraday_upper'] > GROSS_CAP+1e-10:
                raise ValueError('Delayed entry could breach the V5 opening gross limit')
    return book,market,fills,night_fills


def public(path, **params):
    query = urlencode(params)
    for domain in ('fapi.binance.com','fapi1.binance.com','fapi.binance.com'):
        try:
            req = Request('https://'+domain+'/fapi/v1/'+path+'?'+query,headers={'User-Agent':'Mozilla/5.0'})
            with urlopen(req,timeout=5) as response:
                return json.load(response)
        except OSError as error:
            last = error
    raise ValueError(f'Binance public input unavailable: {last}')


def fresh_inputs(folder, day):
    calendar = first.overnight.schedule('2026-11-20',day)
    start,end = calendar[day]
    prev = calendar['2026-11-20'][1]
    with ThreadPoolExecutor() as pool:
        futures = {(s,k):pool.submit(public,k,symbol=s+'USDT',interval='1m',startTime=start,endTime=end-1,limit=500)
                   for s in ('SOXS','SOXL') for k in ('klines','markPriceKlines')}
        funding = {s:pool.submit(public,'fundingRate',symbol=s+'USDT',startTime=prev,endTime=end-1,limit=50)
                   for s in ('SOXS','SOXL')}
    bars = {k:f.result() for k,f in futures.items()}
    if any([r[0] for r in rows]!=list(range(start,end,MIN)) for rows in bars.values()):
        raise ValueError('Incomplete live session history')
    evidence = dict(bars={'_'.join(k):rows for k,rows in bars.items()},funding={s:f.result() for s,f in funding.items()})
    atomic_write(folder/'session_inputs.json',canonical(evidence))
    return calendar,bars,evidence['funding']


def same_session(snapshot, bundle, session, context):
    calendar,bars,funding = session
    start,end = calendar[CASE_DAY]
    friday = bundle['end']
    prior_close = {s:bundle['native_marks'][s][friday]['close'] for s in ('SOXS','SOXL')}
    open_marks = {s:float(bars[s,'markPriceKlines'][0][1]) for s in prior_close}
    close_marks = {s:float(bars[s,'markPriceKlines'][-1][4]) for s in prior_close}
    trade_open = {s:float(bars[s,'klines'][0][1]) for s in prior_close}
    fee = .002
    slip,fee_xl,_ = v5.COSTS['main']['soxl']
    stream = {s:[(r['fundingTime'],float(r['fundingRate'])*float(r['markPrice'])) for r in rows]
              for s,rows in funding.items()}
    def cashflow(s, left, right):
        return math.fsum(a for t,a in stream[s] if left<=t<right)
    qty = [-r['notional_weight']/prior_close['SOXS'] for r in snapshot['sleeves']]
    shares = snapshot['sleeves']
    pre = [r['capital_weight']+q*(prior_close['SOXS']-open_marks['SOXS']+cashflow('SOXS',-1,start))
           for q,r in zip(qty,shares,strict=True)]
    if (not all(r['asset']=='SOXSUSDT' for r in shares)
            or any(r['next_open']['action']!='无' for r in shares[:2])
            or not all(r['next_open'].get('soxl_short_switch') for r in shares[2:])
            or abs(math.fsum(pre[:2])/math.fsum(pre)-.6)>.03
            or snapshot['overlay']['next_open_multiple']!=1.):
        raise ValueError('Current case differs from the frozen opening conditions')
    costs_at_cover = math.fsum(q*(trade_open['SOXS']*(1+fee)-open_marks['SOXS']) for q in qty[2:])
    open_nav = math.fsum(pre)-costs_at_cover
    main_delta = math.fsum(qty[:2])*(open_marks['SOXS']-close_marks['SOXS']+cashflow('SOXS',start,end))
    quotes_xl = {trade[0]:dict(open=float(trade[1]),trades=int(trade[8]),mark_high=float(mark[2]),
        mark_low=float(mark[3]),mark_close=float(mark[4]))
        for trade,mark in zip(bars['SOXL','klines'],bars['SOXL','markPriceKlines'],strict=True)}
    gap = open_marks['SOXL']/prior_close['SOXL']-1
    shock = gap>=SHOCK
    budgets = [min(v5.SIZE*(e-q*(trade_open['SOXS']*(1+fee)-open_marks['SOXS'])),q*open_marks['SOXS'])
               for e,q in zip(pre[2:],qty[2:],strict=True)]
    results = {}
    for name,(vol_half,gap_half,wait,target) in VARIANTS.items():
        scale = .5 if (vol_half and context['chop']) or (gap_half and shock) else 1.
        t = confirmation(CASE_DAY,calendar,quotes_xl,open_marks['SOXL']) if wait and shock else start
        if name=='gap_profit8' and not shock:
            target = 0.
        if t is None:
            results[name] = dict(soxl_nominal=0.,soxl_contribution=0.,
                                 close_return_since_previous= open_nav+main_delta-1.,
                                 after_open_return=main_delta/open_nav)
            continue
        sleeve_entry = quotes_xl[t]['open']*(1-slip)
        size_mark = max(open_marks['SOXL'],quotes_xl[t]['open']) if wait and shock else open_marks['SOXL']
        short_qty = math.fsum(budgets)*scale/max(size_mark,sleeve_entry)
        signal,exit_time = hit(quotes_xl,t,end,sleeve_entry*(1+v5.STOP),v5.DELAY,profit=target)
        cover = quotes_xl[exit_time]['open']*(1+slip) if exit_time is not None else close_marks['SOXL']
        pnl_xl = short_qty*(sleeve_entry-cover-fee_xl*sleeve_entry
                           -(fee_xl*cover if exit_time is not None else 0.)
                           + cashflow('SOXL',t,exit_time or end))
        results[name] = dict(entry_utc=minute.audit.utc(t),entry_price=sleeve_entry,
            soxl_nominal=short_qty*sleeve_entry/open_nav,soxl_trade_pnl=pnl_xl/(short_qty*sleeve_entry),
            soxl_contribution=pnl_xl/open_nav,exit_utc=minute.audit.utc(exit_time),exit_price=cover,
            exit_reason=signal[1] if exit_time is not None else 'marked_at_close',
            close_return_since_previous=open_nav+main_delta+pnl_xl-1.,
            after_open_return=(main_delta+pnl_xl)/open_nav)
    results['cash_after_soxs_cover'] = dict(soxl_nominal=0.,soxl_contribution=0.,
        close_return_since_previous=open_nav+main_delta-1.,after_open_return=main_delta/open_nav)
    live = dict(open_marks=open_marks,close_marks=close_marks,opening_soxl_gap=gap,
        previous_soxx_context=context,open_nav=open_nav,core_return=main_delta/open_nav,
        high_soxl=max(float(r[2]) for r in bars['SOXL','markPriceKlines']),
        low_soxl=min(float(r[3]) for r in bars['SOXL','markPriceKlines']),results=results)
    return live


def run():
    record,snapshot,record_path = load_active(v5.ACTIVE,version=v5.VERSION)
    base_protocol,base_study,files = load_run(SOURCE,SOURCE_HASH)
    hashes = {**record['inputs'],**record['evidence'],**files,str(record_path):sha(record_path),
              str(Path(__file__).resolve()):sha(__file__)}
    verify_hashes(hashes)
    bundle = v5.load_bundle()
    hashes.update(add_mark_fields(bundle['v5_clock'],bundle['end']))
    nights,_ = first.overnight.load(bundle)
    days,window = bundle['sample'],base_protocol['windows']
    folder = v5.ROOT/'research'/datetime.now(UTC).strftime('weather_v5_chop_%Y%m%dT%H%M%S_%fZ')
    session = fresh_inputs(folder,CASE_DAY)
    hashes[str(folder/'session_inputs.json')] = sha(folder/'session_inputs.json')
    save(folder,'protocol.json',dict(strategy_id=v5.VERSION+'-chop',baseline=v5.VERSION,baseline_sha256=sha(record_path),
        parameters=dict(cases=VARIANTS,gap=SHOCK,confirmation_wait=WAIT,confirmation_drop=CONFIRMATION,
                        soxx_days=SOXX_WINDOW,soxx_efficiency=SOXX_EFFICIENCY,soxx_mean_path=SOXX_PATH_MEAN),
        windows=window,costs=v5.COSTS,initial_equity=1.,data_visibility=dict(as_of=bundle['end'],
            diagnostic_session=CASE_DAY,hashes=hashes),
        execution='原V5同日回补切换。测试SOXX过去10日均值绝对对数变动至少1.5%且净位移不超过路径45%时减半；'
        '也测试SOXL高开至少8%减半。延迟组高开时等待前15个完成标记分钟，收盘需较开盘回落至少3%，'
        '从下一有成交分钟开空，只有真实合约段有分钟足迹。8%和12%盘中止盈用标记低价观测，'
        '仍有原12%止损，若同分钟同时触发止损优先。另测高开才启用8%止盈。'
        '沿用原费用、融资和170%开盘上限，延迟成交用日内保守敞口核验；分钟用实际成交首笔及预设滑点。',
        scoring='按截至11月20日的固定四成本及原V5窗口计算组合收益与Calmar。11月23日场景由冻结状态和公有分钟行情单独重算，'
            '不参与历史评分。ETF段只比较仓位减半。'))
    print('RUN',folder,flush=True)
    try:
        closes = {d:bundle['market']['SOXX'][d]['close'] for d in bundle['days']}
        regimes = two_sided_path(bundle['days'],closes)
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        results = {}
        for scenario in v5.COSTS:
            inputs = v5.scenario_inputs(bundle,scenario)
            plans,targets,feed,costs = v5._configuration(bundle,inputs)
            shock = {d for d in days if d!=minute.NATIVE
                     and feed[0][d]['open']/feed[0][bundle['previous'][d]]['close']>=1+SHOCK}
            rows = results[scenario] = {}
            for name,(vol_half,gap_half,_,_) in VARIANTS.items():
                adjusted = {d:.5 for d in days if (vol_half and regimes[bundle['previous'][d]]['chop'])
                            or (gap_half and d in shock)}
                book,market,fills,night_exits = replay(name,bundle,inputs,plans,targets,feed,costs,adjusted,shock)
                if book['status']!='ok':
                    raise ValueError(f'Invalid replay {scenario} {name}')
                metrics = first.v3_study.metrics(book['ledger'],window)
                if name=='v5':
                    assert metrics==base_study['results'][scenario][SELECTED]['metrics']
                    base = book['ledger']
                else:
                    if not (vol_half or gap_half):
                        proxy = sum(d<minute.NATIVE for d in days)
                        assert base[:proxy]==book['ledger'][:proxy]
                risk = first.exposure_check(book['ledger'],market,marks)
                night = minute.overnight_check(nights,market,book,night_exits)
                if risk['unresolved'] or night['days_over']:
                    raise ValueError(f'Unresolved historical exposure {scenario} {name}')
                actions = [event for series in fills.values() for event in series]
                rows[name] = dict(metrics=metrics,risk=risk,overnight=night,entries=first.activity(fills,*window['native']),
                    minute_profits=[d for d in actions if d.get('reason')=='minute_profit'],
                    delayed_entries=[d for d in actions if 'deferred_entry' in d],
                    reduced_days=sorted({d['date'] for d in actions if d['side']=='short' and d['date'] in adjusted}))
            print('VERIFY',scenario,flush=True)
        live = same_session(snapshot,bundle,session,regimes[bundle['end']])
        lines = ['# 半导体 V5 震荡行情试验','',
                 '|成本|方案|全期 Calmar|82 日真实合约收益|真实合约回撤|盘中止盈笔数|延迟成交笔数|',
                 '|---|---|---:|---:|---:|---:|---:|']
        for s,rows in results.items():
            for n,r in rows.items():
                lines.append(f"|{s}|{n}|{r['metrics']['full']['calmar']:.4f}|"
                    f"{r['metrics']['native']['return_in_window']:.2%}|{r['metrics']['native']['drawdown']:.2%}|"
                    f"{len(r['minute_profits'])}|{len(r['delayed_entries'])}|")
        lines += ['', '## 11 月 23 日独立行情诊断', '',
                  '|方案|开盘后组合收益|SOXL 对开盘净值的贡献|','|---|---:|---:|']
        for name,row in live['results'].items():
            lines.append(f"|{name}|{row['after_open_return']:.3%}|{row['soxl_contribution']:.3%}|")
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results,case=live))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__,detail=str(exc)))
        raise


if __name__=='__main__':
    run()
