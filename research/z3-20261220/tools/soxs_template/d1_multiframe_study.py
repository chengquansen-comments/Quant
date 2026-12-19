"""Test D1 with completed 15m/60m context and the full close-to-open path."""

from collections import Counter
from datetime import datetime
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import d1_indicator_exit_study as exits, d1_parameter_study as params
from . import d1_intraday as d1, dual_tactical_indicators as basis, dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'd1_multiframe_study'
SOURCE = 'd1_indicator_exit_study_20261126T075330_472884Z'
CONTEXT = dict(slow_rsi=50, slow_z=0., slow_vote_count=2, pre_close_location=.60,
               rejection_close_location=.50, rejection_from_high=.025, hourly_anchor_minutes=30)
CASES = {
    'original': ('d1', 'none', 'none', 'none', True),
    'first90': ('first90', 'none', 'none', 'none', True),
    'mtf_soft': ('first90', 'soft', 'none', 'none', True),
    'mtf_both': ('first90', 'both', 'none', 'none', True),
    'pre_net': ('first90', 'none', 'net', 'none', True),
    'pre_path': ('first90', 'none', 'path', 'none', True),
    'mtf_pre': ('first90', 'soft', 'path', 'none', True),
    'mtf_both_pre': ('first90', 'both', 'path', 'none', True),
    'exit5': ('first90', 'none', 'none', 'fast', True),
    'exit15': ('first90', 'none', 'none', '15m', True),
    'exit_both': ('first90', 'none', 'none', 'both', True),
    'exit_pre': ('first90', 'none', 'none', 'reclaim', True),
    'exit15_no_tp': ('first90', 'none', 'none', '15m', False),
    'exit_both_no_tp': ('first90', 'none', 'none', 'both', False),
    'exit_pre_no_tp': ('first90', 'none', 'none', 'reclaim', False),
    'joint_15': ('first90', 'soft', 'path', '15m', True),
    'joint_60': ('first90', 'soft', 'path', 'both', True),
    'joint_pre': ('first90', 'soft', 'path', 'reclaim', True),
}
LABELS = ('原 D1', '原首 90 分钟', '15 分偏弱且小时线未偏强入场', '15 分与小时线均偏弱入场',
          '整段盘前收跌入场', '整段盘前偏弱或冲高回落入场', '宽松多周期与盘前组合入场',
          '严格多周期与盘前组合入场', '5 分反转回补', '加 15 分确认回补', '加 15 分与小时确认回补',
          '加 15 分确认及收复盘前区间中点回补', '15 分确认回补，取消固定止盈',
          '15 分与小时确认回补，取消固定止盈', '收复盘前区间中点回补，取消固定止盈',
          '组合开仓＋15 分回补', '组合开仓＋15 分与小时回补', '组合开仓＋盘前区间回补')


def accumulate(target, rows):
    step = direct.MIN
    for i in range(0, len(rows), 5):
        group = rows[i:i+5]
        stamp = group[0]['time']
        if stamp % basis.FIVE or [r['time'] for r in group] != list(range(stamp, stamp+basis.FIVE, step)):
            raise ValueError(f'Incomplete five-minute block {stamp}')
        end = stamp+basis.FIVE
        if end in target:
            raise ValueError(f'Duplicate five-minute block {end}')
        target[end] = (max(r['high'] for r in group), min(r['low'] for r in group), group[-1]['close'])


def five_minute_tape(market, evidence):
    schedule = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS, direct.CASE)
    cutoff = schedule[direct.LAST][1]
    slots = [f'2026-{m:02d}' for m in range(7, 11)] + [f'2026-11-{n:02d}' for n in range(1, 21)]
    output = {}
    for slot in slots:
        _, rows, hashes = direct.mark_inputs._archive('SOXL', slot, None)
        if any(evidence.get(name)!=digest for name, digest in hashes.items()):
            raise ValueError(f'Unsealed minute marks {slot}')
        accumulate(output, [r for r in rows if r['time'] < cutoff])
    weekend = read_json(direct.ROOT/'research'/d1.BASE/'case_weekend_marks.json')['SOXL']
    for row in weekend:
        stamp = row[0]+basis.FIVE
        assert stamp not in output and row[6] == stamp-1
        output[stamp] = tuple(float(row[i]) for i in (2, 3, 4))
    accumulate(output, market[direct.CASE]['SOXL']['minutes'])
    if list(output) != list(range(min(output), max(output)+1, basis.FIVE)):
        raise ValueError('Incomplete close-to-open path including weekend')
    return output, schedule


