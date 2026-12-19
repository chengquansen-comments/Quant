"""Read-only local market evidence and explicitly reconstructed SOXS research account."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
QUANT = Path('H:/Quant')
ROOT = QUANT / 'data/local/soxs_template'
DATA = QUANT / 'data/local/data_center'
sys.path.insert(0, str(QUANT))
from tools.data_center.storage import (Store, DataGateError, canonical, coverage,
                                       load_bars, validate_bar, UTC, atomic_write)
from tools.data_center.alpaca import latest_session
from tools.data_center.macro import SERIES, load_macro
from tools.data_center.sources import upstream, verify_sources
from tools.data_center.raw_io import read_raw_bytes
from tools.soxs_template.engine import replay, RULES
from tools.soxs_template.binance_macro import read_snapshot

SYMBOLS = ('SOXS', 'SOXX', 'QQQ')
OHLCV = ('open', 'high', 'low', 'close', 'volume')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise DataGateError(reason)


class Evidence:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.files = {}
        self.cache = {}

    def raw(self, ref):
        path = (self.root / ref).resolve()
        require(path.is_relative_to(self.root / 'raw'), 'RAW_REFERENCE_OUTSIDE_ROOT')
        if ref not in self.cache:
            data = read_raw_bytes(self.root, ref)
            digest = sha(data)
            require(digest == path.name.removesuffix('.gz').removesuffix('.json'), 'RAW_SHA256_MISMATCH:' + path.name)
            obj = json.loads(data)
            self.cache[ref] = obj
            self.files[ref] = digest
        return self.cache[ref]

    def revision(self, row):
        content = {k: v for k, v in row.items() if k not in (
            'revision', 'collected_at', 'available_at', 'raw_ref')}
        require(sha(canonical(content)) == row['revision'], 'ROW_REVISION_MISMATCH')

    def bars(self, rows):
        indexes = {}
        for row in rows:
            validate_bar(row)
            self.revision(row)
            obj = self.raw(row['raw_ref'])
            request = obj['request']
            require(obj['source'] == 'alpaca' and request.get('feed') == 'sip'
                    and request.get('adjustment') == 'split'
                    and request.get('symbol') == row['symbol'], 'RAW_SIP_SPLIT_REQUIRED')
            if row['raw_ref'] not in indexes:
                payload = obj['payload']
                index = {r[0]: r[1:6] for r in payload}
                require(len(index) == len(payload), 'RAW_DUPLICATE_SESSION')
                indexes[row['raw_ref']] = index
            actual = [row[k] for k in OHLCV]
            require(indexes[row['raw_ref']].get(row['session']) == actual,
                    'RAW_NORMALIZED_OHLCV_MISMATCH:' + row['symbol'] + ':' + row['session'])

    def observation(self, row):
        self.revision(row)
        obj = self.raw(row['raw_ref'])
        require(obj['source'] == row['source'], 'MACRO_RAW_SOURCE_MISMATCH')
        day = dt.datetime.fromtimestamp(row['observation_time'] / 1000, UTC).date().isoformat()
        if row['source'] == 'cboe':
            matches = [r for r in csv.DictReader(io.StringIO(obj['payload']['csv']))
                       if dt.datetime.strptime(r['DATE'], '%m/%d/%Y').date().isoformat() == day]
            require(len(matches) == 1 and float(matches[0]['CLOSE']) == row['value'],
                    'MACRO_RAW_VALUE_MISMATCH')
        else:
            require(obj['request'].get('series_id') == row['series'], 'MACRO_RAW_SERIES_MISMATCH')
            matches = [r for r in obj['payload']['observations'] if r['date'] == day
                       and r['realtime_start'] == row['vintage_start']
                       and r['realtime_end'] == row['vintage_end']]
            require(len(matches) == 1 and (None if matches[0]['value'] == '.' else
                    float(matches[0]['value'])) == row['value'], 'MACRO_RAW_VALUE_MISMATCH')


def local_frame(series, bridge):
    """Match the existing forward bridge's in-memory schema and frozen anchors."""
    import pandas as pd
    by_day = {s: {r['session']: r for r in series[s]} for s in SYMBOLS}
    for symbol in SYMBOLS:
        bars = by_day[symbol]
        overlap, first = bridge.OVERLAP.isoformat(), bridge.FIRST.isoformat()
        require(overlap in bars and first in bars, 'FROZEN_ANCHOR_MISSING:' + symbol)
        require(abs(bars[overlap]['close'] - bridge.FROZEN[symbol]) < .04,
                'FROZEN_PRICE_BREAK_OR_SPLIT:' + symbol)
        require(all(abs(bars[first][field] - anchor) < .04 for field, anchor in
                    zip(('open', 'close'), bridge.AUG7[symbol])),
                'FIRST_NEW_ANCHOR_MISMATCH:' + symbol)
    dates = sorted(d for d in by_day['SOXS'] if d >= bridge.FIRST.isoformat())
    require(all(set(by_day[s]) == set(by_day['SOXS']) for s in SYMBOLS), 'UNALIGNED_SESSIONS')
    result = []
    for day in dates:
        row = {'date': day, 'source': 'Alpaca SIP historical 1Day adjustment=split | local data center',
               'quality': 'source_verified'}
        for symbol in SYMBOLS:
            for field in ('open', 'close'):
                row[symbol + '_' + field] = by_day[symbol][day][field]
        result.append(row)
    return pd.DataFrame(result, columns=bridge.REPLAY_FIELDS)


