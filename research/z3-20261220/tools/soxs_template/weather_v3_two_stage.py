"""Compare premarket and opening DAY-limit phases on the same V3 book."""
import datetime as dt
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import math
from pathlib import Path
from unittest.mock import patch

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_kline_limits as earlier
from . import weather_v3_kline_extension as extension
from . import weather_v3_kline_forecast as forecast
from . import weather_v3_limit as lab
from . import weather_v3_two_stage_long as staged_long
from . import weather_v3_two_stage_prices as source
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


CHAMPION, ROOT = lab.champion, earlier.ROOT
FIRST = CHAMPION.full.FIRST
EARLIER = 'weather_v3_kline_limits_20261122T024344_872475Z'
CAP = .03
PRE_PASSIVE = .005
OPEN_CONCESSION = .005
CASES = {
    'rth_fixed': (0, 'fixed', 0),
    'rth_kline': (0, 'kline', 0),
    'rth_refresh': (0, 'refresh', 0),
    'pre60_fixed': (60, 'fixed', 0),
    'pre60_refresh': (60, 'refresh', 0),
    'pre240_refresh': (240, 'refresh', 0),
    'pre60_refresh_delay': (60, 'refresh', 1),
}
LABELS = {
    'v3': '原 V3 次开盘成交',
    'rth_fixed': '常规盘前收盘价',
    'rth_kline': '常规盘 K 线报价',
    'rth_refresh': '仅开盘更新报价',
    'pre60_fixed': '盘前 60 分钟试价，开盘用前收盘',
    'pre60_refresh': '盘前 60 分钟试价，开盘更新',
    'pre240_refresh': '盘前 240 分钟试价，开盘更新',
    'pre60_refresh_delay': '盘前 60 分钟试价，开盘更新并延迟一分钟',
}


def bounded_price(reference, target, direction):
    step = Decimal('.01')
    center = Decimal(str(reference))
    cap = Decimal(str(CAP))
    lower = (center*(1-cap)).quantize(step,rounding=ROUND_CEILING)
    upper = (center*(1+cap)).quantize(step,rounding=ROUND_FLOOR)
    quote = Decimal(str(target)).quantize(step,rounding=ROUND_FLOOR if direction>0 else ROUND_CEILING)
    return float(min(upper,max(lower,quote)))


def match(quote, side, rows, phase, opening):
    result = dict(limit=quote,price=None,at_open=False,phase=phase,minute=None)
    for index,bar in enumerate(rows):
        if not bar['trades']:
            continue
        crossed_open = index == 0 and side*(bar['open']-quote)<0
        if crossed_open:
            price = bar['open']
        elif side*(bar['low' if side>0 else 'high']-quote)<0:
            price = quote
        else:
            continue
        return {**result,'price':price,'minute':bar['time'],
                'at_open':bar['time']==opening and crossed_open}
    return result


class Staged:
    def __init__(self,fixed,kline,minutes,settings):
        self.fixed,self.kline,self.minutes = fixed,kline,minutes
        self.pre,self.regular,self.delay = settings

    def limit_price(self,asset,qty,signal,day):
        anchor = self.fixed.limit_price(asset,qty,signal,day)
        if day<FIRST:
            return anchor
        if self.regular=='kline':
            return self.kline.limit_price(asset,qty,signal,day)
        if self.regular=='refresh':
            # The quantity at the close is fundable at every permitted replacement price.
            return bounded_price(anchor,anchor*(1+CAP),1.)
        if self.pre and qty<0:
            return bounded_price(anchor,anchor*(1+PRE_PASSIVE),-1.)
        return anchor

    def candidates(self,asset,qty,signal,day):
        assert signal<day and qty
        if day<FIRST:
            price,fill,opening = self.fixed(asset,qty,signal,day)
            return {'attempts':[dict(limit=price,price=fill,at_open=opening,phase='legacy',minute=None)]}
        rows = self.minutes[asset][day]
        opening = rows['regular'][0]['time']
        anchor = self.fixed.limit_price(asset,qty,signal,day)
        side = math.copysign(1.,qty)
        attempts = []
        if self.pre:
            passive = bounded_price(anchor,anchor*(1-side*PRE_PASSIVE),side)
            attempts.append(match(passive,side,rows['pre'][-self.pre:],'pre',opening))
        requote_anchor = None
        if self.regular=='refresh':
            # This is the latest completed trade before the open. The 09:30 bar is used only to test fills.
            requote_anchor = next((r['close'] for r in reversed(rows['pre'][-60:]) if r['trades']),anchor)
            rth = bounded_price(anchor,requote_anchor*(1+side*OPEN_CONCESSION),side)
        elif self.regular=='kline':
            rth = self.kline.limit_price(asset,qty,signal,day)
        else:
            rth = anchor
        attempts.append(match(rth,side,rows['regular'][self.delay:],'regular',opening))
        return dict(attempts=attempts,open_anchor=requote_anchor)


