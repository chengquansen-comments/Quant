"""Backfill observed ETF closes for the three-sleeve SOXS signal warmup."""
import datetime as dt
import math
from pathlib import Path
from statistics import median
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC, atomic_write, canonical, expected_sessions
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account, total_return
from .weather_study import cells
from . import weather_policy, weather_signals
from . import weather_three_study as three

EARLY = three.ROOT/'weather_warmup_inputs/early_20261106'
STATE = three.ROOT/'research_states/weather_warmup_v1.json'
FIRST = '2006-02-06'
SMH_FIRST = '2011-12-21'
OVERLAP_END = '2017-12-29'
REFERENCE_2021 = '2021-01-05'
SYMBOLS = (*three.SYMBOLS, 'QQQ', 'SPY')


def session(timestamp):
    return dt.datetime.fromtimestamp(timestamp,UTC).astimezone(ZoneInfo('America/New_York')).date().isoformat()


def yahoo_snapshot(path, symbol):
    chart = three.read(path)['chart']
    if chart['error'] is not None or len(chart['result'])!=1:
        raise ValueError('WEATHER_WARMUP_CHART_RESPONSE')
    data = chart['result'][0]
    meta = data['meta']
    if meta['symbol']!=symbol or meta['currency']!='USD' or meta['dataGranularity']!='1d':
        raise ValueError('WEATHER_WARMUP_CHART_IDENTITY')
    start = SMH_FIRST if symbol=='SMH' else FIRST
    days = [session(ts) for ts in data['timestamp']]
    closes = {d:c for d,c in zip(days,data['indicators']['quote'][0]['close'],strict=True) if d>=start}
    expected = expected_sessions('us_equity',start,OVERLAP_END)
    if [d for d in days if d>=start]!=expected or any(
            not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0 for v in closes.values()):
        raise ValueError('WEATHER_WARMUP_CHART_CALENDAR_OR_PRICE:'+symbol)
    events = data.get('events',{})
    dividends = {}
    for event in events.get('dividends',{}).values():
        day,amount = session(event['date']),event['amount']
        if day<start:
            continue
        if day not in closes or day in dividends or not math.isfinite(amount) or amount<0:
            raise ValueError('WEATHER_WARMUP_CHART_DIVIDEND:'+symbol)
        dividends[day] = amount
    splits = {session(e['date']):e['denominator']/e['numerator'] for e in events.get('splits',{}).values()}
    return closes,dividends,splits,sum(d<start for d in days)


