"""Measure whether high-zone SOXX warnings lead a material drawdown."""

from bisect import bisect_left, bisect_right
from datetime import datetime
from pathlib import Path
from statistics import mean, median

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_volume_top as volume
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


v6, prior = volume.v6, volume.prior
STUDY = 'weather_v6_early_top'
SOURCE = 'weather_v6_volume_top_20261126T113952_749259Z'
PARAMETERS = dict(high_lookback=20, near_high=.98, fast_high_lookback=5, divergence_high=.997,
                  heat_rsi=60, heat_z=1., rsi_fade=3., z_fade=.35, rsi_floor=50, macd_falls=2,
                  stall_rvol=1.30, stall_return=.006, relative_days=5, xsd_relative_drop=.02,
                  xsd_from_peak=.03, qqq_relative_drop=.015, drawdown=.05, reset_drawdown=.02,
                  warning_days=10, stage_hold=5, stage_cap=.75)
CASES = {
    'v6': ('原 V6', None, None, None, False),
    'left75_5': ('原顶背离，0.75 倍最多 5 日', 'old_top', .75, 5, False),
    'break_volume': ('原放量破位，0.75 倍最多 5 日', 'break_volume', .75, 5, False),
    'confirmed': ('顶背离或放量破位，0.75 倍最多 5 日', 'confirmed', .75, 5, False),
    'momentum': ('高位动能衰减', 'momentum', .90, 3, False),
    'high_div': ('试探新高但指标背离', 'high_div', .90, 3, False),
    'stall': ('高位放量滞涨', 'stall', .90, 3, False),
    'breadth': ('XSD 先于 SOXX 转弱', 'breadth', .90, 3, False),
    'rotation': ('SOXX 高位跑输 QQQ', 'rotation', .90, 3, False),
    'consensus': ('高位两类预警共振', 'consensus', .90, 3, False),
    'staged_momentum': ('动能衰减先减至 0.90，确认后降至 0.75', 'momentum', .90, 3, True),
    'staged_breadth': ('XSD 掉队先减至 0.90，确认后降至 0.75', 'breadth', .90, 3, True),
    'staged_stall': ('放量滞涨先减至 0.90，确认后降至 0.75', 'stall', .90, 3, True),
    'staged_consensus': ('共振先减至 0.90，确认后降至 0.75', 'consensus', .90, 3, True),
    'consensus5': ('高位两类预警共振，0.90 倍最多 5 日', 'consensus', .90, 5, False),
}


def build(market, history):
    p = PARAMETERS
    soxx, xsd, qqq = (market[s] for s in ('SOXX', 'XSD', 'QQQ'))
    signals = volume.build_signals(soxx, history)
    tech = prior.daily_features(soxx, history)
    n = p['high_lookback']
    k = p['fast_high_lookback']
    r = p['relative_days']
    for i, day in enumerate(history):
        if day not in signals:
            continue
        prev = history[i-1]
        range_days = history[i-n:i]
        last_days = history[i-k:i]
        old_sessions = history[i-3*k:i-k]
        close = soxx[day]['close']
        high = max(soxx[d]['close'] for d in range_days)
        mean20 = mean(soxx[d]['close'] for d in range_days)
        near = close/high>=p['near_high'] and close>=mean20
        x = tech[day]
        hist = [tech[d]['hist'] for d in history[i-p['macd_falls']:i+1]]
        weakening = all(a>b for a,b in zip(hist,hist[1:]))
        prior_rsi = max(tech[d]['rsi'] for d in last_days)
        prior_z = max(tech[d]['z'] for d in last_days)
        hot = prior_rsi>=p['heat_rsi'] or prior_z>=p['heat_z']
        fading = prior_rsi-x['rsi']>=p['rsi_fade'] or prior_z-x['z']>=p['z_fade']
        momentum = near and hot and weakening and fading and x['rsi']>=p['rsi_floor']

        prior_peak = max(old_sessions, key=lambda d: soxx[d]['high'])
        retest_high = max(soxx[d]['high'] for d in last_days)
        high_div = (near and hot and soxx[day]['high']>=p['divergence_high']*retest_high
                    and soxx[day]['high']>=soxx[prior_peak]['high']
                    and x['hist']<tech[prior_peak]['hist'] and x['hist']<tech[prev]['hist'] and fading)
        move = close/soxx[prev]['close']-1
        stall = (near and hot and signals[day]['rvol']>=p['stall_rvol'] and abs(move)<=p['stall_return']
                 and (weakening or fading))

        later = history[i-r]
        index_move = close/soxx[later]['close']
        xsd_move = xsd[day]['close']/xsd[later]['close']
        qqq_move = qqq[day]['close']/qqq[later]['close']
        breadth = (near and xsd_move/index_move<=1-p['xsd_relative_drop']
                   and xsd[day]['close']/max(xsd[d]['close'] for d in range_days)<=1-p['xsd_from_peak']
                   and xsd[day]['close']<mean(xsd[d]['close'] for d in last_days))
        rotation = near and index_move/qqq_move<=1-p['qqq_relative_drop'] and (weakening or fading)
        signals[day].update(near_high=near, momentum=momentum, high_div=high_div, stall=stall, breadth=breadth,
            rotation=rotation, consensus=sum((momentum or high_div, stall, breadth or rotation))>=2,
            confirmed=signals[day]['old_top'] or signals[day]['break_volume'])
    return signals


