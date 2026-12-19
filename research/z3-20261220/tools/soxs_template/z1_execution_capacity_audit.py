"""Reconstruct Z1's V7 native ordinary order sizing and test observed tape capacity."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
from datetime import datetime, timezone
from io import BytesIO, TextIOWrapper
from math import fsum, isclose
from pathlib import Path
from statistics import median
from urllib.request import urlopen
from zipfile import ZipFile

from tools.data_center.storage import atomic_write
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import ROOT, save, sha


STUDY = 'z1-execution-capacity'
SOURCE = 'z1-independent-falsification_20261129T131809_284244Z'
GAUGES = ('SOXX', 'SMH')
LAYOUT = tuple((leg, g) for leg in ('short', 'long') for g in GAUGES)
ASSET = 'SOXSUSDT'
MINUTE = 60000
CAPS = (.005, .01, .02, .05, 1.)
CAPITAL_CASES = ('compound', 100_000, 1_000_000, 10_000_000)
URL = 'https://data.binance.vision/data/futures/um/daily/aggTrades'


def infer_seeds(book, first, end):
    """Recover seed normalization from within-sleeve position changes, independent of adds to sleeve capital."""
    market = book['market']
    days = sorted(market)
    native = [d for d in days if first <= d <= end]
    prev = dict(zip(days[1:], days))
    changes = defaultdict(float)
    for order in book['orders']:
        if order['leg']=='short' and order['gauge'] in GAUGES and first < order['date'] <= end:
            changes[order['date'],order['gauge']] += fsum(f['signed_quantity'] for f in order['fills'])
    seeds, evidence = {}, {}
    for gauge in GAUGES:
        i = LAYOUT.index(('short',gauge))
        rows=[]
        for day in native[1:]:
            then = market[prev[day]]['closed'][i]
            now = market[day]['closed'][i]
            if any(a not in (None,'SOXS') for a,_ in (then,now)):
                raise ValueError(f'unexpected short sleeve asset {day}/{gauge}')
            delta = now[1]-then[1]
            raw = changes[day,gauge]
            if abs(delta)<=1e-11 and abs(raw)<=1e-8:
                continue
            if delta==0 or raw/delta<=0:
                raise ValueError(f'unexplained short sleeve change {day}/{gauge}')
            rows.append(dict(date=day,normalized_delta=delta,recorded_delta=raw,inferred_seed=raw/delta))
        if len(rows)<2:
            raise ValueError(f'insufficient seed evidence {gauge}')
        seed = median(r['inferred_seed'] for r in rows)
        if not all(isclose(r['inferred_seed'],seed,rel_tol=1e-10) for r in rows):
            raise ValueError(f'nonconstant short normalization {gauge}')
        seeds[gauge]=seed
        evidence[gauge]=dict(seed=seed,reconciled_change_days=len(rows),rows=rows,
                             max_relative_residual=max(abs(r['inferred_seed']/seed-1) for r in rows))
    return seeds,evidence,prev


def reconstruct(book, z1_daily, tape, first, end):
    seeds, evidence, prev = infer_seeds(book,first,end)
    market = book['market']
    overlay = {r['date']:r for r in book['book']['ledger']}
    z1 = {r['day']:r for r in z1_daily}
    stored = defaultdict(list)
    volumes = {}
    for f in tape['checked']:
        stored[f['asset'],f['minute']].append(f)
        if f['traded_bar'] is not None:
            high,low,volume=f['traded_bar']
            key=f['asset'],f['minute']
            data=(high,low,volume)
            if key in volumes and volumes[key]!=data:
                raise ValueError(f'inconsistent official bar {key}')
            volumes[key]=data
    fills=[]
    independent_open=defaultdict(float)
    for order in book['orders']:
        day=order['date']
        if not first<=day<=end:
            continue
        prior=prev[day]
        if prior not in z1:
            raise ValueError(f'missing Z1 valuation before {day}')
        role,gauge=order['leg'],order['gauge']
        i=LAYOUT.index((role,gauge))
        seed=seeds[gauge] if role=='short' else 1.
        for f in order['fills']:
            if f.get('minute') is None or not f['signed_quantity']:
                continue
            phase=f['phase']
            if phase not in ('pre','regular') or order['asset']!='SOXS':
                raise ValueError(f'unexpected native scope {phase}/{order["asset"]}')
            inner=market[day]['prior_units' if phase=='pre' else 'units'][i]
            outer=overlay[prior if phase=='pre' else day]['units']
            scale=z1[prior]['v7']/overlay[prior]['nav']
            qty=f['signed_quantity']/seed*inner*outer*scale
            if phase=='pre':
                independent_open[day]+=f['signed_quantity']/seed*inner
            fills.append(dict(date=day,prior_close=prior,side='buy' if qty>0 else 'sell',gauge=gauge,leg=role,
                asset=order['asset'],minute=f['minute'],phase=phase,price=f['price'],limit=f['limit'],
                raw_fill_qty=f['signed_quantity'],inner_units=inner,v7_outer_units=outer,z1_v7_scale=scale,
                compound_qty=qty,weight_v7=z1[prior]['v7']/z1[prior]['nav'],z1_equity=z1[prior]['nav']))
    if len(fills)!=tape['n'] or len(fills)!=sum(map(len,stored.values())):
        raise ValueError('missing simulated fills in source or audit tape')
    for key,taped in stored.items():
        planned=[f for f in fills if (f['asset'],f['minute'])==key]
        lhs=sorted((f['date'],f['price'],f['raw_fill_qty']) for f in planned)
        rhs=sorted((f['session'],f['price'],f['signed_quantity']) for f in taped)
        if lhs!=rhs:
            raise ValueError(f'fill differs from parent tape {key}')
    errors={}
    for day in sorted(d for d in market if first < d <= end):
        expected=market[prev[day]]['close_signed_quantity']['SOXS']+independent_open[day]
        actual=market[day]['open_signed_quantity']['SOXS']
        errors[day]=abs(actual-expected)
        if not isclose(actual,expected,rel_tol=1e-9,abs_tol=1e-10):
            raise ValueError(f'SOXS opening inventory differs {day}/{actual}/{expected}')
    return fills,volumes,dict(short_seed_calibration=evidence,grouped_opening_check_days=len(errors),
        grouped_opening_error_max=max(errors.values()))


def minute_groups(fills):
    result=defaultdict(list)
    for f in fills:
        result[f['asset'],f['minute']].append(f)
    if any(len({f['side'] for f in fs})>1 for fs in result.values()):
        raise ValueError('unresolved simultaneous opposing orders')
    return result


def load_prints(folder, groups, cached=None, archives_only=False):
    dates=defaultdict(set)
    for _,stamp in groups:
        dates[datetime.fromtimestamp(stamp/1000,timezone.utc).date().isoformat()].add(stamp)
    raw=folder/'market_inputs'
    raw.mkdir(exist_ok=True)

    def load(work):
        day, stamps = work
        name=f'{ASSET}-aggTrades-{day}.zip'
        address=f'{URL}/{ASSET}/{name}'
        target=cached/name if cached is not None else None
        if target is not None and target.is_file():
            payload=target.read_bytes()
            path=target
        else:
            if archives_only:
                raise FileNotFoundError(f'Official archive unavailable in downloaded cache: {name}')
            with urlopen(address,timeout=25) as response:
                payload=response.read()
            path=raw/name
            atomic_write(path,payload)
        with ZipFile(BytesIO(payload)) as z:
            members=z.namelist()
            if len(members)!=1:
                raise ValueError('unexpected aggregate archive layout')
            out={t:[] for t in stamps}
            for row in csv.reader(TextIOWrapper(z.open(members[0]),encoding='utf-8',newline='')):
                if not row[0].isdigit():
                    continue
                stamp=int(row[5]); stamp=stamp//1000 if stamp>10**14 else stamp
                minute=stamp//MINUTE*MINUTE
                if minute in out:
                    price=float(row[1]); qty=float(row[2]); maker=row[6].lower()
                    if min(price,qty)<=0 or maker not in ('true','false'):
                        raise ValueError(f'invalid trade {row[0]}')
                    out[minute].append((price,qty,maker=='true'))
        return dict(url=address,sha256=sha(path),path=str(path)),out

    records,prints,issues={},{},{}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures={pool.submit(load,w):w for w in dates.items()}
        for f,(day,_) in futures.items():
            try:
                record,data=f.result()
                records[day]=record
                prints.update(data)
            except Exception as exc:
                issues[day]=f'{type(exc).__name__}: {exc}'
    return prints,records,issues


def scaled_quantity(fill, capital):
    return abs(fill['compound_qty'])*(1. if capital=='compound' else capital/fill['z1_equity'])


def fill_with_print_budget(orders, prints, cap, capital, maker_only):
    buy=orders[0]['side']=='buy'
    # The tightest price consumes first. This is a favorable allocation across equal-priority sleeves.
    orders=sorted(orders,key=lambda f:f['limit']*(1 if buy else -1))
    supply=[[p,qty*cap] for p,qty,is_maker_buy in prints if not maker_only or is_maker_buy==buy]
    filled_qty=filled_value=0.
    for f in orders:
        need=scaled_quantity(f,capital)
        for entry in supply:
            if not need:
                break
            price,left=entry
            if buy and price>f['limit']+1e-10 or not buy and price<f['limit']-1e-10:
                continue
            fill=min(need,left)
            need-=fill
            entry[1]-=fill
            filled_qty+=fill
            filled_value+=fill*f['price']
    return filled_qty,filled_value


def audit_groups(groups, bar_volumes, prints):
    rows=[]
    for (asset,stamp),orders in sorted(groups.items()):
        bar=bar_volumes.get((asset,stamp))
        tape=prints.get(stamp)
        printed=fsum(x[1] for x in tape) if tape is not None else None
        close_stamp=datetime.fromtimestamp(stamp/1000,timezone.utc).isoformat()
        # Where feeds differ, give the published-minute upper bound the larger value.
        # The limit-qualified bound still uses only observed aggregate prints.
        volumes=[n for n in (bar[2] if bar is not None else None,printed) if n is not None]
        volume=max(volumes) if volumes else None
        mismatch=(bar is not None and printed is not None and not isclose(bar[2],printed,rel_tol=.001,abs_tol=.01))
        for capital in CAPITAL_CASES:
            q=fsum(scaled_quantity(f,capital) for f in orders)
            value=fsum(scaled_quantity(f,capital)*f['price'] for f in orders)
            proportions={}
            for cap in CAPS:
                if tape is None:
                    raw=min(1.,volume*cap/q) if volume is not None else None
                    proportions[str(cap)]=dict(all_prints_quantity_share=raw,eligible_prints_quantity_share=None,
                        eligible_prints_notional_share=None,passive_side_quantity_share=None)
                    continue
                a,b=fill_with_print_budget(orders,tape,cap,capital,False)
                m,_=fill_with_print_budget(orders,tape,cap,capital,True)
                proportions[str(cap)]=dict(all_prints_quantity_share=min(1.,volume*cap/q),eligible_prints_quantity_share=a/q,
                    eligible_prints_notional_share=b/value,passive_side_quantity_share=m/q)
            rows.append(dict(asset=asset,minute=stamp,minute_utc=close_stamp,session=orders[0]['date'],capital=capital,
                source_fills=len(orders),side=orders[0]['side'],nav_before=orders[0]['z1_equity'],
                quantity=q,notional=value,matched_minute_volume=volume,ohlc_source_present=bar is not None,
                ohlc_volume=bar[2] if bar is not None else None,volume_sources_differ=mismatch,
                trade_source_present=tape is not None,aggregate_print_volume=printed,
                share_of_all_prints=q/volume if volume else None,capacity=proportions))
    return rows


def summarize(rows):
    out={}
    for capital in CAPITAL_CASES:
        bucket=[r for r in rows if r['capital']==capital]
        observed=[r for r in bucket if r['share_of_all_prints'] is not None]
        bycap={}
        for cap in CAPS:
            key=str(cap)
            all_rows=[r for r in bucket if r['capacity'][key]['all_prints_quantity_share'] is not None]
            flags=[r for r in bucket if r['capacity'][key]['eligible_prints_notional_share'] is not None]
            bycap[key]=dict(minutes_partial_or_missed_total=sum(r['share_of_all_prints']>cap+1e-12 for r in all_rows),
                minutes_partial_or_missed_eligible_prints=sum(r['capacity'][key]['eligible_prints_quantity_share']<1-1e-10 for r in flags),
                minutes_with_traded_price_check=len(flags),
                notional_share_at_eligible_prices=(fsum(r['notional']*r['capacity'][key]['eligible_prints_notional_share'] for r in flags)
                    /fsum(r['notional'] for r in flags)) if flags else None,
                share_of_all_sample_notional_when_missing_minutes_simulated_unfilled=(fsum(r['notional']*r['capacity'][key]['eligible_prints_notional_share'] for r in flags)
                    /fsum(r['notional'] for r in bucket)),
                fraction_capped_by_passive_side=(fsum(r['notional']*r['capacity'][key]['passive_side_quantity_share'] for r in flags)
                    /fsum(r['notional'] for r in flags)) if flags else None)
        peak=max((r['share_of_all_prints'] for r in observed),default=None)
        amount=100_000 if capital=='compound' else capital
        out[str(capital)]=dict(minutes=len(bucket),volumes_known=len(observed),volume_sources_differ=[r['minute_utc'] for r in bucket if r['volume_sources_differ']],
            price_tape_known=sum(r['trade_source_present'] for r in bucket),
            missing_execution_minutes=[r['minute_utc'] for r in bucket if not r['trade_source_present']],
            max_required_share=peak,necessary_known_volume_only_capital_upper_bound={str(cap):amount*cap/peak for cap in CAPS} if peak else None,
            worst_minutes=sorted(observed,key=lambda r:-r['share_of_all_prints'])[:5],capacity=bycap)
    return out


def report(result):
    lines=['# Z1 晴雨 V7 原生交易容量复核','',
        '利用冻结账本的两条空腿逐日持仓变化恢复标准化初始资本，再把每笔模拟成交换算成 Z1 资金规模对应的合约数量。',
        '隔夜按前一收盘的外层份额和当天归位前的子账户份额，常规时段按当天归位后的两层份额。相同分钟内合并两条子账户需求。',
        '用币安合约实际聚合成交检查全部成交量和限价可接受成交量。百分比限额为条件模拟。模型没有真实报单回报、排队位置或库存反馈。',
        '固定十万、百万及千万场景保持同一天 Z1 分配权重，仅替换估值资金规模。', '',
        '|成本|资金场景|分钟数|实际量覆盖|交易逐笔覆盖|峰值总量比|需求超过全分钟量|1%限额部分或无成交|1%限价名义完成率|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for case,content in result['scenarios'].items():
        for capital,r in content['summary'].items():
            label={'compound':'十万本金历史复利','100000':'固定十万','1000000':'固定百万','10000000':'固定千万'}[capital]
            o=r['capacity']['1.0'];c=r['capacity']['0.01']
            frac=c['share_of_all_sample_notional_when_missing_minutes_simulated_unfilled']
            lines.append(f"| {case} | {label} | {r['minutes']} | {r['volumes_known']} | {r['price_tape_known']} | {r['max_required_share']:.2%} | "
                         f"{o['minutes_partial_or_missed_total']} | {c['minutes_partial_or_missed_total']} | {frac:.2%} |")
    lines += ['', '1% 限价名义完成率使用全部应成交名义为分母，缺逐笔证据时模拟未成交。该结果允许事后分配同一分钟内所有可接受成交量，是条件化的容量上限诊断。',
        '两条官方数据口径存在成交量不一致的分钟，原数值及差异保存在数量明细。全分钟硬性上限使用两源较大值，限价成交限额仍使用聚合逐笔。',
        '保持原始复利路径的线性缩放时，初始十万乘以参与率后除以已知分钟峰值需求比，得到仅由已知全分钟量决定的必要资本上界。实际限价、缺失分钟、最小名义和队列可能给出更低上界。',
        '已纳入原生普通单的资金规模证据仍不涵盖 ETF 代理段、组合层划拨、券商保证金、借券与排队。成交差额没有回灌冻结策略净值。', '',
        f"逐笔档案 {len(result['trade_archives'])} 日。缺档记录 {len(result['archive_failures'])} 日，保留原分钟证据和未核实状态。"]
    return '\n'.join(lines)+'\n'


def run(cached=None, archives_only=False):
    origin=ROOT/'research'/SOURCE
    original=read_json(origin/'results.json')
    original_digest=sha(origin/'protocol.json')
    if original['protocol_sha256']!=original_digest:
        raise ValueError('parent protocol differs')
    sources={str(origin/n):original['artifacts_sha256'][n] for n in (
        'v7_input_export.json','native_tape_results.json','outer_main_daily.json','outer_stress_daily.json')}
    verify_hashes(sources)
    scope=read_json(origin/'protocol.json')['data_visibility']
    first,end=scope['contract_start'],scope['as_of']
    folder=ROOT/'research'/f'{STUDY}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S_%fZ}'
    folder.mkdir(parents=True,exist_ok=False)
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline='z1_v1.0.0',
        source_run=SOURCE,source_protocol_sha256=original_digest,source_results_sha256=sha(origin/'results.json'),
        windows={'native':[first,end]}, initial_equity=100_000,
        data_visibility=dict(hashes=sources,as_of=end,trade_archive=URL),
        parameters=dict(capital_scenarios=CAPITAL_CASES,participation=CAPS,asset=ASSET),
        execution='固定历史普通成交时点。用两条原生空腿逐日持仓变化还原份额归一化，按前收盘资金比例换算当日数量。'
                  '同分钟同币种合并。以逐笔可接受成交量比例分配，先紧限价。缺档计为未核实；可核实执行名义上限时按零计。',
        archives_only=archives_only,prior_cache=str(cached) if cached is not None else None,
        tape_reconciliation='全分钟容量采用官方 K 线与聚合交易较大值。限价容量只计可观察到的聚合成交，保留两源差异。',
        scoring='已观察样本。区分 100% 成交量硬性不可能和其他参与率条件。没有队列或实际仓位反馈，不能推算实盘净值。'))
    digest=sha(folder/'protocol.json')
    print(folder,flush=True)
    try:
        tape=read_json(origin/'native_tape_results.json')['scenarios']
        books=read_json(origin/'v7_input_export.json')
        prepared={}
        print_keys={}
        for case,book in books.items():
            f,b,e=reconstruct(book,read_json(origin/f'outer_{case}_daily.json'),tape[case],first,end)
            g=minute_groups(f)
            prepared[case]=(f,b,e,g)
            print_keys.update(g)
        prints,archived,issues=load_prints(folder,print_keys,cached,archives_only)
        cases={}
        for case,(f,b,e,g) in prepared.items():
            rows=audit_groups(g,b,prints)
            save(folder,f'quantity_ledger_{case}.json',dict(reconciliation=e,fills=f,minute_groups=rows))
            cases[case]=dict(summary=summarize(rows),quantity_reconciliation=e)
        result=dict(strategy_id=STUDY,protocol_sha256=digest,scenarios=cases,
                    trade_archives=archived,archive_failures=issues,
                    quantity_ledger_sha256={c:sha(folder/f'quantity_ledger_{c}.json') for c in cases},
                    code_sha256=sha(Path(__file__)))
        save(folder,'results.json',result)
        atomic_write(folder/'report.md',report(result).encode())
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cached-archives',type=Path)
    parser.add_argument('--archives-only',action='store_true')
    args=parser.parse_args()
    run(args.cached_archives,args.archives_only)
