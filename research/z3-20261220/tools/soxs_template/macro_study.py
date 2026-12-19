"""Independent macro timing replay on an audited immutable ETF research window."""
import argparse
import collections
import copy
import datetime as dt
import hashlib
import itertools
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical, expected_sessions
from tools.data_center.sources import upstream
from . import engine, research
from .monitor import DATA, ROOT, Evidence
from .alpha_account import simulate, adjusted_dividends
from .alpha_controls import features, controller as price_controller
from .macro_controls import controller as macro_controller
from .macro_inputs import load_snapshot
from .macro_signals import build_signals
from .strict_search import COSTS, MAIN
from .tail_guard_study import unit_audit

SEED = ROOT/'research/tail_guard_20261015T075301_201402Z'


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def frozen_inputs(seed=SEED):
    frozen = json.loads((seed/'frozen_watchlist.json').read_text(encoding='utf-8'))
    audit = json.loads((seed/'input_audit.json').read_text(encoding='utf-8'))
    for name, expected in frozen['source_hashes'].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != expected:
            raise ValueError('FROZEN_IMPLEMENTATION_CHANGED')
    evidence = Evidence(DATA); by_day = {s: {} for s in ('SOXS','SOXX','QQQ','SPY')}
    for ref, expected in audit['raw_sha256'].items():
        obj = evidence.raw(ref)
        if evidence.files[ref] != expected:
            raise ValueError('FROZEN_RAW_CHANGED')
        request = obj.get('request', {}); symbol = request.get('symbol')
        if symbol not in by_day:
            continue
        if obj['source'] != 'alpaca' or request.get('feed') != 'sip' or request.get('adjustment') != 'split':
            raise ValueError('FROZEN_SOURCE_IDENTITY')
        for row in obj['payload']:
            if '2016-10-13' <= row[0] <= frozen['last_session']:
                if row[0] in by_day[symbol] and by_day[symbol][row[0]] != row:
                    raise ValueError('AMBIGUOUS_FROZEN_PRICE')
                by_day[symbol][row[0]] = row
    prices = {}
    for symbol, mapping in by_day.items():
        rows = [mapping[d] for d in sorted(mapping)]
        if digest(rows) != frozen['input_prefix_hashes']['prices'][symbol]:
            raise ValueError('FROZEN_PRICE_HASH_MISMATCH')
        prices[symbol] = [dict(zip(('session','open','high','low','close','volume'), r[:6])) for r in rows]
        if [r['session'] for r in prices[symbol]] != expected_sessions('us_equity','2016-10-13',frozen['last_session']):
            raise ValueError('FROZEN_SESSION_GAP')
    actions = None
    for name, expected in audit['input_sha256'].items():
        body = Path(name).read_bytes()
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError('FROZEN_ACTION_INPUT_HASH_MISMATCH')
        obj = json.loads(body)
        if 'corporate_actions' in obj['payload']:
            actions = obj['payload']['corporate_actions']
    if actions is None:
        raise ValueError('FROZEN_CORPORATE_ACTIONS_MISSING')
    dividends = {s: adjusted_dividends(actions, s, frozen['last_session']) for s in prices}
    if {s:digest(v) for s,v in dividends.items()} != frozen['input_prefix_hashes']['dividends']:
        raise ValueError('FROZEN_DISTRIBUTION_HASH_MISMATCH')
    audit = copy.deepcopy(audit); audit['ohlc_units'] = unit_audit(prices,audit,frozen['trade_start'])
    days = [r['session'] for r in prices['SOXS']]
    dates = [dt.date.fromisoformat(d) for d in days]
    ends = {d.isoformat() for d,_ in upstream('soxs_monitor_indicators').weeks_from_dates(
        dates,{d:r['close'] for d,r in zip(dates,prices['SOXS'])})}
    bars = [dict(date=r['session'],**{k:r[k] for k in ('open','high','low','close')}) for r in prices['SOXS']]
    return days,bars,ends,prices,dividends,audit,frozen


