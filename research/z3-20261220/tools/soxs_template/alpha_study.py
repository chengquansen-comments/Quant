"""Cash-flow audit, 72 light-risk/recovery variants and frozen forward watchlist."""
import argparse
import collections
import copy
import datetime as dt
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import urllib.parse

import numpy as np

from tools.data_center.storage import Store,UTC,atomic_write,canonical,load_bars,coverage
from tools.data_center.alpaca import latest_session
from tools.data_center.sources import upstream,credentials
from . import engine,research
from .monitor import ROOT,DATA,Evidence,market_audit
from .alpha_account import simulate,adjusted_dividends
from .alpha_controls import features,calibrate,controller,risks
from .strict_search import COSTS,MAIN

INPUTS=ROOT/'alpha_inputs'


def collect():
    now=dt.datetime.now(UTC);end=latest_session(now);keys=credentials('H:/Quant/config.agent.yaml')
    if keys.get('proxy'):
        os.environ['HTTP_PROXY']=keys['proxy'];os.environ['HTTPS_PROXY']=keys['proxy']
    queries={
        'corporate':('https://data.alpaca.markets/v1/corporate-actions',dict(symbols='SOXS,SOXX,QQQ,SPY',
            types='cash_dividend,forward_split,reverse_split',start='2016-10-13',
            end=(dt.date.fromisoformat(end)+dt.timedelta(days=120)).isoformat(),limit=1000,sort='asc')),
        'raw_prices':('https://data.alpaca.markets/v2/stocks/bars',dict(symbols='SOXS,SOXX',timeframe='1Day',
            start='2016-10-13T00:00:00Z',end=(dt.date.fromisoformat(end)+dt.timedelta(days=1)).isoformat()+'T00:00:00Z',
            adjustment='raw',feed='sip',limit=10000))}
    manifest=dict(end=end,cached_at=now.isoformat(),process_date_buffer_days=120)
    for name,(base,params) in queries.items():
        url=base+'?'+urllib.parse.urlencode(params)
        payload=upstream('broad_universe').request_json(url,keys['APCA_API_KEY_ID'],keys['APCA_API_SECRET_KEY'],max_attempts=2)
        if payload.get('next_page_token'):raise ValueError('INPUT_PAGINATION_REQUIRED')
        data=canonical(dict(url=url,payload=payload));path=INPUTS/(hashlib.sha256(data).hexdigest()+'.json')
        atomic_write(path,data);manifest[name]=str(path)
    atomic_write(INPUTS/'latest.json',canonical(manifest))


