"""Research completed SOXX and SOXL four-hour warnings on the frozen V6 book."""

from bisect import bisect_right
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import argparse
import gzip
from http.client import IncompleteRead
import json
import math
import os
from pathlib import Path
from statistics import mean, median
from types import FunctionType
from urllib.error import URLError
from zoneinfo import ZoneInfo

from tools.data_center.sources import credentials, upstream
from tools.data_center.storage import UTC, atomic_write, canonical
from . import d1_inputs as sip, d1_multiframe_study as multiframe
from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct
from . import weather_v6_top_persistence as previous
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


v6, prior, early, volume = previous.v6, previous.prior, previous.early, previous.volume
STUDY = 'weather_v6_four_hour_top'
SOURCE = 'weather_v6_top_persistence_20261126T144434_688416Z'
SIP_START = '2016-09-01'
NY = ZoneInfo('America/New_York')
HALF = 30*direct.MIN
FOUR = 8*HALF
PARAMETERS = dict(short_peak=5, long_peak=10, close_near=.98, high_proximity=.997,
                  heat_rsi=60., heat_z=1., rsi_floor=48., rsi_drop=3., z_drop=.35,
                  turnover_bars=20, turnover_multiple=1.30, wick_ratio=.40,
                  distribution_position=.40, daily_confirm_sessions=2)
CONTROLS = ('v6','left75_5','break_volume','high_div','momentum')
CASES = {
    'soxx_fade': ('SOXX 4 小时高位动能衰减', 'sip_fade', .90, 3, False),
    'soxx_div': ('SOXX 4 小时试探高点背离', 'sip_div', .90, 3, False),
    'soxx_vol': ('SOXX 4 小时放量冲高回落', 'sip_volume', .90, 3, False),
    'soxx_context': ('SOXX 日线高位 + 4 小时转弱', 'sip_daily_high', .90, 3, False),
    'daily_only': ('只用日线动能或顶背离对照', 'union', .90, 3, False),
    'daily_and_four': ('日线预警 + 最近两日 4 小时确认', 'daily_and_four', .90, 3, False),
    'daily_or_four': ('日线预警或日线高位 + 4 小时转弱', 'daily_or_four', .90, 3, False),
    'four_then_confirm': ('4 小时高位预警 0.90，日线确认 0.75', 'sip_daily_high', .90, 3, True),
    'perp_latest': ('SOXL 隔夜最后一根 4 小时转弱', 'perp_latest', .90, 3, False),
    'perp_any': ('SOXL 隔夜任一根 4 小时转弱', 'perp_any', .90, 3, False),
    'perp_confirm': ('日线预警 + SOXL 隔夜 4 小时确认', 'perp_confirm', .90, 3, False),
}


