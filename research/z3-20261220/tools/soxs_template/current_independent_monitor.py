"""Identity-checked, read-only monitor for the active independent research version."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v2 as engine, weather_independent_v2_study as study
from . import weather_independent_v3_study as v3
from . import weather_qqq_confirm2 as confirm2
from . import weather_qqq_confirm05 as confirm05
from .binance_positions import collect as read_account
from .decade_credit_study import verify_hashes
from .weather_monthly_champion_monitor import market_clock


VERSIONS = {engine.VERSION: study, v3.VERSION: v3}
VERSIONS.update((variant.VERSION, variant) for variant in confirm2.VERSIONS.values())
VERSIONS.update((variant.VERSION, variant) for variant in confirm05.VERSIONS.values())
LONG_SOXS_ACTIVE = study.REGISTRY/'active_independent_v3_long_soxs.json'
TWO_GAUGE_ACTIVE = study.REGISTRY/'active_independent_v3_two_gauge.json'
LEG_RESET3_ACTIVE = study.REGISTRY/'active_independent_v3_leg_reset3.json'
LONG_SOXS_VERSION = confirm05.VERSIONS['v3'].VERSION + '-long-soxs-third'
TWO_GAUGE_VERSION = LONG_SOXS_VERSION + '-two-gauge-holdings'
LEG_RESET3_VERSION = TWO_GAUGE_VERSION + '-leg-reset3'
V4_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v4-attack125-cap170'
V4_ACTIVE = study.REGISTRY / 'active_independent_v4.json'
V5_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v5-soxl-switch25-stop12m1'
V5_LIMIT_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v5-attack125-cap170-two-stage-limits'
V5_LIMIT_ACTIVE = study.REGISTRY / 'active_independent_v5_limits.json'
V6_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v6-attack125-cap170-overnight-extreme'
V6_ACTIVE = study.REGISTRY / 'active_independent_v6_limits.json'
V7_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v7-daily-cut-low2-rsi-extension'
V7_ACTIVE = study.REGISTRY / 'active_independent_v7.json'
V7_LOW_VERSION = 'soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp'
V7_LOW_ACTIVE = study.REGISTRY / 'active_independent_v7_low_frequency.json'
DAILY_VERSIONS = (*confirm2.POINTERS, 'v4', 'v5', 'v6', 'v7', 'v7-original')
DEFAULT_VERSION = 'v6'


def load_record(registry, pointer):
    name = pointer['record']
    if Path(name).name != name:
        raise ValueError('INDEPENDENT_RECORD_PATH_INVALID')
    record_path = registry / name
    if hashlib.sha256(record_path.read_bytes()).hexdigest() != pointer['sha256']:
        raise ValueError('INDEPENDENT_RECORD_HASH_MISMATCH')
    record = study.three.read(record_path)
    version = VERSIONS.get(record['id'])
    if version is None and record['id'] == LONG_SOXS_VERSION:
        from . import weather_soxs_long_champion as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == TWO_GAUGE_VERSION:
        from . import weather_two_gauge_champion as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == LEG_RESET3_VERSION:
        from . import weather_leg_reset3_champion as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V4_VERSION:
        from . import weather_independent_v4 as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V5_VERSION:
        from . import weather_independent_v5 as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V5_LIMIT_VERSION:
        from . import weather_independent_v5_limits as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V6_VERSION:
        from . import weather_independent_v6_limits as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V7_VERSION:
        from . import weather_independent_v7 as version
        VERSIONS[version.VERSION] = version
    elif version is None and record['id'] == V7_LOW_VERSION:
        from . import weather_independent_v7_low_frequency as version
        VERSIONS[version.VERSION] = version
    if record['id'] != pointer['id'] or version is None or record['parameters'] != version.PARAMETERS:
        raise ValueError('INDEPENDENT_STRATEGY_IDENTITY_MISMATCH')
    parameter_hash = hashlib.sha256(canonical(record['parameters'])).hexdigest()
    if parameter_hash != record['parameter_sha256']:
        raise ValueError('INDEPENDENT_PARAMETER_HASH_MISMATCH')
    if any(record[key] not in record['evidence'] for key in ('snapshot', 'ledger')):
        raise ValueError('INDEPENDENT_OUTPUT_EVIDENCE_MISSING')
    verify_hashes(record['inputs'])
    verify_hashes(record['evidence'])
    snapshot = study.three.read(record['snapshot'])
    if (snapshot['strategy_id'], snapshot['parameters'], snapshot['as_of']) != (
            record['id'], record['parameters'], record['through_date']):
        raise ValueError('INDEPENDENT_SNAPSHOT_IDENTITY_MISMATCH')
    return record, snapshot, record_path


def load_active(path, *, version=engine.VERSION):
    """Frozen v2 callers keep their baseline; the monitor requests the current version."""
    pointer = study.three.read(path)
    if version == engine.VERSION and pointer['id'] == v3.VERSION and path.resolve() == study.ACTIVE.resolve():
        path = v3.PREVIOUS
        pointer = study.three.read(path)
    record, snapshot, record_path = load_record(path.parent, pointer)
    if version is not None and record['id'] != version:
        raise ValueError('INDEPENDENT_STRATEGY_IDENTITY_MISMATCH')
    return record, snapshot, record_path


def generate(now, *, active_path=None, weekly=False, account_reader=None, selected_version=None):
    if now.tzinfo is None:
        raise ValueError('INDEPENDENT_MONITOR_TIMEZONE_REQUIRED')
    if active_path is None and selected_version is None:
        selected_version = DEFAULT_VERSION
    expected, following, opening = market_clock(now)
    low_frequency_v7 = selected_version == 'v7' and V7_LOW_ACTIVE.is_file()
    report = dict(generated_at=now.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        strategy_id={'v4':V4_VERSION,'v5':V5_LIMIT_VERSION,'v5-soxl':V5_VERSION,
                     'v6':V6_VERSION,'v7':V7_LOW_VERSION if low_frequency_v7 else V7_VERSION,
                     'v7-original':V7_VERSION}.get(selected_version,v3.VERSION),
        status='BLOCKED_VERSION', expected_session=expected,
        next_session=following, next_open_beijing=opening.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
        weekly=weekly, orders_enabled=False)
    try:
        if selected_version is None:
            record, snapshot, record_path = load_active(Path(active_path), version=None)
        elif selected_version not in DAILY_VERSIONS:
            raise ValueError('INDEPENDENT_VERSION_NOT_MONITORED')
        elif selected_version == 'v4':
            record, snapshot, record_path = load_active(V4_ACTIVE, version=V4_VERSION)
        elif selected_version == 'v5':
            record, snapshot, record_path = load_active(V5_LIMIT_ACTIVE, version=V5_LIMIT_VERSION)
        elif selected_version == 'v6':
            record, snapshot, record_path = load_active(V6_ACTIVE, version=V6_VERSION)
        elif low_frequency_v7:
            record, snapshot, record_path = load_active(V7_LOW_ACTIVE, version=V7_LOW_VERSION)
        elif selected_version in ('v7','v7-original'):
            record, snapshot, record_path = load_active(V7_ACTIVE, version=V7_VERSION)
        elif selected_version == 'v3' and LEG_RESET3_ACTIVE.is_file():
            record, snapshot, record_path = load_active(LEG_RESET3_ACTIVE,version=LEG_RESET3_VERSION)
        elif selected_version == 'v3' and TWO_GAUGE_ACTIVE.is_file():
            record, snapshot, record_path = load_active(TWO_GAUGE_ACTIVE,version=TWO_GAUGE_VERSION)
        elif selected_version == 'v3' and LONG_SOXS_ACTIVE.is_file():
            record, snapshot, record_path = load_active(LONG_SOXS_ACTIVE,version=LONG_SOXS_VERSION)
        elif confirm05.ACTIVE.is_file():
            selections = study.three.read(confirm05.ACTIVE)
            record, snapshot, record_path = load_record(confirm05.ACTIVE.parent, selections[selected_version])
            if record['id'] != confirm05.VERSIONS[selected_version].VERSION:
                raise ValueError('INDEPENDENT_STRATEGY_IDENTITY_MISMATCH')
        else:
            record, snapshot, record_path = load_active(confirm2.POINTERS[selected_version],
                                                       version=confirm2.VERSIONS[selected_version].VERSION)
        if record['id'] == V5_VERSION:
            report['strategy_id'] = V5_VERSION
            raise ValueError('INDEPENDENT_VERSION_NOT_MONITORED')
        report.update(strategy_id=record['id'], parameter_sha256=record['parameter_sha256'], available_through=record['through_date'],
                      version_record=str(record_path))
        if selected_version in ('v7','v7-original') and record['through_date'] < expected and opening > now:
            from . import weather_v7_review_plan as planner
            version = VERSIONS[record['id']]
            fresh_path = planner.plan_path_for(version,following)
            if fresh_path.is_file():
                snapshot = planner.validate_plan(fresh_path,version,expected,following,record_path)['model']
                report.update(available_through=expected, review_plan=str(fresh_path))
        if report['available_through'] != expected or opening <= now:
            report.update(status='BLOCKED_CORE_DATA_AGE',
                          reason=f'核心回放截至 {record["through_date"]}，本次需要 {expected}')
            return report
        if weekly:
            version = VERSIONS[record['id']]
            bundle = version.load_bundle()
            inputs = version.scenario_inputs(bundle, 'main')
            book = version.fixed_replay(bundle, inputs)
            if book['ledger'] != study.three.read(record['ledger'])['ledger']:
                raise ValueError('INDEPENDENT_WEEKLY_LEDGER_MISMATCH')
            report['weekly_verification'] = dict(first=record['from_date'], end=record['through_date'], full_ledger_verified=True)
        report.update(status='PASS_RESEARCH_MONITOR', model=snapshot)
        if account_reader is not None:
            live = account_reader()
            report['binance_account'] = live
            if live['status'] != 'PASS_LIVE_READ':
                report.update(status='BLOCKED_ACCOUNT_READ', reason=live.get('reason', '账户读取不可用'))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        report.update(status='BLOCKED_VERSION',
                      reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
    return report


def markdown(report):
    lines = ['# 独立时机策略监控', '', f'策略 {report["strategy_id"]}。状态 {report["status"]}。',
             f'本次要求行情截至 {report["expected_session"]}，下一开盘为 {report["next_open_beijing"]}。']
    if report.get('reason'):
        lines += ['', report['reason']]
    if 'parameter_sha256' in report:
        lines += ['', f'参数校验 {report["parameter_sha256"]}，可用回放截至 {report["available_through"]}。']
    if 'model' in report:
        model = report['model']
        lines += ['', f'模拟资本空腿 {model["short_capital_weight"]:.2%}。空头名义 {model["short_notional_weight"]:.2%}，'
                  f'多头名义 {model["long_notional_weight"]:.2%}。']
        if 'overlay' in model:
            overlay = model['overlay']
            lines += ['', f'收盘总名义仓位 {overlay["gross_weight"]:.2%}，外层现金权重 {overlay["cash_weight"]:.2%}。'
                      f'下一开盘目标为基础策略的 {overlay["next_open_multiple"]:.2f} 倍，'
                      f'开盘调仓后总名义仓位上限 {overlay["open_gross_cap"]:.0%}。']
        lines += ['', '|腿|份额|模拟持有|占组合名义|独立储备现金|下一开盘意图|',
                  '|---|---|---|---:|---:|---|']
        for s in model['sleeves']:
            action = s['next_open']['action']
            if 'limit_order' in s['next_open']:
                order = s['next_open']['limit_order']
                action += f'，第一口 {order["first"]:.2f}，开盘未成换 {order["second"]:.2f}'
            lines.append(f'|{"空腿" if s["leg"] == "short" else "多腿"}|{s["gauge"]}|{s["asset"]}|'
                         f'{s["notional_weight"]:.2%}|{s["reserve_weight"]:.2%}|{action}|')
        if quotes := model.get('first_quotes_by_asset'):
            lines += ['', '以下报价供当期调仓意图使用。', '',
                      '|标的|方向|第一档|开盘第二档|模式|', '|---|---|---:|---:|---|']
            for asset, sides in quotes.items():
                for side, quote in sides.items():
                    lines.append(f'|{asset}USDT|{"买入" if side=="buy" else "卖出"}|'
                                 f'{quote["first"]:.2f}|{quote["second"]:.2f}|{quote["mode"]}|')
    live = report.get('binance_account')
    if live and live['status'] == 'PASS_LIVE_READ':
        lines += ['', f'Binance 统一账户实际净值 {live["actual_equity_usd"]:,.2f} USD，读取于 {live["observed_at"]}。']
        lines += [f'- {p["symbol"]} 实际空仓 {p["short_quantity"]}，标记价 {p["mark_price"]}，名义 {p["notional_usdt"]} USDT。'
                  for p in live['positions']]
    if report['strategy_id'] in (V4_VERSION,V5_LIMIT_VERSION,V6_VERSION,V7_VERSION,V7_LOW_VERSION):
        lines += ['', '研究回放从净值 1 开始复利计算，名义仓位与现金权重均以组合净值为分母。']
    else:
        lines += ['', '名义与现金份额来自研究回放，模拟初始预算采用 100,000 USDT。']
    return '\n'.join(lines) + '\n'


def save_report(now, report):
    name = 'soxs_independent_' + now.strftime('%Y%m%dT%H%M%S_%fZ')
    output = study.three.ROOT / 'reports'
    markdown_path = output / (name + '.md')
    atomic_write(output / (name + '.json'), canonical(report))
    atomic_write(markdown_path, markdown(report).encode('utf-8'))
    atomic_write(output / 'latest.json', canonical(dict(report=name + '.json', status=report['status'],
                                                      strategy=report['strategy_id'])))
    return markdown_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weekly', action='store_true')
    parser.add_argument('--version', choices=DAILY_VERSIONS, default=DEFAULT_VERSION)
    args = parser.parse_args()
    now = dt.datetime.now(UTC)
    weekly = args.weekly or now.astimezone(ZoneInfo('Asia/Shanghai')).weekday() == 5
    report = generate(now, weekly=weekly, account_reader=read_account, selected_version=args.version)
    markdown_path = save_report(now, report)
    print(json.dumps(dict(status=report['status'], strategy=report['strategy_id'], report=str(markdown_path))))
    return 2 if report['status'].startswith('BLOCKED') else 0


if __name__ == '__main__':
    raise SystemExit(main())
