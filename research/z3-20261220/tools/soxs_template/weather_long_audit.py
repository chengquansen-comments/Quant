"""Independent SOXL pandemic-window check of the public long-only rules."""
import datetime as dt
import math
from bisect import bisect_left
from pathlib import Path
from statistics import median

from tools.data_center.storage import Store, UTC, load_bars, atomic_write
from .monitor import DATA
from .outer_research_study import save, sha
from .weather_warmup_study import three, session

START, END = '2017-01-03', '2020-04-30'
SCORE_START = '2020-01-02'
SOURCES = three.ROOT/'weather_long_audit_inputs'
RULES = dict(SOXX=(.20,.40,2.), XSD=(.25,.30,3.5), SMH=(.20,.40,2.))
COMMISSION = .0001
SLIPPAGE = .001


def drawdown(rows):
    peak = None
    result = dict(drawdown=0., peak=None, trough=None)
    for day,value in rows:
        if peak is None or value>peak[1]:
            peak = day,value
        loss = 1-value/peak[1]
        if loss>result['drawdown']:
            result = dict(drawdown=loss,peak=peak[0],trough=day)
    return result


def price_inputs():
    all_days,_,_,prices,dividends,_,series,frozen = three.inputs(three.ETF,three.PANEL)
    days = [d for d in all_days if d<=END]
    _,raw = three.load_inputs(three.ETF)
    prepared = {'SOXX':three.prepare(raw,all_days)}
    issuer_file = three.XSD.parent/'issuer_dividends.json'
    issuer = three.read(issuer_file)
    frozen[str(issuer_file)] = sha(issuer_file)
    for symbol,path in [('XSD',three.XSD),('SMH',three.SMH)]:
        prepared[symbol],hashes = three.prepare_sleeve(path,symbol,all_days)
        three.verify_issuer(prepared[symbol],issuer[symbol],all_days)
        frozen.update(hashes)
    for s in prepared:
        prices[s] = prepared[s]['bars']
        dividends[s] = prepared[s]['dividends']
    dividends['SPY'] = {**dividends['SPY'],'2016-03-18':1.049604}
    market = {s:{r['session']:r for r in prices[s] if r['session']<=END} for s in (*RULES,'QQQ','SPY')}
    for s,rows in market.items():
        if list(rows)!=days:
            raise ValueError('WEATHER_LONG_SIGNAL_CALENDAR:'+s)
    store = Store(DATA,read_only=True)
    try:
        sip = {r['session']:r for r in load_bars(store,'alpaca','us_equity','SOXL',START,END,adjustment='split',minimum=1)}
    finally:
        store.close()
    source = SOURCES/'SOXL.json'
    yahoo = three.read(source)['chart']['result'][0]
    if (yahoo['meta']['symbol'],yahoo['meta']['currency'],yahoo['meta']['dataGranularity'])!=('SOXL','USD','1d'):
        raise ValueError('WEATHER_LONG_SOXL_IDENTITY')
    quote = yahoo['indicators']['quote'][0]
    alternative = {day:{k:quote[k][i] for k in ('open','high','low','close','volume')}
                   for i,t in enumerate(yahoo['timestamp']) if START<=(day:=session(t))<=END}
    if list(sip)!=list(alternative) or list(sip)!=[d for d in days if d>=START]:
        raise ValueError('WEATHER_LONG_SOXL_CALENDAR')
    for rows in (sip,alternative):
        for r in rows.values():
            if not all(math.isfinite(r[k]) and r[k]>0 for k in ('open','high','low','close')) or not (
                r['low']<=min(r['open'],r['close'])<=max(r['open'],r['close'])<=r['high']):
                raise ValueError('WEATHER_LONG_INVALID_OHLC')
    dividends['SOXL'] = {session(v['date']):v['amount'] for v in yahoo['events']['dividends'].values()}
    scale = median(sip[d]['close']/alternative[d]['close'] for d in sip)
    if not math.isclose(scale,1.,rel_tol=1e-4):
        raise ValueError('WEATHER_LONG_SOXL_SPLIT_UNITS')
    rates = series['DGS3MO']['rows']
    rate_dates = [r['date'] for r in rates]
    # A two-session embargo on the local Treasury series avoids using the day's quote.
    carry = {d:max(0.,rates[bisect_left(rate_dates,days[i-1])-1]['value'])/100
             for i,d in enumerate(days) if d>=START}
    for path in SOURCES.glob('*'):
        if path.is_file() and path.stat().st_size:
            frozen[str(path)] = sha(path)
    audit = dict(soxl_days=len(sip),median_close_scale=scale,price_differences=[
        dict(day=d,sip=sip[d]['close'],yahoo=alternative[d]['close'],
             difference=sip[d]['close']/alternative[d]['close']-1)
        for d in sip if abs(sip[d]['close']/alternative[d]['close']-1)>.002])
    official = three.read(SOURCES/'official_split.json')['bars']['SOXL']
    audit['fresh_sip_checks'] = {r['t'][:10]:dict(local=sip[r['t'][:10]]['close'],fresh=r['c'])
                                 for r in official if r['t'][:10] in ('2020-03-16','2020-03-18')}
    assert len(audit['fresh_sip_checks'])==2 and all(v['local']==v['fresh'] for v in audit['fresh_sip_checks'].values())
    return days,market,dividends,{'SIP':sip,'Yahoo':alternative},carry,audit,frozen


