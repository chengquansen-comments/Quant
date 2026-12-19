"""Refresh the registered V7 through the last completed session and seal a review plan."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal, ROUND_DOWN
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import FunctionType
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC
from . import weather_independent_v7 as v7
from . import weather_independent_v7_low_frequency as low_frequency
from . import weather_mix_inputs as mix
from . import weather_recent_inputs as recent
from .backtest_catalog import catalog_lock, read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import market_clock


v6 = v7.v6
REPORTS = v7.ROOT/'reports'
ASSETS = v6.BASE.ASSETS
BINANCE = 'https://fapi.binance.com/fapi/v1/'
EQUITY_ANCHOR_DATE = '2026-11-25'
EQUITY_ANCHOR_USDT = Decimal('80000')
QUANTITY_STEP = Decimal('.01')
TRANSITION_DAY = '2026-11-27'
TRANSITION_SESSION = '2026-11-30'


def public(kind, **params):
    for attempt in range(3):
        try:
            with urlopen(BINANCE+kind+'?'+urlencode(params), timeout=16) as response:
                payload = json.load(response)
            if not isinstance(payload, list):
                raise ValueError('币安公开行情响应格式异常')
            return payload
        except (OSError, ValueError):
            if attempt == 2:
                raise


def native_data(day, previous_close, opening, closing):
    def tape(symbol, kind, start, interval, step):
        rows = []
        for left in range(start, closing, 1000*step):
            right = min(closing, left+1000*step)
            batch = public(kind, symbol=symbol, interval=interval, startTime=left, endTime=right-1, limit=1000)
            if [r[0] for r in batch] != list(range(left, right, step)):
                raise ValueError(f'{symbol} {kind} 行情缺口')
            rows.extend(batch)
        return rows

    def minute(row):
        return dict(time=row[0], open=float(row[1]), high=float(row[2]), low=float(row[3]),
                    close=float(row[4]), trades=int(row[8]))

    def collect(asset):
        symbol = asset+'USDT'
        trades = tape(symbol, 'klines', previous_close, '1m', 60_000)
        marks = tape(symbol, 'markPriceKlines', opening, '1m', 60_000)
        rates = public('fundingRate', symbol=symbol, startTime=previous_close, endTime=closing-1, limit=1000)
        five = tape(symbol, 'markPriceKlines', previous_close, '5m', 300_000)
        return asset, (dict(klines=list(map(minute, trades)), markPriceKlines=list(map(minute, marks)),
                            fundingRate=rates), five)

    with ThreadPoolExecutor(max_workers=3) as pool:
        data = dict(pool.map(collect, ASSETS))
    return (dict(as_of=day, previous_close=previous_close, start=opening, end=closing,
                 assets={a: rows[0] for a, rows in data.items()}),
            dict(start=previous_close, end=closing, assets={a: rows[1] for a, rows in data.items()}))


def session_inputs(day, previous_close, opening, closing):
    folder = REPORTS/f'v7_{day.replace("-", "")}_close_inputs'
    folder.mkdir(parents=True, exist_ok=True)
    bars_end = datetime.fromtimestamp(closing/1000, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

    def completed_query(params):
        if params.get('feed') == 'sip' and params.get('timeframe') == '1Day':
            return urlencode({**params, 'end': bars_end})
        return urlencode(params)

    with catalog_lock(folder):
        for module, name in ((recent, 'recent_bounded'), (mix, 'mix_bounded')):
            destination = folder/name
            manifests = list(destination.glob('*/manifest.json'))
            if not manifests:
                with TemporaryDirectory(prefix='gather_', dir=folder) as stage:
                    fn = FunctionType(module.collect.__code__,
                                      {**module.collect.__globals__, 'OUT': Path(stage), 'END': day,
                                       'urlencode': completed_query})
                    fn()
                    staged, = Path(stage).glob('*/manifest.json')
                    verify_manifest(staged, day)
                    destination.mkdir(exist_ok=True)
                    staged.parent.rename(destination/staged.parent.name)
                manifests = list(destination.glob('*/manifest.json'))
            if len(manifests) != 1:
                raise ValueError(f'{day} {name} 无法唯一确认行情清单')
            verify_manifest(manifests[0], day)
        trade_path = folder/'binance_completed_session.json'
        mark_path = folder/'fresh_5m_extension.json'
        if not trade_path.is_file() or not mark_path.is_file():
            native, marks = native_data(day, previous_close, opening, closing)
            save(folder, trade_path.name, native)
            save(folder, mark_path.name, marks)
        data, marks = read_json(trade_path), read_json(mark_path)
        if ((data['as_of'], data['previous_close'], data['start'], data['end']) !=
                (day, previous_close, opening, closing) or (marks['start'], marks['end']) != (previous_close, closing)):
            raise ValueError(f'{day} 合约行情窗口不一致')
    return folder, marks


def verify_manifest(path, day):
    manifest = read_json(path)
    reports = manifest.get('responses', manifest.get('records', ()))
    if manifest['end'] != day or not reports or any(r['status'] != 200 for r in reports):
        raise ValueError(f'{day} 行情采集不完整')
    verify_hashes({str(path.parent/r['path']): r['sha256'] for r in reports})


def extend_bundle(day, extras, mark_tape):
    source = inspect.getsource(v6.load_bundle)
    changes = (
        ('for previous, day, directory in BASE.gap_study.RECENT_INPUTS:',
         'for previous, day, directory in (*BASE.gap_study.RECENT_INPUTS, *extras):'),
        ("if bundle['end'] != protocol['data_visibility']['as_of']:", "if bundle['end'] != signal_day:"),
        ("recent = read_json(root/'v5_indicator_20261125_inputs/fresh_5m_marks.json')", "recent = mark_tape"),
        ("groups['validation']+groups['latest_three']+examples",
         "groups['validation']+groups['latest_three']+[r for r in rows if r['day'] > protocol['data_visibility']['as_of']]+examples"),
    )
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError('V6 母版源码与封存的定时报送入口不一致')
        source = source.replace(old, new)
    namespace = {**vars(v6), 'extras': extras, 'signal_day': day, 'mark_tape': mark_tape}
    exec(compile(source, '<V7 review refresh>', 'exec'), namespace)
    return namespace['load_bundle']()


def active_engine():
    return low_frequency if low_frequency.ACTIVE.is_file() else v7


def review_prefix(model):
    return 'v7_low_frequency' if model is low_frequency else 'v7'


def plan_path_for(model, following):
    return REPORTS/f'{review_prefix(model)}_plan_{following.replace("-", "")}.json'


def validate_plan(path, engine, day, following, record_path):
    plan = read_json(path)
    model = plan['model']
    if (model['strategy_id'],model['as_of'],model['next_session'],model['parameters'],
            plan['history_verified'],plan['orders_enabled']) != (engine.VERSION,day,following,engine.PARAMETERS,True,False):
        raise ValueError('现有 V7 计划身份或行情日期不一致')
    if plan['evidence'].get(str(record_path)) != sha(record_path):
        raise ValueError('现有 V7 计划的版本证据不一致')
    verify_hashes(plan['evidence'])
    return plan


def refresh_plan(now, engine=None):
    day, following, opening = market_clock(now)
    engine = engine or active_engine()
    path = plan_path_for(engine,following)
    record, frozen_state, record_path = load_active(engine.ACTIVE,version=engine.VERSION)
    if path.is_file():
        validate_plan(path,engine,day,following,record_path)
        return path
    if day <= record['through_date']:
        raise ValueError('请用登记版本查阅封存期内的 V7 计划')
    original = REPORTS/'v5_indicator_20261125_inputs/fresh_5m_marks.json'
    tape = read_json(original)
    evidence = {str(p): sha(p) for p in (record_path, original)}
    dates = list(v6.V5.limit.continuous.source.schedule(frozen_state['as_of'], day).items())
    extras = []
    for (previous, (_, previous_close)), (session, (first, last)) in zip(dates, dates[1:]):
        folder, new_marks = session_inputs(session, previous_close, first, last)
        extras.append((previous, session, folder.name))
        for asset in ASSETS:
            tape['assets'][asset].extend(new_marks['assets'][asset])
        evidence.update({str(p): sha(p) for p in folder.rglob('*.json') if p.is_file()})
    bundle = extend_bundle(day, extras, tape)
    replayed, _, overlay = engine.replay(bundle,engine.scenario_inputs(bundle,'main'))
    book, _, _, orders, *_ = replayed
    old = read_json(Path(record['ledger']))['ledger']
    if book['status'] != 'ok' or book['ledger'][:len(old)] != old:
        raise ValueError('V7 复算账本未通过封存前缀验收')
    model = engine.snapshot(bundle,replayed,overlay)
    if (model['as_of'], model['next_session']) != (day, following):
        raise ValueError('V7 计划会话不一致')
    _, _, marks = bundle['v5_limits']
    save(REPORTS, path.name, dict(model=model, latest_orders=[o for o in orders if o['date']==day],
          latest_day_return=book['ledger'][-1]['nav']/book['ledger'][-2]['nav']-1.,
          model_close_nav=book['ledger'][-1]['nav'],
          prices={a: dict(mark_close=marks[a][day]['close'],
                          trade_close=model['first_quotes_by_asset'][a]['buy']['reference']) for a in ASSETS},
          next_open_beijing=opening.astimezone(ZoneInfo('Asia/Shanghai')).isoformat(),
          history_verified=True, orders_enabled=False, evidence=evidence))
    return path


def capital_growth(plan, anchor_nav):
    if 'model_close_nav' in plan:
        return Decimal(str(plan['model_close_nav']))/anchor_nav
    day = plan['model']['as_of']
    calendar = v6.V5.limit.continuous.source.schedule(EQUITY_ANCHOR_DATE, day)
    if list(calendar) != [EQUITY_ANCHOR_DATE, day]:
        raise ValueError('多交易日调仓计划必须提供复算后的收盘净值')
    return Decimal(1)+Decimal(str(plan['latest_day_return']))


def review_orders(model, equity):
    totals = {}
    for sleeve in model['sleeves']:
        order = sleeve['next_open'].get('limit_order')
        if order:
            side = 'BUY' if order['signed_quantity'] > 0 else 'SELL'
            key = (order['asset'], side, order['first'], order['second'], order['reference'])
            quantity = equity*Decimal(str(order['notional_weight']))/Decimal(str(order['reference']))
            totals[key] = totals.get(key, Decimal(0))+quantity
    orders = []
    for (asset, side, first, second, reference), total in totals.items():
        quantity = total.quantize(QUANTITY_STEP, rounding=ROUND_DOWN)
        if quantity > 0:
            orders.append(dict(asset=asset, side=side, quantity=str(quantity), first=first,
                               second=second, reference=reference, time_in_force='GTX'))
    return orders


def refresh_compound_review(now):
    engine = active_engine()
    plan_path = refresh_plan(now,engine)
    plan = read_json(plan_path)
    record, _, record_path = load_active(engine.ACTIVE,version=engine.VERSION)
    anchor, = [r for r in read_json(Path(record['ledger']))['ledger'] if r['date']==EQUITY_ANCHOR_DATE]
    evidence = {str(p):sha(p) for p in (plan_path,record_path,Path(record['ledger']))}
    transition = None
    if engine is low_frequency:
        parent, _, parent_path = load_active(v7.ACTIVE,version=v7.VERSION)
        old_path = plan_path_for(v7,TRANSITION_SESSION)
        new_path = plan_path_for(engine,TRANSITION_SESSION)
        old = validate_plan(old_path,v7,TRANSITION_DAY,TRANSITION_SESSION,parent_path)
        new = validate_plan(new_path,engine,TRANSITION_DAY,TRANSITION_SESSION,record_path)
        parent_ledger = Path(parent['ledger'])
        start, = [r for r in read_json(parent_ledger)['ledger'] if r['date']==EQUITY_ANCHOR_DATE]
        previous_growth = capital_growth(old,Decimal(str(start['nav'])))
        transition_nav = Decimal(str(new['model_close_nav']))
        growth = previous_growth * (Decimal(str(plan['model_close_nav'])) / transition_nav)
        transition = dict(as_of=TRANSITION_DAY,equity_usdt=str(EQUITY_ANCHOR_USDT*previous_growth),
                          model_close_nav=str(transition_nav))
        evidence.update({str(p):sha(p) for p in (old_path,new_path,parent_path,parent_ledger)})
    else:
        growth = capital_growth(plan,Decimal(str(anchor['nav'])))
    if not growth.is_finite() or growth <= 0:
        raise ValueError('V7 复利净值必须是正数')
    equity = EQUITY_ANCHOR_USDT*growth
    model = plan['model']
    joint = model['next_joint_allocation']
    joint_orders = []
    for order in joint.get('orders', ()):
        qty = equity*Decimal(str(order['notional_weight']))/Decimal(str(order['limit']))
        joint_orders.append(dict(asset=order['asset'], side=order['type'].upper(), limit=order['limit'],
                                 quantity=str(qty.quantize(QUANTITY_STEP, rounding=ROUND_DOWN))))
    filename = f'{review_prefix(engine)}_compound_review_{model["next_session"].replace("-", "")}.json'
    save(REPORTS, filename, dict(strategy_id=engine.VERSION, as_of=model['as_of'], next_session=model['next_session'],
          next_open_beijing=plan['next_open_beijing'], anchor_date=EQUITY_ANCHOR_DATE,
          anchor_equity_usdt=str(EQUITY_ANCHOR_USDT), equity_usdt=str(equity), cumulative_return=str(growth-1),
          orders=review_orders(model, equity), joint=dict(triggered=joint['triggered'], orders=joint_orders,
                                                        condition=joint.get('condition')),
          transition=transition, orders_enabled=False, evidence=evidence))
    return REPORTS/filename


if __name__ == '__main__':
    print('V7_COMPOUND_REVIEW', refresh_compound_review(datetime.now(UTC)), flush=True)
