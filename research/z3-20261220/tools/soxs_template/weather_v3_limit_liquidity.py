"""V3 continuous limits with delayed submission, tranches and shared minute capacity."""
import datetime as dt
import inspect
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_adaptive_execution as previous
from . import weather_v3_partial_long as long_leg, weather_v3_partial_short as short_leg
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


lab, continuous, ROOT, FIRST = previous.lab, previous.prior, previous.ROOT, previous.FIRST
CAPITAL = 150_000.
REFERENCE = 'weather_v3_adaptive_execution_20261122T031625_094116Z'
# First-order delay (minutes), short-sleeve offset, tranche long reductions, market participation, limit-only fills.
CASES = {
    'base': (0,.005,False,0.,False),
    'delay1': (1,.005,False,0.,False),
    'delay5': (5,.005,False,0.,False),
    'short75': (0,.0075,False,0.,False),
    'short100': (0,.01,False,0.,False),
    'split': (0,.005,True,0.,False),
    'cap05': (0,.005,False,.005,False),
    'cap1': (0,.005,False,.01,False),
    'cap5': (0,.005,False,.05,False),
    'stress': (1,.005,False,.01,True),
    'stress_split': (1,.005,True,.01,True),
    'stress_short100': (1,.01,False,.01,True),
}
LABELS = dict(base='原双腿两段',delay1='首单延迟1分钟',delay5='首单延迟5分钟',
    short75='空腿首单0.75%',short100='空腿首单1%',split='长腿减仓半数提前',
    cap05='分钟参与率0.5%',cap1='分钟参与率1%',cap5='分钟参与率5%',
    stress='延迟1分钟＋1%容量＋按限价成交',stress_split='压力＋长腿减仓分档',
    stress_short100='压力＋空腿首单1%')


class Exchange(continuous.Continuous):
    def __init__(self,fixed,minutes,settings,start,scales):
        super().__init__(fixed,minutes,('passive',False,'off'))
        self.delay,self.offset,self.split,self.cap,self.no_improve = settings
        self.start,self.scales,self.used = start,scales,{}

    def slices(self,asset,quantity,signal,day,role,gauge,reducing):
        if day < self.start:
            stages = self.candidates(asset,quantity,signal,day)['attempts']
            hit = next((r for r in stages if r['price'] is not None),None)
            return dict(fills=[dict(hit,signed_quantity=quantity)] if hit else [],attempts=stages)
        side = math.copysign(1.,quantity)
        total = abs(quantity)
        center = self.fixed.limit_price(asset,quantity,signal,day)
        offset = self.offset if role=='short' else .005
        passive = continuous.stage.bounded_price(center,center*(1-side*offset),side)
        tranche = self.split and role=='long' and reducing
        pre_orders = [[center,total/2],[passive,total/2]] if tranche else [[passive,total]]
        data = self.minutes[asset][day]
        opening = data['regular'][0]['time']
        remaining,fills,attempts = total,[],[]
        capped = self.cap and gauge in lab.GAUGES
        for phase in ('pre','regular'):
            children = pre_orders if phase=='pre' else [[center,remaining]]
            tape = data[phase][self.delay:] if phase=='pre' else data[phase]
            for price,q in children:
                attempts.append(dict(phase=phase,limit=price,quantity=side*q,from_minute=tape[0]['time']))
            for j,bar in enumerate(tape):
                if not bar['trades']:
                    continue
                key = asset,bar['time']
                if capped:
                    scale = self.scales[day,role,gauge,phase]
                    capacity = self.cap*bar['volume']
                    free = capacity-self.used.get(key,0.)
                    # A rounding remainder from a prior sleeve cannot create a new fill.
                    if free <= max(1e-10, capacity*1e-14):
                        continue
                    available = free/scale
                else:
                    scale,available = 1.,remaining
                for child in children:
                    price,left = child
                    if left <= 0 or available<=0:
                        continue
                    early = j==0 and side*(bar['open']-price)<0
                    if not early and side*(bar['low' if side>0 else 'high']-price)>=0:
                        continue
                    fill = min(left,available,remaining)
                    amount = fill*scale
                    if capped and amount <= 1e-10:
                        continue
                    fill_price = bar['open'] if early and not self.no_improve else price
                    fills.append(dict(limit=price,price=fill_price,signed_quantity=side*fill,
                        minute=bar['time'],phase=phase,at_open=early and bar['time']==opening,
                        capacity_asset=asset,capacity_used=amount if capped else 0.,
                        physical_quantity=amount if capped else None))
                    if capped:
                        self.used[key] = self.used.get(key,0.)+amount
                        assert self.used[key] <= self.cap*bar['volume']+1e-8
                    remaining -= fill
                    available -= fill
                    child[1] -= fill
                if remaining<=total*1e-14:
                    break
            if remaining<=total*1e-14:
                break
        return dict(fills=fills,attempts=attempts)

    def release_fill(self,fill):
        if fill.get('capacity_used'):
            key = fill['capacity_asset'],fill['minute']
            self.used[key] -= fill['capacity_used']
            assert self.used[key]>=-1e-8


