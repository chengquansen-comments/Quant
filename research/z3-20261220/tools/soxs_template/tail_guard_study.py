"""Conditional tail protection versus equal-target mechanical controls."""
import argparse
import collections
import copy
import datetime as dt
import hashlib
import itertools
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC,canonical,atomic_write
from . import engine,research
from .alpha_study import inputs,evaluate as reference_evaluate,survives
from .alpha_account import simulate
from .alpha_controls import features,calibrate
from .tail_guard import controller
from .strict_search import COSTS,MAIN
from .monitor import ROOT


def configurations():
    rows=[dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
          dict(id='RELATIVE70_REFERENCE',foundation='relative70')]
    for cap in (1.,1.5,2.,3.):
        rows.append(dict(id=f'ALWAYS_cap{cap:g}',foundation='relative70',signal='always',cap=cap,clear_days=0,recovery='none'))
    for foundation,signal,cap,clear,recovery in itertools.product(('rebuilt','relative70'),('trend','joint'),
            (1.,1.5,2.,3.),(0,3),('none','full','half')):
        rows.append(dict(id=f'{foundation}_{signal}_cap{cap:g}_clear{clear}_{recovery}',foundation=foundation,
            signal=signal,cap=cap,clear_days=clear,recovery=recovery))
    assert len(rows)==103 and len({r['id'] for r in rows})==103
    return rows


def evaluate(config,bars,ends,signals,cal,start,dividends,cost,window=None,keep=False,margin=None):
    if 'signal' not in config:return reference_evaluate(config,bars,ends,signals,cal,start,dividends,cost,window=window,keep=keep,margin=margin)
    overlay=controller(config,signals,cal,ends)
    kwargs=dict(parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1) if config['foundation']=='relative70' else {}
    account=simulate(bars,ends,trade_start=start,borrow=cost[0],extra_slippage=cost[1],
        risk_control=overlay,dividends=dividends,margin=margin,**kwargs)
    valid=account['status']=='PASS_PRICE_PROXY';peak=20000.;minimum=None;ratio=1.
    if valid:
        for r in account['ledger']:
            minimum=r['intraday_low_nav'] if minimum is None else min(minimum,r['intraday_low_nav'])
            ratio=min(ratio,r['intraday_low_nav']/peak);peak=max(peak,r['nav'])
    result=dict(alive=valid,account_status=account['status'],failure_date=None if valid else account['ledger'][-1]['date'],
        failure_event=None if valid else account['ledger'][-1]['event'],
        metrics=research.metrics(account,ends,start) if valid else dict(status='INVALID_OR_INSOLVENT'),
        window_metrics=research.metrics(account,ends,window or start) if valid else dict(status='INVALID_OR_INSOLVENT'),
        min_intraday_nav=minimum,min_intraday_to_prior_close_peak=ratio if valid else None,
        distribution_charges=sum(r['distribution_charge'] for r in account['ledger']),fills=len(account['fills']),
        fill_reasons=dict(collections.Counter(f['reason'] for f in account['fills'])),
        events=dict(collections.Counter(e['event'] for e in overlay.events)))
    return (result,account,overlay.events) if keep else result


def unit_audit(prices,audit,start):
    sources={}
    for name in audit['input_sha256']:
        obj=json.loads(Path(name).read_text())
        if '/v1/corporate-actions?' in obj['url']:sources['actions']=obj['payload']['corporate_actions']
        else:sources['raw']=obj['payload']['bars']
    result={};exceptions=[]
    for symbol in ('SOXS','SOXX'):
        raw={r['t'][:10]:r for r in sources['raw'][symbol]}
        splits=[r for k in ('forward_splits','reverse_splits') for r in sources['actions'].get(k,[]) if r['symbol']==symbol and r['ex_date']<=audit['end']]
        maximum={k:0. for k in ('open','high','low','close')}
        for row in prices[symbol]:
            factor=math.prod(float(s['old_rate'])/float(s['new_rate']) for s in splits if s['ex_date']>row['session'])
            for key,source in [('open','o'),('high','h'),('low','l'),('close','c')]:
                error=abs(row[key]/raw[row['session']][source]/factor-1)
                maximum[key]=max(maximum[key],error)
                if error>1e-4:
                    if symbol=='SOXS' or row['session']>=start:raise ValueError('ACTIVE_OHLC_UNIT_MISMATCH')
                    exceptions.append(dict(symbol=symbol,date=row['session'],field=key,relative_error=error))
        result[symbol]=maximum
    return dict(status='PASS_ACTIVE_OHLC',maximum_relative_error=result,soxx_prewarm_exceptions=exceptions)