def state_street_history(path):
    ns = {'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    history = {'XSD':{},'SPY':{}}
    cusips = {'XSD':'78464A862','SPY':'78462F103'}
    with ZipFile(path) as book:
        strings = [''.join(s.itertext()) for s in ET.fromstring(book.read('xl/sharedStrings.xml'))]
        sheet = ET.fromstring(book.read('xl/worksheets/sheet1.xml'))
    for row in sheet.findall('x:sheetData/x:row',ns):
        values = {c.attrib['r'].rstrip('0123456789'):strings[int(v.text)] if c.get('t')=='s' else v.text
                  for c in row if (v:=c.find('x:v',ns)) is not None}
        symbol = values.get('B')
        if symbol not in history:
            continue
        day = dt.datetime.strptime(values['D'],'%m/%d/%Y').date().isoformat()
        if not FIRST<=day<=OVERLAP_END:
            continue
        if values['C']!=cusips[symbol] or day in history[symbol]:
            raise ValueError('WEATHER_WARMUP_ISSUER_IDENTITY')
        history[symbol][day] = sum(float(values.get(k) or 0) for k in 'GHI')
    return history


def stitch(symbol, recent, days, early_path, issuer):
    close,divs,splits,excluded = yahoo_snapshot(early_path,symbol)
    anchor = days[0]
    bars = recent['bars']
    distributions = recent['dividends']
    overlap = [d for d in days if d<=OVERLAP_END]
    newer = {b['session']:b['close'] for b in bars}
    scale = median(newer[d]/close[d] for d in overlap)
    price_error = max(abs(newer[d]/(close[d]*scale)-1) for d in overlap)
    return_error = max(abs((newer[d]+distributions.get(d,0.))/newer[p] -
                           (close[d]+divs.get(d,0.))/close[p]) for p,d in zip(overlap,overlap[1:]))
    seam_error = abs(newer[anchor]/(close[anchor]*scale)-1)
    if (price_error>.002 or return_error>.002 or seam_error>.0005 or
            set(overlap)&(set(distributions)^set(divs))):
        raise ValueError(f'WEATHER_WARMUP_OVERLAP:{symbol}:{price_error}:{return_error}:{seam_error}')
    early = [d for d in close if d<=anchor]
    chosen = {d:v for d,v in divs.items() if d<anchor}
    provider_only = {}
    if issuer is not None:
        exact = {d:v*math.prod(f for ex,f in splits.items() if ex>d) for d,v in issuer.items()
                 if early[0]<=d<anchor}
        provider_only = {d:v for d,v in chosen.items() if d not in exact}
        expected_extra = {'2010-09-17':.0525} if symbol=='XSD' else {}
        if (not set(exact)<=set(early) or provider_only!=expected_extra or
                any(abs(chosen[d]-exact[d])>.00051 for d in chosen.keys()&exact.keys())):
            raise ValueError('WEATHER_WARMUP_EARLY_DIVIDEND_MISMATCH:'+symbol)
        chosen = {**exact,**provider_only}
    historical = total_return(early,[dict(session=d,close=close[d]) for d in early],chosen)
    new = total_return(days,bars,distributions)
    joined = {d:v/historical[anchor]*new[anchor] for d,v in historical.items() if d<anchor}
    joined.update(new)
    full_days = list(joined)
    return joined,dict(start=full_days[0],prefix_sessions=len(early)-1,overlap_sessions=len(overlap),
        bubble_ready=full_days[1260],later_close_per_earlier_close=scale,maximum_close_relative_error=price_error,
        maximum_daily_total_return_difference=return_error,anchor_relative_error=seam_error,
        issuer_early_dividends=issuer is not None,early_dividends=len(chosen),earlier_ticker_rows_excluded=excluded,
        provider_only_distributions=provider_only,
        provider_only_factors={d:1+v/close[d] for d,v in provider_only.items()},splits=splits)


def run():
    days,bars,ends,prices,dividends,*_,frozen = three.inputs(three.ETF,three.PANEL)
    _,raw = three.load_inputs(three.ETF)
    recent = {'SOXX':three.prepare(raw,days)}
    issuer_path = three.XSD.parent/'issuer_dividends.json'
    issuer = three.read(issuer_path)
    issuer_book = three.XSD.parent/issuer['XSD']['evidence']
    verify_hashes({str(issuer_book):issuer['XSD']['sha256']})
    distributions = state_street_history(issuer_book)
    distributions['SMH'] = {'2012-12-24':.3500,'2013-12-23':.3295,'2014-12-22':.3160,'2015-12-21':.5705}
    for symbol,path in [('XSD',three.XSD),('SMH',three.SMH)]:
        recent[symbol],hashes = three.prepare_sleeve(path,symbol,days)
        three.verify_issuer(recent[symbol],issuer[symbol],days)
        frozen.update(hashes)
    for s in ('QQQ','SPY'):
        recent[s] = dict(bars=prices[s],dividends=dict(dividends[s]))
    spy_day = '2016-03-18'
    spy_supplement = distributions['SPY'][spy_day]
    assert spy_day not in recent['SPY']['dividends'] and spy_supplement==1.049604
    recent['SPY']['dividends'][spy_day] = spy_supplement
    values,audits = {},{}
    for s in SYMBOLS:
        path = EARLY/(s+'.json')
        values[s],audits[s] = stitch(s,recent[s],days,path,distributions.get(s))
        frozen[str(path)] = sha(path)
    ready = max(audits[s]['bubble_ready'] for s in three.SYMBOLS)
    previous = three.read(three.STATE)
    old_result = Path(previous['report']).parent/'results.json'
    frozen[str(old_result)] = previous['artifacts'][str(old_result)]
    verify_hashes({str(old_result):frozen[str(old_result)]})
    old = three.read(old_result)['scenarios']
    for path in (issuer_path,issuer_book,three.FUNDING,three.PRIOR/'predictions.json',three.STATE):
        frozen[str(path)] = sha(path)
    rate = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    costs = dict(main=(rate,.001),stress=(rate*2,.003))
    sources = {str(p):sha(p) for p in Path(__file__).parent.glob('*.py')}
    protocol = dict(version='weather-warmup-v1',inputs=frozen,source_hashes=sources,score_start=three.START,
        score_end=three.END,full_warmup=ready,signal='price_combined',cut=.25,release='monthly',
        weights=[1/3]*3,costs=costs,delays=three.DELAYS,
        early_source='Yahoo Finance market closes and distributions, cross-checked with issuer data and SIP',
        smh_identity_source='https://www.vaneck.com/globalassets/home/media/managedassets/library/assets/press-releases-archive/market-vectors_-exchange-offers-for-holdrs-expire.pdf',
        spy_issuer_supplement={spy_day:spy_supplement})
    pid = three.digest(protocol)
    if STATE.exists():
        state = three.read(STATE)
        prior_protocol = three.read(Path(state['report']).parent/'protocol.json')
        verify_hashes({**prior_protocol['source_hashes'],**prior_protocol['inputs'],**state['artifacts']})
        if three.digest({**protocol,'source_hashes':prior_protocol['source_hashes']})!=state['protocol_id']:
            raise ValueError('WEATHER_WARMUP_PROTOCOL_CHANGED')
        print('ALREADY_COMPLETED '+state['report'],flush=True)
        return
    folder = three.ROOT/'research'/('weather_warmup_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    save(folder,'protocol.json',protocol)
    save(folder,'input_audit.json',audits)
    risk = {}
    prefix_checks = 0
    for s in three.SYMBOLS:
        dates = list(values[s])
        def signals(ds):
            return weather_signals.build(ds,*[{d:values[t][d] for d in ds} for t in (s,'QQQ','SPY')],[])
        bundle = signals(dates)
        assert bundle['audit']['first_bubble_ready']==audits[s]['bubble_ready']
        for boundary in ('2017-12-29','2021-01-05'):
            ds = [d for d in dates if d<=boundary]
            short = signals(ds)
            assert short['rows']=={d:bundle['rows'][d] for d in ds}
            prefix_checks += 1
        risk[s] = {d:bundle['risks']['price_combined'][d] for d in days}
        if audits[s]['provider_only_factors']:
            alternate = {d:v*math.prod(f for ex,f in audits[s]['provider_only_factors'].items() if d<ex)
                         for d,v in values[s].items()}
            no_disputed_cash = weather_signals.build(dates,alternate,
                {d:values['QQQ'][d] for d in dates},{d:values['SPY'][d] for d in dates},[])
            assert all(no_disputed_cash['risks']['price_combined'][d]==risk[s][d] for d in days)
        save(folder,'signals/'+s+'.json',dict(audit=bundle['audit'],risk=risk[s],
            total_return=values[s],schedule=weather_policy.schedule(days,risk[s],'monthly')))
    price = three.relative_features(days,prices,ends)
    forecasts = three.read(three.PRIOR/'predictions.json')[three.CURRENT]
    scenarios = {}
    parities = 0
    for adj in ('neutralized','raw_price'):
        neutral = adj=='neutralized'
        dv = dividends['SOXS'] if neutral else {}
        scenarios[adj] = {}
        for lag in map(str,three.DELAYS):
            scenarios[adj][lag] = {}
            for cost,(fund,slip) in costs.items():
                current,_ = three.baseline_replay('CURRENT_ML',bars,ends,price,dv,forecasts[lag],(fund*365.25/365,slip))
                old_current = old[adj][lag][cost]['CURRENT']
                original = Path(previous['report']).parent/old_current['account_path']
                verify_hashes({str(original):previous['artifacts'][str(original)]})
                assert export_account(current,neutral,fund)==three.read(original)
                parities+=1
                unit = {s:weather_policy.replay(bars,ends,price,dv,forecasts[lag],risk[s],fund,slip)[0] for s in three.SYMBOLS}
                sleeves = {s:three.sleeve_account(a) for s,a in unit.items()}
                combined = three.combine(sleeves)
                cases = {'CURRENT':current, **unit, 'THREE':combined}
                summary = {n:three.summarize(a,ends,ready) for n,a in cases.items()}
                for n,a in cases.items():
                    previous_window = three.period_metrics(a,ends,REFERENCE_2021,three.END) if a['status']=='PASS_PRICE_PROXY' else summary[n]['full']
                    if 'borrow_charges' in previous_window:
                        previous_window['funding_proxy_charges'] = previous_window.pop('borrow_charges')
                    summary[n]['from_2021'] = previous_window
                scenarios[adj][lag][cost] = summary
                if neutral and lag=='0' and cost=='main':
                    for n,a in {'CURRENT':current,**sleeves,'THREE':combined}.items():
                        save(folder,'accounts/'+n+'.json',export_account(a,neutral,fund))
                    drawdowns = {n:{label:three.drawdown_dates(cases[n],d) for label,d in
                        [('full',three.START),('ready',ready),('from_2021',REFERENCE_2021)]} for n in ('CURRENT','THREE')}
                print(f'{adj} lag={lag} {cost} complete',flush=True)
    verify_hashes({**sources,**frozen})
    result = dict(scenarios=scenarios,drawdowns=drawdowns,ready=ready,
        current_full_parities=parities,signal_prefix_checks=prefix_checks,
        smh_incomplete_days=sum(three.START<=d<ready for d in days))
    save(folder,'results.json',result)
    main = scenarios['neutralized']['0']['main']
    prior = old['neutralized']['0']['main']
    lines = ['# 晴雨三尺使用早期实价预热', '',
        f'SOXX、XSD、QQQ、SPY 从 {FIRST} 补早期实际收盘。SMH 从 {SMH_FIRST} 起使用现行基金交易行情。',
        f'完整评分仍为 {three.START} 至 {three.END}。三尺五年预热共同起点为 {ready}，承接实际仓位和净值。',
        f'SMH 在评分期最初 {result["smh_incomplete_days"]} 日只能启用已可计算的半年相对规则。各尺独立持有 SOXS，入险回补 25%，月首解除。',
        '主成本沿用年化名义资金费 4.8783508%、单边额外滑点 10bp、手续费 3.6bp、原恢复额外 25bp。',
        '', '|策略|十年 年化/回撤/Calmar|全预热后 年化/回撤/Calmar|2021起 年化/回撤/Calmar|',
        '|---|---|---|---|']
    for name in three.LABELS:
        lines.append('|'+ '|'.join([three.LABELS[name],*[' / '.join(cells(main[name][w])) for w in ('full','ready','from_2021')]])+'|')
    lines += ['|上轮三尺（仅2016年起行情）|'+' / '.join(cells(prior['THREE']['full']))+'|—|'+' / '.join(cells(prior['THREE']['ready']))+'|',
        '', '|指标|实际首日|新增早期交易日|五年指标首日|收盘差异上限|',
        '|---|---|---:|---|---:|']
    for s,a in audits.items():
        lines.append(f'|{s}|{a["start"]}|{a["prefix_sessions"]}|{a["bubble_ready"]}|{a["maximum_close_relative_error"]*10000:.2f}bp|')
    lines += ['', '早期来源为 Yahoo Finance 历史市场收盘。2016—2017 共 503 个交易日与后段 SIP 数据交叉核对。',
        'XSD、SPY 分配款参照 State Street 历史表，SMH 参照 VanEck。SPY 2016-03-18 发行方分配款补入新信号。',
        'XSD 2010-09-17 有一笔仅供应商表记录的分配款。剔除该笔重算，2016 起交易输入的风控信号完全一致。',
        '16 个成本、公司行动与原 ML 额外延迟场景见 results.json。历史成交价格及资金费为 SOXS 代理。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    artifacts = {str(p):sha(p) for p in folder.rglob('*') if p.is_file()}
    atomic_write(STATE,canonical(dict(protocol_id=pid,report=str(folder/'report.md'),artifacts=artifacts)))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
