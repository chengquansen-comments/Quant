"""Train a capped V3 overlay on Calmar and audit the frozen choice through the contract period."""
from datetime import datetime
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_capped_account as account, weather_v3_capped_rules as rules
from . import weather_v3_capped_scores as scoring, weather_v3_capped_overnight as overnight
from . import weather_v3_timed_leverage as parent
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


SOURCE = 'weather_v3_high_exposure_20261122T125752_293779Z'
OPEN_CAPS = (1.10, 1.30, 1.50, 1.70, 2.00)
HARD_LIMIT = 2.
REFERENCE = 'base'
EXPOSURE_FIELDS = ('gross_open_before', 'gross_open', 'gross_post_open', 'gross_close', 'gross_intraday_upper')


def cases():
    return {(REFERENCE if rule == 'base' and cap == HARD_LIMIT else f'{rule}_cap{round(cap*100)}'):
            (rule, cap) for rule in rules.GRID for cap in OPEN_CAPS}


def risk(rows):
    peaks = {key: max(rows, key=lambda row: row[key]) for key in EXPOSURE_FIELDS}
    unsafe = [r['date'] for r in rows if any(r[key] > HARD_LIMIT + 1e-10 for key in EXPOSURE_FIELDS)]
    return dict(peaks={k: dict(gross=r[k], date=r['date']) for k, r in peaks.items()},
                days_exceeding_or_unresolved=len(unsafe), first_excess=unsafe[0] if unsafe else None,
                sessions=len(rows), over_100=sum(r['gross_close'] > 1.+1e-10 for r in rows),
                boosted=sum(r['capital_multiple_open'] > 1.+1e-10 for r in rows),
                boosted_over_100=sum(r['capital_multiple_open'] > 1.+1e-10 and
                                     r['gross_close'] > 1.+1e-10 for r in rows),
                reduced=sum(r['capital_multiple_open'] < 1.-1e-10 for r in rows),
                mean_post_open=statistics.fmean(r['gross_post_open'] for r in rows))


def freeze(root, bundle, old, binding, record_path, data_hashes):
    study = root/'research'/SOURCE
    evidence = {str(study/k): binding[k] for k in ('protocol.json','results.json')}
    sources = (account, rules, scoring, overnight, parent, parent.exposures, parent.account)
    evidence.update({m.__file__: sha(m.__file__) for m in sources})
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    protocol = dict(strategy_id=old['baseline']+'-200pct-calmar', baseline=old['baseline'],
        baseline_sha256=sha(record_path), initial_equity=1., costs=old['costs'],
        windows={**old['windows'], **scoring.TRAIN_WINDOWS},
        parameters=dict(baseline=old['parameters']['base_parameters'], rules=rules.GRID,
                        rules_parameters=rules.PARAMETERS, open_caps=OPEN_CAPS, gross_limit=HARD_LIMIT),
        data_visibility=dict(end=bundle['sample'][-1], native_start=parent.champion.full.FIRST,
                             hashes={**old['data_visibility']['hashes'], **data_hashes, **evidence}),
        execution='前收盘冻结目标；次开盘以可见价格及原策略在该开盘的既定交易共同限额，两阶段成交后敞口均限于操作上限。'
                  '未投入原策略的外层现金收益为零；负余额按日历计借款利息。保留原 V3 的成本、资金费与再投资。'
                  '收盘和当日OHLC极值只用于事后审计，次开盘跳空单列。真实合约闭市段另用分钟标记及资金费审计。',
        scoring='16个前收盘仓控规则分别配110%、130%、150%、170%、200%开盘操作上限。'
                '仅以2017–2023四成本训练窗选择，剔除任一训练日隔夜跳空至开盘、开盘两阶段、收盘或盘中保守敞口上界超过200%的组合。'
                '按四成本最差训练Calmar排序，同分按主成本训练Calmar和参数ID。稳健首选还需四成本均胜200%上限的原V3、'
                '三个不重叠训练子期至少两段主成本胜出。另在开盘上限至多130%的组合内按同一排序冻结保守备选，'
                '在四成本训练期均有至少20天主动放大且收盘超100%的择时规则内冻结进攻备选。2024年起和真实合约区间只复核，不因复核结果重选。'
                '同敞口恒定资金倍数仅按训练期主成本平均调仓后敞口拟合，沿用入选方案的操作上限。')
    folder = root/'research'/datetime.now(UTC).strftime('weather_v3_capped_calmar_%Y%m%dT%H%M%S_%fZ')
    save(folder, 'protocol.json', protocol)
    return folder, protocol