def staged_plans(days, previous, plans, signals, early, cap, hold):
    targets, actions = plans.copy(), {}
    soft_end = hard_end = -1
    prev_early = prev_confirmed = False
    last_cap = None
    for i, day in enumerate(days):
        closed = previous[day]
        s = signals[closed]
        early_started = s[early] and not prev_early
        confirmed = s['confirmed'] and not prev_confirmed
        if s['right']:
            soft_end = hard_end = -1
        if early_started:
            soft_end = i+hold
        if confirmed:
            hard_end = i+PARAMETERS['stage_hold']
        active_cap = PARAMETERS['stage_cap'] if i<hard_end else cap if i<soft_end else None
        if active_cap is not None:
            targets[closed] = min(active_cap, plans.get(closed, 1.))
        if active_cap != last_cap:
            actions[day] = 'restore' if active_cap is None else 'cut' if last_cap is None else 'resize'
        last_cap = active_cap
        prev_early, prev_confirmed = s[early], s['confirmed']
    return targets, actions


def drawdowns(days, bars):
    p = PARAMETERS
    n = p['high_lookback']
    events = []
    underwater = False
    for i in range(n, len(days)):
        day = days[i]
        peak = max(bars[d]['close'] for d in days[i-n:i])
        ratio = bars[day]['close']/peak
        if not underwater and ratio<=1-p['drawdown']:
            events.append(day)
            underwater = True
        elif ratio>=1-p['reset_drawdown']:
            underwater = False
    return events


def early_audit(days, previous, bars, signals, windows, history):
    p = PARAMETERS['warning_days']
    index = {d:i for i,d in enumerate(days)}
    downdays = [d for d in drawdowns(history, bars) if d in index]
    keys = list(dict.fromkeys(marker for _,marker,*_ in CASES.values() if marker))
    crossings = {marker: [d for i,d in enumerate(days) if signals[previous[d]][marker]
                            and (i==0 or not signals[previous[days[i-1]]][marker])] for marker in keys}
    audit = {}
    for w in ('full', 'train', 'holdout', 'native', 'validation'):
        start, end = windows[w]
        first, last = bisect_left(days,start), bisect_right(days,end)-1
        eligible = [index[d] for d in downdays if first+p<=index[d]<=last]
        outcome = [index[d] for d in downdays if first<=index[d]<=last]
        audit[w] = {}
        for marker, warning_dates in crossings.items():
            alerts = [index[d] for d in warning_dates if first<=index[d]<=last]
            scorable = [i for i in alerts if i+p<=last]
            matched = [i for i in scorable if any(1<=d-i<=p for d in outcome)]
            leads = {days[d]: [d-i for i in alerts if 1<=d-i<=p] for d in eligible}
            lead = {d: min(v) for d,v in leads.items() if v}
            audit[w][marker] = dict(events=len(eligible), early_hits=len(lead), warning_days=len(alerts),
                scorable_warnings=len(scorable), hit_warnings=len(matched), false_alarms=len(scorable)-len(matched),
                median_lead=median(lead.values()) if lead else None, lead_by_event=lead)
    return audit, crossings, downdays