def signal_rows(days, market, dividends):
    closes = {s:[rows[d]['close'] for d in days] for s,rows in market.items()}
    tr = {}
    for s in (*RULES,'SPY'):
        nav = [100.]
        for i,d in enumerate(days[1:],1):
            nav.append(nav[-1]*(closes[s][i]+dividends[s].get(d,0.))/closes[s][i-1])
        tr[s] = nav
    macro = True
    high = {}
    out = {}
    for i,d in enumerate(days):
        if i<199:
            continue
        qqq = closes['QQQ']
        qgap = qqq[i]/(sum(qqq[i-199:i+1])/200)-1
        before = macro
        if qgap>.01:
            macro = True
        elif qgap<-.01:
            macro = False
        if d<START:
            continue
        if i<252:
            raise ValueError('WEATHER_LONG_INSUFFICIENT_WARMUP')
        out[d] = {}
        for s in RULES:
            p = closes[s]
            v = market[s][d]
            high[s] = max(high.get(s,max(p[i-252:i])),p[i])
            ma20 = sum(p[i-19:i+1])/20
            dd = 1-p[i]/high[s]
            recent_dd = 1-p[i]/max(p[i-251:i+1])
            vol_ratio = v['volume']/(sum(market[s][x]['volume'] for x in days[i-60:i])/60)
            out[d][s] = dict(bull=macro,flip=before!=macro,qqq_gap=qgap,dd=dd,dd252=recent_dd,
                above200=p[i]>=sum(p[i-199:i+1])/200,above20=p[i]>ma20,rising20=p[i]>p[i-20],
                top=dd<=.05 and vol_ratio>RULES[s][2] and v['close']<v['open'],
                relative=tr[s][i]/tr[s][i-126]-tr['SPY'][i]/tr['SPY'][i-126])
    return out


def decision(s, r, weak, state, cold_since, index, weather):
    deep = RULES[s][0 if r['bull'] else 1]
    defense = .90 if r['bull'] else .50
    if r['flip']:
        state,cold_since = None,None
    if state=='TOP' and r['above200']:
        return 'TOP','SPY' if weather else s,.90
    if r['top']:
        return 'TOP','SPY' if weather else s,.90
    if not r['above200']:
        if r['dd']<.15:
            return 'CASH',None,0.
        if r['dd']>=deep:
            if weather and r['dd252']<.30:
                return 'SHALLOW_DEEP',s,defense
            target = 'DEEP','SOXL',.99
        elif r['above20']:
            target = 'ATTACK','SOXL',.99
        else:
            return 'DEFENSE',s,defense
    elif r['dd']>=.15:
        target = 'ATTACK','SOXL',.99
    else:
        target = 'NORMAL','SOXL' if r['bull'] else s,.99 if r['bull'] else .50
    if target[1]=='SOXL' and weather and r['bull'] and weak:
        return ('RELATIVE',s,.99) if r['above200'] else ('RELATIVE_CASH',None,0.)
    if target[0] in ('NORMAL','ATTACK') and cold_since is not None and (
            index-cold_since<(1 if r['bull'] else 2) or not r['rising20']):
        return ('WAIT',s,defense) if state in ('DEFENSE','SHALLOW_DEEP','WAIT') else ('WAIT_CASH',None,0.)
    return target