def market_audit(store, as_of, end, weekly, evidence):
    bridge = upstream('soxs_forward_bridge')
    indicators = upstream('soxs_monitor_indicators')
    series, audits, failures = {}, {}, []
    for symbol in SYMBOLS:
        visible = store.rows('bars', "source='alpaca' AND market='us_equity' AND symbol=? "
                             "AND adjustment='split' AND interval='1d' AND session<=?",
                             (symbol, end), as_of=as_of)
        # Both modes replay the same account history; weekly mode adds the macro archive audit.
        start = min((r['session'] for r in visible), default='2025-01-02')
        audit = coverage(visible, 'us_equity', start, end, minimum=250)
        audits[symbol] = {**audit, 'latest_available_session': max((r['session'] for r in visible), default=None)}
        try:
            require(audit['status'] == 'PASS', 'MISSING_OR_INVALID_SESSIONS:' + symbol)
            rows = load_bars(store, 'alpaca', 'us_equity', symbol, start, end,
                             adjustment='split', minimum=250, as_of=as_of)
            require(all(r['interval'] == '1d' and r['available_at'] <= as_of
                        and r['collected_at'] <= as_of for r in rows), 'INVALID_BAR_VISIBILITY')
            evidence.bars(rows)
            series[symbol] = rows
            audits[symbol].update(status='PASS', rows_sha256=sha(canonical(rows)),
                                 latest_close=rows[-1]['close'], raw_hashes_verified=True)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            audits[symbol]['status'] = 'BLOCKED'
            audits[symbol]['reason'] = str(exc)
            failures.append(str(exc))
    if failures:
        return {'status': 'BLOCKED', 'symbols': audits, 'reasons': failures}
    days = [dt.date.fromisoformat(r['session']) for r in series['SOXS']]
    closes = {s: {dt.date.fromisoformat(r['session']): r['close'] for r in rows}
              for s, rows in series.items()}
    metrics = indicators.compute_metrics(days, closes)
    frame = local_frame(series, bridge)
    week_ends = {day.isoformat() for day, _ in indicators.weeks_from_dates(days, closes['SOXS'])}
    model = replay([{'date': r['session'], 'open': r['open'], 'close': r['close']}
                    for r in series['SOXS']], week_ends)
    model['source_rows_sha256'] = audits['SOXS']['rows_sha256']
    model['engine_sha256'] = sha((QUANT / 'tools/soxs_template/engine.py').read_bytes())
    model['rules_sha256'] = sha(canonical(RULES))
    return {'status': 'PASS', 'symbols': audits, 'indicators': metrics,
            'reconstructed_strategy': model,
            'forward_adapter': {'status': 'PASS_INPUT_ONLY', 'first': frame.iloc[0]['date'],
                                'last': frame.iloc[-1]['date'], 'sessions': len(frame),
                                'snapshot_sha256': sha(canonical(frame.to_dict('records'))),
                                'columns': list(frame.columns), 'frozen_anchors_verified': True}}


