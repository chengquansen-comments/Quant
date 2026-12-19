"""Independent V7 replay with lower-frequency capital and maintenance trades."""

from dataclasses import asdict, dataclass
from datetime import date, datetime
import inspect
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v7 as v7
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


STUDY = 'weather_v7_rebalance_frequency'
v6, v5 = v7.v6, v7.v6.V5
GROUP_OVERRIDE = .08


@dataclass(frozen=True)
class Rule:
    group_band: float = .03
    group_clock: str = 'daily'
    group_wait: int = 0
    ordinary_clock: str = 'daily'
    ordinary_drift: float = 0.
    outer_drift: float = 0.


def cases():
    return {
        'V7': Rule(),
        **{f'group_{n}pp': Rule(group_band=n/100) for n in (4, 5, 6, 8)},
        'group_weekly': Rule(group_clock='weekly'), 'group_twice': Rule(group_clock='twice'),
        'group_weekly_4pp': Rule(group_band=.04, group_clock='weekly'),
        'group_cooldown3': Rule(group_wait=3), 'group_cooldown5': Rule(group_wait=5),
        'long_weekly': Rule(ordinary_clock='weekly'), 'long_twice': Rule(ordinary_clock='twice'),
        'long_3pp': Rule(ordinary_drift=.03), 'long_5pp': Rule(ordinary_drift=.05),
        **{f'outer_{n}pp': Rule(outer_drift=n/100) for n in (1, 2, 4)},
        'group5_long3': Rule(group_band=.05, ordinary_drift=.03),
        'group5_outer2': Rule(group_band=.05, outer_drift=.02),
        'weekly_outer2': Rule(group_clock='weekly', outer_drift=.02),
        'long3_outer2': Rule(ordinary_drift=.03, outer_drift=.02),
        'group5_long3_outer2': Rule(group_band=.05, ordinary_drift=.03, outer_drift=.02),
        'weekly_twice_outer2': Rule(group_clock='weekly', ordinary_clock='twice', outer_drift=.02),
    }


def clocks(days):
    weekly, twice = set(), set()
    previous_week, index = None, 0
    for i, day in enumerate(days):
        current_week = tuple(date.fromisoformat(day).isocalendar()[:2])
        if current_week != previous_week:
            if i:
                weekly.add(day)
            index = 0
        if i and index in (0, 3):
            twice.add(day)
        previous_week = current_week
        index += 1
    prior = {open_day: close for close, open_day in zip(days, days[1:])}
    return {'daily': set(prior), 'weekly': weekly, 'twice': twice}, prior


def with_globals(fn, **changes):
    return FunctionType(fn.__code__, {**fn.__globals__, **changes}, fn.__name__, fn.__defaults__, fn.__closure__)


def group_path(rule, days, open_clock, prior):
    if rule.group_clock == 'daily' and rule.group_band == .03 and not rule.group_wait:
        return v5.union_book
    group_closes = {prior[d] for d in open_clock[rule.group_clock]}
    indices = {d: i for i, d in enumerate(days)}

    def compile_allocator(fn, before, after, values):
        original = inspect.getsource(fn)
        changed = original.replace(before, after)
        old = "    pending = None\n    for day in days:"
        assert changed.count(old) == original.count(before) == 1
        changed = changed.replace(old, "    pending = None\n    last_rebalance = None\n    for day in days:")
        old = '            events.append(dict(date=day, signal_date=signal'
        assert changed.count(old) == 1
        changed = changed.replace(old, '            if filled and not deploy_only:\n'
                                  '                last_rebalance = indices[day]\n'+old)
        old = "        if abs(math.fsum(values[:2])/nav-.60) > champion.PARAMETERS['rebalance_band'] + 1e-12:"
        assert changed.count(old) == 1
        changed = changed.replace(old, '        deviation = abs(math.fsum(values[:2])/nav-.60)\n'
                                  '        ready = last_rebalance is None or indices[prior_to_open[day]]-last_rebalance >= hold\n'
                                  '        if deviation > band+1e-12 and (deviation > override+1e-12 or (day in closes and ready)):')
        return local_variant(fn, original, changed, {**values, 'indices': indices, 'closes': group_closes,
                            'prior_to_open': {d: n for d, n in zip(days, days[1:])}, 'hold': rule.group_wait,
                            'band': rule.group_band, 'override': GROUP_OVERRIDE})

    return with_globals(v5.union_book, local_variant=compile_allocator)