def input_prefix_hashes(prices,dividends,end):
    return dict(prices={s:hashlib.sha256(canonical([
        [r[k] for k in ('session','open','high','low','close','volume')]
        for r in rows if r['session']<=end])).hexdigest() for s,rows in prices.items()},
        dividends={s:hashlib.sha256(canonical({d:v for d,v in values.items() if d<=end})).hexdigest() for s,values in dividends.items()})


def assert_frozen_prefix(old,prefix,old_events,prefix_events):
    if old['ledger']!=prefix['ledger']:raise ValueError('FROZEN_LEDGER_PREFIX_CHANGED')
    if old['pending']!=prefix['pending']:raise ValueError('FROZEN_PENDING_CHANGED')
    if old_events!=prefix_events:raise ValueError('FROZEN_EVENTS_CHANGED')


def run():
    now=dt.datetime.now(UTC);folder=ROOT/'research'/('tail_guard_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    days,bars,ends,prices,dividends,audit=inputs();start=days[499]
    signals=features(days,prices,ends);cal=calibrate(signals,start);grid=configurations()
    paths=[Path(__file__).with_name(n) for n in ('tail_guard.py','tail_guard_study.py','alpha_controls.py','alpha_account.py','alpha_study.py','market_controls.py','research.py','engine.py')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};rules=copy.deepcopy(engine.RULES)
    protocol=dict(created_at=now.isoformat(),grid=grid,costs=COSTS,main_cost=COSTS[MAIN],calibration=cal,
        source_hashes=hashes,start=start,end=days[-1],
        hypothesis='Price-defined tail regime; only clip intents above cap, preserve ordinary refills below cap; no exposure-defined self-triggered exits',
        execution='Completed close freezes quantity; next open; old-position NAV checked before execution, then daily high',
        release='First clear close or three consecutive clear closes; re-entry discards obsolete recovery inventory',
        recovery='None preserves base recovery; full/fixed-half recovery after price repair at completed week and foundation guards; normal refill offsets deficit',
        interpretation='Same-rule recovery comparisons include state feedback, not isolated direct recovery contribution',
        selection='Train<=2020 all6 survive top12 by CAGR; validation2021-22 all6 + >=90% relative70 CAGR, rank Calmar then CAGR, lock2 before2023+; no replacement',
        evidence='RETROSPECTIVE_EXPOSED_HISTORY; full sample ranking descriptive; real broker/PIT promotion still BLOCKED')
    atomic_write(folder/'protocol.json',canonical(protocol))
    for path in paths:atomic_write(folder/'source_snapshot'/path.name,path.read_bytes())
    audit['ohlc_units']=unit_audit(prices,audit,start);atomic_write(folder/'input_audit.json',canonical(audit))
    train=[b for b in bars if b['date']<='2020-12-31'];validation=[b for b in bars if b['date']<='2022-12-31']
    training=[]
    for i,c in enumerate(grid):
        runs=[evaluate(c,train,ends,signals,cal,start,dividends['SOXS'],cost) for cost in COSTS]
        training.append(dict(config=c,runs=runs,survives_all_costs=survives(runs)))
        if (i+1)%25==0:print(json.dumps(dict(phase='train',done=i+1,total=len(grid))),flush=True)
    shortlisted=sorted([r for r in training[3:] if r['survives_all_costs']],key=lambda r:r['runs'][MAIN]['metrics']['cagr'],reverse=True)[:12]
    refval=[evaluate(grid[2],validation,ends,signals,cal,start,dividends['SOXS'],cost,'2021-01-01') for cost in COSTS]
    refcagr=refval[MAIN]['window_metrics'].get('cagr') if survives(refval) else None
    floor=(.9*refcagr if refcagr>0 else refcagr) if refcagr is not None else None
    validated=[]
    for row in shortlisted:
        runs=[evaluate(row['config'],validation,ends,signals,cal,start,dividends['SOXS'],cost,'2021-01-01') for cost in COSTS]
        validated.append(dict(config=row['config'],runs=runs,survives_all_costs=survives(runs)))
    qualified=[r for r in validated if r['survives_all_costs'] and floor is not None and r['runs'][MAIN]['window_metrics']['cagr']>=floor]
    qualified.sort(key=lambda r:(r['runs'][MAIN]['window_metrics']['calmar'] or -999,r['runs'][MAIN]['window_metrics']['cagr']),reverse=True)
    locked=[r['config'] for r in qualified[:2]]
    atomic_write(folder/'locked_before_later_history.json',canonical(dict(training=training,validation=validated,validation_floor=floor,locked=locked)))
    print(json.dumps(dict(phase='locked',ids=[c['id'] for c in locked])),flush=True)
    rows=[]
    for i,c in enumerate(grid):
        runs=[evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],cost,'2023-01-01') for cost in COSTS]
        rows.append(dict(config=c,runs=runs,survives_all_costs=survives(runs)))
        if (i+1)%25==0:print(json.dumps(dict(phase='full',done=i+1,total=len(grid))),flush=True)
    eligible=[r for r in rows[3:] if r['survives_all_costs']]
    best=max(eligible,key=lambda r:r['runs'][MAIN]['metrics']['cagr']) if eligible else None
    ref=rows[2];cagr_floor=.9*ref['runs'][MAIN]['metrics']['cagr'] if ref['survives_all_costs'] else None
    high=[r for r in eligible if cagr_floor is not None and r['runs'][MAIN]['metrics']['cagr']>=cagr_floor]
    calmar=max(high,key=lambda r:r['runs'][MAIN]['metrics']['calmar']) if high else None
    lookup={r['config']['id']:r for r in rows}
    watches=[c for c in locked if lookup[c['id']]['survives_all_costs']]
    if ref['survives_all_costs']:watches.append(grid[2])
    inspect={r['config']['id']:r['config'] for r in rows[1:3]}
    for row in (best,calmar):
        if row:inspect[row['config']['id']]=row['config']
    for c in watches:inspect[c['id']]=c
    details={};verification={}
    for ident,c in inspect.items():
        summary,account,events=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],keep=True)
        atomic_write(folder/(ident+'_account.json'),canonical(account));atomic_write(folder/(ident+'_events.json'),canonical(events))
        _,prefix,pe=evaluate(c,bars[:2000],ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],keep=True)
        assert account['ledger'][:2000]==prefix['ledger']
        assert [e for e in events if e['date']<=days[1999]]==pe
        verification[ident]='PREFIX_LEDGER_AND_EVENTS_EQUAL'
        details[ident]=dict(margin30=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],margin=.3),
            margin50=evaluate(c,bars,ends,signals,cal,start,dividends['SOXS'],COSTS[MAIN],margin=.5))
    assert engine.RULES==rules and all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in hashes.items())
    pairs=[]
    if best and best['config']['signal']!='always':
        cfg=best['config'];pairs=[r for r in rows[3:] if all(r['config'].get(k)==cfg[k] for k in ('foundation','signal','cap','clear_days'))]
    result=dict(start=start,end=days[-1],results=rows,best_full_sample=best,calmar_retaining90=calmar,cagr_floor=cagr_floor,
        locked=locked,watchlist=watches,matched_recovery=pairs,stress=details,verification=verification,
        formal_status='BLOCKED_BROKER_PIT',forward_status='WAIT_NEW_SESSION',selection_trial_count=100)
    atomic_write(folder/'results.json',canonical(result))
    atomic_write(folder/'frozen_watchlist.json',canonical(dict(frozen_at=now.isoformat(),last_session=days[-1],
        configs=watches,calibration=cal,source_hashes=hashes,financial_cost=COSTS[MAIN],trade_start=start,
        input_prefix_hashes=input_prefix_hashes(prices,dividends,days[-1]))))
    render(folder,result)
    atomic_write(ROOT/'research'/'tail_guard_latest.json',canonical(dict(report=str(folder/'results.json'))))
    print(json.dumps(dict(folder=str(folder),best=None if best is None else best['config']['id'],
        calmar=None if calmar is None else calmar['config']['id'],watch=[c['id'] for c in watches],survives=len(eligible))),flush=True)


