"""Isolate first-refill sizing and repeated-cover rearming after daily release."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_reason_release as reason
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = reason.base, reason.early, reason.mix, reason.three, reason.grid
policy = grid.prior.weather_policy
SOURCE = three.ROOT / 'research/weather_short_reason_release_20261107T002547_407553Z'
RULES = {'monthly': ('monthly', False, False)}
RULES.update({f'{clock}_{mode}': (clock, half, dedup) for clock in ('daily', 'clean9')
              for mode, half, dedup in (('original', False, False), ('half', True, False),
                                        ('dedup', False, True), ('both', True, True))})
MODES = {'original': '原补空、原回补', 'half': '首笔半补', 'dedup': '同因重复回补去重', 'both': '半补＋去重'}


class RecoveryState:
    def __init__(self):
        self.last_shares = None
        self.pending = None
        self.pending_cover = frozenset()
        self.protected = frozenset()
        self.reuse_window = False
        self.soft = False
        self.half_due = False

    def at_close(self, shares, soft):
        if self.last_shares is not None:
            delta = shares - self.last_shares
            expected = self.pending['quantity'] if self.pending else 0.
            if not math.isclose(delta, expected, rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError('SOXS_REFILL_REARM_FILL_MISMATCH')
            if delta > 1e-12:
                self.protected, self.reuse_window = frozenset(), False
                if self.pending.get('half_refill'):
                    self.half_due = False
            elif self.pending_cover and delta < 0:
                self.protected, self.reuse_window = self.pending_cover, False
        if self.soft and not soft:
            self.half_due = True
            self.reuse_window = bool(self.protected)
        elif soft:
            self.half_due = False
        self.soft = soft

    def can_skip(self, causes):
        return bool(causes and self.reuse_window and causes <= self.protected)

    def finish(self, shares, accepted, covered, is_week_end):
        if is_week_end and self.reuse_window:
            self.reuse_window, self.protected = False, frozenset()
        self.last_shares, self.pending, self.pending_cover = shares, accepted, covered


def replay(bars, ends, price, dividends, forecasts, levels, ordinary, features, fund, slip, half, dedup):
    days = [b['date'] for b in bars]
    entries = {d: levels[d] for previous, d in zip([None] + days[:-1], days, strict=True)
               if levels[d] > levels.get(previous, 0.)}
    gated = {d: {**row, 'base_restore_allowed': row['base_restore_allowed'] and not levels[d]}
             for d, row in price.items() if d in levels}
    foundation = policy.foundation_controller(dict(foundation='relative70'), price, {}, ends)
    core = policy.ml_controller('cut25', forecasts, gated, ends, days)
    state = RecoveryState()
    skipped = []

    def apply(day, close, shares, nav, pending, base_state):
        state.at_close(shares, ordinary[day])
        order = foundation(day, close, shares, nav, pending, base_state)
        wanted, causes = 0., frozenset()
        if day in entries:
            wanted = shares * entries[day]
            if entries[day] == .25:
                causes = frozenset(k for k in ('relative', 'bubble') if features[day][k])
                if wanted > 0 and dedup and state.can_skip(causes):
                    skipped.append(day)
                    wanted = 0.
            if wanted > max(0., -order['quantity'] if order else 0.):
                order = dict(quantity=-wanted, reason='WEATHER_COVER', signal_date=day, signal_close=close)
        if levels[day] and order and order['quantity'] > 0:
            order = None
        if half and state.half_due and order and order['reason'] == 'REFILL' and order['quantity'] > 0:
            order = {**order, 'quantity': order['quantity'] / 2, 'half_refill': True}
        accepted = core(day, close, shares, nav, order, base_state)
        if levels[day] and accepted and accepted['quantity'] > 0:
            raise ValueError('SOXS_REFILL_REARM_RISK_BYPASS')
        covered = causes if wanted > 0 and accepted and accepted['quantity'] <= -wanted else frozenset()
        state.finish(shares, accepted, covered, day in ends)
        return accepted

    account = policy.simulate(bars, ends, parameters={'base_target': 1.}, shock_trigger=.15, shock_cut=.1,
        trade_start=three.START, borrow=fund * 365.25 / 365, extra_slippage=slip,
        dividends=dividends, risk_control=apply)
    return account, skipped


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = grid.release_features(days, returns, raw)
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    assert list(spot) == [d for d in sample if d >= next(iter(spot))]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    bubble, _ = early.bubble_path(captured[mix.long.long_inputs], soxx, early.qqq_volatility(days, qqq),
                                  sahm, early=True)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    first_spot = next(iter(spot))
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    ordinary = {name: {s: grid.release_schedule(days, features[s], ends, rule) for s in three.SYMBOLS}
                for name, rule in reason.CONTROLS.items()}
    levels = {name: {s: {d: max(1. if strict[s][d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                              .25 if state[d] else 0.) for d in days} for s, state in sleeves.items()}
              for name, sleeves in ordinary.items()}
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
                   wave=('2026-06-23', end), year2018=('2018-01-01', '2018-12-31'),
                   year2022=('2022-01-01', '2022-12-31'))
    results, books = {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        for name, (clock, half, dedup) in RULES.items():
            shorts, fills, suppressed = [], [], 0
            for s in three.SYMBOLS:
                level = levels[clock][s]
                a, skips = replay(bars, ends, relative, dv, forecasts, level, ordinary[clock][s],
                                  features[s], base.FUNDING, slip, half, dedup)
                if not half and not dedup:
                    assert a == mix.targets.direct.replay(bars, ends, relative, dv, forecasts,
                                                          level, 1., base.FUNDING, slip)
                shorts.append(mix.short_marks(three.sleeve_account(a), bars, sample))
                fills.extend((s, f) for f in a['fills'] if f['execution_date'] >= start)
                suppressed += sum(d >= start for d in skips)
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            rows, _ = base.replay(sample, inputs, (.75, .25))
            cases[name] = {w: mix.measure(rows, *dates) for w, dates in windows.items()}
            cases[name].update(covers=sum(f['reason'] == 'WEATHER_COVER' and
                                         levels[clock][s][f['signal_date']] == .25 for s, f in fills),
                               refills=sum(f['reason'] == 'REFILL' for _, f in fills),
                               half_fills=sum(f.get('half_refill', False) for _, f in fills),
                               suppressed=suppressed, min_equity=min(row['intraday_lower_bound'] for row in rows))
            if not half and not dedup:
                assert all(cases[name][w] == old[scenario][clock][w] for w in windows)
                assert cases[name]['covers'] == old[scenario][clock]['covers']
            if scenario == 'main':
                books[name] = rows
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    paths = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in paths}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_refill_rearm_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING, goal=[.75, .25],
        threshold_pp=5, variants=RULES, first_refill_fraction=.5,
        dedup_scope='same_cause_and_no_confirmed_add_through_first_completed_week_close'))
    save(folder, 'results.json', dict(scenarios=results))
    for name, rows in books.items():
        save(folder, f'accounts/{name}.json', rows)
    lines = ['# SOXS 日线解除后的补空速度和重复回补', '',
        f'同窗 {start} 至 {end}，2024 年起留后。组合 75/25，SOXS 资金费 5.7%。',
        '首笔半补仅对解除后第一笔实际成交的普通周度补空生效。下一完整周再计算缺口。',
        '去重限同因重复触发、上一笔防守已成交、实际未新增空头且尚未过首个完整周收盘。照常恢复锁定；新风险原因与更高减仓档照常执行。', '',
        '|成本情景|解除底座|执行改法|年化|最大回撤|Calmar|2018 回撤|留后 Calmar|近期回撤|25% 回补|半补成交|去重次数|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, variants in results.items():
        for name, row in variants.items():
            clock = RULES[name][0]
            label = reason.CONTROLS[clock].label
            mode = MODES[name.split('_')[-1]] if name != 'monthly' else '原规则'
            f = row['full']
            lines.append(f'|{scenario}|{label}|{mode}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{row["year2018"]["drawdown"]:.2%}|{row["test"]["calmar"]:.3f}|{row["wave"]["drawdown"]:.2%}|'
                         f'{row["covers"]}|{row["half_fills"]}|{row["suppressed"]}|')
    lines += ['', '三组旧对照在四成本情景复现。资金费和成交采用历史近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