def ordinary_path(rule, open_clock, prior):
    partial = v5.limit.long_leg
    if rule.ordinary_clock == 'daily' and not rule.ordinary_drift:
        return partial.long_replay

    def retry(day, previous, cash, quantity, asset, last, targets, market, execution, fee, residual):
        wanted = partial.retry(day, previous, cash, quantity, asset, last, targets, market, execution, fee, residual)
        if (wanted is None or residual or wanted[0] != asset or wanted[1]*quantity <= 0.
                or targets[previous][:3] != targets[prior.get(previous, previous)][:3]):
            return wanted
        deviation = abs(wanted[1])*market[asset][previous]['close']/last['nav']
        if day in open_clock[rule.ordinary_clock] and deviation >= rule.ordinary_drift:
            return wanted
        return None

    sleeve = with_globals(partial.sleeve, retry=retry)
    return local_variant(partial.prior.long_replay, 's: sleeve(', 's: after_filter(', {'after_filter': sleeve})


def outer_path(rule):
    if not rule.outer_drift:
        return v5.capped_replay
    original = v5.v4.account.replay
    source = inspect.getsource(original)
    changed = source.replace("    prior = previous_day\n", "    prior = previous_day\n    prior_wanted = None\n")
    fragment = "        denominator = max(gross, post_gross + gross_cap * (opening - post))"
    assert changed.count(fragment) == 1
    changed = changed.replace(fragment, "        denominator = max(gross, post_gross + gross_cap * (opening - post),\n"
                              "                          row['group_gross'] + gross_cap * (opening - row['after_group']))")
    fragment = '        multiple = min(wanted, limit)'
    assert changed.count(fragment) == 1
    changed = changed.replace(fragment, fragment+'\n'
        '        carried = units*opening/before\n'
        '        if wanted >= 1. and wanted == prior_wanted and carried <= limit and abs(carried-multiple) < drift:\n'
        '            multiple = carried\n'
        '        prior_wanted = wanted')
    return local_variant(original, source, changed, {'drift': rule.outer_drift})


def activity(book, reference, ordinary, windows):
    results = {}
    for window, (start, end) in windows.items():
        in_window = lambda r: start <= r['date'] <= end
        matched = [r for r in ordinary if in_window(r) and r['fills']]
        submitted = [r for r in ordinary if in_window(r)]
        transfers = [r for r in reference['transfers'] if in_window(r) and r['filled'] and r['requests']]
        overlay = [r for r in book['events'] if in_window(r) and r['gross_turnover'] > 0.]
        dates = {r['date'] for r in (*matched, *transfers, *overlay)}
        results[window] = dict(trade_days=len(dates), ordinary_attempts=len(submitted), ordinary_filled=len(matched),
                               group_filled=sum(r['kind']=='rebalance' for r in transfers),
                               reserve_filled=sum(r['kind']=='reserve_deploy' for r in transfers),
                               outer_filled=len(overlay), events=len(matched)+len(transfers)+len(overlay))
    return results