def run():
    root = v6.V5.ROOT
    _, source, previous_run, evidence = bound(root, SOURCE)
    active, _, path = load_active(v6.ACTIVE, version=v6.VERSION)
    if source['baseline_sha256']!=sha(path):
        raise ValueError('Active V6 differs from the frozen earlier study')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows, costs = source['windows'], source['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, source_run=SOURCE, baseline=v6.VERSION,
        baseline_sha256=sha(path), windows=windows, costs=costs, initial_equity=source['initial_equity'],
        parameters=dict(cases=CASES, thresholds=PARAMETERS, indicators=prior.PARAMETERS,
                        volume=volume.SETTINGS, gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=active['through_date'], contract_from=v6.V5.FIRST, hashes=evidence,
            signal='使用已完成拆股复权 SOXX、XSD、QQQ 日线。XSD 信号指 ETF 相对强弱，数据中没有逐只成分股宽度。'
                   '预警时 SOXX 收盘在前20日最高收盘的98%以上且在均线上。量价使用原冻结相对成交额。'),
        execution='V6 普通限价与复利保持。预警次日常规盘开盘压到 0.90 倍，最多 3 或 5 日。'
                  '分级版在老顶背离或放量破位时改 0.75 倍最多 5 日。右侧确认提前恢复，确认同日优先。'
                  '模拟组合份额调整包含 SPY，沿用既有开盘估值、调整成本和 170% 总名义约束。',
        scoring='事件为 SOXX 首次收盘较过去20日最高收盘下跌至少5%，恢复到2%以内后可开始新段。'
                '预警按次开起算，比跌破日早1–10个交易日才记命中。同一事件采用最近的一次预警计算提前日。'
                '压低组合仓位的贡献用同一 V6 账本报告，四成本按 2017–2023 最差 Calmar 增量排序；另列历史后段和合约段。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        days, previous, history, market = (bundle[k] for k in ('sample', 'previous', 'days', 'market'))
        signals = build(market, history)
        cutoff = history.index(v6.V5.FIRST)
        assert build(market, history[:cutoff]) == {d:r for d,r in signals.items() if d < v6.V5.FIRST}
        assert bundle['end']==active['through_date'] and all(previous[d] in signals for d in days)
        audit, crossings, downdays = early_audit(days, previous, market['SOXX'], signals, windows, history)
        outcomes = {}
        for cost, terms in costs.items():
            baseline, _, rows, _, plans, *_ = v6.replay(bundle, v6.scenario_inputs(bundle, cost))
            outcomes[cost] = {}
            for case, (_, marker, cap, hold, stage) in CASES.items():
                book, changes = baseline, {}
                if marker:
                    plan_fn = staged_plans if stage else volume.sized_plans
                    targets, changes = plan_fn(days, previous, plans, signals, marker, cap, hold)
                    book = v6.V5.capped_replay(days, rows, targets, gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'V6 replay failed {case}/{cost}')
                metrics = prior.score_replay(book['ledger'], windows)
                if case in ('v6', 'left75_5', 'break_volume'):
                    base = previous_run['scenarios'][cost][case]
                    assert metrics==base['metrics'] and changes==base['next_open_changes']
                outcomes[cost][case] = dict(metrics=metrics, changes=changes, costs=book['costs'])
            print('DONE', cost, flush=True)
        publication(folder, digest, windows, outcomes, audit, crossings, downdays, days, previous, signals)
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


def publication(folder, digest, windows, outcomes, audit, crossings, downdays, days, previous, signals):
    comparison = {name:{w:min(r[name]['metrics'][w]['calmar']-r['v6']['metrics'][w]['calmar'] for r in outcomes.values())
                        for w in ('train','holdout','full','native')} for name in CASES}
    save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest, baselines_verified=True,
        windows=windows, scenarios=outcomes, comparison=comparison, event_study=audit, warning_dates=crossings,
        drawdown_dates=downdays, native_signals={d:signals[previous[d]] for d in days if d>=v6.V5.FIRST}))
    lines = ['# 半导体晴雨 V6 提前逃顶', '',
             '|方案|全期年化|全期最大收盘回撤|全期 Calmar|真实合约收益|真实合约回撤|压力合约收益|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for name, (label,*_) in CASES.items():
        stats = outcomes['main'][name]['metrics']
        f, n = stats['full'], stats['native']
        stress = outcomes['stress'][name]['metrics']['native']['return_in_window']
        lines.append(f'|{label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.2f}|'
                     f'{n["return_in_window"]:.2%}|{n["drawdown"]:.2%}|{stress:.2%}|')
    lines.extend(['', '|信号|全期预警命中|全期下跌段覆盖|全期提前中位日|合约段预警命中|合约段下跌覆盖|',
                  '|---|---:|---:|---:|---:|---:|'])
    titles = {marker:label for label,marker,_,_,stage in reversed(CASES.values()) if marker and not stage}
    for marker,a in audit['full'].items():
        b = audit['native'][marker]
        lines.append(f'|{titles[marker]}|{a["hit_warnings"]}/{a["scorable_warnings"]}|{a["early_hits"]}/{a["events"]}|'
                     f'{a["median_lead"] if a["median_lead"] is not None else "—"}|'
                     f'{b["hit_warnings"]}/{b["scorable_warnings"]}|{b["early_hits"]}/{b["events"]}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