def configs(models):
    rows = [dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
            dict(id='RELATIVE70_REFERENCE',foundation='relative70')]
    for model in models:
        rows.append(dict(id=model+'_gate',foundation='relative70',model=model,cut=0.,recovery='none',wait=1))
        for cut,recovery,wait in itertools.product((.1,.25,.5),('none','full','half'),(0,1)):
            rows.append(dict(id=f'{model}_cut{cut:g}_{recovery}_wait{wait}',foundation='relative70',
                             model=model,cut=cut,recovery=recovery,wait=wait))
    return rows


def replay(config,bars,ends,price_signals,macro_signals,cal,start,dividends,cost,margin=None):
    foundation = price_controller(dict(foundation=config['foundation']),price_signals,cal,ends)
    macro = macro_controller(config,macro_signals[config['model']],price_signals,ends) if 'model' in config else None
    def apply(day,price,shares,nav,pending,state):
        pending = foundation(day,price,shares,nav,pending,state)
        return macro(day,price,shares,nav,pending,state) if macro else pending
    kwargs = dict(trend_risk=False,warmup_weeks=1) if config['foundation']=='pure' else {}
    if config['foundation']=='relative70':
        kwargs.update(parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1)
    account = simulate(bars,ends,trade_start=start,borrow=cost[0],extra_slippage=cost[1],
                       dividends=dividends,risk_control=apply,margin=margin,**kwargs)
    return account, macro.events if macro else []


def measure(account,ends,start,events):
    alive = account['status']=='PASS_PRICE_PROXY'
    rows = [r for r in account['ledger'] if r['date']>=start]
    peak = 20000.; dd = 0.
    for row in rows:
        if row.get('intraday_low_nav') is not None:
            dd = min(dd,row['intraday_low_nav']/peak-1)
        peak = max(peak,row['nav'])
    return dict(alive=alive,account_status=account['status'],
        failure_date=None if alive else account['ledger'][-1]['date'],
        failure_event=None if alive else account['ledger'][-1].get('event'),
        metrics=research.metrics(account,ends,start) if alive else dict(status='INVALID_OR_INSOLVENT'),
        min_intraday_nav=min((r.get('intraday_low_nav',r['nav']) for r in rows),default=None),
        intraday_to_close_peak_drawdown=dd,events=dict(collections.Counter(e['event'] for e in events)),
        fill_reasons=dict(collections.Counter(f['reason'] for f in account['fills'])),
        distribution_charges=sum(r['distribution_charge'] for r in rows))


def evaluate(config,bars,ends,price,macro,cal,start,dividends,cost,window=None,margin=None):
    account,events = replay(config,bars,ends,price,macro,cal,start,dividends,cost,margin)
    result = measure(account,ends,start,events)
    result['window_metrics'] = research.metrics(account,ends,window or start) if result['alive'] else dict(status='INVALID_OR_INSOLVENT')
    return result


def alive_all(runs):
    return len(runs)==len(COSTS) and all(r['alive'] and r['min_intraday_nav']>0 for r in runs)


def retain(candidate,reference,window='metrics',strict=False):
    c,r = candidate[window],reference[window]
    if c.get('cagr') is None or r.get('cagr') is None or c.get('calmar') is None or r.get('calmar') is None:
        return False
    floor=.9*r['cagr'] if r['cagr']>0 else r['cagr']
    return c['cagr']>=floor and (not strict or c['calmar']>r['calmar']+1e-8)


def signal_coverage(days,ends,signals,start,end):
    weeks=[d for d in days if start<=d<=end and d in ends]
    return dict(weeks=len(weeks),known_weeks=sum(signals[d]['known'] for d in weeks))


def assert_prefix(account,events,prefix,prefix_events,boundary):
    future=[{k:v for k,v in f.items() if k not in ('execution_date','execution_price','fee')}
            for f in account['fills'] if f['signal_date']<=boundary<f['execution_date']]
    if account['pending'] is not None and account['pending']['signal_date']<=boundary:
        future.append(account['pending'])
    if (len(future)>1 or prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary]
        or prefix_events!=[e for e in events if e['date']<=boundary]
        or prefix['pending']!=(future[0] if future else None)):
        raise ValueError('MACRO_LEDGER_PENDING_OR_EVENT_PREFIX_CHANGED')


