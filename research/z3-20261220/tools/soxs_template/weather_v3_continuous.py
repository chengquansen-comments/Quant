"""Replay continuous DAY limits and funding-aware price updates on V3."""
import bisect
import datetime as dt
import math
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_kline_extension as extension
from . import weather_v3_kline_limits as kline
from . import weather_v3_limit as lab
from . import weather_v3_two_stage as stage
from . import weather_v3_continuous_prices as source
from . import weather_v3_continuous_long as long_leg
from .current_independent_monitor import load_active
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


CHAMPION, ROOT, FIRST = stage.CHAMPION, stage.ROOT, stage.FIRST
MINUTE = 60_000
FUNDING_INTERVAL = 8 * 60 * MINUTE
FUNDING_CAP = .005
NY = ZoneInfo('America/New_York')
CASES = {
    'regular_close': ('off', False, 'off'),
    'open_refresh': ('off', True, 'off'),
    'continuous_close': ('passive', False, 'off'),
    'continuous_open': ('passive', True, 'off'),
    'multi_price': ('passive', True, 'price'),
    'multi_funding': ('passive', True, 'all'),
    'multi_funding_entry': ('passive', True, 'entry'),
}
LABELS = dict(
    v3='原 V3 次开盘成交',regular_close='只在常规盘挂前收盘价',
    open_refresh='只在开盘更新',continuous_close='全时段先试价，开盘用前收盘价',
    continuous_open='全时段先试价，开盘更新',multi_price='全时段多窗口，按价格更新',
    multi_funding='全时段多窗口，所有标的单考虑费率',
    multi_funding_entry='全时段多窗口，仅增仓考虑费率')


