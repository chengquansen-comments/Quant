"""Positive-equity constrained SOXS search; retrospective research, never promotion."""
import copy
import datetime as dt
import hashlib
import itertools
import json
from pathlib import Path

from tools.data_center.storage import Store, UTC, atomic_write, canonical, load_bars
from tools.data_center.alpaca import latest_session
from tools.data_center.sources import upstream
from . import engine
from .monitor import DATA, ROOT, market_audit, Evidence
from .research import simulate, metrics

COSTS = [(b, s) for b, s in itertools.product((0., .05, .10), (0., .001))]
MAIN = 3  # Assumed 5% annual borrow and 10bp additional adverse one-way slippage.


def configurations():
    grid = []
    for base, trigger, scale, restore in itertools.product((.4,.5,.625,.7,.75),(.2,.25,.3),(.5,1.,1.5,2.),(False,True)):
        params = dict(base_target=base, two_week_risk=trigger,
                      early_cuts=[v*scale for v in engine.RULES['early_cuts']],
                      late_cuts=[v*scale for v in engine.RULES['late_cuts']])
        grid.append(dict(id=f'trend_b{base:g}_t{trigger:g}_m{scale:g}_r{int(restore)}',
                         kwargs=dict(parameters=params,restore=restore)))
    for base in (.4,.5,.625,.7,.75):
        grid.append(dict(id=f'pure_b{base:g}',kwargs=dict(parameters={'base_target':base},trend_risk=False,warmup_weeks=1)))
    for base, trigger, cut in itertools.product((.625,.7),(.15,.2,.25),(.05,.1,.15)):
        grid.append(dict(id=f'shock_b{base:g}_t{trigger:g}_c{cut:g}',
                         kwargs=dict(parameters={'base_target':base},shock_trigger=trigger,shock_cut=cut)))
    for cap in (1.,1.5,2.):
        grid.append(dict(id=f'cap{cap:g}',kwargs=dict(exposure_trigger=cap)))
    assert len(grid)==146 and len({c['id'] for c in grid})==146
    return grid


def evaluate(config, bars, ends, cost, window=None, keep=False):
    borrow, slip = cost
    account = simulate(bars,ends,borrow=borrow,extra_slippage=slip,zero_equity_intraday=True,**config['kwargs'])
    alive = account['status']=='PASS_PRICE_PROXY'
    peak, minimum, lowest_ratio = engine.RULES['initial_equity'], None, 1.
    if alive:
        for row in account['ledger']:
            low = row['intraday_low_nav']
            if low <= 0 or row['nav'] <= 0:
                raise AssertionError('NONPOSITIVE_EQUITY_PASSED_GATE')
            minimum = low if minimum is None else min(minimum,low)
            lowest_ratio = min(lowest_ratio,low/peak)
            peak=max(peak,row['nav'])
    result = dict(alive=alive,failure_date=None if alive else account['ledger'][-1]['date'],
                  failure_event=None if alive else account['ledger'][-1].get('event','NONPOSITIVE_CLOSE'),
                  metrics=metrics(account,ends),window_metrics=metrics(account,ends,window),
                  min_intraday_nav=minimum,min_intraday_to_prior_close_peak=lowest_ratio if alive else None,
                  fills=len(account['fills']),borrow=borrow,extra_slippage=slip)
    return (result,account) if keep else result


def admissible(runs):
    return len(runs)==6 and all(r['alive'] and r['metrics']['status']=='PASS_PRICE_PROXY'
                              and r['min_intraday_nav'] is not None and r['min_intraday_nav']>0 for r in runs)


def rank(row):
    m=row['runs'][MAIN]['metrics']
    return m['cagr'],m['max_drawdown']


