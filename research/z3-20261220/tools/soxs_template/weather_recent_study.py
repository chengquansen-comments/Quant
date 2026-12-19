"""Extend the frozen weather research through the latest completed session."""
import datetime as dt
import math
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.data_center.sources import upstream
from tools.data_center.storage import UTC, atomic_write, expected_sessions
from . import weather_policy, weather_signals
from .decade_credit_study import verify_hashes
from .decade_inputs import macro_rows
from .macro_breadth_inputs import load as load_panel
from .ml_models import predict
from .ml_study import feature_bundle, joblib, with_threshold
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .tail_state_study import digest
from .weather_recent_inputs import END, MODEL, OUT, OVERLAP, SYMBOLS
from .weather_retention_study import trace_candidate
from .weather_warmup_study import EARLY, STATE as WARMUP, stitch, three
from .weather_mixed_study import PREVIOUS as CRASH, crash, replay
from .weather_three_inputs import load_snapshot

SNAPSHOT = OUT/'20261106T074241_011668Z/manifest.json'
SEALED = three.ROOT/'research/weather_retention_20261106T073623_848399Z'
WAVE = '2026-06-22'
CUT = three.END
LABELS = dict(CURRENT='CURRENT',original='原晴雨25%',mixed='上一轮分级回补',all_total60='三尺确认，全平最多60日')
FIELDS = ('o','h','l','c','v')