def replay(s, signals, market, dividends, carry, cash, clock, relative_source=None):
    days = list(signals)
    asset = None
    quantity = 0.
    state = pending = cold_since = None
    weak = False
    rows, fills = [],[]

    def trade(target, i, field):
        nonlocal asset,quantity,cash
        signal, next_asset, weight, signal_day, tolerance = target
        day = days[i]
        p = market[asset][day][field] if asset else 0.
        nav = cash+quantity*p
        minimum = max(500.,.005*nav)
        if asset and next_asset!=asset:
            amount = quantity*p
            if amount<minimum:
                return None
            fills.append(dict(date=day,signal_date=signal_day,asset=asset,amount=-amount,state=signal,field=field))
            cash += amount*(1-COMMISSION-SLIPPAGE)-.35
            asset,quantity = None,0.
            return (target,True) if next_asset else None
        if not next_asset:
            return None
        p = market[next_asset][day][field]
        diff = weight*nav-quantity*p
        if abs(diff)<max(minimum,tolerance*nav):
            return None
        if diff>0:
            diff = min(diff,max(0.,cash-.35)/(1+COMMISSION+SLIPPAGE))
            if diff<minimum:
                return None
        cash -= diff+abs(diff)*(COMMISSION+SLIPPAGE)+.35
        quantity += diff/p
        asset = next_asset
        fills.append(dict(date=day,signal_date=signal_day,asset=asset,amount=diff,state=signal,field=field))
        return None

    for i,day in enumerate(days):
        if i:
            gap = (dt.date.fromisoformat(day)-dt.date.fromisoformat(days[i-1])).days
            cash *= 1+carry[day]*gap/365
        if asset:
            cash += quantity*dividends[asset].get(day,0.)
        skip = False
        if pending:
            target, is_buy_after_sell = pending
            pending = trade(target,i,'close' if clock=='close' else 'open')
            # Preserve the second leg after an open sale until its own execution.
            skip = is_buy_after_sell or pending is not None
        if not skip:
            r = signals[day][s]
            relative = signals[day][relative_source or s]['relative']
            if relative_source and r['bull'] and relative<0:
                weak = True
            elif not i or day[:7]!=days[i-1][:7]:
                if relative>=0:
                    weak = False
            previous = state
            state,new,weight = decision(s,r,weak,state,cold_since,i,bool(relative_source))
            if state in ('TOP','CASH','DEFENSE','SHALLOW_DEEP','RELATIVE','RELATIVE_CASH','WAIT','WAIT_CASH'):
                if cold_since is None or r['flip']:
                    cold_since = i
            else:
                cold_since = None
            target = state,new,weight,day,.20 if state==previous=='NORMAL' else .05
            if clock=='close':
                pending = trade(target,i,'close')
            else:
                pending = target,False
        nav = cash+quantity*market[asset][day]['close'] if asset else cash
        if not math.isfinite(nav) or nav<=0 or cash<-.00001 or quantity<-.00001:
            raise ValueError('WEATHER_LONG_ACCOUNT_INVARIANT')
        rows.append(dict(day=day,nav=nav,cash=cash,asset=asset,quantity=quantity,state=state))
    return rows,fills