def evaluate(bundle, cost, terms, cases, windows, expected):
    attached = v6.tail.build_replay(bundle['v6_estimates'], v6.POLICY, bundle['v6_calendar'])
    days = bundle['sample']
    open_clock, prior = clocks(days)
    inputs = v7.scenario_inputs(bundle, cost)
    short = v5.limit.short_leg.short_replay
    short_cache, long_cache, market_cache = {}, {}, {}

    def short_replay(*args):
        if not short_cache:
            short_cache['value'] = short(*args)
        return short_cache['value']

    outcomes = {}
    for name, rule in cases.items():
        lng = rule.ordinary_clock, rule.ordinary_drift
        mk = lng, rule.group_band, rule.group_clock, rule.group_wait
        if mk not in market_cache:
            long = ordinary_path(rule, open_clock, prior)

            def long_replay(*args):
                if lng not in long_cache:
                    long_cache[lng] = long(*args)
                return long_cache[lng]

            limit = SimpleNamespace(**{**vars(v5.limit), 'short_leg': SimpleNamespace(short_replay=short_replay),
                                      'long_leg': SimpleNamespace(long_replay=long_replay)})
            replay = with_globals(attached, limit=limit, union_book=group_path(rule, days, open_clock, prior))
            _, reference, market, orders, parent_targets, short_book, _ = replay(bundle, inputs)
            targets, _, _ = v7.portfolio_targets(bundle, parent_targets, short_book)
            market_cache[mk] = reference, market, orders, targets
        reference, market, orders, targets = market_cache[mk]
        book = outer_path(rule)(days, market, targets, gross_cap=v7.PARAMETERS['opening_gross_cap'],
                               trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow'])
        if book['status'] != 'ok':
            raise ValueError(f'{cost}/{name} replay failed: {book["failure"]}')
        metrics = v7.study.selected.metrics(book['ledger'], windows)
        if name == 'V7':
            v7.study.selected.frozen_controls({w: metrics[w] for w in expected}, expected)
        outcomes[name] = dict(metrics=metrics, activity=activity(book, reference, orders, windows))
    return outcomes


def deltas(results, names):
    out = {}
    for name in names:
        out[name] = {}
        for w in ('train', 'full', 'holdout', 'native_85'):
            rows = [(r[name], r['V7']) for r in results.values()]
            returns = [a['metrics'][w]['return_in_window' if w=='native_85' else 'cagr'] -
                       b['metrics'][w]['return_in_window' if w=='native_85' else 'cagr'] for a, b in rows]
            cuts = [b['activity'][w]['trade_days']-a['activity'][w]['trade_days'] for a, b in rows]
            out[name][w] = dict(return_floor=min(returns), day_reduction_floor=min(cuts),
                                drawdown_increase=max(a['metrics'][w]['drawdown']-b['metrics'][w]['drawdown'] for a,b in rows))
    return out


def run():
    record, _, record_path = load_active(v7.ACTIVE, version=v7.VERSION)
    original = Path(record['snapshot']).parent.name
    _, protocol, expected, evidence = bound(v7.ROOT, original)
    evidence.update({str(Path(p).resolve()): sha(p) for p in (__file__, record_path)})
    verify_hashes(evidence)
    windows, costs = protocol['windows'], protocol['costs']
    windows = {**windows, 'native_85': [v5.FIRST, record['through_date']]}
    grid = cases()
    folder = v7.ROOT/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v7.VERSION, source_run=original,
        baseline_sha256=sha(record_path), parameters=dict(cases={n:asdict(r) for n,r in grid.items()}, group_override=GROUP_OVERRIDE),
        windows=windows, costs=costs, initial_equity=protocol['initial_equity'],
        data_visibility=dict(as_of=record['through_date'], contract_from=v5.FIRST, hashes=evidence),
        execution='固定 V7 信号和两档限价。调低四份归位频率、放宽 60/40 归位带，或按原信号仅延长同档同标的增配间隔。'
                  '长腿换挡、换标的、首次建仓、减仓与部分成交续补仍走原时钟。偏离8点时可提前归位。'
                  '外层只在前后资金目标相同且至少一倍时使用容差，不能违反170%开盘上限。保留空腿及储备部署路径。',
        scoring='训练为2017至2023年。以四成本年化均不低于V7且成交日数均下降为通过，按最小成交日降幅排序。'
                '另看全期、2024年以后和85日合约累计收益及最大回撤，保留未通过方案作取舍对照。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v7.load_bundle()
        assert bundle['end'] == record['through_date']
        results = {}
        for cost, terms in costs.items():
            results[cost] = evaluate(bundle, cost, terms, grid, windows, expected['scenarios'][cost]['metrics'])
            print('VERIFIED',cost,flush=True)
        gaps = deltas(results, grid)
        ranking = sorted((n for n in grid if n!='V7' and gaps[n]['train']['return_floor']>=-1e-10
                          and gaps[n]['train']['day_reduction_floor']>0),
                         key=lambda n:(-gaps[n]['train']['day_reduction_floor'], -gaps[n]['train']['return_floor'], n))
        save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest, baseline_verified=True,
            windows=windows, scenarios=results, deltas=gaps, ranking=ranking))
        lines = ['# V7 调仓降频试验', '', '|方案|训练四成本最少减少成交日|训练四成本最小年化增量|全期年化 主／压力|2024 年起年化 主／压力|合约85日收益 主／压力|',
                 '|---|---:|---:|---:|---:|---:|']
        for name in dict.fromkeys(['V7', *ranking, *grid]):
            gap = gaps[name]['train']
            own = [results[c][name]['metrics'] for c in ('main','stress')]
            pair = lambda w,k: '／'.join(f'{m[w][k]:.2%}' for m in own)
            lines.append(f'|{name}|{gap["day_reduction_floor"]}|{gap["return_floor"]:+.2%}|'
                         f'{pair("full","cagr")}|{pair("holdout","cagr")}|{pair("native_85","return_in_window")}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
