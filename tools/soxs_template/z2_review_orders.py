"""Activate and calculate Z2's read-only 08:00 order recommendations."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR
from hashlib import sha256
import json
from math import fsum, log, sqrt
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen

from tools.data_center.storage import atomic_write, canonical, xnys_calendar

from .backtest_catalog import catalog_lock, read_json

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / 'data/local/soxs_template'
REGISTRY = ROOT / 'research_champions'
ACTIVE = REGISTRY / 'active_z2_review_execution.json'
EVIDENCE = ROOT / 'research/z2-short-vol-offset_20261211'
MODEL = 'z2@1.3.0'
MODEL_SHA = '54e2731af2a8c5e406025e95af1f45c19db93ce558d067694017b1411b774ac7'
POLICY = 'z2-short-vol-3d-range-amp@0.1.0'
SOURCE_SHA = '1218c1952043b41b15aa4a1e66577622d1ca05e1594e3c76c317f4989f23c93e'
SYMBOLS = {'crypto': ('BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'HYPEUSDT'),
           'V7': ('SOXSUSDT', 'SOXLUSDT', 'SPYUSDT')}
OFFSETS = {'crypto': (.18, .001, .006), 'V7': (.30, .0025, .01)}
BEIJING = timezone(timedelta(hours=8))
UTC = timezone.utc
MINUTE, HOUR, DAY = 60_000, 3_600_000, 86_400_000


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_model():
    pointer = read_json(REGISTRY / 'active_z2.json')
    if (pointer['id'], pointer['version'], pointer['record'], pointer['sha256']) != (
            'z2', '1.3.0', 'Z2-v1.3.0.json', MODEL_SHA) or digest(REGISTRY / pointer['record']) != MODEL_SHA:
        raise ValueError('活动 Z2 与本报价规则绑定的仓位版本不一致')


def registration():
    return dict(id=POLICY, model=MODEL, model_sha256=MODEL_SHA, selected_on='2026-12-11',
        status='ACTIVE_RESEARCH_REVIEW', read_only=True, orders_enabled=False,
        entry_point='tools.soxs_template.z2_review_orders', submission_local='08:00 Asia/Shanghai',
        offset=dict(sessions=3, estimator='parkinson_range', by_sleeve={
            sleeve: dict(multiplier=m, minimum=lo, maximum=hi) for sleeve, (m, lo, hi) in OFFSETS.items()}),
        validity={'crypto': 'NEXT_BEIJING_08', 'V7': 'NEXT_XNYS_REGULAR_CLOSE'},
        open_reprice=False, crypto_weekend_roll=False, remainder='RECONCILE_ON_NEXT_AUTHORIZED_DAILY_TARGET',
        evidence=dict(path=(EVIDENCE / 'results.json').relative_to(REPO).as_posix(), sha256=SOURCE_SHA))


def activate():
    with catalog_lock(REGISTRY):
        verify_model()
        if digest(EVIDENCE / 'results.json') != SOURCE_SHA:
            raise ValueError('冻结回测结果摘要不一致')
        result = read_json(EVIDENCE / 'results.json')
        protocol = read_json(EVIDENCE / 'protocol.json')
        if digest(EVIDENCE / 'protocol.json') != result['protocol_sha256'] or protocol['variants'][POLICY] != {
                'estimator': '3d-range', 'scale': 1.5} or protocol['formal_reference'] != MODEL:
            raise ValueError('报价版本与冻结回测协议不一致')
        for sleeve, (multiplier, lower, upper) in OFFSETS.items():
            source, low, high = protocol['parameters']['volatility'][sleeve]
            if abs(multiplier - source * 1.5) > 1e-12 or (lower, upper) != (low, high):
                raise ValueError(f'{sleeve} 报价参数与冻结回测协议不一致')
        body = canonical(registration())
        if ACTIVE.exists() and ACTIVE.read_bytes() != body:
            raise ValueError('现有 Z2 活动报价登记已变化')
        if not ACTIVE.exists():
            atomic_write(ACTIVE, body)


def stamp(value):
    return int(value.timestamp() * 1000)


def local(stamp_ms):
    return datetime.fromtimestamp(stamp_ms / 1000, BEIJING).isoformat(timespec='minutes')


def periods(sleeve, day):
    if sleeve == 'crypto':
        close = stamp(datetime.combine(day, time(20), UTC))
        windows = [(close - n * DAY, close - (n - 1) * DAY) for n in (3, 2, 1)]
        return windows, close + 4 * HOUR, close + 28 * HOUR
    calendar = xnys_calendar()
    sessions = calendar.sessions_in_range(str(day - timedelta(days=14)), str(day + timedelta(days=14)))
    index = [session.date() for session in sessions].index(day)
    windows = [(stamp(calendar.session_open(s)), stamp(calendar.session_close(s))) for s in sessions[index-2:index+1]]
    close = windows[-1][1]
    return windows, (close // DAY + 1) * DAY, stamp(calendar.session_close(sessions[index + 1]))


def market(path, **parameters):
    url = 'https://fapi.binance.com/fapi/v1/' + path + '?' + urlencode(parameters)
    for attempt in range(3):
        try:
            with urlopen(url, timeout=12) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            sleep(attempt + 1)


def candles(endpoint, symbol, interval, start, end):
    minutes = HOUR if interval == '1h' else MINUTE
    rows = market(endpoint, symbol=symbol, interval=interval, startTime=start, endTime=end - 1,
                  limit=(end - start) // minutes)
    if [r[0] for r in rows] != list(range(start, end, minutes)) or any(r[6] != r[0] + minutes - 1 for r in rows):
        raise ValueError('行情窗口缺少完整蜡烛线')
    return rows


def daily_ranges(symbol, sleeve, windows):
    if sleeve == 'crypto':
        rows = candles('klines', symbol, '1h', windows[0][0], windows[-1][1])
        sessions = [rows[i:i+24] for i in (0, 24, 48)]
    else:
        sessions = [candles('klines', symbol, '1m', start, end) for start, end in windows]
    return [(max(float(r[2]) for r in rows), min(float(r[3]) for r in rows)) for rows in sessions]


def price_for(side, anchor, tick, sleeve, ranges):
    if len(ranges) != 3 or any(not 0 < low <= high for high, low in ranges):
        raise ValueError('需要三个有效的已完成交易区间')
    volatility = sqrt(fsum(log(high / low) ** 2 for high, low in ranges) / (12 * log(2)))
    multiplier, lower, upper = OFFSETS[sleeve]
    depth = max(lower, min(upper, volatility * multiplier))
    buy = side == 'BUY'
    factor = Decimal(1) + Decimal(str(-depth if buy else depth))
    price = (anchor * factor / tick).to_integral_value(rounding=ROUND_FLOOR if buy else ROUND_CEILING) * tick
    return price, depth, volatility


def advise(order, as_of, specs):
    symbol = order['symbol']
    side = order['side']
    amount = Decimal(str(order['quantity']))
    if side not in ('BUY', 'SELL') or not amount.is_finite() or amount <= 0:
        raise ValueError('委托草案须包含有效的方向及正净差额数量')
    sleeve = next((key for key, symbols in SYMBOLS.items() if symbol in symbols), None)
    if sleeve is None:
        raise ValueError(f'未知 Z2 标的 {symbol}')
    answer = dict(order, sleeve=sleeve, time_in_force='GTX')
    windows, opening, expiry = periods(sleeve, date.fromisoformat(order['signal_date']))
    close = windows[-1][1]
    answer.update(signal_close=local(close), first_quote=local(opening), expires=local(expiry))
    if not close <= as_of < expiry:
        return answer | {'status': '日线尚未完成' if as_of < close else '有效期已过，等待下一有效日线'}
    try:
        filters = specs[symbol]
        tick = Decimal(filters['PRICE_FILTER']['tickSize'])
        lot = filters['LOT_SIZE']
        step = Decimal(lot['stepSize'])
        quantity = (amount / step).to_integral_value(rounding=ROUND_FLOOR) * step
        anchor = Decimal(candles('markPriceKlines', symbol, '1m', close - MINUTE, close)[0][4])
        if not anchor.is_finite() or anchor <= 0:
            raise ValueError('缺少有效收盘标记价')
        ranges = daily_ranges(symbol, sleeve, windows)
        limit, depth, vol = price_for(side, anchor, tick, sleeve, ranges)
    except (OSError, ValueError, KeyError, InvalidOperation) as exc:
        return answer | dict(status='行情或合约规格待核对', reason=str(exc))
    below_notional = not order.get('reduce_only', False) and limit * quantity < Decimal(filters.get('MIN_NOTIONAL', {}).get('notional', '0'))
    status = '08:00 建议限价' if as_of <= opening else '08:00 首挂时点已过，限价仅供核对'
    if quantity < Decimal(lot['minQty']) or below_notional:
        status = '数量或名义低于委托下限'
    return answer | dict(status=status, quantity=format(quantity, 'f'), anchor=format(anchor, 'f'),
        planned_limit=format(limit, 'f'), planned_offset=depth, three_session_volatility=vol,
        observation_intervals=[[local(start), local(end)] for start, end in windows],
        remainder='到期撤销未成交余量，下一有效日线按实仓和在途重算净差额')


def recommendations(request):
    verify_model()
    if read_json(ACTIVE) != registration():
        raise ValueError('活动报价登记与复算入口不一致')
    now = datetime.fromisoformat(request['as_of']) if 'as_of' in request else datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError('检阅时点必须带时区')
    orders = request['orders']
    if len({order['symbol'] for order in orders}) != len(orders):
        raise ValueError('每个标的仅接收一笔已经核对的净差额')
    result = dict(policy=POLICY, as_of=local(stamp(now)), orders=[])
    if not orders:
        return result
    market_rows = market('exchangeInfo')['symbols']
    specs = {row['symbol']: {f['filterType']: f for f in row['filters']} for row in market_rows if row['status'] == 'TRADING'}
    with ThreadPoolExecutor(max_workers=4) as pool:
        result['orders'] = list(pool.map(lambda order: advise(order, stamp(now), specs), orders))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--activate', action='store_true')
    action.add_argument('--orders-json', type=Path)
    args = parser.parse_args()
    if args.activate:
        activate()
        print(ACTIVE)
    else:
        print(json.dumps(recommendations(read_json(args.orders_json)), ensure_ascii=False, indent=2))