def slower_features(tape):
    frames = {}
    for minutes, anchor in ((15, 0), (60, CONTEXT['hourly_anchor_minutes'])):
        step, offset = minutes*direct.MIN, anchor*direct.MIN
        calculator = FunctionType(basis.technicals.__code__, {**basis.technicals.__globals__, 'FIVE': step})
        values = calculator({t: prices[2] for t, prices in tape.items() if (t-offset) % step == 0})
        frames[minutes] = (step, offset, values)
    return frames


def slow_state(frame, t):
    step, offset, values = frame
    completed = t-(t-offset)%step
    now, prior = values[completed], values[completed-step]
    rsi, z = CONTEXT['slow_rsi'], CONTEXT['slow_z']
    weak = sum((now['hist']<0, now['rsi']<rsi, now['z']<z)) >= CONTEXT['slow_vote_count']
    strong = sum((now['hist']>0, now['rsi']>rsi, now['z']>z)) >= CONTEXT['slow_vote_count']
    recover = sum((now['hist']>prior['hist'], now['rsi']>=rsi and now['rsi']>prior['rsi'],
                  now['z']>=z and now['z']>prior['z'])) >= CONTEXT['slow_vote_count']
    return weak, strong, recover


def pre_context(market, tape, trail_end):
    opening = market['minutes'][0]
    start = opening['time']
    base, opened = market['previous_close'], opening['open']
    if tape[trail_end][2]!=base or start<=trail_end:
        raise ValueError('Prior close does not match continuous price feed')
    marks = [tape[t] for t in range(trail_end+basis.FIVE, start+1, basis.FIVE)]
    high = max(base, opened, *(r[0] for r in marks))
    low = min(base, opened, *(r[1] for r in marks))
    location = (opened-low)/(high-low) if high>low else .5
    net = opened/base-1
    rejection = 1-opened/high >= CONTEXT['rejection_from_high'] and location <= CONTEXT['rejection_close_location']
    return dict(net=net, high=high, low=low, open=opened, location=location, minutes=(start-trail_end)//direct.MIN,
                midpoint=(high+low)/2, weak=(net<0 and location<=CONTEXT['pre_close_location']) or rejection)


def session_context(market, features, frames, pre):
    bars = market['minutes']
    start = bars[0]['time']
    stop = bars[-1]['time']+direct.MIN
    turn = set(exits.triggers(market, features)['three'])
    entry, close = {}, {key: [] for key in ('fast', '15m', 'both', 'reclaim')}
    for t in range(start+basis.FIVE, stop+1, basis.FIVE):
        slot = (t-start)//direct.MIN
        weak15, _, up15 = slow_state(frames[15], t)
        weak60, strong60, up60 = slow_state(frames[60], t)
        entry[t] = (weak15 and not strong60, weak15 and weak60)
        if slot in turn:
            close['fast'].append(slot)
            if up15:
                close['15m'].append(slot)
                if up60:
                    close['both'].append(slot)
                if bars[slot-1]['close'] >= max(pre['midpoint'], pre['open']):
                    close['reclaim'].append(slot)
    return entry, close


def signal_entry(market, features, relative, settings, checks, condition):
    if relative >= -settings['edge']:
        return None
    bars = market['minutes']
    opening, end = bars[0]['time'], bars[-1]['time']+direct.MIN
    start, last = settings['window']
    horizon = min(opening+last*direct.MIN, end-30*direct.MIN)
    mode = {'soft': 0, 'both': 1}[condition]
    return next(((t-opening)//direct.MIN for t in range(opening+start*direct.MIN+basis.FIVE, horizon+1, basis.FIVE)
                 if checks[t][mode] and basis.triggered(features[t], [features[t-i*basis.FIVE] for i in (3, 2, 1)])['trend_all']), None)


def decorate(market, features, relative, settings, context, case):
    _, gate, pre_gate, close, _ = case
    output = {}
    for day, items in market.items():
        m = items['SOXL']
        relative_move = relative[day, settings['lookback']]
        pre, checks, closing = context[day]
        if pre_gate=='net' and pre['net']>=0 or pre_gate=='path' and not pre['weak']:
            order = None
        elif gate=='none':
            order = params.entry(m, features, relative_move, settings)
        else:
            order = signal_entry(m, features, relative_move, settings, checks, gate)
        output[day] = {'SOXL': {**m, 'entries': {'daily_sector': order}, 'exits': {exits.EXIT: closing.get(close, [])}}}
    return output


