"""Fixed ten-year comparison with real warmup, immutable inputs and no parameter search."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.data_center.storage import UTC,atomic_write,canonical,expected_sessions
from tools.data_center.sources import upstream
from .alpha_account import simulate,adjusted_dividends
from .alpha_controls import controller as price_controller,features as original_features
from .macro_controls import controller as macro_controller
from .macro_rearm import controller as rearm_controller
from .macro_release import driver_signals
from .macro_signals import build_signals
from .macro_study import frozen_inputs,replay as original_replay,measure,assert_prefix,ROOT,SEED
from .strict_search import COSTS,MAIN
from . import research

INPUT_START,START,END='2016-01-04','2016-10-14','2026-10-14'
SYMBOLS=('SOXS','SOXX','QQQ','SPY');CORE=('SOXS','QQQ','SPY');DELAYS=(0,1,3,5)


def digest(value):return hashlib.sha256(canonical(value)).hexdigest()


def relative_features(days,prices,ends):
    """The existing relative20/MA50 rule, without the unused MA200 research warmup."""
    q={r['session']:r['close'] for r in prices['QQQ']};s={r['session']:r['close'] for r in prices['SPY']}
    history=[];last_weak=False;exit_week=None;clear_weeks=0;result={}
    for i,day in enumerate(days):
        history.append(q[day])
        if i<49:continue
        weak=q[day]/q[days[i-20]]-s[day]/s[days[i-20]]<=-.03 and q[day]<sum(history[-50:])/50
        week=dt.date.fromisoformat(day).isocalendar()[:2]
        if weak:exit_week=None;clear_weeks=0
        elif last_weak:exit_week=week;clear_weeks=0
        if not weak and exit_week is not None and week>exit_week and day in ends:clear_weeks+=1
        last_weak=weak
        result[day]=dict(relative_weak=weak,base_restore_allowed=not weak and (exit_week is None or clear_weeks>=2))
    return result


def audit_inputs(inputs):
    wanted=expected_sessions('us_equity',INPUT_START,END);prices={};raw={};diagnostics=[]
    for adjustment,target in (('split',prices),('raw',raw)):
        for symbol in SYMBOLS:
            rows=[]
            for r in inputs[adjustment].get(symbol,[]):
                stamp=dt.datetime.fromisoformat(r['t'].replace('Z','+00:00'))
                if stamp.tzinfo is None:raise ValueError('UNAWARE_ETF_BAR_TIME')
                day=stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat()
                values=[r[k] for k in ('o','h','l','c','v')]
                if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in values):
                    raise ValueError('NONFINITE_ETF_BAR')
                o,h,l,c,v=values
                if not 0<l<=min(o,c)<=max(o,c)<=h or v<0:raise ValueError('INVALID_ETF_OHLCV')
                rows.append(dict(session=day,open=o,high=h,low=l,close=c,volume=v))
            dates=[r['session'] for r in rows]
            if dates!=wanted:
                issue=dict(symbol=symbol,adjustment=adjustment,event='SESSION_MISMATCH',rows=len(rows),
                    missing=sorted(set(wanted)-set(dates)),unexpected=sorted(set(dates)-set(wanted)),
                    duplicate_or_unsorted=dates!=sorted(set(dates)))
                if symbol in CORE:raise ValueError('CORE_ETF_SESSION_MISMATCH:'+symbol+':'+adjustment)
                diagnostics.append(issue)
            target[symbol]=rows
    actions={};duplicates=[];seen_ids=set()
    for kind in ('cash_dividends','forward_splits','reverse_splits'):
        clean=[];economic={}
        for row in inputs['actions'].get(kind,[]):
            symbol=row['symbol'];day=row['ex_date'];identity=row['id']
            if symbol not in SYMBOLS or dt.date.fromisoformat(day).isoformat()!=day or not identity or identity in seen_ids:
                raise ValueError('INVALID_OR_DUPLICATE_ACTION_ID')
            seen_ids.add(identity)
            fields=('rate',) if kind=='cash_dividends' else ('old_rate','new_rate')
            numbers=tuple(float(row[k]) for k in fields)
            if any(not math.isfinite(v) or v<0 or (kind!='cash_dividends' and v==0) for v in numbers):
                raise ValueError('INVALID_CORPORATE_ACTION_RATE')
            key=(symbol,day,*numbers,row.get('foreign'),row.get('special'))
            if key in economic:
                duplicates.append(dict(kind=kind,kept=economic[key],duplicate=row,
                    policy='One ex-date economic entitlement; payable/process differences preserved in audit'))
                continue
            economic[key]=row;clean.append(row)
        actions[kind]=clean
    units={}
    for symbol in SYMBOLS:
        mapping={r['session']:r for r in raw[symbol]}
        splits=[r for k in ('forward_splits','reverse_splits') for r in actions[k]
                if r['symbol']==symbol and r['ex_date']<=END]
        maximum={k:0. for k in ('open','high','low','close')};issues=[]
        for row in prices[symbol]:
            if row['session'] not in mapping:continue
            factor=math.prod(float(r['old_rate'])/float(r['new_rate']) for r in splits if r['ex_date']>row['session'])
            for field in maximum:
                error=abs(row[field]/mapping[row['session']][field]/factor-1)
                maximum[field]=max(maximum[field],error)
                if error>1e-4:issues.append(dict(date=row['session'],field=field,relative_error=error))
        units[symbol]=dict(maximum_relative_error=maximum,exceptions=issues,
            role='ACTIVE_CORE' if symbol in CORE else 'UNUSED_DIAGNOSTIC')
        if issues and symbol in CORE:raise ValueError('CORE_ETF_SPLIT_UNIT_MISMATCH:'+symbol)
    days=wanted;dates=[dt.date.fromisoformat(d) for d in days]
    ends={d.isoformat() for d,_ in upstream('soxs_monitor_indicators').weeks_from_dates(
        dates,{d:r['close'] for d,r in zip(dates,prices['SOXS'])})}
    if START not in relative_features(days,prices,ends) or sum(d<START and d in ends for d in days)<8:
        raise ValueError('INSUFFICIENT_REAL_WARMUP')
    dividends={s:adjusted_dividends(actions,s,END) for s in SYMBOLS}
    bars=[dict(date=r['session'],**{k:r[k] for k in ('open','high','low','close')}) for r in prices['SOXS']]
    audit=dict(status='PASS_CORE_INPUTS',first=days[0],end=END,rows={s:len(v) for s,v in prices.items()},
        warmup_sessions=sum(d<START for d in days),trading_sessions=sum(d>=START for d in days),
        calendar_years=10,units=units,diagnostics=diagnostics,duplicate_actions=duplicates,
        cash_events={s:len(v) for s,v in dividends.items()},action_counts={k:len(v) for k,v in actions.items()},
        strategy_inputs=list(CORE),soxx_not_used=True,price_hashes={s:digest(v) for s,v in prices.items()},
        distribution_hashes={s:digest(v) for s,v in dividends.items()},
        issuer_history_independently_verified=False,cash_timing='Ex-date liability; not payable-date settlement')
    return days,bars,ends,prices,dividends,audit


def configurations():
    return [dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
        dict(id='RELATIVE70_REFERENCE',foundation='relative70'),
        dict(id='RATES_RESET',foundation='relative70',source='rates',rearm='reset',cut=.5,
             release='driver_fast',recovery='half',wait=0),
        dict(id='NFCI_GATE',foundation='relative70',model='nfci',cut=0.,recovery='none',wait=1)]


def replay(config,bars,ends,price,macro,drivers,dividends,cost,margin=None,start=START):
    foundation=price_controller(dict(foundation=config['foundation']),price,{},ends)
    overlay=(rearm_controller(config,drivers,price,ends) if 'source' in config else
             macro_controller(config,macro[config['model']],price,ends) if 'model' in config else None)
    def apply(day,p,q,nav,pending,state):
        pending=foundation(day,p,q,nav,pending,state)
        return overlay(day,p,q,nav,pending,state) if overlay else pending
    kwargs=dict(trend_risk=False,warmup_weeks=1) if config['foundation']=='pure' else {}
    if config['foundation']=='relative70':kwargs.update(parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1)
    account=simulate(bars,ends,trade_start=start,borrow=cost[0],extra_slippage=cost[1],
        dividends=dividends,risk_control=apply,margin=margin,**kwargs)
    return account,overlay.events if overlay else []


def adapter_parity():
    days,bars,ends,prices,dividends,_,frozen=frozen_inputs()
    old=original_features(days,prices,ends);new=relative_features(days,prices,ends);start=frozen['trade_start']
    for day in days:
        if day>=start and any(old[day][k]!=new[day][k] for k in ('relative_weak','base_restore_allowed')):
            raise ValueError('RELATIVE_ADAPTER_SIGNAL_PARITY_FAILED')
    config=configurations()[2]
    expected,_=original_replay(config,bars,ends,old,{},frozen['calibration'],start,dividends['SOXS'],COSTS[MAIN])
    frozen_account=json.loads((SEED/'RELATIVE70_REFERENCE_account.json').read_text(encoding='utf-8'))
    if expected!=frozen_account:raise ValueError('OLD_FROZEN_ACCOUNT_CHANGED')
    actual,_=replay(config,bars,ends,new,{},None,dividends['SOXS'],COSTS[MAIN],start=start)
    if actual!=expected:raise ValueError('RELATIVE_ADAPTER_ACCOUNT_PARITY_FAILED')
    return dict(signals_identical_from=start,complete_account_and_pending_identical=True,ledger_rows=len(actual['ledger']))


def period_metrics(account,ends,left,right):
    if account['status']!='PASS_PRICE_PROXY' and account['ledger'][-1]['date']<=right:
        return dict(status='UNAVAILABLE_ACCOUNT_FAILED',failure_date=account['ledger'][-1]['date'])
    result=research.metrics({**account,'status':'PASS_PRICE_PROXY'},ends,left,right)
    if account['status']!='PASS_PRICE_PROXY':result['account_failed_later']=True
    return result


def macro_coverage(days,streams,source):
    required=('DFII10','DTWEXBGS') if source=='rates' else ('BAMLH0A0HYM2','DFII10','DTWEXBGS')
    relevant=[d for d in days if d>=START]
    missing=[d for d in relevant if not all(streams[d]['inputs'].get(n) and streams[d]['inputs'][n]['known'] for n in required)]
    return dict(days=len(relevant),known_days=len(relevant)-len(missing),unknown_dates=missing)


def source_hashes():
    names=('decade_study','decade_inputs','alpha_account','alpha_controls','market_controls','engine','research',
           'macro_controls','macro_rearm','macro_release','macro_signals','macro_study','strict_search')
    paths=[Path(__file__).with_name(n+'.py') for n in names]
    paths.append(Path(upstream('soxs_monitor_indicators').__file__))
    return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def report(result):
    lines=['# SOXS十年同窗固定比较','',
        '**2016-10-14至2026-10-14完整十周年；官方SIP当前快照及FRED当前版本发布时间代理，不是历史PIT或独立样本外。**',
        '所有账户从20,000美元起，保留净值复利、分配款负债、原价格风控、开盘及日高正净值门禁；不优化、无90%筛选。',
        '真实行情预热始于2016-01-04；独立relative20/MA50适配器与旧有效窗口的信号及整账户已核对。',
        '主成本为年借券5%、额外单边10bp、费用3.6bp、恢复另25bp；六成本与0/1/3/5交易日额外发布延迟全部保留。','',
        '|固定路径|额外延迟|主成本年化|最大收盘回撤|Calmar|六成本状态|','|---|---:|---:|---:|---:|---|']
    for row in result['full']:
        for lag,value in row['delays'].items():
            runs=value.get('runs',[]);main=runs[MAIN] if runs else {};m=main.get('metrics',{})
            cells=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'cagr' in m else ['N/A']*3
            state=value['status'] if not runs else ', '.join(r['account_status'] for r in runs)
            lines.append('|'+ '|'.join([row['config']['id'],lag,*cells,state])+'|')
    lines+=['','信用50%＋利率50%候选：**十年N/A**。官方HY仅覆盖2023年后，缺失保持未知，不能用0替代，也不能把旧三年结果拼接为十年。','',
        '## 2020与2022完整账户切片','',
        '|固定路径|延迟|年份|实际收益|年内最大收盘回撤|Calmar|','|---|---:|---:|---:|---:|---:|']
    for row in result['full']:
        for lag,value in row['delays'].items():
            runs=value.get('runs',[])
            for year in ('2020','2022'):
                m=runs[MAIN]['annual'][year] if runs else {}
                cells=[f"{m['total_return']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'total_return' in m else ['N/A']*3
                lines.append('|'+ '|'.join([row['config']['id'],lag,year,*cells])+'|')
    lines+=['','逐年与六成本明细见results.json；年份承接实际前期账户，不重置持仓或资金。破产后不续算收益，完整已结束的此前年度可另列。',
        'SOXX不参与本轮决策，其全部单位差异见input_audit.json；SOXS/QQQ/SPY有效OHLC单位不合格即阻断。',
        f"现金分配重复记录已去重{len(result['input_audit']['duplicate_actions'])}条，冲突原文保留在input_audit.json；不宣称独立核齐发行人全部历史。",
        '2020/2022截断重建特征、宏观信号及成功账户的账本/事件/待执行意图均复验；失败路径验证范围另记verification.json。',
        '当前快照截止固定为2026-10-14，不称当前行情；真实借券、保证金、召回及发布修订时点未通过。',
        '旧源码、历史结果、日报、checkpoint和凭据均不改；不读取私有账户、不下单、不晋升。']
    return '\n'.join(lines)+'\n'


def run(path):
    from .decade_inputs import load_inputs
    path=Path(path).resolve();manifest,inputs=load_inputs(path)
    hashes=source_hashes();input_hash=hashlib.sha256(path.read_bytes()).hexdigest()
    folder=ROOT/'research'/('decade_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    protocol=dict(start=START,end=END,initial_equity=20000,grid=configurations(),costs=COSTS,main_cost=COSTS[MAIN],
        delays=DELAYS,input_manifest=str(path),input_sha256=input_hash,input_identity=manifest,
        source_hashes=hashes,selection='None; fixed candidates, no optimization or 90% filter',
        credit_candidate='N/A_INSUFFICIENT_OFFICIAL_HY_HISTORY',historical_pit=False,orders_enabled=False)
    atomic_write(folder/'protocol.json',canonical(protocol))
    parity=adapter_parity();days,bars,ends,prices,dividends,audit=audit_inputs(inputs)
    price=relative_features(days,prices,ends)
    series={**inputs['macro']}
    for name in ('DFII10','DTWEXBGS','NFCI','BAMLH0A0HYM2'):series.setdefault(name,dict(rows=[]))
    macros={lag:build_signals(days,series,lag) for lag in DELAYS};drivers={lag:driver_signals(days,series,lag) for lag in DELAYS}
    coverage={str(lag):dict(rates=macro_coverage(days,drivers[lag],'rates'),credit_bundle=macro_coverage(days,drivers[lag],'both'),
        nfci=dict(days=sum(d>=START for d in days),known_days=sum(d>=START and macros[lag]['nfci'][d]['known'] for d in days),
                  unknown_dates=[d for d in days if d>=START and not macros[lag]['nfci'][d]['known']])) for lag in DELAYS}
    prefixes={}
    for boundary in ('2020-12-31','2022-12-31'):
        dd=[d for d in days if d<=boundary];pp={s:[r for r in rows if r['session']<=boundary] for s,rows in prices.items()}
        ps=relative_features(dd,pp,ends);ss={s:{**v,'rows':[r for r in v['rows'] if r['date']<=boundary]} for s,v in series.items()}
        for lag in DELAYS:
            mm=build_signals(dd,ss,lag);ds=driver_signals(dd,ss,lag)
            if (ps!={d:price[d] for d in ps} or ds!={d:drivers[lag][d] for d in dd}
                or any(mm[m]!={d:macros[lag][m][d] for d in dd} for m in mm)):
                raise ValueError('DECADE_SIGNAL_PREFIX_CHANGED')
            prefixes[(boundary,lag)]=(ps,mm,ds)
    full=[];cache={};solvent_prefix=failed_prefix=0
    for config in configurations():
        delays={}
        for lag in DELAYS:
            cov=coverage[str(lag)].get(config.get('source') or config.get('model'))
            if cov and cov['known_days']!=cov['days']:
                delays[str(lag)]=dict(status='N/A_UNKNOWN_REQUIRED_MACRO',coverage=cov,runs=[]);continue
            runs=[]
            for index,cost in enumerate(COSTS):
                key=(config['id'],cost)
                if 'source' not in config and 'model' not in config and key in cache:measured,account,events=cache[key]
                else:
                    account,events=replay(config,bars,ends,price,macros[lag],drivers[lag],dividends['SOXS'],cost)
                    measured=measure(account,ends,START,events)
                    measured['annual']={str(y):period_metrics(account,ends,max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)}
                    if 'source' not in config and 'model' not in config:cache[key]=(measured,account,events)
                runs.append(measured)
                if index==MAIN:
                    if lag==0 or 'source' in config or 'model' in config:
                        atomic_write(folder/'accounts'/(config['id']+'_'+str(lag)+'.json'),canonical(account))
                        atomic_write(folder/'accounts'/(config['id']+'_'+str(lag)+'_events.json'),canonical(events))
                    for boundary in ('2020-12-31','2022-12-31'):
                        ps,mm,ds=prefixes[(boundary,lag)]
                        prefix,pe=replay(config,[b for b in bars if b['date']<=boundary],ends,ps,mm,ds,dividends['SOXS'],cost)
                        if account['status']=='PASS_PRICE_PROXY':assert_prefix(account,events,prefix,pe,boundary);solvent_prefix+=1
                        else:
                            if prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary] or pe!=[e for e in events if e['date']<=boundary]:
                                raise ValueError('DECADE_FAILED_ACCOUNT_PREFIX_CHANGED')
                            failed_prefix+=1
            delays[str(lag)]=dict(status='EVALUATED',coverage=cov,runs=runs)
            print(json.dumps(dict(strategy=config['id'],delay=lag,status='EVALUATED')),flush=True)
        full.append(dict(config=config,delays=delays))
    for name,sha in hashes.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('DECADE_SOURCE_CHANGED_DURING_RUN')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=input_hash:raise ValueError('DECADE_INPUT_CHANGED_DURING_RUN')
    load_inputs(path)
    verification=dict(adapter_parity=parity,signal_prefix=True,solvent_ledger_pending_event_prefix=solvent_prefix,
        failed_ledger_event_prefix=failed_prefix,source_hashes_unchanged=True,orders_enabled=False)
    result=dict(start=START,end=END,full=full,coverage=coverage,input_audit=audit,verification=verification,
        credit_candidate=dict(status='N/A_INSUFFICIENT_OFFICIAL_HY_HISTORY',coverage={k:v['credit_bundle'] for k,v in coverage.items()}),
        historical_pit=False,orders_enabled=False)
    atomic_write(folder/'input_audit.json',canonical(audit));atomic_write(folder/'coverage.json',canonical(coverage))
    atomic_write(folder/'verification.json',canonical(verification));atomic_write(folder/'results.json',canonical(result))
    atomic_write(folder/'report.md',report(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),verification=verification)),flush=True)
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--inputs',type=Path,required=True)
    run(parser.parse_args().inputs)