def inputs():
    now=dt.datetime.now(UTC);as_of=int(now.timestamp()*1000);manifest=json.loads((INPUTS/'latest.json').read_text())
    evidence=Evidence(DATA);store=Store(DATA,read_only=True)
    try:
        audit=market_audit(store,as_of,latest_session(now),False,evidence)
        if audit['status']!='PASS':raise ValueError('MARKET_GATE_BLOCKED')
        end=audit['reconstructed_strategy']['end']
        if manifest['end']!=end:raise ValueError('CORPORATE_ACTION_REFRESH_REQUIRED')
        prices={s:load_bars(store,'alpaca','us_equity',s,'2016-10-13',end,adjustment='split',as_of=as_of)
            for s in ('SOXS','SOXX','QQQ','SPY')}
        for rows in prices.values():
            evidence.bars(rows)
            if coverage(rows,'us_equity','2016-10-13',end)['status']!='PASS':raise ValueError('PRICE_GAP')
    finally:store.close()
    days=[r['session'] for r in prices['SOXS']]
    if not all([r['session'] for r in rows]==days for rows in prices.values()):raise ValueError('DATE_ALIGNMENT')
    payloads={};hashes={}
    for name in ('corporate','raw_prices'):
        path=Path(manifest[name]);raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        if path.stem!=digest:raise ValueError('ACTION_SHA_MISMATCH')
        payloads[name]=json.loads(raw)['payload'];hashes[str(path)]=digest
        if payloads[name].get('next_page_token'):raise ValueError('INPUT_PAGINATION_REQUIRED')
    actions=payloads['corporate']['corporate_actions'];rawbars=payloads['raw_prices']['bars']
    ids=[r['id'] for rows in actions.values() for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError('DUPLICATE_CORPORATE_ACTION')
    # Validate the share unit for every day, rather than guessing dividend adjustment units.
    errors=[]
    for symbol in ('SOXS','SOXX'):
        rawmap={r['t'][:10]:r for r in rawbars[symbol]};splits=[r for k in ('forward_splits','reverse_splits') for r in actions.get(k,[]) if r['symbol']==symbol and r['ex_date']<=end]
        if set(rawmap)!=set(days):raise ValueError('RAW_PRICE_GAP')
        for row in prices[symbol]:
            factor=math.prod(float(s['old_rate'])/float(s['new_rate']) for s in splits if s['ex_date']>row['session'])
            if abs(row['close']/rawmap[row['session']]['c']/factor-1)>1e-4:errors.append((symbol,row['session']))
    if errors:raise ValueError('SPLIT_UNIT_MISMATCH:'+str(errors[:3]))
    dividends={s:adjusted_dividends(actions,s,end) for s in prices}
    dates=[dt.date.fromisoformat(d) for d in days]
    ends={d.isoformat() for d,_ in upstream('soxs_monitor_indicators').weeks_from_dates(dates,
        {d:r['close'] for d,r in zip(dates,prices['SOXS'])})}
    bars=[dict(date=r['session'],open=r['open'],high=r['high'],low=r['low'],close=r['close']) for r in prices['SOXS']]
    evidence=dict(as_of=as_of,rows={s:len(r) for s,r in prices.items()},start=days[499],end=end,
        price_hashes={s:hashlib.sha256(canonical(r)).hexdigest() for s,r in prices.items()},
        raw_sha256=evidence.files,input_sha256=hashes,
        split_units=f"PASS_ALL_{sum(len(prices[s]) for s in ('SOXS','SOXX'))}_DAYS",
        cash_events={s:len(v) for s,v in dividends.items()},corporate_action_counts={k:len(v) for k,v in actions.items()},
        historical_price_pit='BLOCKED_FIRST_OBSERVED_CURRENT_SPLIT_HISTORY',
        actual_borrow_and_margin='BLOCKED_NO_BROKER_HISTORY',cash_interest='ASSUMED_ZERO_MAIN',
        cash_settlement='Ex-date liability immediately debited; payable-date cash timing not modeled',
        corporate_coverage='Complete provider response, not independently certified full issuer history',
        formal_promotion='BLOCKED_BROKER_AND_PIT')
    return days,bars,ends,prices,dividends,evidence


def configurations():
    rows=[dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
          dict(id='RELATIVE70_REFERENCE',foundation='relative70')]
    for foundation,family,cut,recovery in itertools.product(('rebuilt','relative70'),
            ('relative','trend','pressure','joint'),(.05,.1,.15),('none','fast','staged')):
        rows.append(dict(id=f'{foundation}_{family}_cut{cut:g}_{recovery}',foundation=foundation,family=family,cut=cut,recovery=recovery))
    assert len(rows)==75 and len({r['id'] for r in rows})==75
    return rows


def evaluate(config,bars,ends,signals,cal,start,dividends,cost,*,window=None,keep=False,
             distribution=True,cash_rate=0.,margin=None):
    overlay=controller(config,signals,cal,ends)
    kwargs={}
    if config['foundation']=='pure':kwargs.update(trend_risk=False,warmup_weeks=1)
    if config['foundation']=='relative70':kwargs.update(parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1)
    account=simulate(bars,ends,trade_start=start,borrow=cost[0],extra_slippage=cost[1],
        risk_control=overlay,dividends=dividends if distribution else None,cash_rate=cash_rate,margin=margin,**kwargs)
    valid=account['status']=='PASS_PRICE_PROXY'
    def measure(begin):return research.metrics(account,ends,begin) if valid else dict(status='INVALID_OR_INSOLVENT')
    rows=account['ledger'];peak=20000.;low=1.
    if valid:
        for r in rows:low=min(low,r['intraday_low_nav']/peak);peak=max(peak,r['nav'])
    result=dict(alive=valid,account_status=account['status'],failure_date=None if valid else rows[-1]['date'],
        failure_event=None if valid else rows[-1]['event'],metrics=measure(start),window_metrics=measure(window or start),
        min_intraday_nav=min(r.get('intraday_low_nav',r['nav']) for r in rows),
        min_intraday_to_prior_close_peak=low if valid else None,distribution_charges=sum(r['distribution_charge'] for r in rows),
        cash_interest=sum(r['cash_interest'] for r in rows),borrow_charges=sum(r['borrow_charge'] for r in rows),
        fills=len(account['fills']),fill_reasons=dict(collections.Counter(f['reason'] for f in account['fills'])),
        events=dict(collections.Counter(e['event'] for e in overlay.events)))
    return (result,account,overlay.events) if keep else result


def survives(runs):return len(runs)==6 and all(r['alive'] and r['min_intraday_nav']>0 for r in runs)


def tail_diagnostics(days,bars,signals,cal,account,start):
    exposure={r['date']:r['exposure'] for r in account['ledger'] if r['exposure'] is not None};output={}
    for period,left,right in [('train',start,'2020-12-31'),('validation','2021-01-01','2022-12-31'),('later','2023-01-01',days[-1])]:
        groups={f:{h:{True:[],False:[]} for h in (5,20)} for f in ('relative','trend','pressure','joint')}
        for i,day in enumerate(days):
            if not left<=day<=right or day not in signals or day not in exposure:continue
            flags=risks(signals[day],cal,exposure[day])
            for h in (5,20):
                if i+h>=len(days) or days[i+h]>right:continue
                shock=max(b['high'] for b in bars[i+1:i+h+1])/bars[i+1]['open']-1
                for f in flags:groups[f][h][flags[f]].append(shock)
        output[period]={f:{str(h):{str(flag):dict(n=len(v),tail_rate=sum(x>=.25 for x in v)/len(v) if v else None,
            mean_max_rise=float(np.mean(v)) if v else None) for flag,v in split.items()} for h,split in horizons.items()} for f,horizons in groups.items()}
    return output


def matched_long(account,prices,dividends,start,financing=.05,slip=.001,constant_exposure=None):
    """Lagged 3x short-exposure proxy; a diagnostic SOXX account, not a traded hedge."""
    lookup={r['date']:r for r in account['ledger']};cash=20000.;shares=0.;previous=None;rows=[];fees=interest=income=0.
    for bar in prices:
        day=bar['session']
        if day not in lookup:break
        if previous:
            gap=(dt.date.fromisoformat(day)-dt.date.fromisoformat(previous['session'])).days
            interest+=max(0.,-cash)*financing*gap/365.25
            cash-=max(0.,-cash)*financing*gap/365.25
            payment=shares*dividends.get(day,0.);cash+=payment;income+=payment
        if cash+shares*bar['open']<=0:return dict(status='INVALID_LONG_PROXY_NONPOSITIVE',failure_date=day,ledger=rows)
        prior=lookup.get(previous['session']) if previous else None
        if day>=start and prior and prior['exposure'] is not None:
            nav=cash+shares*previous['close']
            exposure=constant_exposure if constant_exposure is not None else 3*prior['exposure']
            target=exposure*nav/previous['close']
            delta=target-shares;execution=bar['open']*(1+slip if delta>0 else 1-slip)
            fee=abs(delta)*execution*engine.RULES['fee_rate'];cash-=delta*execution+fee;fees+=fee;shares=target
        nav=cash+shares*bar['close'];low=cash+shares*bar['low']
        rows.append(dict(date=day,nav=nav,exposure=shares*bar['close']/nav if nav>0 else None))
        if low<=0:return dict(status='INVALID_LONG_PROXY_NONPOSITIVE',failure_date=day,ledger=rows)
        previous=bar
    selected=[r for r in rows if r['date']>=start];peak=20000.;dd=0.
    for r in selected:peak=max(peak,r['nav']);dd=min(dd,r['nav']/peak-1)
    years=(dt.date.fromisoformat(selected[-1]['date'])-dt.date.fromisoformat(start)).days/365.25
    cagr=(selected[-1]['nav']/20000.)**(1/years)-1
    return dict(status='PASS_DIAGNOSTIC',cagr=cagr,max_drawdown=dd,calmar=cagr/abs(dd) if dd else None,
        fees=fees,financing=interest,distributions=income,ledger=rows)


def training_matched_long(account,prices,dividends,start):
    byday={r['session']:r for r in prices};r_strategy=[];r_market=[]
    for prev,row in zip(account['ledger'],account['ledger'][1:]):
        day=row['date']
        if not start<=day<='2020-12-31':continue
        r_strategy.append(row['nav']/prev['nav']-1)
        r_market.append((byday[day]['close']+dividends.get(day,0.))/byday[prev['date']]['close']-1)
    leverage=float(np.std(r_strategy,ddof=1)/np.std(r_market,ddof=1))
    result=matched_long(account,prices,dividends,start,constant_exposure=leverage)
    result.update(training_fixed_exposure=leverage,training_end='2020-12-31',
        interpretation='Training-volatility matched constant exposure, fixed before validation; does not guarantee equal future risk')
    return result


def attribution(account,prices,start,dividends):
    soxx={r['session']:r for r in prices};rows=[r for r in account['ledger'] if r['date']>=start]
    returns=[];market=[];residual=[];costs=[]
    allrows=account['ledger'];index={r['date']:i for i,r in enumerate(allrows)}
    for r in rows:
        i=index[r['date']]
        if i==0:continue
        prev=allrows[i-1];day=r['date'];sp=soxx[prev['date']];s=soxx[day]
        m=(s['close']+dividends.get(day,0.))/sp['close']-1
        ret=r['nav']/prev['nav']-1
        returns.append(ret);market.append(m);residual.append(ret-3*prev['exposure']*m)
        costs.append((r['fee']+r['borrow_charge']+r['distribution_charge']-r['cash_interest'])/prev['nav'])
    y=np.array(returns);m=np.array(market);coef=np.linalg.lstsq(np.column_stack([np.ones(len(m)),m]),y,rcond=None)[0]
    values=np.array(residual);rng=np.random.default_rng(42);means=[];block=20
    for _ in range(500):
        starts=rng.integers(0,len(values),size=math.ceil(len(values)/block))
        sample=np.concatenate([values[(np.arange(block)+j)%len(values)] for j in starts])[:len(values)]
        means.append(float(sample.mean()*252))
    return dict(ols_beta=float(coef[1]),ols_annualized_intercept=float(coef[0]*252),
        lagged_exposure_residual_annual_mean=float(values.mean()*252),
        residual_block20_bootstrap95=[float(x) for x in np.quantile(means,[.025,.975])],
        arithmetic_cost_drag_annual=float(np.mean(costs)*252),
        interpretation='Diagnostic SOXX proxy, not exact underlying; residual includes execution, compounding, basis and costs; not causal alpha')


def session_pnl(account,bars,start):
    byday={r['date']:r for r in bars};fills={r['execution_date']:r for r in account['fills']}
    result={k:0. for k in ('overnight','intraday','execution','fees','borrow','distribution','interest')}
    previous=None;errors=[];peak=20000.;peak_day=None;worst=(0.,None,None)
    for row in account['ledger']:
        if row['date']>=start and previous:
            b=byday[row['date']];fill=fills.get(row['date'])
            parts=dict(overnight=-previous['short_shares']*(b['open']-previous['close']),
                intraday=-row['short_shares']*(b['close']-b['open']),
                execution=fill['quantity']*(fill['execution_price']-b['open']) if fill else 0.,
                fees=-row['fee'],borrow=-row['borrow_charge'],distribution=-row['distribution_charge'],interest=row['cash_interest'])
            errors.append(abs(sum(parts.values())-(row['nav']-previous['nav'])))
            for k,v in parts.items():result[k]+=v
        if row['nav']>peak:peak=row['nav'];peak_day=row['date']
        dd=row['nav']/peak-1
        if dd<worst[0]:worst=(dd,peak_day,row['date'])
        previous=row
    if max(errors,default=0)>1e-5:raise AssertionError('PNL_RECONCILIATION_FAILED')
    return dict(dollar_contributions=result,max_identity_error=max(errors,default=0),worst_close_drawdown=worst)


def source_hashes():
    names=('alpha_study.py','alpha_controls.py','alpha_account.py','engine.py','research.py','market_controls.py')
    return {str(Path(__file__).with_name(n)):hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in names}


def run():
    now=dt.datetime.now(UTC);folder=ROOT/'research'/('alpha_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    days,bars,ends,prices,dividends,audit=inputs();start=days[499]
    signals=features(days,prices,ends);cal=calibrate(signals,start);grid=configurations();before=copy.deepcopy(engine.RULES)
    hashes=source_hashes()
    protocol=dict(created_at=now.isoformat(),start=start,end=days[-1],grid=grid,calibration=cal,costs=COSTS,
        main_cost=COSTS[MAIN],source_hashes=hashes,
        selection='Train<=2020 top12 all6 surviving by CAGR; validation2021-22 >=90% relative70 CAGR; top2 by Calmar then CAGR; lock before inspecting2023+',
        evidence='RETROSPECTIVE_EXPOSED_HISTORY_NOT_INDEPENDENT_OOS',
        pressure='e * max(train95 SOXS daily gain, 3 * SOXX20 daily log-vol * sqrt(5)) >=35%; stress assumption not forecast certainty',
        recovery='At completed week, SOXX five-close high, above SMA20 and five-session return >= QQQ; fast full or staged fixed half deficit with next clear week',
        foundation='All original trend rules retained; relative70 keeps its 2-clear-week gate, which also guards new extra restoration',
        finance='Ex-date prior inventory distributions; borrow ACT/365.25; main cash interest0; all restoration25bp; no real borrow or broker margin history',
        gate='Open before/after trade and daily high NAV strictly positive; formal promotion blocked by missing broker/PIT evidence')
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'input_audit.json',canonical(audit))
    for path in hashes:atomic_write(folder/'source_snapshot'/Path(path).name,Path(path).read_bytes())
    atomic_write(folder/'signal_snapshot.json',canonical(signals))
    trainbars=[b for b in bars if b['date']<='2020-12-31'];valbars=[b for b in bars if b['date']<='2022-12-31']
    trained=[]
    for i,c in enumerate(grid):
        runs=[evaluate(c,trainbars,ends,signals,cal,start,dividends['SOXS'],cost) for cost in COSTS]
        trained.append(dict(config=c,runs=runs,survives_all_costs=survives(runs)))
        if (i+1)%25==0:print(json.dumps(dict(phase='train',done=i+1,total=len(grid))),flush=True)
    shortlist=sorted([r for r in trained[3:] if r['survives_all_costs']],key=lambda r:r['runs'][MAIN]['metrics']['cagr'],reverse=True)[:12]
    reference=grid[2];refval=[evaluate(reference,valbars,ends,signals,cal,start,dividends['SOXS'],cost,window='2021-01-01') for cost in COSTS]
    floor=.9*refval[MAIN]['window_metrics']['cagr'] if survives(refval) else None
    validation=[]
    for row in shortlist:
        runs=[evaluate(row['config'],valbars,ends,signals,cal,start,dividends['SOXS'],cost,window='2021-01-01') for cost in COSTS]
        validation.append(dict(config=row['config'],runs=runs,survives_all_costs=survives(runs)))
    passing=[r for r in validation if r['survives_all_costs'] and floor is not None and r['runs'][MAIN]['window_metrics']['cagr']>=floor]
    passing.sort(key=lambda r:(r['runs'][MAIN]['window_metrics']['calmar'] or -999,r['runs'][MAIN]['window_metrics']['cagr']),reverse=True)
    locked=[r['config'] for r in passing[:2]]
    atomic_write(folder/'locked_before_later_history.json',canonical(dict(training=trained,validation=validation,validation_floor=floor,locked=locked)))
    print(json.dumps(dict(phase='locked',ids=[c['id'] for c in locked])),flush=True)
    rows=[]
    for i,c in enumerate(grid):
        runs=[evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],cost,window='2023-01-01') for cost in COSTS]
        rows.append(dict(config=c,runs=runs,survives_all_costs=survives(runs)))
        if (i+1)%25==0:print(json.dumps(dict(phase='full',done=i+1,total=len(grid))),flush=True)
    ref=rows[2];fullfloor=.9*ref['runs'][MAIN]['metrics']['cagr'] if ref['survives_all_costs'] else None
    eligible=[r for r in rows[3:] if r['survives_all_costs']]
    best=max(eligible,key=lambda r:r['runs'][MAIN]['metrics']['cagr']) if eligible else None
    high=[r for r in eligible if fullfloor is not None and r['runs'][MAIN]['metrics']['cagr']>=fullfloor]
    calmar=max(high,key=lambda r:r['runs'][MAIN]['metrics']['calmar'] or -999) if high else None
    index={r['config']['id']:r for r in rows}
    # Later-history failures remove a locked candidate; they never trigger a replacement search.
    watch=[c for c in locked if index[c['id']]['survives_all_costs']]
    if ref['survives_all_costs']:watch.append(reference)
    report_accounts={};attributions={};finance_checks={};verification={}
    inspect={r['config']['id']:r['config'] for r in rows[:3] if r['survives_all_costs']}
    for r in (best,calmar):
        if r:inspect[r['config']['id']]=r['config']
    for c in watch:inspect[c['id']]=c
    for ident,c in inspect.items():
        result,account,events=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],keep=True)
        report_accounts[ident]=account
        atomic_write(folder/(ident+'_account.json'),canonical(account));atomic_write(folder/(ident+'_events.json'),canonical(events))
        _,prefix,pe=evaluate(c,bars[:2000],ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],keep=True)
        assert account['ledger'][:2000]==prefix['ledger']
        assert [e for e in events if e['date']<=days[1999]]==pe
        verification[ident]='PREFIX_LEDGER_AND_EVENTS_EQUAL'
        attributions[ident]=dict(regression=attribution(account,prices['SOXX'],start,dividends['SOXX']),
            sessions=session_pnl(account,bars,start))
        long=matched_long(account,prices['SOXX'],dividends['SOXX'],start)
        atomic_write(folder/(ident+'_matched_soxx_long.json'),canonical(long))
        attributions[ident]['matched_long']={k:v for k,v in long.items() if k!='ledger'}
        matched=training_matched_long(account,prices['SOXX'],dividends['SOXX'],start)
        atomic_write(folder/(ident+'_training_risk_soxx_long.json'),canonical(matched))
        attributions[ident]['training_risk_matched_long']={k:v for k,v in matched.items() if k!='ledger'}
        finance_checks[ident]=dict(no_distribution=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],distribution=False),
            cash_credit_2pct_proxy=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],cash_rate=.02),
            margin_30pct=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],margin=.3),
            margin_50pct=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],margin=.5))
    tail=tail_diagnostics(days,bars,signals,cal,report_accounts['RELATIVE70_REFERENCE'],start) if 'RELATIVE70_REFERENCE' in report_accounts else None
    matched=[]
    if best:
        cfg=best['config']
        matched=[r for r in rows[3:] if all(r['config'][k]==cfg[k] for k in ('foundation','family','cut'))]
    # Thresholds are fixed; extending a data prefix must not change its historical features.
    shortprices={s:r[:2000] for s,r in prices.items()}
    prefixfeatures=features(days[:2000],shortprices,ends)
    assert prefixfeatures=={d:s for d,s in signals.items() if d<=days[1999]}
    assert engine.RULES==before and source_hashes()==hashes
    result=dict(start=start,end=days[-1],calibration=cal,results=rows,best_full_sample=best,
        calmar_retaining90=calmar,full_cagr_floor=fullfloor,matched_recovery=matched,
        locked=locked,watchlist=watch,attributions=attributions,finance_checks=finance_checks,tail_diagnostics=tail,
        verification=verification,formal_status='BLOCKED_BROKER_PIT_AND_MARGIN_VALIDATION',
        forward_status='WAIT_NEW_SESSION',search_count=72,historical_selection_trials='Includes earlier documented research; this is not 72 independent tests')
    atomic_write(folder/'results.json',canonical(result))
    frozen=dict(frozen_at=now.isoformat(),last_session=days[-1],trade_start=start,calibration=cal,configs=watch,
        source_hashes=hashes,financial_cost=COSTS[MAIN],formal_status=result['formal_status'])
    atomic_write(folder/'frozen_watchlist.json',canonical(frozen))
    render(folder,result,audit)
    atomic_write(ROOT/'research'/'alpha_latest.json',canonical(dict(report=str(folder/'results.json'))))
    print(json.dumps(dict(folder=str(folder),best=None if best is None else best['config']['id'],watch=[c['id'] for c in watch],survives=len(eligible))),flush=True)
    forward(folder)


