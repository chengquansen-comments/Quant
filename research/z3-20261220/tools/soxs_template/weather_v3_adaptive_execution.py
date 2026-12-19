"""Joint fill-probability and funding-aware quote selection for both V3 legs."""
import bisect
import datetime as dt
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import math
from pathlib import Path
from unittest.mock import patch

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_continuous as prior
from . import weather_v3_adaptive_short as short_leg
from . import weather_v3_continuous_long as long_leg
from . import weather_v3_order_probability as probability
from . import weather_v3_limit as lab
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


CHAMPION, FIRST, ROOT = prior.CHAMPION, prior.FIRST, prior.ROOT
MINUTE, INTERVAL = prior.MINUTE, prior.FUNDING_INTERVAL
SOURCE = 'weather_v3_continuous_20261122T030354_970802Z'
TICK = Decimal('.01')
PASSIVE = .03
REGULAR_CAP = .03
KNOWN_PRICE_CAP = .03
FEE_CAP = .005
MOVES_BP = (-200,-100,-50,-30,-15,-5,0,5,15,30,50,75,100,150,200,250,300)
CASES = {
    'both_previous': (False,False,0.,.03),
    'both_multi_fixed': (True,False,0.,.03),
    'prob_3': (True,True,0.,.03),
    'joint_3': (True,True,.25,.03),
    'prob_6': (True,True,0.,.06),
    'joint_6': (True,True,.25,.06),
    'joint_full_6': (True,True,1.,.06),
    'prob_10': (True,True,0.,.10),
    'joint_10': (True,True,.25,.10),
}
LABELS = {
    'long_only_previous':'上轮只改长腿',
    'both_previous':'双腿沿用全天候两段',
    'both_multi_fixed':'双腿固定价多窗口',
    'joint_full_6':'概率＋完整上一期费率，盘前让价上限 6%',
    **{f'{k}_{n}':f"{'概率＋资金费' if k=='joint' else '只看概率'}，盘前让价上限 {n}%"
       for n in (3,6,10) for k in ('prob','joint')},
}