def run_window(label,models,days,bars,ends,prices,macro,cal,start,dividends,folder,snapshot_series):
    train_end,val_start,val_end,later = ('2020-12-31','2021-01-01','2022-12-31','2023-01-01') if label=='long' else (
        '2024-12-31','2025-01-01','2025-12-31','2026-01-01')
    grid=configs(models); price=features(days,prices,ends)
    train=[b for b in bars if b['date']<=train_end]; validation=[b for b in bars if b['date']<=val_end]
    def runs(c,frame,window=None):
        return [evaluate(c,frame,ends,price,macro,cal,start,dividends,cost,window) for cost in COSTS]
    coverage={m:{period:signal_coverage(days,ends,macro[m],left,right)
                  for period,left,right in (('train',start,train_end),('validation',val_start,val_end),('full',start,days[-1]))}
              for m in models}
    reftrain=runs(grid[2],train)
    training=[dict(config=c,runs=runs(c,train)) for c in grid[3:]]
    shortlist=sorted([r for r in training if alive_all(r['runs']) and retain(r['runs'][MAIN],reftrain[MAIN])
        and coverage[r['config']['model']]['train']['known_weeks']==coverage[r['config']['model']]['train']['weeks']],
                     key=lambda r:(r['runs'][MAIN]['metrics']['calmar'] or -1e9,r['runs'][MAIN]['metrics']['cagr']),reverse=True)[:12]
    refval=runs(grid[2],validation,val_start); qualified=[]; checked=[]
    for row in shortlist:
        rr=runs(row['config'],validation,val_start); item=dict(config=row['config'],runs=rr);checked.append(item)
        c,r=rr[MAIN]['window_metrics'],refval[MAIN]['window_metrics']
        if (alive_all(rr) and retain(rr[MAIN],refval[MAIN],'window_metrics',True)
            and c['max_drawdown']>r['max_drawdown']+1e-8
            and coverage[row['config']['model']]['validation']['known_weeks']==coverage[row['config']['model']]['validation']['weeks']):
            qualified.append(item)
    locked=sorted(qualified,key=lambda r:(r['runs'][MAIN]['window_metrics']['calmar'],
                                          r['runs'][MAIN]['window_metrics']['cagr']),reverse=True)[:2]
    atomic_write(folder/(label+'_locked_before_later.json'),canonical(dict(training=training,validation=checked,locked=locked)))
    full=[]
    for i,c in enumerate(grid):
        rr=runs(c,bars); full.append(dict(config=c,runs=rr,survives_all_costs=alive_all(rr)))
        if (i+1)%20==0:print(json.dumps(dict(window=label,phase='full',done=i+1,total=len(grid))),flush=True)
    reference=full[2]['runs'][MAIN]
    descriptive=sorted([r for r in full[3:] if r['survives_all_costs'] and retain(r['runs'][MAIN],reference)],
                       key=lambda r:(r['runs'][MAIN]['metrics']['calmar'] or -1e9,r['runs'][MAIN]['metrics']['cagr']),reverse=True)
    watched=[grid[2]]+[r['config'] for r in locked]
    if descriptive and descriptive[0]['config'] not in watched:watched.append(descriptive[0]['config'])
    delayed=build_signals(days,snapshot_series,extra_sessions=5)
    stress=[]
    for c in watched:
        account,events=replay(c,bars,ends,price,macro,cal,start,dividends,COSTS[MAIN])
        atomic_write(folder/(label+'_'+c['id']+'_account.json'),canonical(account))
        atomic_write(folder/(label+'_'+c['id']+'_events.json'),canonical(events))
        for boundary in (train_end,val_end):
            prefix,pe=replay(c,[b for b in bars if b['date']<=boundary],ends,price,macro,cal,start,dividends,COSTS[MAIN])
            assert_prefix(account,events,prefix,pe,boundary)
        stress.append(dict(config=c,extra_week_release_delay=evaluate(c,bars,ends,price,delayed,cal,start,dividends,COSTS[MAIN]),
            margin30=evaluate(c,bars,ends,price,macro,cal,start,dividends,COSTS[MAIN],margin=.3),
            margin50=evaluate(c,bars,ends,price,macro,cal,start,dividends,COSTS[MAIN],margin=.5),
            subperiods={a:research.metrics(account,ends,a,b) for a,b in ((start,train_end),(val_start,val_end),(later,days[-1]))}))
    result=dict(start=start,end=days[-1],coverage=coverage,full=full,locked=[r['config'] for r in locked],stress=stress,
                best_descriptive=descriptive[0]['config'] if descriptive else None,
                interpretation='RETROSPECTIVE_RELEASE_LAG_PROXY; not historical PIT or independent OOS; no promotion')
    atomic_write(folder/(label+'_results.json'),canonical(result))
    return result