def macro_audit(store, as_of, end, weekly, evidence):
    results = {}
    for name in (s for s in SERIES if s not in ('DCOILWTICO', 'DCOILBRENTEU', 'GOLDAMGBD228NLBM')):
        try:
            # Retained FRED series keep the data center's freshness limits.
            max_age = 14 if name == 'NFCI' else 7
            # Retain stale observations for the report, with the original freshness gate enforced below.
            row = load_macro(store, name, as_of, maximum_age_days=36500)
            require(row['source'] == 'fred', 'MACRO_SOURCE_MISMATCH')
            require(math.isfinite(row['value']) and row['available_at'] <= as_of
                    and row['collected_at'] <= as_of, 'INVALID_MACRO_VISIBILITY')
            evidence.observation(row)
            day = dt.datetime.fromtimestamp(row['observation_time'] / 1000, UTC).date().isoformat()
            stale = as_of - row['observation_time'] > max_age * 86400000
            status = 'BLOCKED' if stale else 'PASS_CURRENT_OBSERVED_ONLY'
            checkpoint = store.root / 'checkpoints' / ('macro_' + name + '.json')
            version = json.loads(checkpoint.read_bytes()) if checkpoint.exists() else {}
            results[name] = {'status': status, 'observation_date': day, 'value': row['value'],
                             'unit': row['unit'], 'available_at': row['available_at'],
                             'published_at': row['published_at'], 'visibility': row['visibility'],
                             'vintage_history_available': version.get('vintage_history_available'),
                             'row_sha256': sha(canonical(row))}
            if status == 'BLOCKED':
                results[name]['reason'] = 'STALE_OBSERVATION'
        except (ValueError, OSError, KeyError, TypeError) as exc:
            results[name] = {'status': 'BLOCKED', 'reason': str(exc)}
    history = {'status': 'NOT_RUN_DAILY'}
    if weekly:
        rows = store.rows('observations', 'series IN (' + ','.join('?' for _ in results) + ')',
                          tuple(results), as_of=as_of)
        rows.sort(key=lambda r: (r['series'], r['observation_time'], r['vintage_start'], r['collected_at']))
        for row in rows:
            evidence.revision(row)
            evidence.raw(row['raw_ref'])
        history = {'status': 'PASS_STORED_VISIBLE_VINTAGES_INTEGRITY_ONLY', 'rows': len(rows),
                   'snapshot_sha256': sha(canonical(rows)),
                   'historical_release_time_verification': 'BLOCKED_OFFICIAL_TIMESTAMPS_UNAVAILABLE'}
    binance = read_snapshot(as_of)
    results.update(binance['series'])
    return {'status': 'BLOCKED' if any(r['status'] == 'BLOCKED' for r in results.values())
            else 'PASS_CURRENT_OBSERVED_ONLY', 'series': results, 'weekly_history': history,
            'binance_snapshot': binance,
            'historical_pit': 'BLOCKED_OFFICIAL_PUBLICATION_TIMESTAMPS_UNAVAILABLE'}


def frozen_audit(directory):
    files = {}
    for name in ('SOXS_v112_frozen_forward_paper_replay.zip', 'soxs_v19_frozen_monitor.py'):
        path = directory / name
        files[name] = {'path': str(path), 'status': 'FOUND_UNVERIFIED' if path.is_file() else 'MISSING'}
        if path.is_file():
            files[name]['sha256'] = sha(path.read_bytes())
    return {'status': 'BLOCKED', 'reason': 'ORIGINAL_FILES_MISSING' if any(
        f['status'] == 'MISSING' for f in files.values()) else 'ORIGINAL_INTERFACE_AND_PARITY_NOT_VERIFIED',
        'files': files, 'model_nav': None, 'model_short_exposure': None, 'new_orders': None,
        'parity_2663_sessions': 'NOT_VERIFIED', 'broker_holdings': 'NOT_CONNECTED'}


