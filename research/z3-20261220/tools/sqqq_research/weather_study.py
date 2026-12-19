"""Three-sleeve SQQQ weather replay on observed prices and common costs."""
import datetime as dt
import math
from fractions import Fraction
from pathlib import Path
from statistics import median

from tools.data_center.storage import UTC, atomic_write, expected_sessions
from tools.sqqq_allweather import study as historical
from tools.sqqq_allweather.sleeve import simulate as historical_replay
from tools.soxs_template import weather_crash_study as crash, weather_policy, weather_signals
from tools.soxs_template.decade_credit_study import verify_hashes
from tools.soxs_template.outer_research_study import save, sha
from tools.soxs_template.soxx_pullback_inputs import prepare
from tools.soxs_template.soxx_duration_policy import total_return
from tools.soxs_template.weather_retention_study import trace_candidate
from tools.soxs_template.weather_warmup_study import EARLY as SOXS_EARLY, session, stitch, three
from .risk_search import schedule
from .study import OUTPUT, full_week_endpoints, risk_flags
from .weather_inputs import OUT, FIRST, END, SYMBOLS, digest, read
from .weather_replay import replay

MANIFEST = OUT/'20261106T075707_274342Z/manifest.json'
START = '2016-10-14'
SCALES = ('QQQ','QQQE','XLK')
TRANSFER = dict(zip(three.SYMBOLS,SCALES))
LABELS = dict(CURRENT='原周度策略',BASE='仅周度不足补空',soft='普通晴雨25%',
              one='单尺放量全平60日',two='两尺确认全平60日',three='三尺确认全平60日',
              fast='QQQ同弱MA20减25%')


def market():
    m = read(MANIFEST)
    if digest({k:v for k,v in m.items() if k!='content_sha256'})!=m['content_sha256'] or (
            m['first'],m['end'],m['symbols'])!=(FIRST,END,list(SYMBOLS)):
        raise ValueError('SQQQ_WEATHER_MANIFEST')
    hashes = {str(MANIFEST):sha(MANIFEST)}
    pages = {}
    for n,records in m['streams'].items():
        pages[n] = []
        for i,r in enumerate(records):
            path = MANIFEST.parent/f'raw/{n}_{i}.json'
            if r['path']!=f'raw/{n}_{i}.json' or sha(path)!=r['sha256']:
                raise ValueError('SQQQ_WEATHER_PAGE_HASH')
            hashes[str(path)] = r['sha256']
            body = read(path)
            if bool(body.get('next_page_token'))!=(i+1<len(records)):
                raise ValueError('SQQQ_WEATHER_PAGE_SEQUENCE')
            pages[n].append(body)
    if set(pages)!={'raw','split','actions','QQQE','XLK'}:
        raise ValueError('SQQQ_WEATHER_STREAMS')
    raw = {s:[r for page in pages['raw'] for r in page['bars'].get(s,[])] for s in SYMBOLS}
    split = {s:[r for page in pages['split'] for r in page['bars'].get(s,[])] for s in SYMBOLS}
    actions = {}
    for page in pages['actions']:
        for n,rows in page['corporate_actions'].items():
            actions.setdefault(n,[]).extend(rows)
    days = expected_sessions('us_equity',FIRST,END)
    prepared = {}
    for s in SYMBOLS:
        ca = {n:[{**r,'symbol':'SOXX'} for r in rows if r['symbol']==s] for n,rows in actions.items()}
        published = split[s]
        floor_verified = 0
        if s=='SQQQ':
            published = []
            for a,b in zip(raw[s],split[s],strict=True):
                day = a['t'][:10]
                factor = math.prod(Fraction(r['old_rate'])/Fraction(r['new_rate'])
                    for k in ('forward_splits','reverse_splits') for r in ca.get(k,[])
                    if day<r['ex_date']<=END)
                value = Fraction(str(a['v']))/factor
                if b['v']!=value and b['v']!=math.floor(value):
                    raise ValueError('SQQQ_WEATHER_VOLUME_ROUNDING')
                floor_verified+=b['v']!=value
                published.append(dict(b,v=float(value)))
        result = prepare(dict(raw={'SOXX':raw[s]},split={'SOXX':published},actions=ca),days,END)
        result['audit'].update(symbol=s,volume_floor_verified=floor_verified)
        prepared[s] = result
    d = prepared['SPY']['dividends']
    if '2016-03-18' not in d:
        d['2016-03-18'] = 1.049604
    tr = {}
    for s in ('QQQ','SPY'):
        path = SOXS_EARLY/(s+'.json')
        tr[s],early_audit = stitch(s,prepared[s],days,path,None)
        prepared[s]['audit']['early'] = early_audit
        hashes[str(path)] = sha(path)
    for s in ('QQQE','XLK'):
        data = pages[s][0]['chart']
        if data['error'] is not None or len(data['result'])!=1:
            raise ValueError('SQQQ_WEATHER_EARLY_RESPONSE')
        y = data['result'][0]
        if (y['meta']['symbol'],y['meta']['currency'],y['meta']['dataGranularity'])!=(s,'USD','1d'):
            raise ValueError('SQQQ_WEATHER_EARLY_IDENTITY')
        dates = [session(t) for t in y['timestamp']]
        expected_start = '2012-03-21' if s=='QQQE' else '2006-02-06'
        if dates!=expected_sessions('us_equity',expected_start,'2017-12-29'):
            raise ValueError('SQQQ_WEATHER_EARLY_CALENDAR:'+s)
        yclose = dict(zip(dates,y['indicators']['quote'][0]['close'],strict=True))
        observed = {r['session']:r['close'] for r in prepared[s]['bars'] if r['session']<=dates[-1]}
        scale = median(p/yclose[d] for d,p in observed.items())
        maximum = max(abs(p/(yclose[d]*scale)-1) for d,p in observed.items())
        if maximum>.002 or any(not math.isfinite(v) or v<=0 for v in yclose.values()):
            raise ValueError('SQQQ_WEATHER_EARLY_OVERLAP:'+s)
        dividends = {session(r['date']):r['amount'] for r in y['events']['dividends'].values()}
        prefix = [d for d in dates if d<=days[0]]
        pre = total_return(prefix,[dict(session=d,close=yclose[d]) for d in prefix],dividends)
        tr[s] = {d:pre[d]/pre[days[0]]*100 for d in prefix[:-1]}|prepared[s]['total_return']
        prepared[s]['audit']['early'] = dict(start=dates[0],overlap=len(observed),max_close_difference=maximum)
    return days,prepared,tr,hashes