def match_exposure(days, market, terms, cap, target):
    low, high = 0., 2.
    for _ in range(26):
        middle = (low+high)/2
        book = account.replay(days, market, dict.fromkeys(days, middle), gross_cap=cap, **terms)
        if book['status'] != 'ok':
            raise ValueError('Matched exposure control insolvent')
        avg = statistics.fmean(r['gross_post_open'] for r in book['ledger'])
        if avg < target:
            low = middle
        else:
            high = middle
    if abs(avg-target)>1e-6:
        raise ValueError('Matched exposure control outside bracket')
    return middle


def render(folder, out, selection, matched):
    lines = ['# 半导体 V3 总名义仓位不超过 200% 的 Calmar 研究', '',
        f"训练期稳健首选 {selection['robust_best']}，四成本最差 Calmar 首选 {selection['raw_best']}。"
        f"恒定敞口对照的原 V3 资金倍数为 {matched:.5f}。", '',
        '回撤取收盘净值。盘中读数为常规盘价格区间的保守上界。隔夜价格跳空、实际合约闭市时段另行核对。', '',
        '|成本|方案|训练 Calmar|2024 年起 Calmar|全期年化|全期最大回撤|全期 Calmar|合约段收益|常规盘上界峰值|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, variants in out.items():
        for name, case in variants.items():
            m = case['metrics']
            lines.append(f"|{scenario}|{name}|{m['train']['calmar']:.3f}|{m['holdout']['calmar']:.3f}|"
                         f"{m['full']['cagr']:.2%}|{m['full']['drawdown']:.2%}|{m['full']['calmar']:.3f}|"
                         f"{m['native']['return_in_window']:.2%}|{case['risk']['full']['peaks']['gross_intraday_upper']['gross']:.2%}|")
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode())