def check():
    q = 100.
    rows = [dict(time=1,open=98.,low=97.,high=99.,trades=0),
            dict(time=2,open=101.,low=100.,high=102.,trades=2),
            dict(time=3,open=99.,low=98.,high=102.,trades=2)]
    assert match(q,1.,rows[:2],'pre',4)['price'] is None
    assert match(q,1.,rows,'pre',4)==dict(limit=q,price=q,at_open=False,phase='pre',minute=3)
    assert match(q,1.,rows[2:],'regular',3)['at_open']
    assert bounded_price(100.03,120.,1.)<=100.03*1.03
    staged_long.check()


def replay(bundle,scenario,fixed,kline,minutes,short,settings,mark):
    quote = Staged(fixed,kline,minutes,settings)
    long = staged_long.long_replay(bundle,scenario,quote)
    pre_days = {r['date'] for r in long['execution_orders']
                if r['gauge'] in lab.GAUGES and r['price'] is not None and r['phase']=='pre'}
    # A premarket fill changes the shares a frozen four-sleeve resize would scale.
    # Cancel the frozen package that day instead of rewriting its quantities at the open.
    portfolio = local_variant(lab.paired_portfolio,
        '            filled = filled and all(at_open for _,_,_,_,at_open in requests)',
        '            filled = day not in pre_days and filled and all(at_open for _,_,_,_,at_open in requests)',
        {'pre_days': pre_days})
    with patch.object(lab.long_leg,'long_replay',return_value=long), patch.object(
        lab.short_leg,'short_replay',return_value=short), patch.object(lab,'paired_portfolio',portfolio):
        book,orders = lab.replay(bundle,scenario,fixed,'joint',mark)
    assert all(not x['filled'] for x in book['transfers'] if x['date'] in pre_days)
    return book,orders,pre_days


def stats(orders,window,transfers,pre_days):
    lo,hi = window
    rows = [r for r in orders if lo<=r['date']<=hi and r['leg']=='long']
    fills = [r for r in rows if r['price'] is not None]
    pre = [r for r in fills if r.get('phase')=='pre']
    stages = [leg for r in rows for leg in r.get('stages',())]
    reducing = [r for r in rows if earlier.reducing(r['asset'],r['signed_quantity'])]
    return dict(attempts=len(rows),fills=len(fills), misses=len(rows)-len(fills),
        pre_fills=len(pre), regular_fills=len(fills)-len(pre),
        pre_attempts=sum(a['phase']=='pre' for a in stages), regular_attempts=sum(a['phase']=='regular' for a in stages),
        reduce_misses=sum(r['price'] is None for r in reducing), reduce_attempts=len(reducing),
        package_pre_conflicts=sum(lo<=r['date']<=hi and r['date'] in pre_days for r in transfers))


def verify_earlier():
    path = ROOT/'research'/EARLIER
    binding = ROOT/'backtest_catalog'/EARLIER/'backtest_record.json'
    evidence = {str(path/k):CHAMPION.v2.three.read(binding)['artifacts_sha256'][k]
                for k in ('protocol.json','results.json')}
    verify_hashes(evidence)
    protocol,result = [CHAMPION.v2.three.read(path/k) for k in ('protocol.json','results.json')]
    assert result['protocol_sha256']==evidence[str(path/'protocol.json')]
    verify_hashes(protocol['data_visibility']['hashes'])
    return protocol,result,evidence