def signal_levels(days, funds, tr):
    base,feat,ready = {},{},{}
    for s in SCALES:
        dates = list(tr[s])
        b = weather_signals.build(dates,*[{d:tr[t][d] for d in dates} for t in (s,'QQQ','SPY')],[])
        raw = {d:b['risks']['price_combined'][d] for d in days}
        base[s] = weather_policy.schedule(days,raw,'monthly')
        ready[s] = b['audit']['first_bubble_ready']
        feat[s] = crash.features(days,tr[s])
        history = funds[s]['bars']
        for i,r in enumerate(history):
            f = feat[s][r['session']]
            volume = math.fsum(x['volume'] for x in history[max(0,i-60):i])/60
            f['top'] = i>=60 and f['dd']<=.05 and r['close']<r['open'] and r['volume']>volume*(3.5 if s=='QQQE' else 2.)
    bull = True
    old = {s:{} for s in SCALES}
    for d in days:
        ratio = feat['QQQ'][d]['year_ratio']
        if ratio>1.01:
            bull=True
        elif ratio<.99:
            bull=False
        for s in SCALES:
            old[s][d] = dict(original_active=base[s][d]['active'],qqq_bull=bull)
    states = {'soft':{s:{d:.25 if v['original_active'] else 0. for d,v in old[s].items()} for s in SCALES}}
    traces = {}
    # The reused pure helper uses fixed slot names; map these slots to the three ETFs.
    for name,needed in [('one',1),('two',2),('three',3)]:
        f = {k:feat[s] for k,s in TRANSFER.items()}
        o = {k:old[s] for k,s in TRANSFER.items()}
        signal = trace_candidate(days,f,o,{},'total',needed,False)
        prefix = [d for d in days if d<='2020-03-12']
        check = trace_candidate(prefix,f,o,{},'total',needed,False)
        assert all(check[k]=={d:signal[k][d] for d in prefix} for k in TRANSFER)
        traces[name] = {s:signal[k] for k,s in TRANSFER.items()}
        states[name] = {s:{d:1. if v['extra_active'] else .25 if v['original_active'] else 0.
                           for d,v in rows.items()} for s,rows in traces[name].items()}
    states['fast'] = {s:{} for s in SCALES}
    for s in SCALES:
        active = False
        clear = 0
        for d in days:
            a,q = feat[s][d],feat['QQQ'][d]
            if a['below20'] and a['falling20'] and q['below20'] and q['falling20']:
                active,clear = True,0
            elif active:
                clear = clear+1 if a['above20'] and a['rising20'] else 0
                if clear>=(1 if old[s][d]['qqq_bull'] else 2):
                    active,clear = False,0
            states['fast'][s][d] = .25 if active or old[s][d]['original_active'] else 0.
    return states,traces,ready