def render(folder,result):
    picked=result['results'][:7]
    for row in (result['best_full_sample'],result['calmar_retaining90']):
        if row and row not in picked:picked.append(row)
    for c in result['locked']:
        row=next(r for r in result['results'] if r['config']['id']==c['id'])
        if row not in picked:picked.append(row)
    lines=['# SOXS价格风险状态与条件敞口保护','',f"共同窗口：{result['start']} 至 {result['end']}。100保护方案＋3对照、6成本。",
        '主成本：5%借券年费、额外单边10bp、3.6bp费用、所有恢复额外25bp，计入除息日分配款补偿。',
        '原策略基础不变；风险段只由价格信号定义，敞口仅决定覆盖幅度。低于目标允许基础策略的普通补空，下一开盘按冻结股数执行。','',
        '|方案|年化|最大收盘回撤|Calmar|最大收盘敞口|六成本存活|','|---|---:|---:|---:|---:|---|']
    for r in picked:
        m=r['runs'][MAIN]['metrics'];fields=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}",f"{m['max_exposure']:.2f}"] if 'cagr' in m else ['失效']*4
        lines.append('|'+ '|'.join([r['config']['id']]+fields+[str(r['survives_all_costs'])])+'|')
    lines+=['','## 恢复规则配对（含仓位反馈）','', '|方案|年化|最大回撤|Calmar|','|---|---:|---:|---:|']
    for r in result['matched_recovery']:
        m=r['runs'][MAIN]['metrics'];fields=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}"] if 'cagr' in m else ['失效']*3
        lines.append('|'+ '|'.join([r['config']['id']]+fields)+'|')
    lines+=['','训练2020年底以前；2021—2022验证先锁定，之后才检查2023以后历史。历史已被研究接触，不是独立样本外。',
        f"预锁定：{[c['id'] for c in result['locked']]}；后段存活观察清单：{[c['id'] for c in result['watchlist']]}。",
        '状态WAIT_NEW_SESSION表示没有冻结后的新交易日，不代表前向验证成功。正式晋升仍受真实借券、保证金、历史PIT及发行人分配款对账阻断。',
        '敞口目标只决定收盘股数，不保证跳空及日内敞口上限；不能用下一开盘回补挽救已非正净值路径。',
        '额外恢复none保留原策略恢复；full/half等待价格修复及完整周，正常补空抵扣。价格重新恶化取消旧恢复目标。',
        '恢复会改变后续敞口、回补数量和门禁，配对仅比较完整策略，不把差额称纯恢复贡献。',
        '独立审计未发现上轮账户重大错误，但上轮压力配对同样包含仓位反馈；旧报告保留，本次明确更正解释。',
        '日OHLC单位校验、保证金代理失败日期、全部成本结果、逐日账本、事件与源快照见本目录。',
        '运行：本地虚拟环境 python -B -m tools.soxs_template.tail_guard_study；不采集网络、不改日报或冠军、不下单。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


def forward(folder):
    folder=Path(folder);frozen=json.loads((folder/'frozen_watchlist.json').read_text())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h for p,h in frozen['source_hashes'].items()):raise ValueError('FROZEN_SOURCE_CHANGED')
    days,bars,ends,prices,dividends,audit=inputs();checks={}
    unit_audit(prices,audit,frozen['trade_start'])
    if input_prefix_hashes(prices,dividends,frozen['last_session'])!=frozen['input_prefix_hashes']:raise ValueError('FROZEN_INPUT_PREFIX_CHANGED')
    if not frozen['configs']:status='BLOCKED_NO_SURVIVING_WATCHLIST'
    elif days[-1]<=frozen['last_session']:status='WAIT_NEW_SESSION'
    else:
        signals=features(days,prices,ends)
        for c in frozen['configs']:
            old=json.loads((folder/(c['id']+'_account.json')).read_text())
            old_events=json.loads((folder/(c['id']+'_events.json')).read_text())
            _,prefix,pe=evaluate(c,[b for b in bars if b['date']<=frozen['last_session']],ends,signals,
                frozen['calibration'],frozen['trade_start'],dividends['SOXS'],tuple(frozen['financial_cost']),keep=True)
            assert_frozen_prefix(old,prefix,old_events,pe)
            result,account,events=evaluate(c,bars,ends,signals,frozen['calibration'],frozen['trade_start'],
                dividends['SOXS'],tuple(frozen['financial_cost']),keep=True)
            if account['ledger'][:len(old['ledger'])]!=old['ledger']:raise ValueError('FROZEN_LEDGER_PREFIX_CHANGED')
            checks[c['id']]=result
            atomic_write(folder/'forward'/(c['id']+'_'+days[-1]+'.json'),canonical(account))
        status='PASS_RESEARCH_ONLY' if all(r['alive'] for r in checks.values()) else 'BLOCKED_NONPOSITIVE'
    result=dict(status=status,last_session=days[-1],new_sessions=sum(d>frozen['last_session'] for d in days),checks=checks)
    atomic_write(folder/'forward_status.json',canonical(result));print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--forward');parser.add_argument('--collect',action='store_true')
    args=parser.parse_args()
    if args.collect:
        from .alpha_study import collect
        collect()
    if args.forward:forward(args.forward)
    else:run()