def run():
    now=dt.datetime.now(UTC)
    folder=ROOT/'research'/('strict_positive_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    grid=configurations()
    reference=next(c for c in grid if c['id']=='trend_b0.625_t0.25_m1_r1')
    baseline=next(c for c in grid if c['id']=='pure_b0.625')
    original_rules=copy.deepcopy(engine.RULES)
    protocol=dict(created_at=now.isoformat(),hard_gate='NAV strictly positive before/after open fills and at daily high',
                  train_end='2020-12-31',validation_end='2022-12-31',holdout_start='2023-01-01',
                  configurations=grid,cost_scenarios=COSTS,main_cost=COSTS[MAIN],
                  objective='All six full-history scenarios survive; maximize main-cost CAGR, then smaller closing drawdown',
                  chronological='Train top12 by main-cost CAGR after zero/worst-cost survival; validate all6, retain >=90% reference validation CAGR; lock before holdout',
                  evidence='RETROSPECTIVE; full-sample search is not independent OOS or a future solvency guarantee',
                  source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in (Path(engine.__file__),Path(__file__),Path(__file__).with_name('research.py'))})
    atomic_write(folder/'protocol.json',canonical(protocol))
    for source in protocol['source_hashes']:
        atomic_write(folder/'source_snapshot'/Path(source).name,Path(source).read_bytes())
    store=Store(DATA,read_only=True)
    try:
        audit=market_audit(store,int(now.timestamp()*1000),latest_session(now),False,Evidence(DATA))
        if audit['status']!='PASS':
            raise ValueError('MARKET_GATE_BLOCKED')
        model=audit['reconstructed_strategy']
        raw=load_bars(store,'alpaca','us_equity','SOXS',model['start'],model['end'],adjustment='split',
                      as_of=int(now.timestamp()*1000))
    finally:
        store.close()
    bars=[dict(date=r['session'],open=r['open'],close=r['close'],high=r['high']) for r in raw]
    dates=[dt.date.fromisoformat(b['date']) for b in bars]
    indicator=upstream('soxs_monitor_indicators')
    ends={d.isoformat() for d,_ in indicator.weeks_from_dates(dates,dict(zip(dates,[b['close'] for b in bars])))}
    _,control=evaluate(reference,bars,ends,COSTS[0],keep=True)
    assert len(control['ledger'])==len(model['ledger'])
    assert all(all(a[k]==b[k] for k in ('cash','nav','short_shares')) for a,b in zip(control['ledger'],model['ledger']))
    train=[b for b in bars if b['date']<='2020-12-31']
    training=[]
    for i,c in enumerate(grid):
        zero=evaluate(c,train,ends,COSTS[0]);worst=evaluate(c,train,ends,COSTS[-1])
        main=evaluate(c,train,ends,COSTS[MAIN])
        training.append(dict(config=c,checked_zero=zero,checked_worst=worst,main=main))
        if (i+1)%40==0: print(json.dumps(dict(phase='training',completed=i+1,total=len(grid))),flush=True)
    valid_train=[r for r in training if all(r[k]['alive'] for k in ('checked_zero','checked_worst','main'))]
    shortlist=[r['config'] for r in sorted(valid_train,key=lambda r:r['main']['metrics']['cagr'],reverse=True)[:12]]
    if reference['id'] not in {c['id'] for c in shortlist}:shortlist.append(reference)
    atomic_write(folder/'training.json',canonical(dict(results=training,shortlist=shortlist)))
    before_holdout=[b for b in bars if b['date']<='2022-12-31']
    validation=[dict(config=c,runs=[evaluate(c,before_holdout,ends,cost,'2021-01-01') for cost in COSTS]) for c in shortlist]
    ref_val=next(r for r in validation if r['config']['id']==reference['id'])
    floor=.9*ref_val['runs'][MAIN]['window_metrics'].get('cagr',0.)
    qualified=[r for r in validation if admissible(r['runs']) and r['runs'][MAIN]['window_metrics']['cagr']>=floor]
    locked=max(qualified,key=rank)['config'] if qualified else None
    atomic_write(folder/'chronological_lock_before_holdout.json',canonical(dict(selected=locked,validation=validation,
                  reference_validation_floor=floor)))
    print(json.dumps(dict(phase='locked_before_holdout',selected=locked['id'] if locked else None)),flush=True)
    chronological=None if locked is None else dict(config=locked,
        runs=[evaluate(locked,bars,ends,cost,'2023-01-01') for cost in COSTS])
    all_full=[]
    for i,c in enumerate(grid):
        row=dict(config=c,runs=[evaluate(c,bars,ends,cost) for cost in COSTS])
        row['admissible']=admissible(row['runs'])
        all_full.append(row)
        if (i+1)%25==0:print(json.dumps(dict(phase='full_sample_exploration',completed=i+1,total=len(grid))),flush=True)
    survivors=sorted([r for r in all_full if r['admissible']],key=rank,reverse=True)
    best=survivors[0] if survivors else None
    for name,c in [('pure_baseline',baseline),('reference',reference)]+([('exploratory_best',best['config'])] if best else []):
        result,account=evaluate(c,bars,ends,COSTS[MAIN],keep=True)
        atomic_write(folder/(name+'_main_cost_account.json'),canonical(account))
    assert engine.RULES==original_rules
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in protocol['source_hashes'].items())
    result=dict(status='RESEARCH_ONLY',period=[bars[0]['date'],bars[-1]['date']],sessions=len(bars),
        hard_constraint='Strictly positive marked equity in all six tested cost scenarios',
        survivors=len(survivors),total=len(grid),full_sample_best=best,top10=survivors[:10],
        all_results=all_full,chronological=chronological,
        chronological_holdout_pass=chronological is not None and admissible(chronological['runs']),
        baseline=next(r for r in all_full if r['config']['id']==baseline['id']),
        reference=next(r for r in all_full if r['config']['id']==reference['id']),
        protocol=protocol,data_sha256=model['source_rows_sha256'],
        original_engine_changed=False,daily_strategy_changed=False,orders_enabled=False)
    atomic_write(folder/'results.json',canonical(result))
    atomic_write(folder/'report.md',render(result).encode())
    atomic_write(ROOT/'research/strict_positive_latest.json',canonical(dict(report=str(folder/'results.json'))))
    print(json.dumps(dict(report=str(folder/'report.md'),survivors=len(survivors),total=len(grid),
        full_sample_best=best['config'] if best else None,
        chronological=locked,chronological_holdout_pass=result['chronological_holdout_pass'])),flush=True)
    return result


