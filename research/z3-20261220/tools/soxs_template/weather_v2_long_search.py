"""Frozen v2 long-leg allocation, execution and defensive-exit comparisons."""
import datetime as dt
import inspect
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v2_study as v2, weather_long_sync_short_clock as history
from . import weather_v2_execution as execution
from .current_independent_monitor import load_active
from .outer_research_study import save, sha


HISTORY = v2.three.ROOT/'research/weather_long_sync_short_clock_20261107T030705_960218Z'
LABELS = dict(v2='原版 v2', sync='历史同步版', mix25='同步子仓 25%', mix50='同步子仓 50%',
              guard10='同步子仓 10%，保留强防守', guard15='同步子仓 15%，保留强防守',
              guard25='同步子仓 25%，保留强防守', guard50='同步子仓 50%，保留强防守',
              same_open='跨标的同次开盘先卖后买', top_high='创新高解除逃顶锁',
              weekly='相对弱势可在完整周末解除')
WINDOWS = dict(full=('2017-01-03','2026-11-05'), author=('2017-01-03','2026-11-02'),
               early=('2017-01-03','2023-12-31'), late=('2024-01-01','2026-11-05'),
               recent=('2026-06-23','2026-11-05'), year2021=('2021-01-01','2021-12-31'),
               year2022=('2022-01-01','2022-12-31'))
PREFIX = '2023-12-29'
MARKS = ('nav','before_open','low_nav','pre_notional')


def mix_marks(plain, sync, fraction):
    return {d:{k:(1-fraction)*r[k]+fraction*sync[d][k] for k in MARKS} for d,r in plain.items()}


def guarded_events(days, previous, signals, original, gauge, events):
    accepted = {}
    for day in days:
        prior = previous[day]
        state = original[prior]['state'] if prior in original else None
        if prior in signals and (signals[prior][gauge]['bubble'] or state in ('TOP','SAHM')):
            accepted[day] = dict(action='trim',fraction=1.,signal=prior,source='V2_HARD_DEFENSE')
        elif day in events:
            accepted[day] = events[day]
    return accepted


def top_unlock(gauge, row, weak, state, cold, index, weather):
    if state=='TOP' and row['dd']==0 and row['bull'] and row['rising20'] and not row['bubble']:
        state = None
    return v2.engine.long.long_audit.decision(gauge,row,weak,state,cold,index,weather)


def local_variant(function, before, after, extra=None):
    source = inspect.getsource(function)
    assert source.count(before)==1
    ns = {**function.__globals__, **(extra or {})}
    exec(compile(source.replace(before,after),f'<{function.__name__} long research>','exec'),ns)
    return ns[function.__name__]