def snapshot(fixed,minutes,previous):
    schedule = {}
    reference = next(iter(minutes))
    days = minutes[reference]
    for day,data in days.items():
        start,opening = data['pre'][0]['time'],data['regular'][0]['time']
        end = data['regular'][-1]['time']+MINUTE
        cuts = dict(prior.windows_for(start,opening,end,True,True))
        for lead in (60,15):
            cuts.setdefault(opening-lead*MINUTE,f'pre_{lead}')
        all_rows = {asset:[*by_day[day]['pre'],*by_day[day]['regular']] for asset,by_day in minutes.items()}
        closes = {asset:fixed.limit_price(asset,1.,previous[day],day) for asset in minutes}
        table = sorted(cuts.items())
        next_points = [t for t,_ in table[1:]]+[end]
        schedule[day] = []
        for index,((now,purpose),upper) in enumerate(zip(table,next_points,strict=True)):
            # Estimate from the most recent completed minute with real prints.
            anchors = {}
            for asset,rows in all_rows.items():
                left = (now-start)//MINUTE
                anchors[asset] = next((rows[i]['close'] for i in range(left-1,max(-1,left-61),-1)
                                       if rows[i]['trades']),closes[asset])
            next_funding = ((now//INTERVAL)+1)*INTERVAL
            due = next_funding if now<next_funding<upper else None
            schedule[day].append(dict(
                stage=str(index),purpose=purpose,phase='pre' if now<opening else 'regular',
                start=now,end=upper,settlement=due,anchors=anchors,
                next_settlement=next_funding if next_funding<end else None))
    return schedule


def bounded(center,near,raw,side,aggression,guard):
    lower = center*(1-(PASSIVE if side>0 else aggression))
    upper = center*(1+(aggression if side>0 else PASSIVE))
    if guard and side>0:
        upper = min(upper,near*(1+KNOWN_PRICE_CAP))
    if guard and side<0:
        lower = max(lower,near*(1-KNOWN_PRICE_CAP))
    lo = Decimal(str(lower)).quantize(TICK,rounding=ROUND_CEILING)
    hi = Decimal(str(upper)).quantize(TICK,rounding=ROUND_FLOOR)
    if lo>hi:
        return None
    target = Decimal(str(raw)).quantize(TICK,rounding=ROUND_FLOOR if side>0 else ROUND_CEILING)
    return float(min(hi,max(lo,target)))


def choose_price(candidates,fit,side,near,estimated_rate,penalty,*,all_before=False,protect=False):
    best = None
    for quote in sorted(candidates):
        fill,effective,n,early = probability.evaluate(fit,side,quote/near)
        if fill is None:
            return None
        paid = side*(effective-1)*fill if fill else 0.
        before = fill if all_before else early
        funding_cost = side*estimated_rate*(before or 0.)
        total = paid+funding_cost+(1-fill)*penalty
        below_floor = protect and fill<.70
        score = (below_floor,-fill if below_floor else 0.,total,-fill,side*quote)
        if best is None or score<best[0]:
            best = score,quote,dict(probability=fill,probability_before_funding=before,
                matched_sample=n,expected_price_cost_bp=paid*10_000,
                expected_funding_cost_bp=funding_cost*10_000,miss_penalty_bp=penalty*10_000)
    return best


class Quote(prior.Continuous):
    def __init__(self,fixed,minutes,settings,schedule,fits):
        super().__init__(fixed,minutes,('passive',False,'off'))
        self.multi,self.optimise,self.funding_weight,self.pre_cap = settings
        self.schedule,self.fits = schedule,fits

    def limit_price(self,asset,quantity,signal,day):
        if day < FIRST or not self.multi:
            return super().limit_price(asset,quantity,signal,day)
        close = self.fixed.limit_price(asset,quantity,signal,day)
        high = max(self.pre_cap,REGULAR_CAP)
        return bounded(close,close,close*(1+high),1.,high,False)

    def candidates(self,asset,quantity,signal,day):
        if day<FIRST or not self.multi:
            return super().candidates(asset,quantity,signal,day)
        assert signal<day and quantity
        data = self.minutes[asset][day]
        bars = [*data['pre'],*data['regular']]
        start,opening = bars[0]['time'],self.opening(day,asset)
        close = self.fixed.limit_price(asset,quantity,signal,day)
        side = math.copysign(1.,quantity)
        reducing = prior.kline.reducing(asset,quantity)
        times,rates = self.rates[asset]
        quotes = []
        for window in self.schedule[day]:
            now,upper,purpose = window['start'],window['end'],window['purpose']
            near = window['anchors'][asset]
            early = now<opening
            cap = self.pre_cap if early else REGULAR_CAP
            static = (close*(1-side*prior.stage.PRE_PASSIVE) if purpose=='prior_close'
                      else near*(1+side*(.005 if now>=opening-60*MINUTE else -.005)))
            fallback = bounded(close,near,static,side,cap,True)
            price,note = fallback,None
            if self.optimise and fallback is not None and purpose!='prior_close':
                fit = self.fits[asset][day].get(window['stage'])
                lookup = bisect.bisect_left(times,now)-1
                known = self.funding_weight*rates[lookup] if lookup>=0 else 0.
                forecast_rate = min(FEE_CAP,max(-FEE_CAP,known))
                penalty = (.012 if reducing else .004) if now<opening-60*MINUTE else (.024 if reducing else .008)
                possible = {bounded(close,near,near*(1+side*x/10_000),side,cap,True) for x in MOVES_BP}
                candidate = choose_price((possible|{fallback})-{None},fit,side,near,forecast_rate,penalty,
                    all_before=window['settlement'] is None and window['next_settlement'] is not None,
                    protect=reducing and now>=opening-60*MINUTE)
                if candidate is not None:
                    _,price,note = candidate
                    note['rate_used'] = forecast_rate if window['next_settlement'] is not None else 0.
                    note['rate_known_at'] = times[lookup] if lookup>=0 and self.funding_weight else None
            phase = window['phase']
            if price is None:
                attempt = dict(limit=None,price=None,phase=phase,at_open=False,minute=None)
            else:
                attempt = prior.stage.match(price,side,bars[(now-start)//MINUTE:(upper-start)//MINUTE],
                                            phase,opening)
            quotes.append({**attempt,'window':purpose,'from_minute':now,'through_before':upper,
                           'forecast':note,'anchor':near})
        return {'attempts':quotes}


def check():
    short_leg.check()
    long_leg.check()
    probability.check()
    assert bounded(100.,106.,107.,1.,.06,True)==106.
    assert bounded(100.,94.,90.,-1.,.06,True)==94.
    assert bounded(100.,110.,110.,1.,.03,True)==103.
    assert bounded(100.,90.,90.,1.,.03,True) is None
    with patch.object(probability,'evaluate',side_effect=lambda fit,s,ratio:
                      (.4,ratio,40,.4) if ratio<1. else (.7,ratio,40,.7)):
        assert choose_price((99.,100.),True,1.,100.,0.,.01)[1]==99.
        assert choose_price((99.,100.),True,-1.,100.,.005,.04)[1]==100.


def paired(bundle,scenario,fixed,minutes,settings,schedule,fits,mark):
    quote = Quote(fixed,minutes,settings,schedule,fits)
    short = short_leg.short_replay(bundle,scenario,quote)
    long = long_leg.long_replay(bundle,scenario,quote)
    pre = {r['date'] for r in [*long['execution_orders'],
                                *(r for s in lab.GAUGES for r in short['execution_orders'][s])]
           if r.get('gauge','SOXX') in lab.GAUGES and r['price'] is not None and r.get('phase')=='pre'}
    portfolio = local_variant(lab.paired_portfolio,
        '            filled = filled and all(at_open for _,_,_,_,at_open in requests)',
        '            filled = day not in pre and filled and all(at_open for _,_,_,_,at_open in requests)',
        {'pre':pre})
    with patch.object(lab.short_leg,'short_replay',return_value=short), patch.object(
            lab.long_leg,'long_replay',return_value=long), patch.object(lab,'paired_portfolio',portfolio):
        book,orders = lab.replay(bundle,scenario,fixed,'joint',mark)
    assert all(not r['filled'] for r in book['transfers'] if r['date'] in pre)
    return book,orders


def scored(orders,window):
    lo,hi = window
    data = {}
    for leg in ('short','long'):
        rows = [r for r in orders if r['leg']==leg and lo<=r['date']<=hi]
        filled = [r for r in rows if r['price'] is not None]
        stages = [q for r in rows for q in r.get('stages',())]
        estimates = [(q['forecast']['probability'],int(q['price'] is not None)) for q in stages if q.get('forecast')]
        reduce = [r for r in rows if prior.kline.reducing(
            r['asset'],r.get('signed_quantity',r.get('quantity')))]
        data[leg] = dict(attempts=len(rows),fills=len(filled),misses=len(rows)-len(filled),
            pre_fills=sum(r.get('phase')=='pre' for r in filled),reduce_misses=sum(r['price'] is None for r in reduce),
            reduce_attempts=len(reduce), sampled_windows=len(estimates),
            no_legal_quote=sum(q['limit'] is None for q in stages),
            funding_windows=sum(bool(q.get('forecast') and q['forecast']['rate_used']) for q in stages),
            brier=sum((p-y)**2 for p,y in estimates)/len(estimates) if estimates else None)
    return data


def load_source():
    root = ROOT/'research'/SOURCE
    binding = CHAMPION.v2.three.read(ROOT/'backtest_catalog'/SOURCE/'backtest_record.json')
    hashes = {str(root/k):binding['artifacts_sha256'][k] for k in ('protocol.json','results.json')}
    verify_hashes(hashes)
    p,r = (CHAMPION.v2.three.read(root/k) for k in ('protocol.json','results.json'))
    assert r['protocol_sha256']==hashes[str(root/'protocol.json')]
    verify_hashes(p['data_visibility']['hashes'])
    return p,r,hashes


def run():
    v2 = CHAMPION.v2
    previous,reference,hashes = load_source()
    base = CHAMPION.load_bundle()
    bars,evidence,anchor = lab.price_source.load_trade_bars(base)
    bundle,bars,tail = prior.extension.extend(base,bars)
    minutes,time_hashes = prior.source.load_continuous(bundle)
    end = bundle['end']
    windows = dict(native=(FIRST,end),first_half=(FIRST,'2026-09-30'),late=('2026-10-01',end),
                   last_five=('2026-11-16',end))
    folder = ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_adaptive_execution_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(baseline=previous['baseline'],baseline_sha256=previous['baseline_sha256'],
        strategy_id=previous['strategy_id']+'-joint-scoring',initial_equity=1.,costs=previous['costs'],windows=windows,
        parameters=dict(cases=CASES, candidates_bp=MOVES_BP, max_passiveness=PASSIVE, regular_cap=REGULAR_CAP,
            contemporaneous_quote_proxy=KNOWN_PRICE_CAP, funding_estimate_cap=FEE_CAP,
            reserve_miss_penalty=dict(early_entry=.004,early_reduce=.012,late_entry=.008,late_reduce=.024),
            late_reduce_probability_floor=.70, probability_minimum_windows=8,
            probability_lookback_days=probability.LOOKBACK),
        data_visibility=dict(as_of=end,contract_from=FIRST,hashes={
            **previous['data_visibility']['hashes'],**hashes,**evidence,**tail,**time_hashes,
            **{x.__file__:sha(x.__file__) for x in (prior,short_leg,probability)},str(Path(__file__)):sha(__file__)}),
        execution='空腿和长腿都使用次收盘到收盘全天候限价，前收盘冻结数量。新增开盘前60、15分钟改价窗。'
                  '对候选限价用历史可见的成交概率、条件成交价与结算前成交概率，'
                  '最小化成交价方向成本＋预期资金费＋未成罚分。按下一预定结算计费，通常取上一已知费率的25%，'
                  '另测100%。开盘前一小时起，减仓先达到70%模拟成交概率，无法达到则取最高估计概率。'
                  '保持前收盘有利方向3%，开盘前只放宽不利方向至3/6/10%，常规盘仍为3%。'
                  '另以最近成交价的单向3%作报价合理性代理。合约保守取整至0.01。'
                  '只使用正成交分钟严格越价，同分钟先结资金费。开盘前已经成交的日期冻结归位失效。',
        scoring='限价方案共用历史前缀。真实合约段四成本收益、回撤、双腿成交及减仓漏单。'
                '同一让价宽度配对比较有无资金费。样本内为研究比较，无冠军晋升。'))
    print('RUN',folder,flush=True)
    try:
        check()
        fixed = lab.Execution(bars,anchor,0)
        schedule = snapshot(fixed,minutes,bundle['previous'])
        fits = probability.fit_probabilities(minutes,schedule)
        mark = prior.kline.marks(bundle)
        results = {}
        for scenario in v2.base.SCENARIOS:
            short = lab.short_leg.short_replay(bundle,scenario,fixed)
            old,old_orders,_ = prior.replay(bundle,scenario,fixed,minutes,short,('passive',False,'off'),mark)
            base_metric = lab.metrics(old['ledger'],windows)
            assert base_metric['native']==reference['results'][scenario]['continuous_close']['metrics']['native']
            scores = {'long_only_previous':dict(metrics=base_metric,execution={
                k:scored(old_orders,w) for k,w in windows.items()})}
            prefix = [r for r in old['ledger'] if r['date']<FIRST]
            for key,settings in CASES.items():
                book,orders = paired(bundle,scenario,fixed,minutes,settings,schedule,fits,mark)
                assert [r for r in book['ledger'] if r['date']<FIRST]==prefix
                scores[key]=dict(metrics=lab.metrics(book['ledger'],windows),execution={
                    k:scored(orders,w) for k,w in windows.items()})
                if scenario=='main':
                    save(folder,f'{key}_ledger.json',dict(book=book,orders=orders))
                    if key=='joint_6':
                        audit_prefix(bundle,scenario,fixed,minutes,settings,schedule,mark,book,orders,base['end'])
            results[scenario] = scores
            print(scenario,'verified',flush=True)
        report(folder,results)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                          error=type(exc).__name__,detail=str(exc)))
        raise