def run(now, weekly=False, data=DATA, frozen=ROOT / 'frozen'):
    as_of = int(now.timestamp() * 1000)
    local = now.astimezone(ZoneInfo('Asia/Shanghai'))
    weekly = weekly or local.weekday() == 5
    report = {'status': 'BLOCKED', 'generated_at': local.isoformat(),
              'mode': 'WEEKLY_FULL' if weekly else 'DAILY', 'data_source': str(data),
              'orders_enabled': False, 'original_strategy_changed': False, 'strategy_rebuilt': True,
              'frozen_engine': frozen_audit(frozen)}
    report['selected_strategy'] = RULES['strategy_id']
    report['frozen_engine']['role'] = 'LEGACY_REFERENCE_ONLY_NOT_A_PREREQUISITE'
    store = None
    try:
        require(data.is_dir() and (data / 'normalized').is_dir(), 'LOCAL_DATA_CENTER_MISSING')
        report['source_code_tree'] = verify_sources()
        report['expected_session'] = latest_session(now)
        store = Store(data, read_only=True)
        evidence = Evidence(data)
        for key, fn in (('market', market_audit), ('macro', macro_audit)):
            try:
                report[key] = fn(store, as_of, report['expected_session'], weekly, evidence)
            except Exception as exc:
                report[key] = {'status': 'BLOCKED', 'reason': type(exc).__name__ + ':' + str(exc)}
        report['raw_sha256'] = evidence.files
        acceptance = data / 'reports/acceptance.json'
        report['data_center_acceptance'] = json.loads(acceptance.read_bytes()) if acceptance.exists() else {'status': 'MISSING'}
        manifest = QUANT / 'internal/strategies/soxsfrozen/manifest.go'
        report['strategy_manifest'] = {'path': str(manifest), 'sha256': sha(manifest.read_bytes()),
                                       'role': 'DISPLAY_ONLY_NOT_EXECUTABLE_ENGINE'}
    except Exception as exc:
        report['error'] = type(exc).__name__ + ':' + str(exc)
    finally:
        if store:
            store.close()
    report['strategy'] = {'status': 'PASS_TEMPLATE_REPLAY' if report.get('market', {}).get(
        'reconstructed_strategy', {}).get('status') == 'PASS_TEMPLATE_REPLAY' else 'BLOCKED'}
    report['blocking_reasons'] = [k for k in ('market', 'macro', 'strategy')
                                  if report.get(k, {}).get('status') in (None, 'BLOCKED')]
    report['status'] = 'BLOCKED' if report['blocking_reasons'] else 'PASS_RESEARCH_ONLY'
    return report


