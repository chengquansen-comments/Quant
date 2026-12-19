"""Refresh the frozen V5 limit ledger by one completed session for a dated model plan."""
from pathlib import Path
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict

from tools.data_center.storage import UTC
from . import weather_independent_v5_limits as v5
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .outer_research_study import save, sha


PRIOR = '2026-11-20'
DAY = '2026-11-23'
NEXT = '2026-11-24'
ROOT = v5.ROOT/'reports'
COLLECTED = ROOT/'v5_limits_20261124_inputs'
ASSETS = ('SOXS','SOXL','SPY')
CN = ZoneInfo('Asia/Shanghai')


def market_extension(frozen):
    engine = v5.limit.continuous.extension
    source = engine.full.champion.load_bundle()
    refreshed,captured = engine.v2.observe(engine.common.refresh_bundle,
        {engine.common.refresh_bundle:lambda row:(row['market'],row['distributions'])},source,COLLECTED)
    markets,distributions = captured[engine.common.refresh_bundle]
    if refreshed['end']!=DAY or refreshed['sample']!=frozen['sample']+[DAY]:
        raise ValueError('V5 next completed U.S. session could not be recovered')
    bundle = {**frozen}
    for field in ('days','sample','end'):
        bundle[field] = refreshed[field]
    bundle['bars'] = [*frozen['bars'],next(r for r in refreshed['bars'] if r['date']==DAY)]
    for field in ('previous','signals','forecasts','relative','carry'):
        new = refreshed[field]
        if DAY in new:
            bundle[field] = {**frozen[field],DAY:new[DAY]}
    bundle['market'] = {a:{**series,**({DAY:markets[a][DAY]} if DAY in markets.get(a,{}) else {})}
                        for a,series in frozen['market'].items()}
    bundle['prices'] = {a:[*series,*[r for r in refreshed['prices'][a] if r['session']==DAY]]
                        for a,series in frozen['prices'].items()}
    bundle['dividends'] = {a:{**series,**{d:v for d,v in refreshed['dividends'][a].items() if d==DAY}}
                           for a,series in frozen['dividends'].items()}
    bundle['distributions'] = {a:{**series,**{d:v for d,v in distributions[a].items() if d==DAY}}
                                for a,series in frozen['distributions'].items()}
    bundle['etf_soxs'] = {**frozen['etf_soxs'],DAY:bundle['bars'][-1]}
    bundle['etf_soxl'] = {**frozen['etf_soxl'],DAY:markets['SOXL'][DAY]}
    bundle['etf_dividends'] = {a:{**rows,**{d:v for d,v in distributions.get(a,{}).items() if d==DAY}}
                               for a,rows in frozen['etf_dividends'].items()}
    bundle['schedules'] = {a:tuple({**old,**{d:v for d,v in new.items() if d==DAY}}
        for old,new in zip(rows,refreshed['schedules'][a],strict=True)) for a,rows in frozen['schedules'].items()}
    bundle['ends'] = refreshed['ends']
    bundle['forecast_refresh'] = dict(published_through=DAY,changes_overridden_through=PRIOR)
    bundle['hashes'] = {**frozen['hashes'],**refreshed['hashes']}
    return bundle


def ohlc(rows):
    return dict(open=rows[0]['open'],high=max(r['high'] for r in rows),
                low=min(r['low'] for r in rows),close=rows[-1]['close'])


def native_extension(frozen,updated,data):
    calendar = v5.limit.continuous.source.schedule(PRIOR,DAY)
    first,last = calendar[DAY]
    prior = calendar[PRIOR][1]
    if (data['as_of'],data['previous_close'],data['start'],data['end'])!=(DAY,prior,first,last):
        raise ValueError('V5 native session identity mismatch')
    previous_minutes,fixed,_ = frozen['v5_limits']
    tapes = {a:dict(series) for a,series in previous_minutes.items()}
    trade_bars = {a:dict(series) for a,series in fixed.bars.items()}
    for name in ('native_marks','native_trades','native_funding'):
        updated[name] = {a:dict(rows) for a,rows in frozen[name].items()}
    for asset in ASSETS:
        asset_data = data['assets'][asset]
        trades,marks = (asset_data[k] for k in ('klines','markPriceKlines'))
        if ([r['time'] for r in trades]!=list(range(prior,last,60_000)) or
                [r['time'] for r in marks]!=list(range(first,last,60_000))):
            raise ValueError(f'Incomplete consecutive V5 minute evidence {asset}')
        payments = [
            (r['fundingTime'],float(r['fundingRate'])*float(r['markPrice']),float(r['fundingRate']))
            for r in asset_data['fundingRate'] if prior<=r['fundingTime']<last
        ]
        if (not all(r['symbol']==asset+'USDT' for r in asset_data['fundingRate'])
                or [r[0] for r in payments]!=sorted({r[0] for r in payments})):
            raise ValueError(f'Invalid V5 funding interval {asset}')
        early = [r for r in trades if r['time']<first]
        regular = [r for r in trades if r['time']>=first]
        updated['native_marks'][asset][DAY] = ohlc(marks)
        updated['native_trades'][asset][DAY] = regular[0]['open']
        updated['native_funding'][asset][DAY] = (
            math.fsum(x for t,x,_ in payments if t<first),math.fsum(x for t,x,_ in payments if t>=first))
        tapes[asset][DAY] = dict(pre=early,regular=regular,
                               funding=[(t,x) for t,x,_ in payments],rates=[(t,r) for t,_,r in payments])
        trade_bars[asset][DAY] = ohlc(regular)
    updated['v5_limits'] = (tapes,v5.limit.lab.Execution(trade_bars,fixed.prior_native,0),
                             v5.limit.continuous.kline.marks(updated))
    return updated