def run():
    v2 = CHAMPION.v2
    previous,past,history = verify_earlier()
    record,_,record_path = load_active(CHAMPION.ACTIVE,version=CHAMPION.VERSION)
    sealed = CHAMPION.load_bundle()
    bars,trade_hashes,prior_native = lab.price_source.load_trade_bars(sealed)
    bundle,bars,extension_hashes = extension.extend(sealed,bars)
    minutes,minute_hashes = source.load_minutes(bundle,pre_minutes=240)
    end = bundle['end']
    windows = dict(full=(sealed['start'],end),native=(FIRST,end), prior_native=(FIRST,sealed['end']),
                   additional=('2026-11-16',end))
    folder = ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_two_stage_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(baseline=record['id'],baseline_sha256=sha(record_path),
        strategy_id=previous['strategy_id']+'-preopen-two-stage',initial_equity=1.,costs=previous['costs'],windows=windows,
        parameters=dict(cases=CASES,pre_price_offset=PRE_PASSIVE,at_open_concession=OPEN_CONCESSION,
            max_deviation_from_prior_close=CAP,kline_increase_reduce=(80,95),native_tick='0.01'),
        data_visibility=dict(as_of=end,session_open='纽约常规盘，自动识别夏冬令时',actual_from=FIRST,
            hashes={**history,**previous['data_visibility']['hashes'],**trade_hashes,**extension_hashes,
                    **minute_hashes,str(Path(__file__)):sha(__file__),staged_long.__file__:sha(staged_long.__file__)}),
        execution='由前一完成美股收盘给出方向和数量。盘前最后60或240分钟尝试改善0.5%的第一口限价。'
                  '未成交时该单失效，按最后一根有成交的已完成盘前分钟收盘报价加0.5%方向让价，'
                  '距前一常规盘收盘上限3%，也对照原前收盘报价。补验一档在09:31才启用第二口。'
                  '只用正成交分钟严格越价取证，先成交的阶段入账，挂单未成交时只保留现仓。'
                  '维持现有空腿和四份归位；有盘前成交的交易日，取消当日已冻结的联合归位，下一收盘重算。',
        scoring='使用相同的ETF历史限价账本至7月28日，再比较合同段的累计收益、最大收盘回撤、两阶段成交与风险退出漏单。'
                '本轮不按82个交易日选参。盘外量只用于交易取证，不估盘口排队和部分成交，也不作为日内标记回撤。'))
    print('RUN',folder,flush=True)
    try:
        check()
        fixed = lab.Execution(bars,prior_native,0)
        predictions,_ = forecast.forecast(bars,bundle['sample'],FIRST)
        kline = earlier.Adaptive(fixed,predictions,('kline',80,95),switch=FIRST)
        mark = earlier.marks(bundle)
        results = {}
        for scenario in v2.base.SCENARIOS:
            origin = CHAMPION.fixed_replay(bundle,CHAMPION.scenario_inputs(bundle,scenario))
            exact = CHAMPION.fixed_replay(sealed,CHAMPION.scenario_inputs(sealed,scenario))
            assert [r for r in origin['ledger'] if r['date']<=sealed['end']]==exact['ledger']
            if scenario=='main':
                assert exact==v2.three.read(record['ledger'])
            scores = {'v3':dict(metrics=lab.metrics(origin['ledger'],windows))}
            short = lab.short_leg.short_replay(bundle,scenario,fixed)
            baseline,_,_ = replay(bundle,scenario,fixed,kline,minutes,short,CASES['rth_fixed'],mark)
            shared = [r for r in baseline['ledger'] if r['date']<FIRST]
            for name,spec in CASES.items():
                book,orders,pre = replay(bundle,scenario,fixed,kline,minutes,short,spec,mark)
                assert [r for r in book['ledger'] if r['date']<FIRST]==shared
                m = lab.metrics(book['ledger'],windows)
                if scenario=='main' and name in ('rth_fixed','rth_kline'):
                    key = 'close' if name=='rth_fixed' else 'kline_same_start'
                    assert m['native']==past['latest'][key]['metrics']['native_latest']
                scores[name] = dict(metrics=m,execution={k:stats(orders,windows[k],book['transfers'],pre)
                                    for k in ('native','prior_native','additional')})
                if scenario=='main':
                    save(folder,f'{name}_ledger.json',dict(book=book,orders=orders))
                    if name=='pre60_refresh':
                        days = [d for d in bundle['sample'] if d<=sealed['end']]
                        small = {**bundle, 'sample':days,
                            'bars':[r for r in bundle['bars'] if r['date']<=days[-1]],
                            'ends':{d for d in bundle['ends'] if d<=days[-1]}}
                        shortened = lab.short_leg.short_replay(small,scenario,fixed)
                        check_book,_,_ = replay(small,scenario,fixed,kline,minutes,shortened,spec,mark)
                        assert check_book['ledger']==book['ledger'][:len(days)]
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
    lines = ['# 半导体晴雨 V3 盘前与开盘两段限价', '',
             '真实合约窗口为 2026-07-29 至 2026-11-20。各限价方案承接同一 ETF 时期账本。',
             '', '| 成本 | 方案 | 合约段收益 | 最大收盘回撤 | 长腿成交／尝试 | 盘前成交 | 减仓漏单／尝试 |',
             '|---|---|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for key,row in cases.items():
            m,e = row['metrics']['native'],row.get('execution',{}).get('native')
            trades = (f"{e['fills']}/{e['attempts']} | {e['pre_fills']} | "
                      f"{e['reduce_misses']}/{e['reduce_attempts']}" if e else '— | — | —')
            lines.append(f"| {scenario} | {LABELS[key]} | {m['return_in_window']:.2%} | {m['drawdown']:.2%} | {trades} |")
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