def markdown(results,snapshot,audit):
    lines=['# SOXS宏观择时独立研究','',
           '**当前版本＋发布时间滞后代理研究，不是历史PIT、独立样本外或实盘晋升证据。**',
           '旧ETF冻结窗口截至2026-10-14；当前行情门禁失败不被绕过，本工具只对经过哈希及账本复验的旧快照研究。',
           '信用仅2023年后，长短窗口独立初始化20,000美元、同窗对照，不跨窗排名。',
           '主成本：借券5%、额外单边10bp、费用3.6bp、所有恢复25bp，计入分配款；净值随账户复利。','']
    for label,res in results.items():
        lines += [f"## {'长窗口' if label=='long' else '信用短窗口'}：{res['start']}—{res['end']}",'',
                  '|方案|年化|最大收盘回撤|Calmar|六成本存活|','|---|---:|---:|---:|---|']
        selected=res['full'][:3]
        for model in res['coverage']:
            rows=[r for r in res['full'][3:] if r['config']['model']==model and r['survives_all_costs']]
            rows.sort(key=lambda r:r['runs'][MAIN]['metrics'].get('calmar') or -1e9,reverse=True)
            if rows:selected.append(rows[0])
        for row in selected:
            m=row['runs'][MAIN]['metrics']
            cells=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m['calmar'] is not None else '—'] if 'cagr' in m else ['失效']*3
            lines.append('|'+ '|'.join([row['config']['id'],*cells,str(row['survives_all_costs'])])+'|')
        lines += ['',f"训练/验证锁定候选：{json.dumps(res['locked'],ensure_ascii=False)}。失败不补选。",
                  f"全史保留参考90%收益后的探索性候选：{json.dumps(res['best_descriptive'],ensure_ascii=False)}；不是已验证赢家。",
                  '数据已知完整周：'+json.dumps(res['coverage'],ensure_ascii=False),
                  '历史后段和发布时间延迟、30%/50%保证金代理压力结果见同名JSON；历史正净值不能证明可真实交易。','']
        for row in res['stress']:
            lines.append(f"- {row['config']['id']}：额外一周发布延迟={row['extra_week_release_delay']['account_status']}；"
                         f"30%/50%保证金代理={row['margin30']['account_status']}/{row['margin50']['account_status']}。")
            delayed=row['extra_week_release_delay']['metrics']
            if 'cagr' in delayed:
                lines.append(f"  延迟后年化{delayed['cagr']:.2%}、回撤{delayed['max_drawdown']:.2%}、Calmar {delayed['calmar']:.3f}。")
        if res['best_descriptive']:
            best=next(r for r in res['full'] if r['config']==res['best_descriptive'])['runs'][MAIN]
            lines.append('探索性候选宏观事件次数：'+json.dumps(best['events'],ensure_ascii=False)+'。')
            lines.append('恢复方法若未实际产生额外恢复成交，则成绩相同不证明恢复规则有效。')
    lines += ['','## 数据口径','',
        'DFII10为本次官方FRED补取的当前版本；其他宏观来自只读本地数据中心。所有精确历史发布时间未知，不能用2026首次采集时间冒充过去可见。',
        '利率及信用保守延后两个联邦工作日；美元按下周一批次发布、假日顺延并再延一天；NFCI按次周三及假日顺延。此日历代理不能消除历史版本修订。',
        '宏观只在完整周末触发一次减仓，恢复按原风控门禁执行；未知输入不自动变成风险解除。',
        '原ETF研究输入、原代码及完整参考账本复验通过；未修改原策略、监控checkpoint、账户凭据或日报暂停状态。',
        '运行环境：H:/Quant/data/local/data_center/.venv/Scripts/python.exe -B -m tools.soxs_template.macro_study --snapshot <内容哈希宏观快照路径>',
        '本次不读取真实账户，不下单、不撤单、不晋升。']
    return '\n'.join(lines)+'\n'