def candidates(bundle, inputs, cash, settings):
    days, signals = bundle['sample'],bundle['signals']
    fee = inputs['fees'][3]
    gauges = v2.three.SYMBOLS
    independent = {s:{d:inputs['new_long'][s]['ledger'][d] for d in days} for s in gauges}
    synced, guarded, diag = {},{},{}
    for s in gauges:
        orders = history.short_clock(inputs['short'][s],days[0])
        guard = guarded_events(days,bundle['previous'],signals,independent[s],s,orders)
        for key, output, stream in (('sync',synced,orders),('guard',guarded,guard)):
            marks,fills,_ = history.replay_long(days,bundle['market']['SOXL'],bundle['distributions']['SOXL'],cash,
                                              fee,stream,handoff=settings['spot_from'],
                                              token_dividend=tuple(settings['token_dividend']))
            output[s] = marks
            diag[f'{key}_{s}'] = dict(fills=len(fills),soxl_days=sum(r['asset']=='SOXL' for r in marks.values()))
            if key=='guard':
                assert all(marks[d]['asset'] is None for d,e in guard.items() if e['source']=='V2_HARD_DEFENSE')
    same_open = local_variant(execution.long_replay,"                if clock == 'open':\n                    return\n",'')
    top_env = SimpleNamespace(long_audit=SimpleNamespace(decision=top_unlock))
    reopen = FunctionType(v2.engine.long_replay.__code__,{**v2.engine.long_replay.__globals__,'long':top_env})
    weekly = local_variant(v2.engine.long_replay,
                          "elif (not i or day[:7] != days[i - 1][:7]) and row['relative'] >= 0:",
                          "elif (not i or day[:7] != days[i - 1][:7] or day in week_ends) and row['relative'] >= 0:",
                          {'week_ends':bundle['ends']})
    result = dict(v2=independent,sync=synced)
    for prefix, child, weights in (('mix',synced,(.25,.50)),('guard',guarded,(.10,.15,.25,.50))):
        for f in weights:
            result[f'{prefix}{int(f*100)}'] = {s:mix_marks(independent[s],child[s],f) for s in gauges}
    for key,run in (('same_open',same_open),('top_high',reopen),('weekly',weekly)):
        rows={}
        for s in gauges:
            if key=='same_open':
                marks,fills = run(s,bundle,cash,fee,{},'open')
                assert all(f['signal_date']<f['date'] for f in fills)
                marks = {d:dict(row,before_open=row['pre_trade']) for d,row in marks.items()}
            else:
                a = run(s,signals,bundle['market'],bundle['distributions'],cash,fee)
                marks,fills = a['ledger'],a['fills']
            rows[s] = marks
            diag[f'{key}_{s}'] = dict(fills=len(fills),soxl_days=sum(r['asset']=='SOXL' for r in marks.values()))
        result[key] = rows
    return result,diag


def books(bundle, inputs, longs):
    parts = inputs['short_series']+[longs[s] for s in v2.three.SYMBOLS]
    days = bundle['sample']
    solo, transfers = history.base.replay(days,history.base.pack(days,parts,inputs['fees']),(0.,1.))
    combined = v2.engine.portfolio_replay(days,parts,inputs['blocked'],inputs['deploy'],inputs['fees'])
    return dict(long=solo,portfolio=combined['ledger'],long_rebalances=transfers[-1])


def score(book):
    return {k:{w:v2.mix.measure(book[k],*span) for w,span in WINDOWS.items()} for k in ('long','portfolio')}