def render(r):
    lines=['# SOXS 正净值硬约束搜索','',f"数据：{r['period'][0]}—{r['period'][1]}，{r['sessions']}个交易日。",'',
           f"硬约束：开盘交易前、扣费后及日内最高价对应净值均严格大于0；6个费用情景全部存活才准入。通过 {r['survivors']}/{r['total']} 组。",'',
           '主排序成本：假设年借券费5%＋额外单边10bp滑点；另含原3.6bp单边费用、恢复额外25bp滑点。',
           '全历史探索最优使用了全历史择参，不能称为独立OOS；时间分段候选另列，历史存活不保证未来。','',
           'Calmar = 年化收益 / 收盘最大回撤绝对值；爆仓路径不计算正常Calmar。', '',
           '| 路径 | 主成本年化 | 收盘最大回撤 | Calmar | 主成本最小盘中NAV/此前收盘峰值 | 六情景存活 |','|---|---:|---:|---:|---:|---|']
    rows=[('纯补空baseline',r['baseline']),('当前重建参考',r['reference'])]
    if r['full_sample_best']:rows.append(('全历史探索最优',r['full_sample_best']))
    if r['chronological']:rows.append(('时间分段锁定候选',r['chronological']))
    for label,row in rows:
        v=row['runs'][MAIN];m=v['metrics']
        if v['alive']:
            lines.append(f"| {label} | {m['cagr']:.2%} | {m['max_drawdown']:.2%} | {m['calmar']:.3f} | {v['min_intraday_to_prior_close_peak']:.4%} | {admissible(row['runs'])} |")
        else:lines.append(f"| {label} | 爆仓，不适用 | 不适用 | 不适用 | 不适用 | False，{v['failure_date']} |")
    lines+=['','## 候选规则','']
    for label,row in [('全史探索',r['full_sample_best']),('时间分段锁定',r['chronological'])]:
        lines += [label+'：','```json',json.dumps(row['config'] if row else None,ensure_ascii=False,indent=2),'```']
    lines+=['','## 主候选成本压力','', '| 借券费 | 额外单边滑点 | 年化 | 收盘回撤 | Calmar | 最小盘中净值 |','|---:|---:|---:|---:|---:|---:|']
    if r['full_sample_best']:
        for v in r['full_sample_best']['runs']:
            m=v['metrics']
            lines.append(f"| {v['borrow']:.0%} | {v['extra_slippage']*10000:.0f}bp | {m['cagr']:.2%} | {m['max_drawdown']:.2%} | {m['calmar']:.3f} | {v['min_intraday_nav']:.2f} |")
    lines+=['','## 时间后留出检查','',f"锁定后2023起检查六情景存活：{r['chronological_holdout_pass']}。未通过时不会重选一个候选冒充留出优胜。"]
    if r['chronological']:
        for v in r['chronological']['runs']:
            m=v['window_metrics']
            lines.append(f"- 借券{v['borrow']:.0%}，额外{v['extra_slippage']*10000:.0f}bp："+
                         (f"2023起年化{m['cagr']:.2%}，收盘回撤{m['max_drawdown']:.2%}。" if v['alive'] else f"{v['failure_date']}失效。"))
    lines+=['','纯基准为62.5%周末低于目标才补空，无趋势减仓或恢复。趋势候选仍采用8完整周预热，纯基准从首个完整周开始。',
            '日内高点只用于验证是否触及零净值，不进入决策；收盘冻结数量、下一开盘模拟成交，不使用未来开盘价倒推数量。',
            '分配款、实际融券可得性/召回、券商更早保证金强平、历史PIT和真正未来OOS未覆盖。',
            '已保存全部候选、淘汰日期、协议、锁定记录、代码/输入哈希与主成本账本；日报、原引擎和自动交易均未修改。','']
    return '\n'.join(lines)


if __name__=='__main__':
    run()