def raw_day(r):
    stamp = dt.datetime.fromisoformat(r['t'].replace('Z','+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('WEATHER_RECENT_UNAWARE_BAR')
    return stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat()


def snapshot():
    m = three.read(SNAPSHOT)
    identity = {k:v for k,v in m.items() if k!='content_sha256'}
    if digest(identity)!=m['content_sha256'] or (m['start'],m['end'],m['symbols'])!=(OVERLAP,END,list(SYMBOLS)):
        raise ValueError('WEATHER_RECENT_MANIFEST')
    hashes = {str(SNAPSHOT):sha(SNAPSHOT)}
    output = {}
    for r in m['responses']:
        n = r['name']
        if n in output or n not in (*m['macro'],'raw','split','actions') or r['status']!=200:
            raise ValueError('WEATHER_RECENT_SOURCE_UNAVAILABLE:'+n)
        path = SNAPSHOT.parent/'raw'/(n+'.json')
        if r['path']!='raw/'+n+'.json' or sha(path)!=r['sha256']:
            raise ValueError('WEATHER_RECENT_RESPONSE_HASH:'+n)
        hashes[str(path)] = r['sha256']
        output[n] = three.read(path)
    if set(output)!=set(m['macro'])|{'raw','split','actions'}:
        raise ValueError('WEATHER_RECENT_RESPONSE_SET')
    for n in ('raw','split','actions'):
        if output[n]['next_page_token']:
            raise ValueError('WEATHER_RECENT_INCOMPLETE_PAGE:'+n)
    if any(set(output[n]['bars'])!=set(SYMBOLS) for n in ('raw','split')):
        raise ValueError('WEATHER_RECENT_SYMBOL_SET')
    return output,hashes


def extend_market(days, prices, dividends, old_raw, payload):
    overlap_days = expected_sessions('us_equity',OVERLAP,END)
    new_days = [d for d in overlap_days if d>CUT]
    actions = payload['actions']['corporate_actions']
    audits = {}
    raw = dict(old_raw)
    for s in SYMBOLS:
        projected = {mode:{'SOXX':payload[mode]['bars'][s]} for mode in ('raw','split')}
        projected['actions'] = {kind:[{**r,'symbol':'SOXX'} for r in rows if r['symbol']==s]
                                for kind,rows in actions.items()}
        audited = three.prepare(projected,overlap_days,END)
        effective = audited['audit']['effective_splits']
        scale = math.prod(Fraction(r['old_rate'])/Fraction(r['new_rate']) for r in effective if r['ex_date']>CUT)
        fresh_raw = projected['raw']['SOXX']
        old = {raw_day(r):r for r in old_raw[s] if raw_day(r)>=OVERLAP}
        conflicts = [dict(date=d,fields=[k for k in FIELDS if r[k]!=old[d][k]])
                     for r in fresh_raw if (d:=raw_day(r))<=CUT and any(r[k]!=old[d][k] for k in FIELDS)]
        if any(k!='v' for conflict in conflicts for k in conflict['fields']):
            raise ValueError('WEATHER_RECENT_OVERLAP_PRICE_CONFLICT:'+s)
        new_bars = []
        for r in audited['bars']:
            if r['session']>CUT:
                new_bars.append(dict(session=r['session'],
                    **{k:r[k]/float(scale) for k in ('open','high','low','close')},
                    volume=r['volume']*float(scale)))
        if [r['session'] for r in new_bars]!=new_days:
            raise ValueError('WEATHER_RECENT_NEW_SESSIONS:'+s)
        if any(r['ex_date']<=CUT for r in effective):
            raise ValueError('WEATHER_RECENT_UNEXPECTED_PRIOR_SPLIT:'+s)
        new_distributions = {d:v/float(scale) for d,v in audited['dividends'].items() if d>CUT}
        prices[s] = prices[s]+new_bars
        dividends[s] = {**dividends[s],**new_distributions}
        raw[s] = old_raw[s]+[r for r in fresh_raw if raw_day(r)>CUT]
        audits[s] = dict(overlap=len(overlap_days)-len(new_days),appended=len(new_days),
            frozen_overlap_volume_conflicts=conflicts,split_events=effective,
            close_exchange=audited['bars'][-1]['close'],close_old_units=prices[s][-1]['close'],
            new_distributions=new_distributions)
    return days+new_days,raw,audits


def append_returns(index, rows, distributions):
    result = dict(index)
    closes = {r['session']:r['close'] for r in rows}
    prev = CUT
    for day in (r['session'] for r in rows if r['session']>CUT):
        result[day] = result[prev]*(closes[day]+distributions.get(day,0.))/closes[prev]
        prev = day
    return result


def forecast_extension(days, ends, prices, raw, series, payload):
    panel = load_panel(three.PANEL)
    combined = {n:{**v,'metadata':panel['series'][n]['metadata']} for n,v in series.items()}
    sources = {}
    for n,data in payload.items():
        if n in ('raw','split','actions'):
            continue
        newer = macro_rows(data,OVERLAP,END)['rows']
        previous = {r['date']:r['value'] for r in combined[n]['rows']}
        rows = [r for r in newer if r['date']>CUT]
        sources[n] = dict(last=data['observations'][-1]['date'],last_valid=newer[-1]['date'],
            appended=len(rows),overlap_revisions=[r['date'] for r in newer
                if r['date'] in previous and previous[r['date']]!=r['value']])
        combined[n] = {**combined[n],'rows':combined[n]['rows']+rows}
    features = feature_bundle(days,prices,combined,raw,0)
    model = joblib.load(MODEL)
    old = three.read(three.PRIOR/'predictions.json')[three.CURRENT]['0']
    threshold = three.read(three.PRIOR/'threshold_choices.json')[three.CURRENT]['2026']['threshold']
    latest = sorted(d for d in ends if d>CUT)
    parity_dates = sorted(d for d in old if d.startswith('2026-'))[-6:]
    reproduced = with_threshold(predict(model,features,parity_dates),threshold,'2026-01-01')
    if not all(all(math.isclose(row[k],old[d][k],rel_tol=1e-11,abs_tol=1e-12)
        for k in ('gate_gain','cut_gain','tail_loss')) and row['threshold']==old[d]['threshold']
        for d,row in reproduced.items()):
        raise ValueError('WEATHER_RECENT_FROZEN_MODEL_PARITY')
    extra = with_threshold(predict(model,features,latest),threshold,'2026-01-01')
    missing = {d:[c for c in model['columns'] if features['rows'][d].get(c) is None] for d in latest}
    return {**old,**extra},dict(new=extra,missing_model_features=missing,
                                frozen_predictions_reproduced=parity_dates,sources=sources)


def metrics(account, bars, days):
    risk = crash.window(account,bars,days[days.index(WAVE)+1],END)
    if risk['status']!='PASS':
        return risk
    recent = [r for r in account['ledger'] if r['date']>=WAVE]
    current = recent[-1]
    peak = max(recent,key=lambda r:r['nav'])
    former = [r for r in recent if r['date']<=CUT]
    prior_nav = former[-1]['nav']
    return dict(**risk,latest_drawdown=1-current['nav']/peak['nav'],latest_peak=peak['date'],
        peak_nav=peak['nav'],latest_nav=current['nav'],latest_exposure=current['exposure'],
        wave_return=current['nav']/recent[0]['nav']-1,
        drawdown_at_old_cut=1-prior_nav/max(r['nav'] for r in former),
        extension_return=current['nav']/prior_nav-1,flat_sessions=sum(r['short_shares']==0 for r in recent))


def run():
    old_days,_,old_ends,prices,dividends,_,series,hashes = three.inputs(three.ETF,three.PANEL)
    verify_hashes(three.read(SEALED/'protocol.json')['inputs'])
    prices,dividends = dict(prices),dict(dividends)
    _,raw_core = three.load_inputs(three.ETF)
    old_raw = dict(raw_core['raw'])
    prices['SOXX'] = three.prepare(raw_core,old_days)['bars']
    issuer = three.read(three.XSD.parent/'issuer_dividends.json')
    for s,path in [('XSD',three.XSD),('SMH',three.SMH)]:
        fund,checked = three.prepare_sleeve(path,s,old_days)
        three.verify_issuer(fund,issuer[s],old_days)
        prices[s],dividends[s] = fund['bars'],fund['dividends']
        old_raw[s] = load_snapshot(path,s)[0]['raw']['SOXX']
        hashes.update(checked)
    spy = dict(dividends['SPY'],**{'2016-03-18':1.049604})
    market_tr = {s:stitch(s,dict(bars=prices[s],dividends=spy if s=='SPY' else dividends[s]),
                          old_days,EARLY/(s+'.json'),None)[0] for s in ('QQQ','SPY')}
    warmed_state = three.read(WARMUP)
    warmed = Path(warmed_state['report']).parent
    risk_prefix = {}
    for s in three.SYMBOLS:
        p = warmed/f'signals/{s}.json'
        hashes[str(p)] = warmed_state['artifacts'][str(p)]
        frame = three.read(p)
        market_tr[s],risk_prefix[s] = frame['total_return'],frame['risk']
    payload,checked = snapshot()
    hashes.update(checked)
    days,raw,market_audit = extend_market(old_days,prices,dividends,old_raw,payload)
    bars = [dict(date=r['session'],**{k:r[k] for k in ('open','high','low','close')}) for r in prices['SOXS']]
    datetimes = [dt.date.fromisoformat(d) for d in days]
    ends = {d.isoformat() for d,_ in upstream('soxs_monitor_indicators').weeks_from_dates(
        datetimes,{d:r['close'] for d,r in zip(datetimes,bars)})}
    assert {d for d in ends if d<=CUT}==set(old_ends)
    for s,tr in market_tr.items():
        market_tr[s] = append_returns(tr,prices[s],dividends[s])
    risk = {}
    for s in three.SYMBOLS:
        full = sorted(market_tr[s])
        bundle = weather_signals.build(full,*[{d:market_tr[t][d] for d in full} for t in (s,'QQQ','SPY')],[])
        risk[s] = {d:bundle['risks']['price_combined'][d] for d in days}
        assert {d:risk[s][d] for d in old_days}==risk_prefix[s]
    fpath = CRASH/'signal_features.json'
    f = three.read(fpath)
    sector = {}
    for s in three.SYMBOLS:
        current = crash.features(days,market_tr[s])
        rows = prices[s]
        for i in range(len(old_days),len(rows)):
            r = rows[i]
            average = math.fsum(x['volume'] for x in rows[i-60:i])/60
            current[r['session']]['top'] = (current[r['session']]['dd']<=.05 and r['close']<r['open']
                and r['volume']>average*(3.5 if s=='XSD' else 2.))
        sector[s] = {**f['sector'][s],**{d:current[d] for d in days if d>CUT}}
    q = {**f['QQQ'],**{d:v for d,v in crash.features(days,market_tr['QQQ']).items() if d>CUT}}
    _,base = crash.risk_stream(days,risk,sector,q,'top_to_year','rebound')
    _,year = crash.risk_stream(days,risk,sector,q,'year','rebound')
    strict = trace_candidate(days,sector,base,year,'total',3,False)
    signal_path = SEALED/'signals/all_total60.json'
    frozen_trace = three.read(signal_path)
    assert all({d:strict[s][d] for d in old_days}==frozen_trace[s] for s in three.SYMBOLS)
    pred,forecast_audit = forecast_extension(days,ends,prices,raw,series,payload)
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dividends['SOXS'],pred,(funding*365.25/365,.001))
    cases = {'CURRENT':current}
    for n,trace in [('original',{s:{d:dict(v,extra_active=False,combined=v['original_active'])
                                    for d,v in rows.items()} for s,rows in base.items()}),
                    ('mixed',base),('all_total60',strict)]:
        cases[n] = three.combine({s:three.sleeve_account(
            replay(bars,ends,price,dividends['SOXS'],pred,trace[s],funding,.001)[0]) for s in three.SYMBOLS})
    for n,a in cases.items():
        reference = SEALED/f'accounts/{n}.json'
        expected = three.read(reference)
        actual = export_account(a,True,funding)
        assert expected['ledger']==[r for r in actual['ledger'] if r['date']<=CUT]
        assert expected['fills']==[r for r in actual['fills'] if r['execution_date']<=CUT]
        hashes[str(reference)] = sha(reference)
    for path in (MODEL,fpath,signal_path,Path(__file__),three.FUNDING,three.PRIOR/'predictions.json',
                 three.PRIOR/'threshold_choices.json',EARLY/'QQQ.json',EARLY/'SPY.json'):
        hashes[str(path)] = sha(path)
    verify_hashes(hashes)
    folder = three.ROOT/'research'/('weather_recent_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(inputs=hashes,end=END,wave_anchor=WAVE,cost=0.001,funding_proxy=funding,
                                    prefix_ledger_and_fills_exact=True))
    save(folder,'data_audit.json',dict(market=market_audit,forecast=forecast_audit))
    for n,a in cases.items():
        save(folder,f'accounts/{n}.json',export_account(a,True,funding))
    summary = {n:metrics(a,bars,days) for n,a in cases.items()}
    strong_days = {s:sum(r['extra_active'] for d,r in strict[s].items() if WAVE<=d<=END) for s in three.SYMBOLS}
    save(folder,'results.json',dict(end=END,wave_start=WAVE,cases=summary,three_latest={s:strict[s][END] for s in three.SYMBOLS},
        strong_days_in_wave=strong_days,
        soxs_close=market_audit['SOXS']['close_exchange'],soxx_close=market_audit['SOXX']['close_exchange']))
    lines = ['# 晴雨三尺近期回撤','',f'从 {WAVE} 收盘至美东 {END} 完整收盘。沿用上一轮主成本和原始历史账本。',
        '', '|方案|区间收益|最大收盘回撤|峰值→谷值|截至末日回撤|期末空头敞口|',
        '|---|---:|---:|---|---:|---:|']
    for n,x in summary.items():
        if x['status']!='PASS':
            lines.append(f'|{LABELS[n]}|账户失败|—|—|—|—|')
            continue
        dd = x['close']
        interval = f'{dd["peak"]} → {dd["trough"]}' if dd['drawdown'] else '—'
        lines.append(f'|{LABELS[n]}|{x["wave_return"]:.2%}|{dd["drawdown"]:.2%}|{interval}|'
                     f'{x["latest_drawdown"]:.2%}|{x["latest_exposure"]:.2f}×|')
    strict_summary = summary['all_total60']
    if strict_summary['status']=='PASS':
        lines += ['', f'三尺确认版在旧截止日的回撤为 {strict_summary["drawdown_at_old_cut"]:.2%}，'
            f'新增窗口收益为 {strict_summary["extension_return"]:.2%}。波段内三尺强防守天数为 '
            + '、'.join(f'{s} {n} 日' for s,n in strong_days.items())+'。']
    lines += ['', '市场输入、拆股、续跑模型和不利价回撤见数据审计与结果 JSON。最新周未完成，周度策略仍以此前完整周信号为准。',
        '回测沿用 ETF 价格与固定资金费代理。宏观采用已有的可见日期近似。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