def run():
    root = direct.ROOT
    _, source, original, hashes = params.bound(root, SOURCE)
    early, _, _, early_hashes = params.bound(root, params.EARLY)
    evidence = {**hashes, **early_hashes, str(Path(__file__).resolve()): sha(__file__)}
    verify_hashes(evidence)
    settings = source['parameters']['entries']
    windows = {**source['windows'], 'prior_july': ('2026-07-06', '2026-07-28')}
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, source_run=SOURCE, baseline=['original', 'first90'],
        windows=windows, initial_equity=1., costs=direct.COSTS, parameters=dict(cases=CASES, entries=settings,
            indicators=source['parameters']['levels'], context=CONTEXT, higher_frames_minutes=[15, 60]),
        data_visibility=dict(hashes=evidence, as_of=direct.LAST,
            signal='用已完结 5、15、60 分钟合约标记线。1 小时线按美股开盘半点对齐。'
                   '使用前一常规盘收盘到开盘全段 5 分钟标记高低与开盘价，包括假日和周末。'
                   '7 月提前窗口从 7 月 6 日起，以满足 60 根小时线和前一小时的预热。'),
        execution='五分钟 D1 原门槛处产生入场，比较增加盘前或慢周期规则。偏弱由 MACD 柱、RSI 对 50、Z-score 对 0 的两票决定。'
                  '柔性入场需 15 分钟偏弱且小时线非偏强，双确认需两周期均偏弱。盘前净跌或路径过滤分别测试。'
                  '路径过滤要求净跌且开盘相对区间位置不超过60%，或从高点回落至少2.5%且开在区间下半部。'
                  '回补用 5 分钟三项回升，附加慢周期的两项转强或收复盘前区间中点及开盘价。沿用日末、硬止损和交易延迟。',
        scoring='复现原 82 日同入口对照与 5 分钟回补。对比入场数、压力收益、回撤、指标回补数和更早独立历史段。'
                '按9月底前两档成本最差收益减1.5倍收盘回撤排序，各至少8个开仓日，再看10月后的已见历史复核。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        market, features, july, july_features, relative = exits.inputs(evidence, early)
        tape, schedule = five_minute_tape(market, evidence)
        july = {d: m for d, m in july.items() if d>=windows['prior_july'][0]}
        sessions = direct.mark_inputs.schedule('2026-07-01', direct.CASE)
        previous = dict(zip(list(sessions)[1:], sessions))
        assert all(sessions[d] == clock for d, clock in schedule.items())
        frames = slower_features(tape)
        context = {}
        for cohort, signal in ((july, july_features), (market, features)):
            for day, data in cohort.items():
                m = data['SOXL']
                pre = pre_context(m, tape, sessions[previous[day]][1])
                context[day] = (pre, *session_context(m, signal, frames, pre))
        outcomes = {cost: {} for cost in direct.COSTS}
        for label, case in CASES.items():
            parent, _, _, method, fixed = case
            p = settings[parent]
            decorated = decorate(market, features, relative, p, context, case)
            sample = decorated.pop(direct.CASE)
            earlier = decorate(july, july_features, relative, p, context, case)
            scan = exits.close_scanner(p, method!='none', fixed)
            for cost, terms in direct.COSTS.items():
                row, ledger, _ = d1.evaluate(decorated, sample, params.CASE, terms, scan)
                ref = {'original': 'd1_control_keep', 'first90': 'first90_control_keep', 'exit5': 'first90_three_keep'}.get(label)
                if ref:
                    assert all(value==original['scenarios'][cost][ref][key] for key, value in row.items())
                row['july'] = params.early_score(earlier, scan, terms)
                row['exit_reasons'] = dict(Counter(f['reason'] for f in ledger['trades'] if f['side']=='cover'))
                outcomes[cost][label] = row
        publish(folder, digest, outcomes, context)
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


def publish(folder, digest, outcomes, context):
    screen, ranked = params.select(outcomes, CASES)
    save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest, baselines_verified=True,
        scenarios=outcomes, screening=screen, train_order=ranked, premarket_features={d: row[0] for d,row in context.items()}))
    lines = ['# D1 多周期及完整盘前路径', '',
             '|方案|压力训练|压力 10 月起|压力全段|全段收盘回撤|全段入场日|指标回补次数|7 月前段压力收益|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key, title in zip(CASES, LABELS, strict=True):
        row = outcomes['stress'][key]
        m = row['metrics']
        lines.append(f'|{title}|{m["train"]["return_in_window"]:.2%}|{m["holdout"]["return_in_window"]:.2%}|'
                     f'{m["full"]["return_in_window"]:.2%}|{m["full"]["drawdown"]:.2%}|{row["entry_days"]}|'
                     f'{row["exit_reasons"].get(exits.EXIT, 0)}|{row["july"]["return_in_window"]:.2%}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__ == '__main__':
    run()