def run():
    rec,_,rec_path = load_active(v2.ACTIVE)
    bundle = v2.load_bundle()
    settings = v2.three.read(HISTORY/'protocol.json')
    folder = v2.three.ROOT/'research'/('weather_v2_long_search_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    evidence = (rec_path,HISTORY/'protocol.json',HISTORY/'accounts/synced_spot.json',Path(__file__),Path(execution.__file__))
    save(folder,'protocol.json',dict(baseline=rec['id'],windows=WINDOWS,weights=dict(mix=[.25,.50],guard=[.10,.15,.25,.50]),
        candidates=LABELS,prefix=PREFIX,files={str(p):sha(p) for p in evidence}))
    print(f'OUTPUT {folder}',flush=True)
    results, checks = {}, {}
    for scenario,(_,_,cash_yield) in v2.base.SCENARIOS.items():
        base = v2.scenario_inputs(bundle,scenario)
        carry = bundle['carry'] if cash_yield else dict.fromkeys(bundle['sample'],0.)
        variants,diag = candidates(bundle,base,carry,settings)
        results[scenario] = {}
        for name,longs in variants.items():
            book = books(bundle,base,longs)
            results[scenario][name] = score(book)
            if name=='v2':
                assert book['portfolio']==v2.fixed_replay(bundle,base)['ledger']
                if scenario=='main':
                    assert book['portfolio']==v2.three.read(Path(rec['ledger']))['ledger']
            elif name=='sync' and scenario=='main':
                assert book['long']==v2.three.read(HISTORY/'accounts/synced_spot.json')['long']
            if scenario=='main':
                save(folder,f'accounts/{name}.json',book)
        if scenario=='main':
            prefix = {**bundle,'sample':[d for d in bundle['sample'] if d<=PREFIX],
                      'signals':{d:r for d,r in bundle['signals'].items() if d<=PREFIX}}
            subset,_ = candidates(prefix,base,carry,settings)
            for name,longs in subset.items():
                prefix_book = books(prefix,base,longs)
                full = v2.three.read(folder/f'accounts/{name}.json')
                for key in ('long','portfolio'):
                    assert prefix_book[key]==[r for r in full[key] if r['date']<=PREFIX], (name,key)
                checks[name] = len(prefix['sample'])
            save(folder,'diagnostics.json',diag)
        print(f'{scenario} PASS',flush=True)
    save(folder,'results.json',results)
    save(folder,'prefix_checks.json',checks)
    render(folder,results)
    return folder


def render(folder, results):
    def pct(x): return f'{x:.2%}'
    lines = ['# v2 长腿优化空间复核','',
        '比较独立长腿与历史同步长腿。三份长腿独立回放使用相同的 5 个百分点腿内再平衡。组合对照使用原 v2 的 75/25 配比、空腿和再平衡。评分日期为 2017-01-03 至 2026-11-05。另列截至 11-02 与作者研究的对齐成绩。',
        '同步子仓在每个份额内部独立复利，后续比例自然漂移。强防守档仅在前一收盘泡沫活跃或原份额处于 TOP、SAHM 时清空同步子仓。解除后等待原获准的同步补仓。初轮比较 25% 和 50%，见到独立长腿改善而组合 Calmar 下降后，补测强防守的 10% 和 15%。',
        '同次开盘换仓使用前一完成收盘的目标，先卖旧仓再用到账后的份额现金买新仓。创新高解除 TOP 还要求大盘强、MA20 向上且泡沫解除。完整周允许相对弱势解除时，仍要求当日相对收益不再落后。',
        '同次开盘成交为撮合代理。SOXLB 按原现货样本衔接和零代币分配主口径估值。2024 年以来的区间已在前轮研究中查看，作为后段复核。',
        '', '|情景|方案|长腿年化|长腿最大回撤|长腿 Calmar|后段长腿 Calmar|近期长腿回撤|75/25 年化|75/25 最大回撤|75/25 Calmar|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for name in LABELS:
            case = cases[name]
            l,p = (case[k]['full'] for k in ('long','portfolio'))
            lines.append(f"|{scenario}|{LABELS[name]}|{pct(l['cagr'])}|{pct(l['drawdown'])}|{l['calmar']:.3f}|"
                         f"{case['long']['late']['calmar']:.3f}|{pct(case['long']['recent']['drawdown'])}|"
                         f"{pct(p['cagr'])}|{pct(p['drawdown'])}|{p['calmar']:.3f}|")
    lines += ['', '## 与原作者同日截止', '', '|方案|至 2026-11-02 年化|最大回撤|Calmar|', '|---|---:|---:|---:|']
    for name in LABELS:
        m=results['main'][name]['long']['author']
        lines.append(f"|{LABELS[name]}|{pct(m['cagr'])}|{pct(m['drawdown'])}|{m['calmar']:.3f}|")
    lines.append('|原作者公开研究回测|101.80%|44.36%|2.295|')
    lines += ['', '## 四种成本情景的一致性', '',
              '|方案|独立长腿年化提高、回撤降低、全期与后段 Calmar 同升|75/25 全期 Calmar 提高|',
              '|---|---:|---:|']
    for name in LABELS:
        if name in ('v2','sync'):
            continue
        long_hits, combo_hits = 0,0
        for r in results.values():
            a,b = r[name],r['v2']
            lf,base_lf = a['long']['full'],b['long']['full']
            long_hits += (lf['cagr']>base_lf['cagr'] and lf['drawdown']<base_lf['drawdown'] and
                          lf['calmar']>base_lf['calmar'] and a['long']['late']['calmar']>b['long']['late']['calmar'])
            combo_hits += a['portfolio']['full']['calmar']>b['portfolio']['full']['calmar']
        lines.append(f'|{LABELS[name]}|{long_hits}/4|{combo_hits}/4|')
    lines += ['', '完整期 v2、历史同步版长腿账本及 2023 年末截断路径复现。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