def run():
    champion = parent.champion
    root = champion.v2.three.ROOT
    previous = root/'research'/SOURCE
    binding = read_json(root/'backtest_catalog'/SOURCE/'backtest_record.json')['artifacts_sha256']
    verify_hashes({str(previous/k): v for k,v in binding.items()})
    old, prior = (read_json(previous/k) for k in ('protocol.json', 'results.json'))
    assert prior['protocol_sha256'] == binding['protocol.json']
    verify_hashes(old['data_visibility']['hashes'])
    record, _, record_path = parent.load_active(champion.ACTIVE, version=champion.VERSION)
    assert sha(record_path) == old['baseline_sha256'] and record['id'] == old['baseline']
    sealed = champion.load_bundle()
    trade, _, _ = parent.trade_inputs.load_trade_bars(sealed)
    bundle, _, ext = parent.extension.extend(sealed, trade)
    night_marks, night_hashes = overnight.load(bundle)
    folder, protocol = freeze(root, bundle, old, binding, record_path, {**ext, **night_hashes})
    print('RUN', folder, flush=True)
    try:
        days = bundle['sample']
        train_days = [d for d in days if d <= parent.CUTOFF]
        windows, grid = protocol['windows'], cases()
        training, admissible, training_risk, material = {}, set(grid), {}, {}
        for scenario in scoring.COSTS:
            inputs = champion.scenario_inputs(bundle, scenario)
            raw = champion.fixed_replay(bundle, inputs)
            assert parent.metrics(raw['ledger'], old['windows']) == prior['results'][scenario]['base']['metrics']
            market = account.add_range_bounds(bundle, parent.exposures.market_rows(bundle, inputs, raw))
            plans = rules.targets(train_days, market, bundle, inputs)
            cost = old['costs'][scenario]
            terms = dict(trade_fee=cost['external_trade_fee'], borrow_rate=cost['external_borrow'])
            training[scenario], training_risk[scenario] = {}, {}
            for name, (rule, cap) in grid.items():
                book = account.replay(train_days, market, plans[rule], gross_cap=cap, **terms)
                if book['status'] != 'ok':
                    admissible.discard(name)
                    training_risk[scenario][name] = book['failure']
                    continue
                training[scenario][name] = scoring.training_metrics(book['ledger'])
                observed = risk(book['ledger'])
                training_risk[scenario][name] = observed
                if observed['days_exceeding_or_unresolved']:
                    admissible.discard(name)
            material[scenario] = market, inputs, plans, terms
            print('TRAIN', scenario, flush=True)
        selection = scoring.select(training, admissible)
        ranked = selection['ranked']
        selection['buffered'] = next((n for n in ranked if grid[n][1] <= 1.30), None)
        selection['timed_over_100'] = next((n for n in ranked if rules.GRID[grid[n][0]]['kind'] != 'fixed'
            and all(training_risk[c][n]['boosted_over_100'] >= 20 for c in scoring.COSTS)), None)
        winner = selection['robust_best']
        if not winner:
            raise ValueError('No feasible strategy across training costs')
        first_rule, first_cap = grid[winner]
        market, _, _, terms = material['main']
        matched = match_exposure(train_days, market, terms, first_cap, training_risk['main'][winner]['mean_post_open'])
        save(folder, 'selection.json', dict(selection=selection, calibrated_constant=matched))
        names = list(dict.fromkeys(n for n in (REFERENCE, 'fixed_125_cap150', 'attack_125_cap150',
            selection['raw_best'], winner, selection['buffered'], selection['timed_over_100'], 'matched') if n))
        out, ledger_hashes = {}, {}
        for scenario, (market, inputs, train_plans, terms) in material.items():
            out[scenario] = {}
            plans = rules.targets(days, market, bundle, inputs)
            assert all({d: plans[k][d] for d in train_days} == train_plans[k] for k in rules.GRID)
            for name in names:
                rule, cap = (None, first_cap) if name == 'matched' else grid[name]
                targets = dict.fromkeys(days, matched) if rule is None else plans[rule]
                book = account.replay(days, market, targets, gross_cap=cap, **terms)
                if book['status'] != 'ok':
                    raise ValueError(f'Insolvency in validation: {scenario}/{name}')
                ledger = book['ledger']
                if name == REFERENCE:
                    assert all(math.isclose(r['nav'], market[r['date']]['nav'], rel_tol=1e-12) for r in ledger)
                if name == winner:
                    prefix = account.replay(train_days, market, train_plans[rule], gross_cap=cap, **terms)
                    assert prefix['ledger'] == ledger[:len(train_days)]
                metrics = parent.metrics(ledger, windows)
                if name in grid:
                    assert metrics['train']['calmar'] == training[scenario][name]['train']['calmar']
                window_risk = {key: risk([r for r in ledger if start<=r['date']<=end])
                               for key,(start,end) in windows.items()}
                out[scenario][name] = dict(metrics=metrics, risk=window_risk, latest_target=targets[days[-1]],
                    last_base_gross=market[days[-1]]['gross_close']/market[days[-1]]['nav'],
                    last_actual_gross=ledger[-1]['gross_close'], costs=book['costs'],
                    overnight=overnight.audit(night_marks, market, book))
                if name == winner and scenario in ('main','stress'):
                    path = folder/f'{scenario}_selected_ledger.json'
                    save(folder, path.name, ledger)
                    ledger_hashes[path.name] = sha(path)
            print('VALIDATE', scenario, flush=True)
        assert abs(out['main']['matched']['risk']['train']['mean_post_open']-
                   training_risk['main'][winner]['mean_post_open']) < 1e-6
        render(folder, out, selection, matched)
        save(folder, 'results.json', dict(protocol_sha256=sha(folder/'protocol.json'),
            selection_sha256=sha(folder/'selection.json'), ledger_hashes=ledger_hashes,
            trained_cases=len(grid), eligible_cases=len(admissible), selection=selection,
            matched_constant=matched, results=out, training=training, training_risk=training_risk))
        print('COMPLETE', folder, winner, flush=True)
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__, detail=str(exc)))
        raise


if __name__ == '__main__':
    run()