def sip_spans(end):
    start = datetime.fromisoformat(SIP_START)
    stop = datetime.fromisoformat(end)+timedelta(days=1)
    while start<stop:
        month = start.month+6
        right = datetime(start.year+(month-1)//12,(month-1)%12+1,1)
        yield start.date().isoformat(), (min(stop,right)-timedelta(days=1)).date().isoformat()
        start = right


def capture_soxx(folder, end, reuse):
    project = Path(__file__).resolve().parents[2]
    config = credentials(project/'config.agent.yaml')
    auth = tuple(config.get(k) for k in ('APCA_API_KEY_ID','APCA_API_SECRET_KEY'))
    if not all(auth):
        raise ValueError('SOXX SIP market-data credentials unavailable')
    if config.get('proxy'):
        os.environ['HTTPS_PROXY'] = config['proxy']
    alpaca = upstream('broad_universe')
    request = local_variant(sip.query, 'limit=10000', 'limit=1500')

    def get(bounds):
        start, stop = bounds
        path = folder/'inputs'/f'soxx_sip_{start}_{stop}.json.gz'
        reused = reuse/path.name if reuse is not None else None
        first, last = start+'T00:00:00Z', stop+'T23:59:59Z'
        if reused is not None and reused.is_file():
            raw = reused.read_bytes()
            payload = json.loads(gzip.decompress(raw))
        else:
            for attempt in range(4):
                try:
                    payload = request(alpaca,auth,['SOXX'],'30Min',first,last)
                    break
                except (IncompleteRead, URLError, TimeoutError, json.JSONDecodeError):
                    if attempt==3:
                        raise
            raw = gzip.compress(canonical(payload),mtime=0)
        expected = dict(symbols='SOXX',timeframe='30Min',start=first,end=last,feed='sip',adjustment='split')
        if any(payload['request'].get(k)!=v for k,v in expected.items()) or payload['pages'][-1].get('next_page_token'):
            raise ValueError('Wrong identity or incomplete SOXX SIP archive')
        atomic_write(path,raw)
        return [r for page in payload['pages'] for r in page['bars'].get('SOXX',[])], (str(path),sha(path))

    raw, evidence = [], {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for rows,(name,digest) in pool.map(get,sip_spans(end)):
            raw.extend(rows)
            evidence[name] = digest
    minutes = {}
    for row in raw:
        stamp = int(datetime.fromisoformat(row['t'].replace('Z','+00:00')).timestamp()*1000)
        if stamp in minutes or stamp%HALF or float(row['v'])<=0:
            raise ValueError('Invalid or duplicated SOXX SIP half-hour bar')
        sip.bar_prices(row)
        minutes[stamp] = dict(open=float(row['o']), high=float(row['h']), low=float(row['l']),
                              close=float(row['c']), volume=float(row['v']))
    return minutes,evidence


def combine(rows, stamp, slot):
    return dict(time=stamp, slot=slot, open=rows[0]['open'], high=max(r['high'] for r in rows),
        low=min(r['low'] for r in rows), close=rows[-1]['close'], volume=math.fsum(r.get('volume',0.) for r in rows))


def sip_four_hours(raw, end):
    sessions = direct.mark_inputs.schedule(SIP_START,end)
    bars, expected = [], 0
    by_day = defaultdict(list)
    for day,(opening,close) in sessions.items():
        local = datetime.fromtimestamp(opening/1000,NY)
        for hour in (8,12):
            start = int(local.replace(hour=hour,minute=0,second=0,microsecond=0).timestamp()*1000)
            stop = start+FOUR
            if stop>close:
                continue
            expected += 1
            booked = list(range(start,stop,HALF))
            if not all(t in raw for t in booked if t>=opening):
                raise ValueError(f'Missing SOXX regular half-hour in four-hour window {day}/{hour}')
            rows = [raw[t] for t in booked if t in raw]
            bar = combine(rows, stop, hour)
            bars.append(bar)
            by_day[day].append(stop)
    assert len(bars)==expected
    return bars, by_day


def binance_four_hours(end, evidence):
    calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS,end)
    raw_close = calendar[direct.LAST][1]
    final = calendar[end][1]
    slots = [f'2026-{m:02d}' for m in range(7,11)]+[f'2026-11-{d:02d}' for d in range(1,21)]
    bars5, opens = {}, {}
    for slot in slots:
        _,rows,hashes = direct.mark_inputs._archive('SOXL',slot,None)
        if any(evidence.get(k)!=v for k,v in hashes.items()):
            raise ValueError(f'Unsealed SOXL mark archive {slot}')
        observed = [r for r in rows if r['time']<raw_close]
        multiframe.accumulate(bars5,observed)
        opens.update({r['time']:r['open'] for r in observed if r['time']%FOUR==0})
    path = v6.V5.ROOT/'reports/v5_indicator_20261125_inputs/fresh_5m_marks.json'
    if evidence[str(path)]!=sha(path):
        raise ValueError('Unsealed recent SOXL 5-minute marks')
    new = read_json(path)['assets']['SOXL']
    assert [r[0] for r in new]==list(range(raw_close,final,basis.FIVE))
    bars5.update({r[0]+basis.FIVE:tuple(float(r[k]) for k in (2,3,4)) for r in new})
    opens.update({r[0]:float(r[1]) for r in new if r[0]%FOUR==0})
    start = min(bars5)-basis.FIVE
    assert list(bars5)==list(range(start+basis.FIVE,final+1,basis.FIVE))
    output = []
    for close in range((start//FOUR+1)*FOUR,final+1,FOUR):
        rows = [bars5[t] for t in range(close-FOUR+basis.FIVE,close+1,basis.FIVE)]
        output.append(dict(time=close,slot=close//FOUR%6,open=opens[close-FOUR],high=max(r[0] for r in rows),
                           low=min(r[1] for r in rows),close=rows[-1][2],volume=0.))
    return output,calendar


def four_hour_flags(bars, *, use_volume):
    p = PARAMETERS
    technical = basis.technicals({(i+1)*basis.FIVE:r['close'] for i,r in enumerate(bars)})
    turnover = defaultdict(lambda:deque(maxlen=p['turnover_bars']))
    output = {}
    for i, x in enumerate(bars):
        v = turnover[x['slot']]
        dollars = x['volume']*x['close']
        lively = use_volume and len(v)==p['turnover_bars'] and dollars>=p['turnover_multiple']*median(v)
        if use_volume:
            v.append(dollars)
        if (i-p['long_peak']+1)*basis.FIVE not in technical:
            continue
        now, prev, prev2 = (technical[(i-j+1)*basis.FIVE] for j in range(3))
        fast = [technical[(i-j+1)*basis.FIVE] for j in range(1,p['short_peak']+1)]
        recent = bars[i-p['long_peak']:i]
        zone = x['close']/max(b['close'] for b in recent)>=p['close_near'] and x['close']>=mean(b['close'] for b in recent)
        hot = max(b['rsi'] for b in fast)>=p['heat_rsi'] or max(b['z'] for b in fast)>=p['heat_z']
        fade = (max(b['rsi'] for b in fast)-now['rsi']>=p['rsi_drop'] or max(b['z'] for b in fast)-now['z']>=p['z_drop'])
        momentum = zone and hot and fade and now['hist']<prev['hist']<prev2['hist'] and now['rsi']>=p['rsi_floor']
        j = max(range(i-p['long_peak'],i-p['short_peak']),key=lambda n:bars[n]['high'])
        high = max(b['high'] for b in recent[-p['short_peak']:])
        divergence = (zone and hot and fade and x['high']>=max(bars[j]['high'],p['high_proximity']*high)
                      and now['hist']<technical[(j+1)*basis.FIVE]['hist'] and now['hist']<prev['hist'])
        span = x['high']-x['low']
        churn = (lively and zone and hot and fade and now['hist']<prev['hist'] and span>0
                 and (x['high']-max(x['open'],x['close']))/span>=p['wick_ratio']
                 and (x['close']-x['low'])/span<=p['distribution_position'])
        output[x['time']] = dict(fade=momentum,div=divergence,volume=churn,any=momentum or divergence or churn)
    return output


def context(bundle, sip_signals, by_day, perp, calendar):
    days, previous_day = bundle['sample'], bundle['previous']
    signals = previous.annotate(bundle['market'],bundle['days'])
    times = sorted(perp)
    diagnostic = {}
    checked = set()
    for day in days:
        prior_day = previous_day[day]
        s = signals[prior_day]
        used = by_day[prior_day]
        assert used and all(t in sip_signals for t in used)
        checked.add(prior_day)
        present = [sip_signals[t] for t in used]
        preceding = by_day.get(previous_day[prior_day],[])
        recent = [sip_signals[t] for t in preceding+used if t in sip_signals]
        daily = s['union']
        s.update(sip_fade=any(h['fade'] for h in present),sip_div=any(h['div'] for h in present),
                 sip_volume=any(h['volume'] for h in present),sip_daily_high=s['near_high'] and any(h['any'] for h in present),
                 daily_and_four=daily and any(h['any'] for h in recent))
        s['daily_or_four'] = daily or s['sip_daily_high']
        s.update(perp_latest=False,perp_any=False,perp_confirm=False)
        if day>=v6.V5.FIRST:
            opening = calendar[day][0]
            left = bisect_right(times,calendar[prior_day][1])
            right = bisect_right(times,opening)
            seen = times[left:right]
            assert seen and all(calendar[prior_day][1]<t<=opening for t in seen)
            s['perp_latest'] = s['near_high'] and perp[seen[-1]]['any']
            s['perp_any'] = s['near_high'] and any(perp[t]['any'] for t in seen)
            s['perp_confirm'] = daily and any(perp[t]['any'] for t in seen)
            diagnostic[day] = dict(soxx_completed=used,soxx_warning=[t for t in used if sip_signals[t]['any']],
                                   soxl_completed=seen,soxl_warning=[t for t in seen if perp[t]['any']])
    assert len(checked)==len(days)
    return signals,diagnostic


def replay(bundle, windows, costs, signals, reference):
    dates, earlier = bundle['sample'],bundle['previous']
    events = reference['drawdown_dates']
    outcomes = {}
    for cost, terms in costs.items():
        baseline, _, rows, _, plans, *_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
        rows_out = {}
        for case in (*CONTROLS,*CASES):
            book, changes = baseline,{}
            if case!='v6':
                _, marker, cap, hold, staged = CASES.get(case,early.CASES.get(case))
                plan = early.staged_plans if staged else volume.sized_plans
                targets, changes = plan(dates,earlier,plans,signals,marker,cap,hold)
                book = v6.V5.capped_replay(dates,rows,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
            if book['status']!='ok':
                raise ValueError(f'V6 replay failed {cost}/{case}')
            metrics = prior.score_replay(book['ledger'],windows)
            if case in CONTROLS:
                old = reference['scenarios'][cost][case]
                assert metrics==old['metrics'] and changes==old['changes']
            rows_out[case] = dict(metrics=metrics,changes=changes,costs=book['costs'],
                coverage=previous.coverage(book['ledger'],baseline['ledger'],events,windows))
        outcomes[cost] = rows_out
        print('DONE',cost,flush=True)
    return outcomes


def run(reuse=None):
    root = v6.V5.ROOT
    _, source, reference, evidence = bound(root,SOURCE)
    record, _, path = load_active(v6.ACTIVE,version=v6.VERSION)
    if source['baseline_sha256']!=sha(path):
        raise ValueError('The V6 research baseline changed')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    hash_protocol = None
    print('RUN',folder,flush=True)
    try:
        end = record['through_date']
        with ThreadPoolExecutor(max_workers=3) as pool:
            daily_task = pool.submit(v6.load_bundle)
            sip_task = pool.submit(capture_soxx,folder,end,reuse)
            perp_task = pool.submit(binance_four_hours,end,evidence)
            raw, added = sip_task.result()
            perp_bars,calendar = perp_task.result()
            bundle = daily_task.result()
        evidence.update(added)
        verify_hashes(evidence)
        windows, costs = source['windows'],source['costs']
        save(folder,'protocol.json',dict(strategy_id=STUDY,source_run=SOURCE,baseline=v6.VERSION,
            baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=source['initial_equity'],
            data_visibility=dict(as_of=end,hashes=evidence,contract_from=v6.V5.FIRST,
                signal='SOXX SIP 30分钟成交合成美东08–12与12–16两根4小时，保留08点后可见盘前成交，长周末和无成交时段不补价。'
                       '早收盘的非完整块不用。SOXL合约用完整的UTC 4小时连续标记价，含周末；该支只用于真实合约段。'),
            parameters=dict(indicators=prior.PARAMETERS,thresholds=PARAMETERS,controls=CONTROLS,cases=CASES,
                            gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
            execution='SOXX只消费上一常规盘收前完成的信息。SOXL隔夜支允许次开前最后或任一根已完成4小时，'
                      '只作用于次开盘资金倍数，不回填前收盘挂单。降至0.90倍最多3日，日线确认组合可再降至0.75倍。'
                      '保留原挂单、复利、成本与开盘170%约束。次开份额调整包含SPY。',
            scoring='同窗对比四成本收益回撤、5%回撤日覆盖，以及提前1–10日命中。ETF代理与真实合约分开，固定历史窗口。'))
        hash_protocol = sha(folder/'protocol.json')
        bars,by_day = sip_four_hours(raw,end)
        sip_flags = four_hour_flags(bars,use_volume=True)
        mark_flags = four_hour_flags(perp_bars,use_volume=False)
        signals,diagnostic = context(bundle,sip_flags,by_day,mark_flags,calendar)
        # A prediction for the earlier row is invariant to appending subsequent four-hour bars.
        for source_bars, flags, with_volume in ((bars,sip_flags,True),(perp_bars,mark_flags,False)):
            part = source_bars[:len(source_bars)//2]
            assert four_hour_flags(part,use_volume=with_volume)=={t:r for t,r in flags.items() if t<=part[-1]['time']}
        audit_cases = {**{k:early.CASES[k] for k in CONTROLS},**CASES}
        audit_fn = FunctionType(early.early_audit.__code__,{**early.early_audit.__globals__,'CASES':audit_cases})
        audit,warnings,events = audit_fn(bundle['sample'],bundle['previous'],bundle['market']['SOXX'],signals,windows,bundle['days'])
        assert events==reference['drawdown_dates']
        outcomes = replay(bundle,windows,costs,signals,reference)
        publish(folder,hash_protocol,windows,outcomes,audit,warnings,diagnostic,{'soxx':len(bars),'soxl':len(perp_bars)})
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=hash_protocol,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,outcomes,audit,warnings,diagnostic,bar_counts):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
        windows=windows,scenarios=outcomes,event_study=audit,warning_dates=warnings,native_timing=diagnostic,counts=bar_counts))
    lines = ['# V6 四小时逃顶信号', '',
             '|方案|全期年化|全期 Calmar|真实合约收益|真实合约最大收盘回撤|压力合约收益|合约回撤日覆盖|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for key,row in outcomes['main'].items():
        title = (CASES.get(key) or early.CASES[key])[0]
        m = row['metrics']
        risk = outcomes['stress'][key]['metrics']['native']
        cover = row['coverage']['native']
        lines.append(f'|{title}|{m["full"]["cagr"]:.2%}|{m["full"]["calmar"]:.2f}|'
            f'{m["native"]["return_in_window"]:.2%}|{m["native"]["drawdown"]:.2%}|{risk["return_in_window"]:.2%}|'
            f'{len(cover["covered_drawdowns"])}/{cover["drawdowns_in_window"]}|')
    lines.extend(['','|信号|全周期命中／预警|提前中位数|合约命中／预警|','|---|---:|---:|---:|'])
    for key,a in audit['full'].items():
        native = audit['native'][key]
        lines.append(f'|{key}|{a["hit_warnings"]}/{a["scorable_warnings"]}|{a["median_lead"] or "—"}|'
                     f'{native["hit_warnings"]}/{native["scorable_warnings"]}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse-inputs',type=Path)
    run(parser.parse_args().reuse_inputs)
