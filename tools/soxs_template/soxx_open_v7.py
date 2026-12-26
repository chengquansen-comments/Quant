"""Read the sealed V7 comparator. All rows become observable at the NY close."""
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path, PureWindowsPath
import json


ROOT = Path(__file__).resolve().parents[2] / 'data/local/soxs_template/research'
VERSION = 'soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp'
V7 = 'weather_independent_v7_low_frequency_20261129T053638_761327Z'
EXPORT = 'z1-independent-falsification_20261129T131809_284244Z'
TURN = 'z6-k-hold-r2_20261220'
PIN = {
    EXPORT: 'ff601940c34981c0b86d8acdf4eac83fd05670a0d2631af03afff25c42904fbf',
    TURN: 'ffcdb6b70908a958fb6803c41518be6f14436d163355d7563978594b99e99801',
}
COSTS = ('main', 'stress')


def _read(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f'V7 evidence mismatch: {path.parent.name}/{path.name}')
    return raw


def _archive(root, name, needed):
    """Check the pinned protocol and artifact manifest, retaining only V7 inputs."""
    directory = root / name
    result = json.loads(_read(directory / 'results.json', PIN[name]))
    digest = result['protocol_sha256']
    protocol = json.loads(_read(directory / 'protocol.json', digest))
    hashes = result['artifacts_sha256']
    data = {}
    for file, expected in hashes.items():
        raw = _read(directory / file, expected)
        if file in needed:
            data[file] = json.loads(raw)
    evidence = dict(results_sha256=PIN[name], protocol_sha256=digest,
                    checked_artifacts=len(hashes), used={k: hashes[k] for k in needed})
    return protocol, data, evidence


def _daily(source, trades, start, contract, through):
    book = source['book']
    if book['status'] != 'ok' or book['failure']:
        raise ValueError('V7 baseline did not complete')
    rows = {}
    previous_day, previous_nav = '', 1.
    for i, row in enumerate(book['ledger']):
        day, nav = row['date'], row['nav']
        if day <= previous_day or not isfinite(nav) or nav <= 0 or nav != trades['nav'][i]:
            raise ValueError(f'Invalid V7 ordering or NAV: {day}')
        mark = source['market'][day]
        if mark['date'] != day or (previous_day and row['target'] != rows[previous_day]['target']):
            raise ValueError(f'V7 decision clock mismatch: {day}')
        signed = mark['close_signed_notional']
        soxs, soxl, spy = (signed[k] * row['units'] / nav for k in ('SOXS', 'SOXL', 'SPY'))
        gross = row['gross_close']
        turnover = trades['turn'][i]
        if (soxs > 0 or soxl < 0 or spy < 0 or not isfinite(turnover) or turnover < 0
                or not isclose(gross, abs(soxs) + soxl + spy, abs_tol=1e-12, rel_tol=1e-12)
                or not isclose(gross, trades['gross'][i], abs_tol=1e-12, rel_tol=1e-12)):
            raise ValueError(f'V7 holdings mismatch: {day}')
        # Same-close intent is directly archived. Never read tomorrow's fills to set it.
        rows[day] = dict(nav=nav, ret=nav / previous_nav - 1, gross=gross,
                         exposure=3 * (soxl - soxs), soxl=soxl, soxs=soxs, spy=spy,
                         target=source['targets'][day], opening_request=row['target'],
                         cap_binding=row['cap_binding'], turnover=turnover,
                         overlay_fee=row['overlay_fee'] / previous_nav,
                         borrow_cost=row['borrow_cost'] / previous_nav,
                         scope='etf_proxy' if day < contract else 'native')
        previous_day, previous_nav = day, nav
    if next(iter(rows), None) != start or previous_day != through or contract not in rows:
        raise ValueError('V7 calendar boundary mismatch')
    return rows


def load_v7(root=ROOT):
    """Return (books[cost][ISO date], evidence). No live state, replay or network."""
    evidence = {}
    z1, export, evidence[EXPORT] = _archive(root, EXPORT, ('frozen_v7.json', 'v7_input_export.json'))
    _, turns, evidence[TURN] = _archive(root, TURN, [f'{c}_V7.json' for c in COSTS])
    record = export['frozen_v7.json']
    hashes = {PureWindowsPath(f).name: h for f, h in record['evidence'].items()}
    original = {}
    for name, digest in hashes.items():
        raw = _read(root / V7 / name, digest)
        if name in ('ledger.json', 'protocol.json', 'results.json'):
            original[name] = json.loads(raw)
    protocol = original['protocol.json']
    if (original['results.json']['protocol_sha256'] != hashes['protocol.json']
            or z1['parameters']['semiconductor']['id'] != VERSION
            or protocol['strategy_id'] != VERSION or record['id'] != VERSION
            or protocol['parameters'] != record['parameters'] or protocol['initial_equity'] != 1):
        raise ValueError('V7 registration mismatch')
    source = export['v7_input_export.json']
    if source['main']['book'] != original['ledger.json']:
        raise ValueError('V7 primary ledger differs from the registered book')
    start, end = record['from_date'], record['through_date']
    contract = protocol['data_visibility']['contract_from']
    books = {c: _daily(source[c], turns[f'{c}_V7.json'], start, contract, end) for c in COSTS}
    if books['main'].keys() != books['stress'].keys():
        raise ValueError('V7 cost calendars differ')
    evidence[V7] = hashes
    return books, dict(version=VERSION, archives=evidence, start=start, through=end,
                       contract_from=contract, costs={c: protocol['costs'][c] for c in COSTS},
                       clock='纽约常规收盘后可见，target 为次开盘资金请求，opening_request 为当日开盘请求。',
                       exposure='按净值计有符号收盘仓位，半导体穿透为 3×(SOXL−SOXS)，SPY 另列。',
                       turnover='沿用 Z6.66 的 V7 成交名义额与前收净值之比，排除内部调拨。仅取与登记账本逐日相符的前缀。',
                       fees='净值已含成本。overlay_fee 与 borrow_cost 仅列外层交易及融资费除前收净值。',
                       limits='ETF 代理期无完整成交分钟。原 V7 开盘上限依赖同开盘归位状态，合约期也是模拟成交。')