def allocator(pre_days,open_days,trace,exchange,dollars,start):
    original = lab.paired_portfolio
    source = inspect.getsource(original)
    changed = source
    for before,after in (
        ('        rows = [s[day] for s in sleeves]', '        prior_units = units[:]\n        rows = [s[day] for s in sleeves]'),
        ('            filled = filled and all(at_open', """            filled = filled and day not in pre_days
            if filled and volume_cap and day >= start:
                filled = all(a not in open_days.get(day, ()) for a,_,_,_,_ in requests) and all(
                    abs(q)*dollars <= volume_cap*tape[a][day]['regular'][0]['volume']
                    and tape[a][day]['regular'][0]['trades']>0 for a,q,_,_,_ in requests)
            filled = filled and all(at_open"""),
        ("        values = [u*r['nav']", "        trace[day] = prior_units,units[:]\n        values = [u*r['nav']"),
    ):
        assert changed.count(before)==1
        changed = changed.replace(before,after)
    return local_variant(original,source,changed,dict(trace=trace,pre_days=pre_days,open_days=open_days,
        volume_cap=exchange.cap,tape=exchange.minutes,dollars=dollars,start=start))


def simulate(bundle,scenario,fixed,minutes,settings,start,cohort,scales,dollars,mark):
    ex = Exchange(fixed,minutes,settings,start,scales)
    short = short_leg.short_replay(bundle,scenario,ex)
    long = long_leg.long_replay(bundle,scenario,ex)
    days = [d for d in bundle['sample'] if not cohort or d>=start]
    parts,positions = lab.pack(short,long)
    norm = [1.]*4
    if cohort:
        last = bundle['previous'][start]
        norm = [s[last]['nav'] for s in parts]
        parts = [{d:{k:s[d][k]/z for k in ('nav','before_open','low_nav','pre_notional')} for d in days}
                 for s,z in zip(parts,norm,strict=True)]
        positions = [{d:(a,q/z,p) for d,(a,q,p) in pos.items() if d>=start}
                     for pos,z in zip(positions,norm,strict=True)]
    orders = [dict(r,leg='short',gauge=s) for s in lab.GAUGES for r in short['execution_orders'][s]]
    orders.extend(r for r in long['execution_orders'] if r['gauge'] in lab.GAUGES)
    pre_days = {r['date'] for r in orders if any(f['phase']=='pre' for f in r['fills'])}
    # Ordinary orders were submitted at the prior close, so this capacity reservation is knowable at the open.
    open_days = {}
    for r in orders:
        open_days.setdefault(r['date'],set()).add(r['asset'])
    deploy = {d:[False,False] for d in days}
    for r in orders:
        if r['date'] in deploy and r['leg']=='short' and r['at_open'] and r['filled_quantity']<0:
            deploy[r['date']][lab.GAUGES.index(r['gauge'])] = True
    statuses = short['native_status']
    gates = {d:([not statuses[s][d]['close_new_allowed'] for s in lab.GAUGES],
        [bool(statuses[s][d]['pending'] and statuses[s][d]['pending']['quantity']>0) for s in lab.GAUGES])
        for d in days}
    slip = lab.champion.v2.base.SCENARIOS[scenario][1]
    fees = [lab.champion.v2.base.SHORT_FEE+slip]*2+[lab.champion.v2.base.SPOT_FEE+slip]*2
    trace = {}
    run = allocator(pre_days,open_days,trace,ex,dollars,start)
    book = run(days,parts,positions,gates,deploy,fees,fixed,mark)
    if not cohort:
        initial = next(r['nav'] for r in reversed(book['ledger']) if r['date']<start)
        dollars = CAPITAL/initial
    else:
        dollars = CAPITAL
    factors = {}
    for d,(old,new) in trace.items():
        if d < start:
            continue
        for i,gauge in enumerate((*lab.GAUGES,*lab.GAUGES)):
            leg = 'short' if i<2 else 'long'
            seed = short['seeds'][gauge] if i<2 else 1.
            for phase,units in [('pre',old),('regular',new)]:
                factors[d,leg,gauge,phase] = dollars*units[i]/(seed*norm[i])
    return book,[r for r in orders if r['date']>=start],factors,dollars


