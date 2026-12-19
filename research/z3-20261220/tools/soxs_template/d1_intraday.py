"""Run the complete D1 independent semiconductor short research grid."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import math
from pathlib import Path
from statistics import mean
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write, expected_sessions
from . import d1_inputs as sip, d1_signals as signals
from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STRATEGY = 'd1-intraday-semiconductor-short-v1'
BASE = 'dual_tactical_indicators_20261124T021549_118450Z'
PROJECT = Path(__file__).resolve().parents[2]
US_TEN = PROJECT / 'data/local/us_ten_daily/research_variants/v2_long_2020_2025'
TRAIN_DAYS = 8
GROSS_AUDIT = 2.
COVERAGE = .90
LABELS = {
    'cash': '现金', 'gap': '高开直接空', 'trend': '三指标弱势延续', 'fade': '三指标冲高回落',
    'ema_reject': '三指标＋EMA 反弹失败', 'daily_sector': '三指标＋前收盘板块强弱',
    'intraday_sector': '三指标＋盘中板块强弱', 'breadth': '三指标＋盘中成分股广度',
    'failed_range': '开盘区间假突破', 'failed_range_volume': '开盘区间假突破＋放量',
    'squeeze': '布林挤压破位', 'squeeze_close': '布林破位＋收盘位置', 'squeeze_volume': '布林破位＋放量',
    'channel20': '海龟 20 根破位', 'channel55': '海龟 55 根破位', 'divergence': 'MACD 背离后破位',
    'ordinary_pullback': '普通幅度回抽', 'fibonacci': '斐波那契回抽', 'mean_fade': '震荡高开回归',
}
# Each tuple contains contract, entry, optional exit, and a same-calendar comparison.
CASES = {'cash': ('SOXL', 'cash', None, None)}
CASES.update({f'{label}_SOXL': ('SOXL', label, None, f'{parent}_SOXL' if parent else 'cash')
              for label, parent in {
                  'gap': None, 'trend': None, 'fade': 'gap', 'ema_reject': 'trend', 'daily_sector': 'trend',
                  'intraday_sector': 'trend', 'breadth': 'trend', 'failed_range': 'gap',
                  'failed_range_volume': 'failed_range', 'squeeze': 'trend', 'squeeze_close': 'squeeze',
                  'squeeze_volume': 'squeeze', 'channel20': 'trend', 'channel55': 'trend',
                  'divergence': 'fade', 'ordinary_pullback': None, 'fibonacci': 'ordinary_pullback',
                  'mean_fade': 'gap',
              }.items()})
for rule in ('channel20', 'channel55'):
    CASES[f'{rule}_exit_SOXL'] = ('SOXL', rule, 'channel', f'{rule}_SOXL')
CASES['mean_fade_exit_SOXL'] = ('SOXL', 'mean_fade', 'mean', 'mean_fade_SOXL')
CASES.update({f'{rule}_SOXS': ('SOXS', rule, None, 'cash' if rule in ('gap', 'trend') else 'trend_SOXS')
              for rule in ('gap', 'trend', 'daily_sector', 'intraday_sector', 'breadth', 'squeeze', 'channel20')})


def market_context(schedule, rosters, minutes, daily):
    dates = expected_sessions('us_equity', sip.DAILY_START, direct.CASE)
    previous = {d: i-1 for i,d in enumerate(dates)}
    contexts, audit = {}, {}
    params = signals.PARAMETERS
    for day, (start, end) in schedule.items():
        index = previous[day]
        lag = params['sector_daily_sessions']
        if index < lag or any(d not in daily[name] for name in sip.ETFS for d in dates[index-lag:index+1]):
            raise ValueError(f'D1_SIP_DAILY_COVERAGE:{day}')
        old, recent = dates[index-lag], dates[index]
        changes = [math.log(daily[name][recent]/daily[name][old]) for name in sip.ETFS]
        weights = rosters[day]['weights']
        minute_momentum, breadth = {}, {}
        horizon = params['sector_intraday_minutes']*direct.MIN
        for stamp in range(start, end, sip.FIVE):
            completed = stamp+sip.FIVE
            if completed >= start+horizon:
                earlier = completed-horizon
                if all(t in minutes[name] for name in sip.ETFS for t in range(earlier, completed, sip.FIVE)):
                    a,b = [math.log(minutes[name][stamp][1]/minutes[name][earlier][0]) for name in sip.ETFS]
                    minute_momentum[completed] = (a, a-b)
            signs = [name for name in weights if start in minutes[name] and stamp in minutes[name]]
            if (len(signs) >= COVERAGE*rosters[day]['count'] and
                    math.fsum(weights[name] for name in signs) >= COVERAGE*rosters[day]['stock_weight']):
                ratios = [minutes[name][stamp][1]/minutes[name][start][0] for name in signs]
                breadth[completed] = (mean(r < 1 for r in ratios), mean(r > 1 for r in ratios))
        contexts[day] = dict(daily=changes[0]-changes[1], intraday=minute_momentum, breadth=breadth)
        trade_end = min(end-30*direct.MIN,start+signals.PARAMETERS['entry_limit_minutes']*direct.MIN)
        audit[day] = dict(roster=rosters[day]['accession'], etf_usable=sum(t<=trade_end for t in minute_momentum),
                          etf_expected=max(0,(trade_end-start-horizon)//sip.FIVE+1),
                          breadth_usable=sum(t<=trade_end for t in breadth), breadth_expected=(trade_end-start)//sip.FIVE)
    return contexts, audit


def read_reference():
    root = direct.ROOT
    folder = root/'research'/BASE
    protocol = read_json(folder/'protocol.json')
    outcomes = read_json(folder/'results.json')
    catalog = read_json(root/'backtest_catalog'/BASE/'backtest_record.json')
    hashes = {**protocol['data_visibility']['hashes'],
              **{str(folder/name): hashed for name,hashed in catalog['artifacts_sha256'].items()},
              str(folder/'ledgers.json'): outcomes['ledger_sha256']}
    if hashes[str(folder/'protocol.json')] != outcomes['protocol_sha256']:
        raise ValueError('D1_BASELINE_PROTOCOL_MISMATCH')
    ten = read_json(US_TEN/'presentation_manifest.json')
    hashes.update({str(US_TEN/'sealed_result.json'): ten['sealed_result_sha256'],
                   str(US_TEN/'long_report.md'): sha(US_TEN/'long_report.md')})
    verify_hashes(hashes)
    return folder, outcomes['results'], hashes


def decorate(sessions, continuous, context):
    output = {}
    previous_bars = {asset: [] for asset in direct.ASSETS}
    volumes = {asset: [[] for _ in range(78)] for asset in direct.ASSETS}
    for day, markets in sessions.items():
        output[day] = {}
        for asset, market in markets.items():
            result,bars = signals.decisions(asset, market, continuous[asset], previous_bars[asset],
                                            volumes[asset], context[day])
            output[day][asset] = result
            previous_bars[asset] = bars[-max(signals.PARAMETERS['channel_entries']):]
            for slot,bar in enumerate(bars):
                volumes[asset][slot].append(bar['volume'])
    return output


def scan(market, asset, rule, extra, nav, costs, base_scan):
    row, fills = base_scan({asset: market}, rule, (asset,), nav, **costs)
    if extra is None or not fills:
        return row, fills
    minutes = market['minutes']
    start = minutes[0]['time']
    filled = (fills[0]['timestamp']-start)//direct.MIN
    trigger = next((i for i in market['exits'][extra] if i>filled), None)
    if trigger is None:
        return row, fills
    # A structural trigger comes from the last minute of a completed five-minute bar.
    earliest = trigger-1+costs['exit_latency']
    if start+earliest*direct.MIN >= fills[-1]['timestamp']:
        return row, fills
    fill_slot = next((i for i in range(earliest,len(minutes)) if minutes[i]['trades']), len(minutes))
    horizon = fill_slot+direct.CLOSE_LEAD
    if horizon >= len(minutes) or start+fill_slot*direct.MIN >= fills[-1]['timestamp']:
        return row, fills
    clipped = {**market, 'minutes': minutes[:horizon]}
    result, executions = base_scan({asset: clipped}, rule, (asset,), nav, **costs)
    assert executions[0] == fills[0] and executions[-1]['timestamp'] < fills[-1]['timestamp']
    if executions[-1]['reason'] == 'time_exit':
        executions[-1]['reason'] = extra
    return result, executions


def returns(ledger):
    opening = 1.
    values = {}
    for row in ledger:
        values[row['date']] = row['nav']/opening-1
        opening = row['nav']
    return values


def evaluate(sessions, single, label, costs, scan_day):
    asset, rule, extra, comparison = CASES[label]
    ledger, fills = [], []
    nav = 1.
    for day, markets in sessions.items():
        row, events = scan(markets[asset], asset, rule, extra, nav, costs, scan_day)
        nav = row['close_equity']
        ledger.append(dict(date=day, nav=nav, **row))
        fills.extend(dict(date=day, **event) for event in events)
    case_nav, case_fills = scan(single[asset], asset, rule, extra, 1., costs, scan_day)
    scored = direct.stats(ledger, fills, direct.mark_inputs.PREVIOUS)
    daily = returns(ledger)
    tail = sorted(daily.values())
    days = len({event['date'] for event in fills if event['side']=='short'})
    scored.update(entry_days=days, worst_day_mean10=mean(tail[:math.ceil(.1*len(tail))]),
                  ex_best_day_return=math.prod(1+r for r in tail[:-1])-1,
                  case=dict(nav=case_nav, fills=case_fills), paired_baseline=comparison)
    return scored, dict(daily=ledger, trades=fills), daily


def publication(folder, outcomes, coverage, screen):
    rows = ['# D1 半导体独立日内短空','',
            '2026-07-29 至 2026-11-20 共 82 个常规交易日，按既有切分保留 9 月底前与 10 月起。'
            '这些窗口已看，11 月 23 日为独立单场诊断。D1 不读取长期策略仓位、资金或换仓意图。','',
            '|标的和方案|实验标识|全段主成本／压力|压力训练／10 月起|压力收盘回撤|入场日|压力剔除最佳日|',
            '|---|---|---:|---:|---:|---:|---:|']
    for label,(asset,rule,extra,_) in CASES.items():
        a,b = (outcomes[cost][label] for cost in ('main','stress'))
        m,n = a['metrics'],b['metrics']
        name = LABELS[rule]+({'channel':'＋10 根通道回补','mean':'＋日内均值回补'}.get(extra,''))
        rows.append(f'|{asset} {name}|`{label}`|{m["full"]["return_in_window"]:.2%}／{n["full"]["return_in_window"]:.2%}|'
                    f'{n["train"]["return_in_window"]:.2%}／{n["holdout"]["return_in_window"]:.2%}|'
                    f'{n["full"]["drawdown"]:.2%}|{b["entry_days"]}|{b["ex_best_day_return"]:.2%}|')
    rows.extend(['','## 覆盖与筛查','',
        f'- SIP 盘中板块有效时间点 {coverage["etf_usable"]}／{coverage["etf_expected"]}，'
        f'成分股广度有效时间点 {coverage["breadth_usable"]}／{coverage["breadth_expected"]}。',
        f'- 两档成本训练通过 {len(screen["training"])} 个，10 月起历史复核后剩 {len(screen["historical"])} 个。'
        '结果 JSON 包含同日配对、最差 10% 日均收益、盘中回撤上界、资金费及单场成交。',
        '- 资金费包含在回补净盈亏中。成交以第一个允许且有成交的分钟开价加滑点模拟，采用足额成交假设。',
        '- 前瞻验收等待协议冻结后的新合约交易日。V4/V5 路径未进入 D1。',''])
    atomic_write(folder/'report.md','\n'.join(rows).encode('utf-8'))


def run():
    reference, baseline, hashes = read_reference()
    schedule, rosters, minutes, daily, sip_hashes = sip.load()
    hashes.update(sip_hashes)
    for module in (sip, signals, basis, direct):
        hashes[str(Path(module.__file__))] = sha(module.__file__)
    hashes[str(Path(__file__).resolve())] = sha(__file__)
    folder = direct.ROOT/'research'/datetime.now(UTC).strftime('d1_intraday_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(strategy_id=STRATEGY, strategy_family='D1', baseline='cash/gap/trend',
        source_run=BASE, initial_equity=1., costs=direct.COSTS, windows={**direct.WINDOWS,'case':direct.CASE},
        data_visibility=dict(as_of=direct.LAST, case=direct.CASE, hashes=hashes, known_historical_windows=True,
            roster='上一自然日以前已接受的 N-PORT 持仓镜像，按证券数量与权重各至少90%覆盖',
            context='SIP 日线使用前收盘；盘中用已完成5分钟，覆盖不足的时点禁开对应候选'),
        parameters={**signals.PARAMETERS, 'variants':CASES, 'opening_cap_per_asset':direct.PER_ASSET,
            'opening_gross_cap':direct.GROSS, 'stop':direct.STOP, 'take_profit':(.08,.12),
            'high_open_threshold':direct.GAP, 'close_lead_minutes':direct.CLOSE_LEAD},
        execution='合约标记价产生信号，只用常规盘完成的结构条和连续标记指标。沿用原独立账本的'
            '分钟成交、收盘前清仓、资金费顺序、止损优先。海龟退出按前10根最高价，均值退出按当日已见5分钟收盘均值。'
            '放量用过去20个交易日同一时间槽合约成交量中位数，至少10日。各标的单独复利。',
        scoring='已见历史诊断。每档成本至少8个训练入场日，训练净收益均正，盘中名义历史峰值至多200%。'
            '10月起两档均正记作历史复核通过，报告同日基准收益差、左尾和剔除最佳日收益，冻结后待前瞻验证。'))
    print('RUN',folder,flush=True)
    try:
        verify_hashes(hashes)
        calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS,direct.LAST)
        case_path = direct.ROOT/'research'/direct.CASE_SOURCE/'session_inputs.json'
        with ThreadPoolExecutor(max_workers=4) as pool:
            data = {asset:pool.submit(direct.load_asset,asset,calendar) for asset in direct.ASSETS}
            history = {asset:pool.submit(basis.historical_marks,asset,calendar) for asset in direct.ASSETS}
            data,history = ({asset:task.result() for asset,task in jobs.items()} for jobs in (data,history))
        if any(hashes.get(p)!=v for _,e in (*data.values(),*history.values()) for p,v in e.items()):
            raise ValueError('D1_CONTRACT_ARCHIVE_CHANGED')
        sessions, case = direct.assemble({a:row[0] for a,row in data.items()},calendar,case_path)
        raw, weekend = read_json(case_path), read_json(reference/'case_weekend_marks.json')
        continuous = {}
        for asset, (closes, _) in history.items():
            for markets in sessions.values():
                for bar in markets[asset]['minutes']:
                    bar['volume'] = data[asset][0]['trades'][bar['time']]['volume']
            for bar,row in zip(case[asset]['minutes'],raw['bars'][asset+'_klines'],strict=True):
                bar['volume'] = float(row[5])
            extended = {**closes, **{r[0]+sip.FIVE:float(r[4]) for r in weekend[asset]},
                **{b['time']+direct.MIN:b['close'] for b in case[asset]['minutes'] if (b['time']+direct.MIN)%sip.FIVE==0}}
            continuous[asset] = signals.indicators(extended)
        if tuple(schedule) != (*sessions,direct.CASE):
            raise ValueError('D1_SIP_AND_CONTRACT_WINDOWS_DIFFER')
        context,coverage = market_context(schedule,rosters,minutes,daily)
        decorated = decorate({**sessions,direct.CASE:case},continuous,context)
        single = decorated.pop(direct.CASE)
        train_cache = decorate({d:m for d,m in sessions.items() if d<=direct.WINDOWS['train'][1]},
                               continuous,context)
        assert all(decorated[d]==markets for d,markets in train_cache.items())
        scan_day = FunctionType(direct.scan_day.__code__,{**direct.scan_day.__globals__,
                                                        'entry_order':lambda market,rule:market['entries'].get(rule)})
        outcomes, ledgers = {}, {}
        for name,costs in direct.COSTS.items():
            outcomes[name],ledgers[name],changes = {},{},{}
            for label in CASES:
                record,ledger,daily_pnl = evaluate(decorated,single,label,costs,scan_day)
                outcomes[name][label],ledgers[name][label],changes[label] = record,ledger,daily_pnl
                rule,asset = CASES[label][1],CASES[label][0]
                if rule in ('gap','trend','fade'):
                    original = {'gap':'direct_gap','trend':'trend_all','fade':'fade_all'}[rule]
                    assert all(record[k]==baseline[name][f'{original}_{asset}'][k]
                               for k in ('metrics','trades','train_trade_days','peak_gross','intraday_bound_drawdown'))
            for label, record in outcomes[name].items():
                if parent := record['paired_baseline']:
                    record['paired_mean_daily_delta'] = mean(changes[label][d]-changes[parent][d] for d in decorated)
        for a,b in [('channel20_exit_SOXL','channel20_SOXL'),('channel55_exit_SOXL','channel55_SOXL'),
                    ('mean_fade_exit_SOXL','mean_fade_SOXL')]:
            for cost in ledgers.values():
                entries = lambda label: [(f['date'],f['timestamp']) for f in cost[label]['trades'] if f['side']=='short']
                assert entries(a)==entries(b)
        passed = [label for label in CASES if all(
            rows[label]['train_trade_days']>=TRAIN_DAYS and rows[label]['peak_gross']<=GROSS_AUDIT
            and rows[label]['metrics']['train']['return_in_window']>0 for rows in outcomes.values())]
        screen = dict(training=passed,historical=[label for label in passed if all(
            rows[label]['metrics']['holdout']['return_in_window']>0 for rows in outcomes.values())],
            forward='WAIT_NEW_UNSEEN_SESSIONS')
        audit = {key:sum(row[key] for d,row in coverage.items() if d!=direct.CASE)
                 for key in ('etf_usable','etf_expected','breadth_usable','breadth_expected')}
        save(folder,'ledgers.json',ledgers)
        save(folder,'coverage.json',coverage)
        publication(folder,outcomes,audit,screen)
        save(folder,'results.json',dict(strategy_id=STRATEGY,protocol_sha256=sha(folder/'protocol.json'),
            ledger_sha256=sha(folder/'ledgers.json'),coverage_sha256=sha(folder/'coverage.json'),
            coverage=audit, historical_screen=screen, results=outcomes))
        print('COMPLETE',folder,flush=True)
        return folder
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                          error=type(exc).__name__,detail=str(exc)))
        raise


if __name__ == '__main__':
    run()