def audit_prefix(bundle,scenario,fixed,minutes,settings,schedule,mark,book,orders,cut):
    small = {**bundle,'sample':[d for d in bundle['sample'] if d<=cut],
             'bars':[r for r in bundle['bars'] if r['date']<=cut],
             'ends':{d for d in bundle['ends'] if d<=cut}}
    seen = {a:{d:r for d,r in rows.items() if d<=cut} for a,rows in minutes.items()}
    windows = {d:x for d,x in schedule.items() if d<=cut}
    fits = probability.fit_probabilities(seen,windows)
    replay,attempts = paired(small,scenario,fixed,seen,settings,windows,fits,mark)
    assert replay['ledger']==book['ledger'][:len(small['sample'])]
    assert attempts==[r for r in orders if r['date']<=cut]


def report(folder,results):
    lines = ['# 半导体晴雨 V3 双腿成交概率与资金费联合限价','',
             '2026-07-29 至 2026-11-20。同一份 ETF 限价账本作为合约段起点。','',
             '|成本|方案|合约段收益|收盘最大回撤|空腿成交/尝试|长腿成交/尝试|两腿减仓漏单|',
             '|---|---|---:|---:|---:|---:|---:|']
    for cost,result in results.items():
        for k,row in result.items():
            m = row['metrics']['native']
            a,b = (row['execution']['native'][leg] for leg in ('short','long'))
            lines.append(f"|{cost}|{LABELS[k]}|{m['return_in_window']:.2%}|{m['drawdown']:.2%}|"
                         f"{a['fills']}/{a['attempts']}|{b['fills']}/{b['attempts']}|"
                         f"{a['reduce_misses']+b['reduce_misses']}/{a['reduce_attempts']+b['reduce_attempts']}|")
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