def benchmark_parity():
    _,_,_,bars,_,_ = historical.load_inputs()
    flags = risk_flags(bars,full_week_endpoints(bars))
    guard = schedule(flags,'W01_03',False,2,.05)
    expected = historical_replay(bars,target=1.,borrow_pct=5.,trade_bps=3.6,guard_schedule=guard,liquidate=False)
    a = replay(bars,guard,None,.05*365/365.25,3.6)
    marks = expected[5]
    assert a['failure'] is None and len(a['ledger'])==len(marks) and len(a['fills'])==len(expected[2])
    for x,y in zip(a['ledger'],marks):
        assert x['date']==y['date'].isoformat()
        assert all(math.isclose(x[k],y[v],rel_tol=1e-10,abs_tol=1e-10) for k,v in (
            ('nav','close_nav'),('open_nav','open_nav'),('intraday_low_nav','low_nav'),('short_shares','shares')))
    for x,y in zip(a['fills'],expected[2]):
        assert (x['signal_date'],x['date'],x['reason'],round(x['quantity'],10),round(x['fee'],10))==(
            y['signal_week_close'],y['execution_open'],y['action'],y['shares_delta'],y['fee'])
    return len(marks)


def combine(sleeves):
    failed = min((a['failure']['date'] for a in sleeves.values() if a['failure']),default=None)
    rows = []
    for group in zip(*(a['ledger'] for a in sleeves.values())):
        day = group[0]['date']
        if failed and day>=failed:
            break
        assert all(r['date']==day for r in group)
        vals = {k:math.fsum(r[k] for r in group)/3 for k in (
            'nav','before_open','open_nav','intraday_low_nav','short_shares','fee','funding','distribution')}
        vals['exposure'] = math.fsum(r['exposure']*r['nav'] for r in group)/3/vals['nav']
        rows.append(dict(date=day,**vals))
    return dict(ledger=rows,failure=dict(date=failed) if failed else None)


def stats(a, left, right):
    if a['failure'] and a['failure']['date']<=right:
        return dict(status='FAILED',date=a['failure']['date'])
    rows = a['ledger']
    subset = [r for r in rows if left<=r['date']<=right]
    prior = [r for r in rows if r['date']<left]
    initial = prior[-1]['nav'] if prior else 1.
    start = prior[-1]['date'] if prior else subset[0]['date']
    peak = initial
    peak_day = start
    mdd,tail = 0.,0.
    interval = [None,None]
    for r in subset:
        tail = max(tail,1-min(r['before_open'],r['intraday_low_nav'])/peak)
        if r['nav']>peak:
            peak,peak_day = r['nav'],r['date']
        dd = 1-r['nav']/peak
        if dd>mdd:
            mdd,interval = dd,[peak_day,r['date']]
    last = subset[-1]
    span = (dt.date.fromisoformat(last['date'])-dt.date.fromisoformat(start)).days
    growth = last['nav']/initial
    cagr = math.expm1(math.log(growth)*365.25/span) if span else None
    return dict(status='PASS',cagr=cagr,total_return=growth-1,mdd=mdd,intraday=tail,
                calmar=cagr/mdd if cagr is not None and mdd else None,peak_trough=interval,
                latest_drawdown=1-last['nav']/peak,flat_days=sum(r['short_shares']==0 for r in subset))