def run():
    _,market,dividends,variants,carry,audit,hashes = price_inputs()
    days = list(market['QQQ'])
    signals = signal_rows(days,market,dividends)
    folder = three.ROOT/'research'/('weather_long_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'inputs.json',dict(market=market,dividends=dividends,soxl=variants,carry=carry,audit=audit,
        source_hashes=hashes,implementation_sha256=sha(Path(__file__))))
    save(folder,'signals.json',signals)
    results = {}
    prefix = {d:r for d,r in signals.items() if d<='2020-03-18'}
    checks = 0
    for provider,soxl in variants.items():
        prices = {**market,'SOXL':soxl}
        market_dd = {s:drawdown((d,r['close']) for d,r in prices[s].items() if d>=SCORE_START)
                     for s in ('SOXL','SOXX','SMH','XSD')}
        summary = {}
        for clock in ('close','open'):
            attack,orders = replay('SOXX',signals,prices,dividends,carry,100000.,clock)
            short,short_orders = replay('SOXX',prefix,prices,dividends,carry,100000.,clock)
            assert short==attack[:len(prefix)] and short_orders==[f for f in orders if f['date'] in prefix]
            checks+=1
            save(folder,f'{provider}_{clock}_attack.json',dict(ledger=attack,fills=orders))
            summary[clock] = dict(attack=drawdown((r['day'],r['nav']) for r in attack if r['day']>=SCORE_START))
            for scope in ('global','local'):
                sleeves = {s:replay(s,signals,prices,dividends,carry,100000./3,clock,
                    relative_source='SOXX' if scope=='global' else s) for s in RULES}
                merged = [(d,math.fsum(sleeves[s][0][i]['nav'] for s in RULES)) for i,d in enumerate(signals)]
                for s,(a,f) in sleeves.items():
                    short,short_orders = replay(s,prefix,prices,dividends,carry,100000./3,clock,
                        relative_source='SOXX' if scope=='global' else s)
                    assert short==a[:len(prefix)] and short_orders==[z for z in f if z['date'] in prefix]
                    if clock=='open':
                        assert all(z['signal_date']<z['date'] for z in f)
                    checks+=1
                summary[clock][scope] = drawdown((d,v) for d,v in merged if d>=SCORE_START)
                save(folder,f'{provider}_{clock}_{scope}.json',dict(
                    sleeves={s:dict(ledger=a,fills=f) for s,(a,f) in sleeves.items()},portfolio=merged))
            if clock=='open':
                assert all(f['signal_date']<f['date'] for f in orders)
            assert attack[0]['nav']<=100000.
        results[provider] = dict(buy_hold=market_dd,strategies=summary)
    save(folder,'results.json',results)
    save(folder,'verification.json',dict(prefix_checks=checks,next_open_causality_verified=True,
        local_and_fresh_sip_close_checks=audit['fresh_sip_checks']))
    lines = ['# SOXL 多头疫情窗口核对','',
        '测量窗口 2020-01-02 至 2020-04-30，账户从 2017-01-03 开始。原作者公开页报告晴雨 32.3%、SOXX 持有 34.3%，用户提供的 MD 报告进攻约 26%。',
        '独立回放采用公开状态和阈值。冷静期、资金结算、仓位阈值及佣金为明示近似。分配款计入现金，空仓计三个月国债利率代理。',
        '原作者的收盘撮合用于口径核对，同时测试次开盘。相对强弱以全局 SOXX 和各尺独立两种解释复算。',
        '观察窗止于 4 月末。2020 年 3 月 Sahm 为 0.30，4 月 4.00 于 5 月 8 日就业报告后可见，泡沫观察最早在 12 月。',
        '', '|SOXL 价格源|SOXL 持有回撤|SOXX 持有回撤|成交口径|进攻回撤|晴雨全局|晴雨逐尺|',
        '|---|---:|---:|---|---:|---:|---:|']
    for p,entry in results.items():
        for clock,r in entry['strategies'].items():
            values = [entry['buy_hold'][s]['drawdown'] for s in ('SOXL','SOXX')]
            lines.append('|'+ '|'.join([p,*[f'{v:.2%}' for v in values],clock,
                                       *[f'{r[k]["drawdown"]:.2%}' for k in ('attack','global','local')]])+'|')
    lines += ['', 'SIP 与 Yahoo 在 2020-03-16 等日期有差异。新取 Alpaca SIP 确认本地该日及 03-18 收盘。分源保留完整账本。',
        f'重算 {checks} 条截至 2020-03-18 的前缀，逐日权益和成交均吻合。次开盘场景逐笔核对信号早于成交。',
        '来源：[晴雨说明](https://aiyuan.ai/signals/guide/semis-qingyu)、[进攻说明](https://aiyuan.ai/signals/guide/soxx-soxl)、'
        '[快线说明](https://aiyuan.ai/signals/guide/xsd-soxl)、[FRED实时Sahm](https://fred.stlouisfed.org/data/SAHMREALTIME)。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