def run(snapshot_path):
    snapshot=load_snapshot(snapshot_path)
    if any(snapshot['series'][n]['status']!='AVAILABLE' for n in ('DFII10','DTWEXBGS','NFCI')):
        raise ValueError('REQUIRED_MACRO_SERIES_UNAVAILABLE')
    days,bars,ends,prices,dividends,audit,frozen=frozen_inputs()
    macro=build_signals(days,snapshot['series'])
    now=dt.datetime.now(UTC);folder=ROOT/'research'/('macro_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    paths=[Path(__file__),Path(__file__).with_name('macro_signals.py'),Path(__file__).with_name('macro_controls.py'),
           Path(__file__).with_name('macro_inputs.py')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(n) for n in frozen['source_hashes']]}
    protocol=dict(created_at=now.isoformat(),snapshot=str(Path(snapshot_path).resolve()),source_hashes=hashes,
        protected_source_hashes=protected,macro_snapshot_sha256=Path(snapshot_path).stem,
        models=dict(long=('rates_dollar','nfci','rates_or_nfci'),short=('credit','credit_or_rates')),
        thresholds=dict(credit_pp=.50,real_rate_pp=.25,dollar_return=.02,nfci_level=0,nfci_4week_change=.15),
        grid=dict(cuts=(.1,.25,.5),recovery=('none','full','half'),wait_complete_weeks=(0,1),gate_control=True),
        costs=COSTS,main_cost=COSTS[MAIN],execution='Full-week close decisions; next session open; original account engine',
        selection='Training six-cost positive NAV and >=90% reference CAGR; top12 by training Calmar; validation 90% CAGR, shallower DD, higher Calmar, full known macro coverage; lock2 before later',
        evidence='CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT; all historical periods previously observed; no production')
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'input_audit.json',canonical(audit))
    for path in paths:atomic_write(folder/'source_snapshot'/path.name,path.read_bytes())
    base,events=replay(dict(id='RELATIVE70_REFERENCE',foundation='relative70'),bars,ends,
        features(days,prices,ends),macro,frozen['calibration'],frozen['trade_start'],dividends['SOXS'],COSTS[MAIN])
    old=json.loads((SEED/'RELATIVE70_REFERENCE_account.json').read_text(encoding='utf-8'))
    if old!=base:raise ValueError('FROZEN_REFERENCE_ACCOUNT_NOT_IDENTICAL')
    results={}
    results['long']=run_window('long',protocol['models']['long'],days,bars,ends,prices,macro,
        frozen['calibration'],frozen['trade_start'],dividends['SOXS'],folder,snapshot['series'])
    if snapshot['series']['BAMLH0A0HYM2']['status']=='AVAILABLE':
        delayed=build_signals(days,snapshot['series'],extra_sessions=5)
        start=next(d for d in days if d in ends and macro['credit_or_rates'][d]['known']
                   and delayed['credit_or_rates'][d]['known'])
        results['short']=run_window('short',protocol['models']['short'],days,bars,ends,prices,macro,
            frozen['calibration'],start,dividends['SOXS'],folder,snapshot['series'])
    for name,expected in {**hashes,**protected}.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=expected:raise ValueError('SOURCE_CHANGED_DURING_RESEARCH')
    atomic_write(folder/'verification.json',canonical(dict(original_reference_account_identical=True,
        protected_sources_unchanged=True,ledger_pending_and_events_prefix=True,orders_enabled=False,historical_pit=False)))
    atomic_write(folder/'report.md',markdown(results,snapshot,audit).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),windows={k:dict(start=v['start'],end=v['end'],locked=v['locked'],
          best_descriptive=v['best_descriptive']) for k,v in results.items()})),flush=True)
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,required=True)
    run(parser.parse_args().snapshot)