def render(folder,result,audit):
    rows=result['results'];picked=rows[:3]+([result['best_full_sample']] if result['best_full_sample'] else [])
    if result['calmar_retaining90'] and result['calmar_retaining90'] not in picked:picked.append(result['calmar_retaining90'])
    lines=['# SOXS收益归因、轻减仓与恢复研究','',f"统一窗口：{result['start']} 至 {result['end']}；72新组合＋3对照，6种成本。",
        '主成本：5%借券年费＋额外单边10bp，另计3.6bp费用和所有恢复25bp。前一收盘股数承担除息日分配款；主情景现金利息0。',
        '数据为当前可见历史，阈值仅用2020年底之前拟合。历史后段已被前轮研究接触，不能称独立样本外。',
        '**正式晋升：BLOCKED。缺真实借券、保证金和历史首次可见性；除息日直接扣现金是负债确认代理，未模拟付款日资金结算。**','',
        '|策略|年化|收盘最大回撤|Calmar|分配款补偿美元|六成本存活|','|---|---:|---:|---:|---:|---|']
    for r in picked:
        m=r['runs'][MAIN]['metrics'];fields=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}"] if 'cagr' in m else ['失效']*3
        lines.append('|'+ '|'.join([r['config']['id']]+fields+[f"{r['runs'][MAIN]['distribution_charges']:.2f}",str(r['survives_all_costs'])])+'|')
    lines+=['','## 配对恢复','', '|策略|年化|最大回撤|Calmar|','|---|---:|---:|---:|']
    for r in result['matched_recovery']:
        m=r['runs'][MAIN]['metrics'];fields=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}"] if 'cagr' in m else ['失效']*3
        lines.append('|'+ '|'.join([r['config']['id']]+fields)+'|')
    lines+=['','## 归因与实际限制','']
    for name,a in result['attributions'].items():
        reg=a['regression'];long=a['matched_long'];finance=result['finance_checks'][name]
        lines.append(f"- {name}：SOXX回归beta={reg['ols_beta']:.3f}，机械3倍方向暴露残差年均={reg['lagged_exposure_residual_annual_mean']:.2%}；20日块自助95%区间={reg['residual_block20_bootstrap95']}。残差含基差、执行和成本，不能直接认定alpha。")
        lines.append(f"  配对SOXX多头状态={long['status']}；30%/50%保证金代理={finance['margin_30pct']['account_status']}/{finance['margin_50pct']['account_status']}。压力失败直接终止，未伪造成交强平。")
        match=a['training_risk_matched_long']
        lines.append(f"  训练波动匹配SOXX恒定敞口={match['training_fixed_exposure']:.3f}倍，状态={match['status']}，年化={match.get('cagr')}，回撤={match.get('max_drawdown')}；只在训练期匹配，未来风险不保证相同。")
    lines+=['','## 历史后段尾部诊断','',
        '标签为下一开盘起未来5/20交易日最高价相对该开盘上涨至少25%；样本相互重叠，只是条件频率，不能视为独立事件或统计显著性。',
        '|条件|5日触发/未触发频率|20日触发/未触发频率|','|---|---:|---:|']
    if result['tail_diagnostics']:
        for family,horizons in result['tail_diagnostics']['later'].items():
            cells=[]
            for h in ('5','20'):
                a,b=horizons[h]['True'],horizons[h]['False']
                cells.append(f"{a['tail_rate']:.2%}（n={a['n']}）/{b['tail_rate']:.2%}（n={b['n']}）" if a['n'] and b['n'] else '样本不足')
            lines.append('|'+ '|'.join([family]+cells)+'|')
    lines+=['','## 冻结与运行','',f"验证阶段预锁定：{[c['id'] for c in result['locked']]}。",
        f"后段存活后前向观察清单：{[c['id'] for c in result['watchlist']]}；未以失败候选的替补重新选择。",
        '冻结后的新增交易日才构成前向证据；当前WAIT_NEW_SESSION，不把历史回放当新观察。',
        '运行：本地虚拟环境 python -B -m tools.soxs_template.alpha_study；--collect仅刷新这4只ETF公司行动和2只ETF原始价；--forward 本研究目录只用冻结参数重放并检查旧账本前缀。',
        '全部配置、失败日期、尾部5/20日标签诊断、隔夜/盘中/费用PnL恒等式、现金利息与保证金压力见results.json。',
        '本轮不引入未通过历史PIT的宏观因子；SOXX仅为半导体基准代理，不冒充跨全史精确标的指数。所有改动仅独立研究工具，日报和冠军不变。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


def forward(folder):
    folder=Path(folder);frozen=json.loads((folder/'frozen_watchlist.json').read_text())
    if frozen['source_hashes']!=source_hashes():raise ValueError('FROZEN_SOURCE_CHANGED')
    days,bars,ends,prices,dividends,audit=inputs()
    if not frozen['configs']:status='BLOCKED_NO_SURVIVING_WATCHLIST';checks={}
    elif days[-1]<=frozen['last_session']:status='WAIT_NEW_SESSION';checks={}
    else:
        signals=features(days,prices,ends);checks={}
        for c in frozen['configs']:
            result,account,events=evaluate(c,bars,ends,signals,frozen['calibration'],frozen['trade_start'],
                dividends['SOXS'],tuple(frozen['financial_cost']),keep=True)
            old=json.loads((folder/(c['id']+'_account.json')).read_text())
            if account['ledger'][:len(old['ledger'])]!=old['ledger']:raise ValueError('FROZEN_LEDGER_PREFIX_CHANGED')
            checks[c['id']]=result
            atomic_write(folder/'forward'/(c['id']+'_'+days[-1]+'.json'),canonical(account))
        status='PASS_RESEARCH_ONLY' if all(v['alive'] for v in checks.values()) else 'BLOCKED_NONPOSITIVE_OR_MARGIN'
    atomic_write(folder/'forward_status.json',canonical(dict(status=status,last_session=days[-1],
        frozen_last_session=frozen['last_session'],new_sessions=sum(d>frozen['last_session'] for d in days),checks=checks)))
    print(json.dumps(dict(forward_status=status,new_sessions=sum(d>frozen['last_session'] for d in days))),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--collect',action='store_true');parser.add_argument('--forward')
    args=parser.parse_args()
    if args.collect:collect()
    if args.forward:forward(args.forward)
    else:run()
