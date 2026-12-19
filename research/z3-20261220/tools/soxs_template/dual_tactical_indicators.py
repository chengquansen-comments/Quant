"""MACD, log-price Z-score and RSI for the standalone SOXL/SOXS short book."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import math
from pathlib import Path
import statistics
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v5_chop import public

SOURCE = 'dual_tactical_shorts_20261124T005125_872727Z'
FIVE = 5*direct.MIN
WARMUP = 60
ENTRY_MINUTES = 180
RULES = {'fade_all':('fade_all','fade_all'), 'trend_all':('trend_all','trend_all'),
         'fade_soxl_trend_soxs':('fade_all','trend_all'),
         'fade_z':('fade_z','fade_z'), 'fade_z_rsi':('fade_z_rsi','fade_z_rsi'),
         'direct_gap':('gap_open','gap_open')}
COMBINED = ('fade_all','trend_all','fade_soxl_trend_soxs')


def ema(value, prior, n):
    return prior+(value-prior)*2/(n+1)


def technicals(closes):
    """Emit indicators at the right edge of each complete, chronological five-minute bar."""
    timestamps = sorted(closes)
    if not timestamps or any(b-a!=FIVE for a,b in zip(timestamps,timestamps[1:])):
        raise ValueError('Incomplete five-minute mark history')
    log_prices = [math.log(closes[t]) for t in timestamps]
    fast = slow = log_prices[0]
    signal = gain = loss = 0.
    features = {}
    for i,p in enumerate(log_prices):
        fast,slow = ema(p,fast,12),ema(p,slow,26)
        macd = fast-slow
        signal = ema(macd,signal,9)
        if i:
            move = p-log_prices[i-1]
            if i<=14:
                gain += max(0.,move)/14
                loss += max(0.,-move)/14
            else:
                gain += (max(0.,move)-gain)/14
                loss += (max(0.,-move)-loss)/14
        if i+1>=WARMUP:
            window = log_prices[i-19:i+1]
            sigma = statistics.pstdev(window)
            z = (p-statistics.mean(window))/sigma if sigma else 0.
            rsi = 100*gain/(gain+loss) if gain+loss else 50.
            features[timestamps[i]] = dict(macd=macd,hist=macd-signal,z=z,rsi=rsi)
    return features


def triggered(now, history):
    previous = history[-1]
    falling_z = now['z']<=previous['z']-.20 and now['z']>-.5
    recent_peak = any(row['z']>=1.5 for row in history)
    peak_rsi = any(row['z']>=1.5 and row['rsi']>=65 for row in history)
    faded = peak_rsi and falling_z and now['rsi']<previous['rsi']
    weaker_macd = now['hist']<history[-1]['hist']<history[-2]['hist']
    return dict(fade_z=recent_peak and falling_z, fade_z_rsi=faded,
                fade_all=faded and weaker_macd,
                trend_all=-2.<=now['z']<=-.5 and 35<=now['rsi']<=50
                and now['rsi']<previous['rsi'] and now['macd']<0
                and now['hist']<0 and weaker_macd)


def available_entries(features, start, end):
    cutoff = min(start+ENTRY_MINUTES*direct.MIN,end-30*direct.MIN)
    decisions, orders = {}, {}
    for timestamp in range(start+FIVE,cutoff+1,FIVE):
        history = [features[timestamp-FIVE*steps] for steps in (3,2,1)]
        current = features[timestamp]
        for name,valid in triggered(current,history).items():
            if valid and name not in orders:
                orders[name] = (timestamp-start)//direct.MIN
                decisions[name] = dict(timestamp=timestamp,**current)
    return orders,decisions


def historical_marks(asset, calendar):
    start = calendar[direct.mark_inputs.PREVIOUS][1]-(WARMUP+4)*FIVE
    end = calendar[direct.LAST][1]
    quotes, hashes = {}, {}
    slots = [f'2026-{m:02d}' for m in range(7,11)] + [f'2026-11-{d:02d}' for d in range(1,21)]
    for slot in slots:
        _, rows, evidence = direct.mark_inputs._archive(asset,slot,None)
        for row in rows:
            if start<=row['time']<end:
                if row['time'] in quotes:
                    raise ValueError(f'Duplicate mark minute {asset}')
                quotes[row['time']] = row['close']
        hashes.update(evidence)
    if len(quotes)!=(end-start)//direct.MIN or not all(t in quotes for t in range(start,end,direct.MIN)):
        raise ValueError(f'Incomplete continuous historical marks {asset}')
    return {t:quotes[t-direct.MIN] for t in range(start+FIVE,end+1,FIVE)},hashes


def weekend_marks(asset, start, end):
    raw = public('markPriceKlines',symbol=asset+'USDT',interval='5m',startTime=start,endTime=end-1,limit=1500)
    if [row[0] for row in raw]!=list(range(start,end,FIVE)) or any(
            r[6]!=r[0]+FIVE-1 or not 0<float(r[3])<=min(float(r[1]),float(r[4]))
            <=max(float(r[1]),float(r[4]))<=float(r[2]) for r in raw):
        raise ValueError(f'Incomplete diagnostic overnight marks {asset}')
    return raw


def decorate(markets, timeframes):
    result = {}
    for a,market in markets.items():
        bars = market['minutes']
        start,end = bars[0]['time'],bars[-1]['time']+direct.MIN
        orders,findings = available_entries(timeframes[a],start,end)
        result[a] = {**market,'asset':a,'entries':orders,'decision_details':findings}
    return result


def entry_order(market, rule):
    variant = RULES[rule][direct.ASSETS.index(market['asset'])]
    if variant=='gap_open':
        return direct.entry_order(market,variant)
    return market['entries'].get(variant)


def check():
    flat = technicals({i*FIVE:100. for i in range(1,81)})
    assert list(flat.values())[-1]==dict(macd=0.,hist=0.,z=0.,rsi=50.)
    data = {i*FIVE:100.+math.sin(i/8) for i in range(1,181)}
    truncated = {t:p for t,p in data.items() if t<=105*FIVE}
    assert technicals(truncated)=={t:v for t,v in technicals(data).items() if t<=105*FIVE}
    recent = [dict(macd=.1,z=1.6,rsi=70.,hist=.03),dict(macd=.1,z=1.7,rsi=70.,hist=.02),
              dict(macd=.1,z=1.4,rsi=66.,hist=.01)]
    assert triggered(dict(macd=.1,z=1.0,rsi=63.,hist=.005),recent)['fade_all']
    assert not triggered(dict(macd=.1,z=1.0,rsi=63.,hist=.02),recent)['fade_all']


def run():
    root = direct.ROOT
    parent = root/'research'/SOURCE
    reference,old = (read_json(parent/k) for k in ('protocol.json','results.json'))
    binding = read_json(root/'backtest_catalog'/SOURCE/'backtest_record.json')
    hashes = {**reference['data_visibility']['hashes'],str(Path(__file__).resolve()):sha(__file__),
              **{str(parent/k):v for k,v in binding['artifacts_sha256'].items()}}
    assert old['protocol_sha256']==hashes[str(parent/'protocol.json')]
    verify_hashes(hashes)
    calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS,direct.LAST)
    end = calendar[direct.LAST][1]
    case_path = root/'research'/direct.CASE_SOURCE/'session_inputs.json'
    with ThreadPoolExecutor(max_workers=4) as pool:
        data_tasks = {a:pool.submit(direct.load_asset,a,calendar) for a in direct.ASSETS}
        feature_tasks = {a:pool.submit(historical_marks,a,calendar) for a in direct.ASSETS}
        data = {a:f.result() for a,f in data_tasks.items()}
        inputs = {a:f.result() for a,f in feature_tasks.items()}
        sessions,case = direct.assemble({a:v[0] for a,v in data.items()},calendar,case_path)
        case_open = case[direct.ASSETS[0]]['minutes'][0]['time']
        weekend_tasks = {a:pool.submit(weekend_marks,a,end,case_open) for a in direct.ASSETS}
        weekend = {a:f.result() for a,f in weekend_tasks.items()}
    assert all(hashes[k]==v for _,evidence in (*data.values(),*inputs.values()) for k,v in evidence.items())

    folder = root/'research'/datetime.now(UTC).strftime('dual_tactical_indicators_%Y%m%dT%H%M%S_%fZ')
    weekend_path = folder/'case_weekend_marks.json'
    save(folder,weekend_path.name,weekend)
    hashes[str(weekend_path)] = sha(weekend_path)
    save(folder,'protocol.json',dict(strategy_id='soxl-soxs-intraday-macd-z-rsi',baseline='tactical-gap-open',
        source_run=SOURCE, initial_equity=1., costs=direct.COSTS, windows=direct.WINDOWS,
        data_visibility=dict(as_of=direct.LAST,case=direct.CASE,hashes=hashes),
        parameters=dict(bar_minutes=5,macd=(12,26,9),z_period=20,rsi=14,warmup=WARMUP,
            entry_cutoff=ENTRY_MINUTES,fade_z=1.5,fade_rsi=65,fade_retrace_z=.20,trend_z=(-2.,-.5),
            trend_rsi=(35,50),rules=RULES),
        execution='指标用连续实际合约标记价，包括隔夜，五分钟收齐后才检查，使用对数价格的MACD和Z-score，'
        '用对数收益的Wilder算法计算RSI。常规开盘后最多180分钟发信号，之后的第一个有成交分钟模拟开空。'
        '冲高回落用前三根的高Z与高RSI、当前Z下降至少0.20、RSI下行和MACD柱连续缩短两根。'
        '弱势延续用MACD线和柱为负且柱继续走弱、适度负Z及下行RSI。'
        '两标的使用原短线名义、费用、实际资金费、12%止损、8%或12%止盈及收盘前退出。',
        scoring='与原高开以及只用Z、使用Z与RSI的方案比较。仅以7月至9月各成本最差Calmar选三指标组，'
        '要求两个成本训练收益为正且至少8个训练入场日。10月起验证，11月23日观察单场。'))
    print('RUN',folder,flush=True)
    try:
        check()
        history = {a:technicals(row[0]) for a,row in inputs.items()}
        extended = {}
        for a in direct.ASSETS:
            closes = {**inputs[a][0],**{r[0]+FIVE:float(r[4]) for r in weekend[a]},
                      **{b['time']+direct.MIN:b['close'] for b in case[a]['minutes']
                         if (b['time']+direct.MIN)%FIVE==0}}
            extended[a] = technicals(closes)
            assert all(extended[a][t]==v for t,v in history[a].items())
        sessions = {d:decorate(m,history) for d,m in sessions.items()}
        case = decorate(case,extended)
        scan = FunctionType(direct.scan_day.__code__,{**direct.scan_day.__globals__,'entry_order':entry_order})
        replay = FunctionType(direct.replay.__code__,{**direct.replay.__globals__,'scan_day':scan})
        portfolios = {'both':direct.ASSETS,'SOXL':('SOXL',),'SOXS':('SOXS',)}
        result,ledgers = {},{}
        for s,cost in direct.COSTS.items():
            result[s] = {}
            for name in RULES:
                for group,assets in portfolios.items():
                    key = f'{name}_{group}'
                    ledger,fills = replay(sessions,name,assets,cost)
                    scored = direct.stats(ledger,fills,direct.mark_inputs.PREVIOUS)
                    if name=='direct_gap':
                        assert scored['metrics']==old['results'][s][f'gap_open_{group}']['metrics']
                    nav,orders = scan(case,name,assets,1.,**cost)
                    result[s][key] = {**scored,'case':dict(nav=nav,fills=orders,
                        indicators={a:case[a]['decision_details'].get(RULES[name][direct.ASSETS.index(a)]) for a in assets})}
                    if s=='main':
                        ledgers[key] = dict(daily=ledger,trades=fills)
        keys = [f'{name}_{g}' for name in COMBINED for g in portfolios]
        eligible = [n for n in keys if all(table[n]['train_trade_days']>=8 and table[n]['peak_gross']<=2.
                    and table[n]['metrics']['train']['return_in_window']>0
                    and table[n]['metrics']['train']['calmar'] is not None for table in result.values())]
        rank = sorted(eligible,key=lambda n:-min(v[n]['metrics']['train']['calmar'] for v in result.values()))
        selected = {g:next((n for n in rank if n.endswith('_'+g)),None) for g in portfolios}
        passed = [n for n in selected.values() if n and all(tab[n]['metrics']['holdout']['return_in_window']>0
                                                            for tab in result.values())]
        lines = ['# SOXL 与 SOXS 的三指标日内做空回测','',
                 '|成本|方案|训练收益|10 月起收益|全期收益|最大收盘回撤|交易笔数|11 月 23 日收益|',
                 '|---|---|---:|---:|---:|---:|---:|---:|']
        for s,table in result.items():
            for name,row in table.items():
                m = row['metrics']
                lines.append(f"|{s}|{name}|{m['train']['return_in_window']:.2%}|"
                             f"{m['holdout']['return_in_window']:.2%}|{m['full']['return_in_window']:.2%}|"
                             f"{m['full']['drawdown']:.2%}|{row['trades']}|{row['case']['nav']['close_equity']-1:.2%}|")
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'ledgers.json',ledgers)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),selected=selected,
            passed=passed,all_eligible=eligible,results=result,ledger_sha256=sha(folder/'ledgers.json')))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),error=type(exc).__name__,
                                             detail=str(exc)))
        raise


if __name__=='__main__':
    run()