def run():
    days,funds,tr,hashes = market()
    states,traces,ready = signal_levels(days,funds,tr)
    parity = benchmark_parity()
    candidate_path = OUTPUT/'risk_search_positive_nav/candidate.json'
    old = read(candidate_path)
    if old['parameters']!=[1.,.05,'W01_03',False,2]:
        raise ValueError('SQQQ_WEATHER_ORIGINAL_CANDIDATE_CHANGED')
    by_symbol = {s:{r['session']:r for r in funds[s]['bars']} for s in ('SQQQ','QQQ')}
    bars = [dict(date=dt.date.fromisoformat(d),SQQQ=by_symbol['SQQQ'][d]['open'],
                 SQQQ_close=by_symbol['SQQQ'][d]['close'],SQQQ_high=by_symbol['SQQQ'][d]['high'],
                 QQQ=by_symbol['QQQ'][d]['open'],QQQ_close=by_symbol['QQQ'][d]['close']) for d in days if d>=START]
    guard = schedule(risk_flags(bars,full_week_endpoints(bars)),'W01_03',False,2,.05)
    funding = float(read(three.FUNDING)['symbols']['SQQQUSDT']['annual_short_cost_rate'])
    import tools.sqqq_research.weather_replay as replay_module
    import tools.sqqq_allweather.sleeve as historical_module
    hashes.update({str(p):sha(p) for p in (candidate_path,three.FUNDING,Path(__file__),
        Path(replay_module.__file__),Path(historical_module.__file__),
        historical.OUT/'inputs/manifest.json')})
    folder = OUTPUT/'weather'/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(inputs=hashes,start=START,end=END,funding_proxy=funding,initial_weights=[1/3]*3,
        confirmation=20,maximum_full_days=60,old_close_parities=parity,bubble_ready=ready))
    save(folder,'market_audit.json',{s:f['audit'] for s,f in funds.items()})
    save(folder,'signals.json',dict(levels=states,traces=traces))
    result = {}
    next_session = dict(zip(days,days[1:]))
    for adjusted in (True,False):
        b = [dict(row,dividend=funds['SQQQ']['dividends'].get(row['date'].isoformat(),0.) if adjusted else 0.) for row in bars]
        for mode,rate,fees in [('main',funding,13.6),('stress',abs(funding),33.6)]:
            name = ('neutralized' if adjusted else 'raw')+'_'+mode
            accounts = {'CURRENT':replay(b,guard,None,rate,fees),'BASE':replay(b,None,None,rate,fees,trend=False)}
            for k,signals in states.items():
                sleeves = {s:replay(b,guard,signals[s],rate,fees,initial_level=signals[s][days[days.index(START)-1]])
                           for s in SCALES}
                assert all(next_session[f['signal_date']]==f['date'] for a in sleeves.values()
                           for f in a['fills'] if f['signal_date'])
                accounts[k] = combine(sleeves)
                if name=='neutralized_main':
                    save(folder,'sleeves/'+k+'.json',sleeves)
            result[name] = {n:dict(full=stats(a,START,END),covid=stats(a,'2020-02-19','2020-04-30'),
                year2022=stats(a,'2022-01-01','2022-12-31'),recent=stats(a,'2026-06-23',END)) for n,a in accounts.items()}
            if name=='neutralized_main':
                save(folder,'accounts.json',accounts)
            print(name+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',result)
    lines = ['# SQQQ 三尺晴雨空头','',f'评分 {START} 至 {END}。原周度策略 100% 目标、QQQ 周跌 3% 防守 5% 与两周等待。三尺为 QQQ、QQQE、XLK。',
        '普通晴雨减25%，放量确认按单尺、两尺、三尺比较。全平最长60日，原周度补空与恢复保留。',
        '主成本年化资金费净收入约0.67%、手续费3.6bp、额外滑点10bp、恢复另25bp。ETF价格为历史代理。',
        '', '|策略|年化|收盘回撤|Calmar|2020回撤|2022回撤|最近波段回撤|', '|---|---:|---:|---:|---:|---:|---:|']
    for n,v in result['neutralized_main'].items():
        f=v['full']
        primary = [f'{f["cagr"]:.2%}',f'{f["mdd"]:.2%}',f'{f["calmar"]:.3f}'] if f['status']=='PASS' else ['失败']*3
        windows = [f'{v[k]["mdd"]:.2%}' if v[k]['status']=='PASS' else '失败' for k in ('covid','year2022','recent')]
        lines.append('|'+ '|'.join([LABELS[n],*primary,*windows])+'|')
    lines += ['', '|配对场景|原周度 Calmar|三尺 Calmar|三尺年化|', '|---|---:|---:|---:|']
    for name,r in result.items():
        lines.append(f'|{name}|{r["CURRENT"]["full"]["calmar"]:.3f}|{r["three"]["full"]["calmar"]:.3f}|'
                     f'{r["three"]["full"]["cagr"]:.2%}|')
    lines += ['',f'旧经济账本复现 {parity} 个交易日。另有反向资金费、30bp 滑点及原始价格敏感性。',
        '最近波段从 2026-06-22 收盘至 11-05 收盘。所有收益和回撤为历史研究，真实保证金、资金费和成交仍待验证。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