def windows_for(start, opening, end, active, multiple):
    cuts = {opening:'open'}
    if active:
        cuts[start] = 'prior_close'
    if multiple:
        next_funding = ((start//FUNDING_INTERVAL)+1)*FUNDING_INTERVAL
        for stamp in range(next_funding,end,FUNDING_INTERVAL):
            for time,label in ((stamp-15*MINUTE,'before_funding'),(stamp+MINUTE,'after_funding')):
                if start < time < end:
                    cuts.setdefault(time,label)
    return sorted(cuts.items())


class Continuous:
    def __init__(self,fixed,minutes,settings):
        self.fixed,self.minutes = fixed,minutes
        self.pre,self.refresh,self.funding_mode = settings
        self.rates = {}
        for asset,days in minutes.items():
            changes = sorted(pair for d in days.values() for pair in d['rates'])
            self.rates[asset] = tuple(x[0] for x in changes), tuple(x[1] for x in changes)

    def opening(self,day,asset):
        return self.minutes[asset][day]['regular'][0]['time']

    def settlements(self,asset,day):
        if day < FIRST:
            return ()
        return self.minutes[asset][day]['funding']

    def limit_price(self,asset,quantity,signal,day):
        center = self.fixed.limit_price(asset,quantity,signal,day)
        if day < FIRST:
            return center
        if self.refresh:
            return stage.bounded_price(center,center*(1+stage.CAP),1.)
        if self.pre=='passive' and quantity<0:
            return stage.bounded_price(center,center*(1+stage.PRE_PASSIVE),-1.)
        return center

    def candidates(self,asset,quantity,signal,day):
        assert signal < day and quantity
        anchor = self.fixed.limit_price(asset,quantity,signal,day)
        if day < FIRST:
            limit, price, opening = self.fixed(asset,quantity,signal,day)
            return {'attempts':[dict(limit=limit,price=price,at_open=opening,phase='legacy',minute=None)]}
        data = self.minutes[asset][day]
        opening = self.opening(day,asset)
        bars = [*data['pre'],*data['regular']]
        start,end = bars[0]['time'],bars[-1]['time']+MINUTE
        side = math.copysign(1.,quantity)
        cuts = windows_for(start,opening,end,self.pre=='passive',self.funding_mode!='off')
        quotes = []
        settled_at,settled_rate = self.rates[asset]
        for (now,purpose),(until,_) in zip(cuts,[*cuts[1:],(end,'end')],strict=True):
            left,right = (now-start)//MINUTE,(until-start)//MINUTE
            phase = 'pre' if now < opening else 'regular'
            known = next((bars[i]['close'] for i in range(left-1,max(-1,left-61),-1)
                          if bars[i]['trades']),anchor)
            if purpose=='prior_close':
                raw = anchor*(1-side*stage.PRE_PASSIVE)
            elif purpose=='open' and not self.refresh:
                raw = anchor
            else:
                raw = known*(1+side*(stage.OPEN_CONCESSION if phase=='regular' else -stage.PRE_PASSIVE))
            adjust = None
            can_use_funding = (self.funding_mode=='all'
                    or self.funding_mode=='entry' and not kline.reducing(asset,quantity))
            if purpose=='before_funding' and can_use_funding:
                pos = bisect.bisect_left(settled_at,now)-1
                if pos>=0:
                    rate = settled_rate[pos]
                    bounded_rate = max(-FUNDING_CAP,min(FUNDING_CAP,rate))
                    raw -= bounded_rate*known
                    adjust = dict(observed_at=settled_at[pos],rate=rate,bounded_rate=bounded_rate)
            quote = stage.bounded_price(anchor,raw,side)
            attempt = stage.match(quote,side,bars[left:right],phase,opening)
            quotes.append({**attempt,'from_minute':now,'through_before':until,
                           'window':purpose,'funding_quote':adjust})
        return {'attempts':quotes}


def check():
    long_leg.check()
    # An old quote can rest across a weekend and each funding window must have its own lifespan.
    start = 21*60*MINUTE
    opening = (24*3+14)*60*MINUTE+30*MINUTE
    end = (24*3+21)*60*MINUTE
    cuts = windows_for(start,opening,end,True,True)
    assert cuts[0]==(start,'prior_close')
    assert (opening,'open') in cuts
    assert sum(name=='before_funding' for _,name in cuts)==9
    assert all(start<=time<end for time,_ in cuts)


def replay(bundle,scenario,fixed,minutes,short,settings,mark):
    book_long = long_leg.long_replay(bundle,scenario,Continuous(fixed,minutes,settings))
    pre_days = {r['date'] for r in book_long['execution_orders']
                if r['gauge'] in lab.GAUGES and r['price'] is not None and r['phase']=='pre'}
    portfolio = local_variant(lab.paired_portfolio,
        '            filled = filled and all(at_open for _,_,_,_,at_open in requests)',
        '            filled = day not in pre_days and filled and all(at_open for _,_,_,_,at_open in requests)',
        {'pre_days':pre_days})
    with patch.object(lab.long_leg,'long_replay',return_value=book_long), patch.object(
        lab.short_leg,'short_replay',return_value=short), patch.object(lab,'paired_portfolio',portfolio):
        book,orders = lab.replay(bundle,scenario,fixed,'joint',mark)
    assert all(not r['filled'] for r in book['transfers'] if r['date'] in pre_days)
    return book,orders,pre_days


def scored(orders,transfers,pre_days,window,minutes):
    result = stage.stats(orders,window,transfers,pre_days)
    lo,hi = window
    rows = [r for r in orders if lo<=r['date']<=hi and r['leg']=='long']
    fills = [r for r in rows if r['price'] is not None]
    weekend = [r for r in fills if r['phase']=='pre'
               and dt.datetime.fromtimestamp(r['minute']/1000,NY).weekday()>=5]
    adjustments = [s for r in rows for s in r['stages'] if s.get('funding_quote')]
    changes = []
    for r in fills:
        cash_per_unit = math.fsum(amount for stamp,amount in minutes[r['asset']][r['date']]['funding']
                                 if stamp//MINUTE > r['minute']//MINUTE)
        changes.append(-math.copysign(1.,r['signed_quantity'])*cash_per_unit/r['price']*10_000)
    result.update(weekend_fills=len(weekend), weekend_dates=sorted({
        dt.datetime.fromtimestamp(r['minute']/1000,NY).date().isoformat() for r in weekend}),
        funding_informed_quotes=len(adjustments),
        incremental_funding_bp_per_filled_order=math.fsum(changes)/len(changes) if changes else 0.)
    return result


def run():
    v2 = CHAMPION.v2
    previous,_,archive_hashes = stage.verify_earlier()
    record,_,record_path = load_active(CHAMPION.ACTIVE,version=CHAMPION.VERSION)
    sealed = CHAMPION.load_bundle()
    bars,trade_hashes,prior_native = lab.price_source.load_trade_bars(sealed)
    bundle,bars,extension_hashes = extension.extend(sealed,bars)
    minutes,continuous_hashes = source.load_continuous(bundle)
    end = bundle['end']
    windows = dict(full=(sealed['start'],end),native=(FIRST,end),
                   prior_native=(FIRST,sealed['end']),additional=('2026-11-16',end))
    folder = ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_continuous_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(baseline=record['id'],baseline_sha256=sha(record_path),
        strategy_id=previous['strategy_id']+'-continuous-funding-limit',initial_equity=1.,
        costs=previous['costs'],windows=windows,parameters=dict(cases=CASES,
            prior_close_passive=stage.PRE_PASSIVE,regular_concession=stage.OPEN_CONCESSION,
            maximum_change=stage.CAP,funding_adjustment_cap=FUNDING_CAP,
            funding_quoting_clock='固定 00:00/08:00/16:00 UTC 前 15 分钟、后 1 分钟'),
        data_visibility=dict(as_of=end,contract_from=FIRST,hashes={
            **archive_hashes,**previous['data_visibility']['hashes'],**trade_hashes,**extension_hashes,
            **continuous_hashes,str(Path(__file__)):sha(__file__),long_leg.__file__:sha(long_leg.__file__),
            stage.__file__:sha(stage.__file__)}),
        execution='上一美股常规盘收盘冻结方向和数量。全天候组自该时点挂第一口，持续至下一美股常规盘收盘，'
                  '含夜间、周末和节假日。若未成交，可在开盘及固定资金费结算前后更新限价。'
                  '前收盘基准第一口有利偏移0.5%，报价距前收盘最多3%。只用该时点之前的成交价和已知历史费率。'
                  '资金费报价按最近已结算费率乘已知价格扣减，最多相当于价格0.5%。'
                  '实际资金费按事件时戳和对应实际库存入账，同一分钟先结资金费。'
                  '每份标的单每天最多成功一次。已发生开盘前成交时，不再执行前收盘冻结的四份联合归位。'
                  '空腿执行沿用原限价。撮合忽略零成交分钟，按实际1分钟严格越价验证。'
                  '仅模拟限价，不估部分成交、盘口优先权或撤改单延迟。',
        scoring='同一ETF前缀，实际合约段累计收益、最大收盘回撤、分时段成交、周末成交和资金费诊断。固定方案，不排序选参。'))
    print('RUN',folder,flush=True)
    try:
        check()
        fixed = lab.Execution(bars,prior_native,0)
        mark = kline.marks(bundle)
        results = {}
        for scenario in v2.base.SCENARIOS:
            origin = CHAMPION.fixed_replay(bundle,CHAMPION.scenario_inputs(bundle,scenario))
            exact = CHAMPION.fixed_replay(sealed,CHAMPION.scenario_inputs(sealed,scenario))
            assert [r for r in origin['ledger'] if r['date']<=sealed['end']]==exact['ledger']
            if scenario=='main':
                assert exact==v2.three.read(record['ledger'])
            scores = {'v3':dict(metrics=lab.metrics(origin['ledger'],windows))}
            short = lab.short_leg.short_replay(bundle,scenario,fixed)
            prefix = None
            for name,settings in CASES.items():
                book,orders,pre = replay(bundle,scenario,fixed,minutes,short,settings,mark)
                immutable = [r for r in book['ledger'] if r['date']<FIRST]
                if prefix is None:
                    prefix = immutable
                else:
                    assert immutable==prefix
                m = lab.metrics(book['ledger'],windows)
                scores[name] = dict(metrics=m,execution={k:scored(orders,book['transfers'],pre,windows[k],minutes)
                                    for k in ('native','prior_native','additional')})
                if scenario=='main':
                    save(folder,f'{name}_ledger.json',dict(book=book,orders=orders))
                    if name=='multi_funding':
                        days = [d for d in bundle['sample'] if d<=sealed['end']]
                        small = {**bundle,'sample':days,
                                 'bars':[r for r in bundle['bars'] if r['date']<=days[-1]],
                                 'ends':{d for d in bundle['ends'] if d<=days[-1]}}
                        small_prices = {a:{d:r for d,r in rows.items() if d<=days[-1]}
                                        for a,rows in minutes.items()}
                        shortened = lab.short_leg.short_replay(small,scenario,fixed)
                        check_book,check_orders,_ = replay(small,scenario,fixed,small_prices,shortened,settings,mark)
                        assert check_book['ledger']==book['ledger'][:len(days)]
                        assert check_orders==[r for r in orders if r['date']<=days[-1]]
            results[scenario] = scores
            print(scenario,'verified',flush=True)
        report(folder,results)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                          error=type(exc).__name__,detail=str(exc)))
        raise


def report(folder,results):
    lines = ['# 半导体晴雨 V3 全天候多窗口限价', '',
        '真实合约段从 2026-07-29 至 2026-11-20。限价组到 7 月 28 日共享同一仓位与净值。',
        '', '| 成本 | 方案 | 合约段收益 | 最大收盘回撤 | 成交／尝试 | 开盘前成交 | 周末成交 | 减仓漏单 |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for key,row in cases.items():
            m,e = row['metrics']['native'],row.get('execution',{}).get('native')
            trades = (f"{e['fills']}/{e['attempts']} | {e['pre_fills']} | {e['weekend_fills']} | "
                      f"{e['reduce_misses']}/{e['reduce_attempts']}" if e else '— | — | — | —')
            lines.append(f"| {scenario} | {LABELS[key]} | {m['return_in_window']:.2%} | {m['drawdown']:.2%} | {trades} |")
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