def markdown(report):
    market = report.get('market', {})
    lines = ['# SOXS 冻结冠军模板重建版｜本地研究日报', '',
             f"北京时间：{report['generated_at']} ｜ {report['mode']}", '',
             f"**研究日报状态：{report['status']}**。应完成交易日：{report.get('expected_session', '未知')}。", '',
             '使用已授权的模板重建策略与本地只读数据；原研究包不再是运行前提。',
             '模型账户为历史回放代理，不是原版冻结账本或真实券商账户；所有意图仅供研究。', '',
             '| 检查 | 状态 |', '|---|---|']
    for key, title in (('market', 'SOXS / SOXX / QQQ 行情与哈希'), ('macro', '宏观当前可见数据'),
                       ('strategy', '模板重建策略回放')):
        lines.append(f"| {title} | {report.get(key, {}).get('status', 'BLOCKED')} |")
    metrics = market.get('indicators', {}).get('metrics', {})
    if metrics:
        semis = metrics['SOXX']
        lines += ['', f"SOXX 收盘{'低于' if semis['daily_close'] < semis['20day_sma'] else '不低于'}20日均线、"
                  f"{'低于' if semis['daily_close'] < semis['200day_sma'] else '不低于'}200日均线；"
                  '这只是价格位置观察，不据此生成新的风险等级或交易信号。']
        lines += ['', '以下为已验证行情的观察指标，不代表 v1.9 信号或新增策略阈值。', '',
                  '| 标的 | 收盘 | 当日% | 10日% | 20日均线 | 200日均线 | 完整周截至 | 10周均线 | 30周均线 |',
                  '|---|---:|---:|---:|---:|---:|---|---:|---:|']
        for symbol, m in metrics.items():
            lines.append('| ' + ' | '.join(str(x) for x in (symbol, m['daily_close'], m['day_return_pct'],
                m['10day_return_pct'], m['20day_sma'], m['200day_sma'], m['last_complete_week'],
                m['10week_sma'], m['30week_sma'])) + ' |')
    if report['mode'] == 'WEEKLY_FULL':
        lines += ['', '本次完整周复核：']
        for symbol, item in market.get('symbols', {}).items():
            lines.append(f"- {symbol}：{item.get('start')} 至 {item.get('end')}，"
                         f"{item.get('present', 0)}/{item.get('expected', 0)} 个交易日，{item['status']}。")
        history = report.get('macro', {}).get('weekly_history', {})
        lines += [f"- 宏观存档版本：检查 {history.get('rows', 0)} 条，{history.get('status', 'BLOCKED')}。",
                  '- 存档完整性检查不证明历史发布时刻或冻结引擎回放一致性。']
    lines += ['', '| 宏观系列 | 状态 | 观察日 | 值 | 原因 |', '|---|---|---|---:|---|']
    for name, item in report.get('macro', {}).get('series', {}).items():
        labels = {'BN_WTI': 'WTI', 'BN_BRENT': 'Brent', 'BN_GOLD': '黄金', 'BN_UVXY': 'UVXY波动率代理'}
        label = labels.get(name, name) + (' / ' + item['symbol'] if name.startswith('BN_') else '')
        note = ('Binance合约指数价，已完成UTC日线；非FRED现货或LBMA fixing' if name.startswith('BN_')
                else '仅首次实际观测可见，历史发布时间未知')
        if name == 'BN_UVXY':
            note = 'Binance UVXY合约指数价，波动率代理；非VIX现货点位，不沿用VIX阈值'
        lines.append('| ' + ' | '.join(str(x) for x in (label, item['status'], item.get('observation_date', '—'),
                    item.get('value', '—'), item.get('reason', note))) + ' |')
    model = market.get('reconstructed_strategy', {})
    if model:
        latest = model.get('latest', {})
        lines += ['', '## 模板重建策略账户', '',
                  f"身份：{RULES['strategy_id']}，版本 {RULES['version']}；{model['status']}。",
                  f"当前可见拆股历史回放：{model.get('start', '—')} 至 {model.get('end', latest.get('date'))}。",
                  '初始假设权益20,000美元；8个完整周预热后开始；单边费用3.6bp、恢复额外滑点25bp、假设借券费0。',
                  '不含分配款、实际借券费、保证金和召回；回放不是历史PIT或原策略一致性验收。', '',
                  f"- 模拟净值：{latest.get('nav', 0):,.2f} 美元。",
                  f"- 模拟空头股数：{latest.get('short_shares', 0):,.6f}；模拟敞口：{latest.get('short_exposure')}。",
                  f"- 趋势风险状态：{latest.get('risk')}；阶段：{latest.get('stage')}。",
                  f"- 历史最大回撤：{model.get('max_drawdown', 0):.2%}；回放成交记录：{len(model.get('fills', []))} 笔。",
                  f"- 收盘冻结、待下一开盘执行的模拟意图：{json.dumps(model.get('pending'), ensure_ascii=False)}。",
                  '- 自动交易关闭，模板重建结果不替换旧冻结冠军历史记录。']
    lines += ['', '基础补空目标仍为 NAV 的 62.5%，不把它当作实际敞口上限。',
              '', '阻断详情：', '```json', json.dumps({k: report.get(k) for k in ('error', 'blocking_reasons', 'selected_strategy', 'strategy')},
                    ensure_ascii=False, indent=2), '```', '',
              'SIP/拆股复权、XNYS 完整性、原始文件 SHA256、标准化行版本哈希及原始 OHLCV 逐值核对详见同名 JSON。',
              '数据中心总验收：' + report.get('data_center_acceptance', {}).get('status', '未知') + '。',
              '原版2663日NAV/股数一致性不再作为本重建版运行门槛，也不声称已通过；券商账户未连接。', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weekly', action='store_true')
    parser.add_argument('--as-of', help='ISO timestamp with timezone; historical visibility audit only')
    parser.add_argument('--output', type=Path, default=ROOT / 'reports')
    parser.add_argument('--frozen-dir', type=Path, default=ROOT / 'frozen')
    args = parser.parse_args()
    now = dt.datetime.fromisoformat(args.as_of) if args.as_of else dt.datetime.now(UTC)
    require(now.tzinfo is not None and now <= dt.datetime.now(UTC), 'INVALID_OR_FUTURE_AS_OF')
    output = args.output.resolve()
    require(not output.is_relative_to(DATA.resolve()) and not output.is_relative_to(ROOT / 'sources'),
            'OUTPUT_MUST_NOT_WRITE_SOURCE_DATA')
    report = run(now, args.weekly, frozen=args.frozen_dir)
    stamp = now.astimezone(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d_%H%M%S_%f')
    name = 'soxs_' + stamp + ('_weekly' if report['mode'] == 'WEEKLY_FULL' else '_daily')
    atomic_write(output / (name + '.json'), json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False).encode())
    atomic_write(output / (name + '.md'), markdown(report).encode())
    atomic_write(output / 'latest.json', canonical({'status': report['status'], 'report': name + '.json'}))
    print(json.dumps({'status': report['status'], 'expected_session': report.get('expected_session'),
                      'market': report.get('market', {}).get('status'), 'macro': report.get('macro', {}).get('status'),
                      'blocking_reasons': report['blocking_reasons'], 'report': str(output / (name + '.md'))}))
    return 2 if report['status'] == 'BLOCKED' else 0


if __name__ == '__main__':
    sys.exit(main())