def allocation_signal(book,market,short,prices,day):
    row = market[day]
    nav = row['nav']
    ratio = math.fsum(row['sleeve_nav'][:2])/nav
    reserve = v5.limit.lab.TARGETS
    threshold = v5.v4.v3.PARAMETERS['rebalance_band']
    if abs(ratio-.60)<=threshold+1e-12:
        return dict(triggered=False,short_capital_weight=ratio)
    units = row['units']
    closing = [(value-cash)/u if u else 0. for value,cash,u in zip(
        row['sleeve_nav'],row['reserves'],units,strict=True)]
    if min(closing)<=0:
        return dict(triggered=True,short_capital_weight=ratio,target_short_capital=.60)
    _,fixed,marks = prices
    notionals = [abs(q)*marks[a][day]['close'] if a else 0. for a,q in row['closed']]
    statuses = short['native_status']
    blocked = [not statuses[g][day]['close_new_allowed'] for g in v5.GAUGES]+[False,False]
    slip = v5.v4.v3.v2.base.SCENARIOS['main'][1]
    fees = [v5.v4.v3.v2.base.SHORT_FEE+slip]*2+[v5.v4.v3.v2.base.SPOT_FEE+slip]*2
    desired,_,_ = v5.v4.v3.v2.engine.allocate(units,row['reserves'],closing,notionals,reserve,blocked,fees)
    net = defaultdict(float)
    for u,v,(asset,qty) in zip(units,desired,row['closed'],strict=True):
        if asset:
            net[asset] += (v-u)*qty
    current = book['ledger'][-1]
    orders = [dict(asset=a+'USDT',type='buy' if q>0 else 'sell',
        limit=fixed.limit_price(a,q,day),notional_weight=abs(q)*fixed.limit_price(a,q,day)*current['units']/current['nav'])
        for a,q in net.items() if abs(q)>1e-12]
    return dict(triggered=True,short_capital_weight=ratio,target_short_capital=.60,orders=orders,
                condition='所有相关标的必须在开盘按限价同时成交，且开盘前普通单没有成交')


def c_time(stamp):
    return datetime.fromtimestamp(stamp/1000,CN).isoformat() if stamp else None


def run():
    official,_,record_path = load_active(v5.ACTIVE,version=v5.VERSION)
    if official['through_date']!=PRIOR:
        raise ValueError('Unexpected source V5 cutoff')
    frozen = v5.load_bundle()
    refreshed = market_extension(frozen)
    native_file = COLLECTED/'binance_completed_session.json'
    bundle = native_extension(frozen,refreshed,read_json(native_file))
    main = v5.replay(bundle,v5.scenario_inputs(bundle,'main'))
    book,_,market,orders,_,short,_ = main
    if book['status']!='ok':
        raise ValueError(f"Extended V5 failed {book.get('failure')}")
    old = read_json(Path(official['ledger']))
    if book['ledger'][:-1]!=old['ledger']:
        mismatch = next((d['date'] for d,b in zip(book['ledger'][:-1],old['ledger']) if d!=b),None)
        raise ValueError(f'V5 frozen prefix first mismatch {mismatch}')
    close = v5.snapshot(bundle,main)
    group = allocation_signal(book,market,short,bundle['v5_limits'],DAY)
    old_window = [{**o,'fill_times':[c_time(f['minute']) for f in o['fills']]} for o in orders if o['date']==DAY]
    latest = book['ledger'][-1]
    weights = {s['gauge']+'_'+s['leg']:s['notional_weight'] for s in close['sleeves']}
    nav_return = latest['nav']/old['ledger'][-1]['nav']-1.
    nxt = v5.limit.continuous.source.schedule(DAY,NEXT)[NEXT][0]
    files = {str(record_path):sha(record_path),str(Path(__file__).resolve()):sha(__file__),
             str(native_file):sha(native_file),**bundle['hashes']}
    for directory in ('recent_bounded','mix_bounded','archives'):
        for path in (COLLECTED/directory).rglob('*'):
            if path.is_file():
                files[str(path)]=sha(path)
    published = dict(generated_at=datetime.now(UTC).astimezone(CN).isoformat(),strategy_id=v5.VERSION,
        as_of=DAY,next_session=NEXT,next_open=c_time(nxt),model=close,
        next_joint_allocation=group,previous_session_orders=old_window,previous_session_return=nav_return,
        data_hashes=files,history_verified=True)
    save(ROOT,'v5_limits_20261124_plan.json',published)
    print('weights',weights,'return',nav_return,'gross',close['overlay'],'group',group,flush=True)
    for s in close['sleeves']:
        print(s['leg'],s['gauge'],s['asset'],s['capital_weight'],s['next_open'],flush=True)
    for o in old_window:
        print(o['leg'],o['gauge'],o['asset'],o['status'],o['price'],o['fill_times'],flush=True)
    print('COMPLETE',ROOT/'v5_limits_20261124_plan.json',flush=True)


if __name__=='__main__':
    run()