def solve(bundle,scenario,fixed,minutes,settings,start,cohort,seed_scales,dollars,mark):
    factors = seed_scales
    for iteration in range(1,len(minutes['SOXS'])+2):
        book,orders,actual,dollars = simulate(bundle,scenario,fixed,minutes,settings,start,cohort,
                                              factors,dollars,mark)
        if not settings[3] or all(math.isclose(v,factors[k],rel_tol=1e-12,abs_tol=1e-16)
                                  for k,v in actual.items()):
            return book,orders,actual,dollars,iteration
        factors = actual
    raise ValueError('PARTIAL_PORTFOLIO_UNITS_DID_NOT_RECONCILE')


def statistics(orders,scales,minutes,cap,fixed):
    out = {}
    volume = {}
    for leg in ('short','long'):
        rows = [r for r in orders if r['leg']==leg]
        delays = []
        gross = left = execution_cost = unfilled_cost = 0.
        for r in rows:
            key = (r['date'],leg,r['gauge'])
            opening = minutes[r['asset']][r['date']]['regular'][0]['time']
            size = r.get('quantity',r.get('signed_quantity'))
            reference = fixed.limit_price(r['asset'],size,r['signal_date'],r['date'])
            close = fixed.bars[r['asset']][r['date']]['close']
            gross += abs(size)*scales[(*key,'pre')]*reference
            residual = r['remaining']*scales[(*key,'regular')]
            left += abs(residual)*reference
            unfilled_cost += residual*(close-reference)
            if r['fills']:
                delays.append((r['fills'][-1]['minute']-r['fills'][0]['minute'])/60_000)
            for f in r['fills']:
                phase = 'pre' if f['minute']<opening else 'regular'
                qty = abs(f['signed_quantity'])*scales[(*key,phase)]
                execution_cost += math.copysign(qty,size)*(f['price']-reference)
                f['book_quantity'] = math.copysign(qty,size)
                if cap:
                    assert math.isclose(qty,f['physical_quantity'],rel_tol=1e-9,abs_tol=1e-8)
                    vk = r['asset'],r['date'],phase,f['minute']
                    volume[vk] = volume.get(vk,0.)+qty
        out[leg] = dict(attempts=len(rows),complete=sum(r['status']=='FILLED' for r in rows),
            missed=sum(r['price'] is None for r in rows),partial_end=sum(r['status']=='PARTIAL' for r in rows),
            multi_minute=sum(d>0 for d in delays),pre_fills=sum(any(f['phase']=='pre' for f in r['fills']) for r in rows),
            max_fill_span_minutes=max(delays,default=0.),unfilled_attempt_notional=left,
            summed_order_notional=gross,fill_price_cost_vs_signal_close=execution_cost,
            unfilled_markout_cost_at_close=unfilled_cost)
    for (asset,d,phase,minute),qty in volume.items():
        rows=minutes[asset][d][phase]
        bar=rows[(minute-rows[0]['time'])//60_000]
        assert bar['time']==minute and qty<=bar['volume']*cap+1e-7
    return out


def verify_match(a,b):
    for k in ('return_in_window','drawdown','calmar','cagr'):
        assert math.isclose(a[k],b[k],rel_tol=1e-10,abs_tol=1e-11), (k,a[k],b[k])


def check():
    short_leg.check()
    long_leg.check()
    rows = [dict(time=i*60_000,open=10.,high=12.,low=8.,close=10.,trades=1,volume=100.) for i in range(1,5)]
    minutes={'SOXS':{'b':dict(pre=rows[:2],regular=rows[2:],rates=[],funding=[])}}
    class Fixed:
        @staticmethod
        def limit_price(*_): return 10.
    scale={('b','short',g,phase):1. for g in lab.GAUGES for phase in ('pre','regular')}
    ex=Exchange(Fixed(),minutes,(0,.005,False,.01,False),'b',scale)
    first=ex.slices('SOXS',2.5,'a','b',role='short',gauge='SOXX',reducing=True)
    second=ex.slices('SOXS',2.5,'a','b',role='short',gauge='SMH',reducing=True)
    assert math.fsum(r['signed_quantity'] for r in first['fills'])==2.5
    assert math.fsum(r['signed_quantity'] for r in second['fills'])==1.5
    assert all(n<=1. for n in ex.used.values())


def run():
    root,v2 = previous.ROOT,lab.champion.v2
    ref=root/'research'/REFERENCE
    binding=v2.three.read(root/'backtest_catalog'/REFERENCE/'backtest_record.json')
    hashes={str(ref/k):binding['artifacts_sha256'][k] for k in ('protocol.json','results.json')}
    verify_hashes(hashes)
    proto,saved=(v2.three.read(ref/k) for k in ('protocol.json','results.json'))
    assert saved['protocol_sha256']==sha(ref/'protocol.json')
    verify_hashes(proto['data_visibility']['hashes'])
    frozen=lab.champion.load_bundle()
    bars,evidence,anchor=lab.price_source.load_trade_bars(frozen)
    bundle,bars,extension=continuous.extension.extend(frozen,bars)
    minutes,minute_hashes=continuous.source.load_continuous(bundle)
    fixed=lab.Execution(bars,anchor,0)
    mark=continuous.kline.marks(bundle)
    end=bundle['end']
    windows=dict(native=(FIRST,end),cohort=('2026-10-05',end))
    folder=root/'research'/dt.datetime.now(UTC).strftime('weather_v3_limit_liquidity_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(baseline=proto['baseline'],baseline_sha256=proto['baseline_sha256'],
        strategy_id=proto['strategy_id']+'-liquidity',initial_equity=CAPITAL,costs=proto['costs'],windows=windows,
        parameters=dict(cases=CASES, leg_weights=lab.TARGETS, reference_case='both_previous'),
        data_visibility=dict(end=end,from_contract=FIRST,hashes={**proto['data_visibility']['hashes'],**hashes,
            **evidence,**extension,**minute_hashes,**{m.__file__:sha(m.__file__) for m in (short_leg,long_leg)},
            str(Path(__file__)):sha(__file__)}),
        execution='完整连续合约分钟。延迟只改首次发出时间；首单空腿偏移只改开盘前一口。长腿减仓分档各半，'
                  '前收盘原价档优先，另一半有利偏移0.5%，开盘撤余量换为前收盘价。容量按合约、分钟共用，'
                  '固定优先顺序空腿先于长腿，各腿 SOXX 先于 SMH。未用印量传给后续分仓。影子 XSD 不占用。'
                  '只记正成交、严格越限价的分钟。容量约束归位净单必须在开盘共同满足，不与开盘分钟普通单抢量。'
                  '使用真实股数倍数、逐笔资金费和成交量，合约数量连续，队列以及限价处成交占比待验。'
                  '逐次重放至各时刻实际分仓单位和用于限量的单位相等，恢复套用实际分笔回补。',
        scoring='先看各自对照、四成本累计收益与收盘回撤，再看压力下的分仓余量和成交跨度。'
                '7月29日窗口前收盘继承原账本并折算15万U；10月5日队列在10月2日收盘按30/30/20/20、'
                '15万U承接原两段分仓，再承受整段隔夜变动。固定候选不优化。'))
    print('RUN',folder,flush=True)
    try:
        check()
        results={}
        for scenario in v2.base.SCENARIOS:
            sections={}
            for window,(start,last) in windows.items():
                cohort=window=='cohort'
                if cohort and scenario!='main':
                    continue
                cases={}
                baseline_scales,dollars=None,CAPITAL
                for name,settings in CASES.items():
                    book,orders,factors,dollars,passes=solve(bundle,scenario,fixed,minutes,settings,
                        start,cohort,baseline_scales,dollars,mark)
                    m=lab.metrics(book['ledger'],{window:(start,last)})[window]
                    m['final_equity']=dollars*book['ledger'][-1]['nav']
                    assert math.isclose(m['final_equity'],CAPITAL*(1+m['return_in_window']),rel_tol=1e-10)
                    if name=='base':
                        baseline_scales=factors
                        if not cohort:
                            verify_match(m,saved['results'][scenario]['both_previous']['metrics']['native'])
                    cases[name]=dict(metrics=m,execution=statistics(orders,factors,minutes,settings[3],fixed),
                                     coupling_passes=passes)
                    if scenario=='main':
                        save(folder,f'{window}_{name}_ledger.json',dict(orders=orders,book=book))
                    print(scenario,window,name,round(m['return_in_window']*100,3),passes,flush=True)
                sections[window]=cases
            results[scenario]=sections
        report(folder,results)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results))
        print('COMPLETE',folder,flush=True)
    except Exception as error:
        save(folder,'failed_run.json',dict(error=type(error).__name__,detail=str(error),
                                          protocol_sha256=sha(folder/'protocol.json')))
        raise


def report(folder,results):
    lines=['# 半导体晴雨 V3 延迟、部分成交与减仓分档','',
           '7 月 29 日和 10 月 5 日两个起点分别折算 15 万 U。金额与比例见各自队列。','',
           '|成本|窗口|方案|收益|收盘回撤|期末权益 U|最终未成／部分的尝试|','|---|---|---|---:|---:|---:|---:|']
    for cost,sections in results.items():
        for window,cases in sections.items():
            for name,row in cases.items():
                m,e=row['metrics'],row['execution']
                missed=sum(r['missed'] for r in e.values())
                partial=sum(r['partial_end'] for r in e.values())
                lines.append(f"|{cost}|{window}|{LABELS[name]}|{m['return_in_window']:.2%}|{m['drawdown']:.2%}|"
                             f"{m['final_equity']:,.0f}|{missed}／{partial}|")
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
