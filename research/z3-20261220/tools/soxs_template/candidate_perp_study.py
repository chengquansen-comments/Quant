"""Fixed candidate study: verified ETF proxy plus separate native-minute diagnostic."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical, expected_sessions, xnys_calendar
from .candidate_perp import DAY, MODELS, measure, replay
from .candidate_perp_inputs import ROOT, START_MS, END_MS, FUNDING, load
from .decade_inputs import load_inputs
from .decade_study import audit_inputs

START, END = '2016-01-04', '2026-08-06'
ETF_INPUT = ROOT / 'decade_inputs/20261029T022049_846745Z/manifest.json'
PRIORITY = dict(mark=0, proxy_funding=1, funding=1, execution=2, adverse=3, signal=4, eod=5)


def stamp(day):
    return int(dt.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp() * 1000)


def schedule(start, end):
    cal = xnys_calendar()
    return {d: (int(cal.session_open(d).timestamp() * 1000), int(cal.session_close(d).timestamp() * 1000))
            for d in expected_sessions('us_equity', start, end)}


def week_number(day):
    date = dt.date.fromisoformat(day)
    monday = date - dt.timedelta(days=date.weekday())
    return monday.toordinal() // 7


def ordered(events):
    return sorted(events, key=lambda x: (x['time'], PRIORITY[x['kind']]))


def proxy_events(bars, ends):
    times = schedule(START, END)
    byday = {b['date']: b for b in bars if START <= b['date'] <= END}
    if set(byday) != set(times):
        raise ValueError('PROXY_MISSING_SESSION')
    events = []
    for day, b in byday.items():
        opening, closing = times[day]
        events.extend([dict(time=opening, kind='mark', price=b['open']),
            dict(time=opening, kind='execution', price=b['open']),
            dict(time=closing-2, kind='adverse', price=b['high']),
            dict(time=closing-1, kind='mark', price=b['close'])])
        if day in ends:
            events.append(dict(time=closing-1, kind='signal', week=week_number(day)))
    for t in range(stamp(START), stamp(END)+1, DAY):
        if t > stamp(START):
            events.append(dict(time=t, kind='proxy_funding'))
        events.append(dict(time=t+DAY-1, kind='eod'))
    return ordered(events)


def native_events(prices, funding, ends):
    trade, marks = prices['klines'], prices['markPriceKlines']
    wanted = set(range(START_MS, END_MS+1, 60000))
    if set(trade) != wanted or set(marks) != wanted:
        raise ValueError('NATIVE_MINUTE_COVERAGE')
    for rows in prices.values():
        for b in rows.values():
            if any(not math.isfinite(b[k]) for k in ('open', 'high', 'low', 'close')) or not 0 < b['low'] <= min(b['open'], b['close']) <= max(b['open'], b['close']) <= b['high']:
                raise ValueError('INVALID_NATIVE_OHLC')
    events = []
    for t, b in marks.items():
        events.extend([dict(time=t, kind='mark', price=b['open']),
            dict(time=t+59998, kind='adverse', price=b['high']),
            dict(time=t+59999, kind='mark', price=b['close'])])
    for day, (opening, closing) in schedule('2026-07-16', END).items():
        if opening >= START_MS:
            events.append(dict(time=opening, kind='execution', price=trade[opening]['open']))
        if day in ends:
            events.append(dict(time=closing-1, kind='signal', week=week_number(day)))
    for f in funding:
        t = f['funding_time']
        p = float(f['settlement_mark']) if f['settlement_mark'] else marks[t//60000*60000]['open']
        events.append(dict(time=t, kind='funding', price=p, rate=float(f['rate'])))
    for t in range(stamp('2026-07-16'), stamp(END)+1, DAY):
        events.append(dict(time=t+DAY-1, kind='eod'))
    times = [f['funding_time'] for f in funding]
    if times != sorted(set(times)) or not times:
        raise ValueError('FUNDING_EVENT_ORDER')
    if (times[0]-START_MS > float(funding[0]['reported_interval_hours'])*3600000+60000
            or END_MS-times[-1] > float(funding[-1]['reported_interval_hours'])*3600000+60000):
        raise ValueError('FUNDING_WINDOW_EDGE_GAP')
    for a, b in zip(funding, funding[1:]):
        if abs(b['funding_time']-a['funding_time']-float(b['reported_interval_hours'])*3600000) > 60000:
            raise ValueError('FUNDING_EVENT_GAP')
    return ordered(events)


def audit_account(account):
    cash, quantity, cursor, maximum = 20000., 0., 0, 0.
    for row in account['ledger']:
        while cursor < len(account['fills']) and account['fills'][cursor]['time'] <= row['time']:
            fill = account['fills'][cursor]
            cash += fill['delta'] * fill['price'] - fill['fee']
            quantity += fill['delta']
            cursor += 1
        expected = cash + row['funding_cashflow'] - quantity * row['mark']
        error = abs(expected - row['equity'])
        maximum = max(maximum, error)
        if error > max(1e-6, 256 * math.ulp(abs(cash)), 256 * math.ulp(abs(quantity*row['mark']))):
            raise ValueError('INDEPENDENT_CASH_EQUIVALENT_AUDIT')
        if not math.isclose(quantity, row['quantity'], rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError('INDEPENDENT_QUANTITY_AUDIT')
    return dict(rows=len(account['ledger']), maximum_equity_error=maximum)


def run(native_manifest):
    folder = ROOT / 'research' / ('candidate_perp_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    source_files = [Path(__file__).with_name(n+'.py') for n in
                    ('candidate_perp', 'candidate_perp_inputs', 'candidate_perp_study', 'test_candidate_perp',
                     'perp_funding', 'perp_funding_archives', 'decade_inputs', 'decade_study')]
    sources = {}
    for path in source_files:
        body = path.read_bytes()
        sources[str(path)] = hashlib.sha256(body).hexdigest()
        atomic_write(folder / 'source_snapshot' / path.name, body)
    _, inputs = load_inputs(ETF_INPUT)
    _, bars, ends, _, _, audit = audit_inputs(inputs)
    events = proxy_events(bars, ends)
    atomic_write(folder / 'proxy_input_audit.json', canonical(audit))
    results = []
    account_checks = {}
    prefix_checks = 0

    def save_case(scope, event_rows, model, cost, slip, first):
        nonlocal prefix_checks
        account = replay(event_rows, model, annual_funding_cost=cost, slippage=slip)
        ident = f'{scope}_{model}_fund{cost:g}_slip{slip:g}'
        account_checks[ident] = audit_account(account)
        atomic_write(folder / 'accounts' / (ident+'.json'), canonical(account))
        metric = measure(account, first, stamp(END)+DAY)
        row = dict(case=ident, scope=scope, model=model, annual_funding_cost=cost,
                   slippage=slip, **metric)
        results.append(row)
        cutoff = stamp('2020-01-01') if scope == 'LONG_PROXY' else stamp('2026-07-25')
        prefix = replay([e for e in event_rows if e['time'] < cutoff], model,
                        annual_funding_cost=cost, slippage=slip)
        for key in ('ledger', 'fills', 'signals', 'funding_events'):
            if prefix[key] != [r for r in account[key] if r['time'] < cutoff]:
                raise ValueError('CANDIDATE_PREFIX_MISMATCH:'+ident+':'+key)
        prefix_checks += 1
        print(json.dumps(row), flush=True)

    for model in MODELS:
        for cost in (0., .05):
            for slip in (0., .0025):
                save_case('LONG_PROXY', events, model, cost, slip, stamp(START))
    native = dict(status='BLOCKED', strict_status='BLOCKED', reasons=[])
    try:
        manifest, prices, funding = load(native_manifest)
        native_rows = native_events(prices, funding, ends)
    except (OSError, ValueError, KeyError) as exc:
        native['reasons'].append(str(exc))
    else:
        native.update(status='MINUTE_PRICE_DIAGNOSTIC', input_manifest=str(native_manifest),
            minutes=len(prices['klines']), funding_events=len(funding),
            missing_exact_settlement_marks=sum(f['settlement_mark'] is None for f in funding),
            reasons=['Historical quantity filters and corporate-action rules not certified',
                     'Continuous quantity; bar-open execution is a research assumption',
                     'Missing exact funding marks use that minute open; no future minute close is used',
                     'No liquidation or portfolio margin simulation; only nonpositive-equity stopping'],
            input_manifest_hash=manifest['sha256'])
        for model in MODELS:
            for slip in (0., .0025):
                save_case('NATIVE_MINUTE_DIAGNOSTIC', native_rows, model, 0., slip, stamp('2026-07-16'))
    report = dict(protocol='soxs-candidate-perp-20261105-v1', start=START, end=END,
        initial_equity=20000, fee_rate=.00036, models=list(MODELS), results=results,
        native=native, prefix_checks=prefix_checks, source_hashes=sources,
        independent_account_checks=account_checks,
        etf_manifest=str(ETF_INPUT), etf_manifest_sha256=hashlib.sha256(ETF_INPUT.read_bytes()).hexdigest(),
        native_funding_source=str(FUNDING), orders_enabled=False,
        long_proxy='Split-adjusted ETF OHLC; continuous quantity; no dividend neutralization; no actual Binance history',
        cost_clock='Proxy: previous UTC-day-end notional times annual assumption /365; native: settlement events',
        sharpe='Calendar daily returns; rf=0; sample standard deviation; sqrt(365)',
        insolvency='Stop at first observed nonpositive equity or high proving a crossing; no later rebound',
        drawdown='mdd uses completed UTC-day-end rows only; failure_drawdown separately includes the terminal failure observation',
        unavailable_models={'C1':'Original risk execution parameters missing', 'C2':'Depends on original C1',
                            'C3':'Volatility threshold/window and full precedence missing', 'C4':'Full rules missing'})
    for path, digest in sources.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError('SOURCE_CHANGED_DURING_REPLAY')
    atomic_write(folder / 'report.json', canonical(report))
    flat = [{k:v for k,v in r.items() if k != 'failure'} for r in results]
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(flat[0]))
    writer.writeheader(); writer.writerows(flat)
    atomic_write(folder / 'comparison.csv', stream.getvalue().encode('utf-8-sig'))
    lines = ['# SOXS合约候选首轮回测', '', '长历史为ETF价格代理；上市后为真实分钟行情诊断。严格合约复现仍BLOCKED。',
        '不模拟强平，不中性化ETF分配款；不计借券费。16条代理路径与8条分钟诊断分别比较。', '',
        '|口径|策略|年化资金费支出假设|滑点|状态|CAGR|MDD|Calmar|Sharpe|最大日末敞口|期末/停止权益|',
        '|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|']
    def fmt(x, pct=False):
        return '—' if x is None else f'{x*100:.2f}%' if pct else f'{x:.3f}'
    for r in results:
        lines.append('|'+ '|'.join([r['scope'],r['model'],fmt(r['annual_funding_cost'],True) if r['scope']=='LONG_PROXY' else '实际事件',
            fmt(r['slippage'],True),r['status'],fmt(r['cagr'],True),fmt(r['mdd'],True),fmt(r['calmar']),
            fmt(r['sharpe']),fmt(r['max_daily_exposure']),f"{r['final_equity']:,.2f}"])+'|')
    lines += ['', '真实行情诊断只有22个日历日；年化指标是数学换算，不代表长期收益预期。',
              'MDD仅计算完整日末；失败日的归零或跳空负权益另存failure_drawdown，不混成日末回撤。',
              '最大事件敞口见report.json；日高证明触及零权益的路径，其触及前敞口无界，不能用有限日末值代表最大风险。',
              f'前缀一致性检查：{prefix_checks}条；C1至C4未复现。', '', '合约精确复现限制：',
              *['- '+r for r in native['reasons']]]
    atomic_write(folder / 'report.md', '\n'.join(lines).encode())
    print('CANDIDATE_REPORT '+str(folder / 'report.json'), flush=True)
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--native-manifest', type=Path, required=True)
    args = parser.parse_args()
    run(args.native_manifest)
