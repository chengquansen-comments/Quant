"""Replay V6 early warnings with measured restoration and observed follow-through."""

from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from statistics import mean

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_early_top as early
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


v6, prior, volume = early.v6, early.prior, early.volume
STUDY = 'weather_v6_top_persistence'
SOURCE = 'weather_v6_early_top_20261126T143637_177806Z'
CONTROL = ('v6', 'left75_5', 'break_volume', 'confirmed', 'momentum', 'high_div', 'staged_momentum')
PARAMETERS = dict(anchor_days=5, weakness_days=3, ma_short=5, weakness_rsi=55, watch=7,
                  hard_cap=.75, hard_hold=5, light_cap=.95, soft_cap=.90)


@dataclass(frozen=True)
class Rule:
    label: str
    warning: str
    maximum: int
    release: str
    minimum: int = 1
    cap: float = PARAMETERS['soft_cap']
    follow: str = ''
    confirmed: bool = False


CASES = {
    'div_min3': Rule('新高背离，至少减仓 3 日再看右侧', 'high_div', 7, 'right', 3),
    'div_min5': Rule('新高背离，至少减仓 5 日再看右侧', 'high_div', 7, 'right', 5),
    'div_high5': Rule('新高背离，两收盘突破前高恢复，最多 5 日', 'high_div', 5, 'high'),
    'div_high7': Rule('新高背离，两收盘突破前高恢复，最多 7 日', 'high_div', 7, 'high'),
    'momentum_high5': Rule('动能衰减，两收盘突破前高恢复，最多 5 日', 'momentum', 5, 'high'),
    'momentum_high7': Rule('动能衰减，两收盘突破前高恢复，最多 7 日', 'momentum', 7, 'high'),
    'union_two7': Rule('动能或背离，连续两次右侧确认恢复，最多 7 日', 'union', 7, 'two'),
    'union_high7': Rule('动能或背离，两收盘突破前高恢复，最多 7 日', 'union', 7, 'high'),
    'union_fixed5': Rule('动能或背离，固定减仓 5 日', 'union', 5, 'fixed'),
    'union_fixed7': Rule('动能或背离，固定减仓 7 日', 'union', 7, 'fixed'),
    'union_light7': Rule('动能或背离，固定 0.95 倍 7 日', 'union', 7, 'fixed', cap=PARAMETERS['light_cap']),
    'watch_break': Rule('先预警，收盘跌破前 3 日低点再减仓', 'union', 5, 'high', follow='short_break'),
    'watch_ma': Rule('先预警，跌破 5 日线及动能转弱再减仓', 'union', 5, 'high', follow='mean_break'),
    'stage_high': Rule('预警 0.90 倍，突破前高恢复，确认后 0.75 倍', 'union', 7, 'high', confirmed=True),
    'stage_light': Rule('预警 0.95 倍，突破前高恢复，确认后 0.75 倍', 'union', 7, 'high', cap=.95, confirmed=True),
    'stage_watch': Rule('先预警，短线破位 0.90 倍，确认后 0.75 倍', 'union', 5, 'high', follow='short_break', confirmed=True),
}


def annotate(market, history):
    signals = early.build(market, history)
    soxx = market['SOXX']
    tech = prior.daily_features(soxx, history)
    for i, day in enumerate(history):
        if day not in signals:
            continue
        previous = history[i-1]
        close = soxx[day]['close']
        lag = soxx[previous]['close']
        x, y = tech[day], tech[previous]
        last = [soxx[d]['close'] for d in history[i-PARAMETERS['ma_short']:i]]
        sma5 = mean(last)
        s = signals[day]
        s.update(close=close, previous_close=lag, ceiling=max(last[-PARAMETERS['anchor_days']:]+[close]),
                 right_twice=s['right'] and signals.get(previous, {}).get('right', False),
                 union=s['momentum'] or s['high_div'],
                 short_break=close<min(last[-PARAMETERS['weakness_days']:]) and x['hist']<y['hist'],
                 mean_break=close<sma5<=lag and x['rsi']<PARAMETERS['weakness_rsi'] and x['z']<y['z'])
    return signals


def above_anchor(signal, anchor):
    return min(signal['close'], signal['previous_close']) > anchor


def soft_caps(days, previous, signals, rule):
    caps = {}
    active = None
    waiting = None
    seen = False
    for i, day in enumerate(days):
        s = signals[previous[day]]
        warning = s[rule.warning] and not seen
        seen = s[rule.warning]
        if active:
            began, anchor = active
            restored = (rule.release=='right' and s['right'] or rule.release=='two' and s['right_twice']
                        or rule.release=='high' and above_anchor(s, anchor))
            if i-began>=rule.maximum or i-began>=rule.minimum and restored:
                active = None
        if waiting:
            since, anchor = waiting
            if i-since>PARAMETERS['watch'] or above_anchor(s, anchor):
                waiting = None
            elif s[rule.follow] and active is None:
                active = i, anchor
                waiting = None
        if warning and active is None:
            if rule.follow:
                waiting = i, s['ceiling']
            else:
                active = i, s['ceiling']
        if active:
            caps[day] = rule.cap
    return caps


def overlay(days, previous, plans, soft, hard):
    targets, changes = plans.copy(), {}
    last_cap = None
    for day in days:
        cap = min(soft.get(day, 1.), hard.get(day, 1.))
        active_cap = cap if cap < 1 else None
        if active_cap is not None:
            closed = previous[day]
            targets[closed] = min(active_cap, plans.get(closed, 1.))
        if active_cap != last_cap:
            changes[day] = active_cap
        last_cap = active_cap
    return targets, changes


def coverage(rows, baseline, events, windows):
    nav = {r['date']:r for r in rows}
    original = {r['date']:r for r in baseline}
    active = {d for d,r in nav.items() if r['target']<original[d]['target']-1e-10}
    return {name: dict(capped_days=sum(start<=d<=end for d in active),
                       drawdowns_in_window=sum(start<=d<=end for d in events),
                       covered_drawdowns={d:nav[d]['target'] for d in events if start<=d<=end and d in active})
            for name,(start,end) in windows.items()}


def run():
    root = v6.V5.ROOT
    _, protocol, champion, evidence = bound(root, SOURCE)
    record, _, active = load_active(v6.ACTIVE, version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(active):
        raise ValueError('Current V6 differs from the frozen early-warning study')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows, costs = protocol['windows'], protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v6.VERSION, baseline_sha256=sha(active),
        source_run=SOURCE, windows=windows, costs=costs, initial_equity=protocol['initial_equity'],
        parameters=dict(experiments={k:asdict(v) for k,v in CASES.items()}, controls={c:early.CASES[c] for c in CONTROL},
                        settings=PARAMETERS, gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=record['through_date'], contract_from=v6.V5.FIRST, hashes=evidence,
            timing='预警沿用已完结日线，只在次常规盘开盘调整。价格前高锁定在预警日及之前五个收盘。'),
        execution='对照原右侧恢复。试至少3/5日后才可恢复、连续两次右侧、连续两次收盘突破预警前高，固定期和0.95轻减仓。'
                  '观察版在预警后七日中等待短线破位，预警日不触发破位执行，同期站回预警前高则解除。'
                  '组合版叠加原顶背离或放量破位确认，取两者较低资金倍数，保留底层 V6 挂单。'
                  '外层份额次开盘估值回放，包含 SPY，沿用 V6 成本和开盘170%名义约束。',
        scoring='比较四成本全周期、2017–2023、2024起和合约段 Calmar。'
                '独立核对 SOXX 首次较近20日收盘高点回落5%的当天，组合在开盘是否仍低于原 V6 资金目标。'
                '对回撤日计算，当日才减仓也计覆盖，完整时点见变化记录。全部窗口为已见历史复核。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        days, previous, history, market = (bundle[k] for k in ('sample','previous','days','market'))
        signals = annotate(market, history)
        cut = history.index(v6.V5.FIRST)
        assert annotate(market,history[:cut]) == {d:s for d,s in signals.items() if d<v6.V5.FIRST}
        assert bundle['end']==record['through_date'] and all(previous[d] in signals for d in days)
        events = sorted(set(early.drawdowns(history, market['SOXX'])) & set(days))
        assert events == champion['drawdown_dates']
        soft = {case:soft_caps(days,previous,signals,rule) for case,rule in CASES.items()}
        dummy_plans = dict.fromkeys(previous.values(),1.)
        hard_targets,_ = volume.sized_plans(days,previous,dummy_plans,signals,'confirmed',PARAMETERS['hard_cap'],PARAMETERS['hard_hold'])
        hard = {day:hard_targets[previous[day]] for day in days if hard_targets[previous[day]]<1.}
        results = {}
        for cost, terms in costs.items():
            baseline, _, rows, _, plans, *_ = v6.replay(bundle, v6.scenario_inputs(bundle, cost))
            result = {}
            for name in (*CONTROL,*CASES):
                book, changes = baseline,{}
                if name in CASES:
                    targets, changes = overlay(days,previous,plans,soft[name],hard if CASES[name].confirmed else {})
                elif name!='v6':
                    _, marker, cap, hold, stage = early.CASES[name]
                    targets, changes = (early.staged_plans if stage else volume.sized_plans)(days,previous,plans,signals,marker,cap,hold)
                if name!='v6':
                    book = v6.V5.capped_replay(days,rows,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'V6 replay failed {name}/{cost}')
                metrics = prior.score_replay(book['ledger'],windows)
                if name in CONTROL:
                    known = champion['scenarios'][cost][name]
                    assert metrics==known['metrics'] and changes==known['changes']
                result[name] = dict(metrics=metrics, changes=changes,
                    coverage=coverage(book['ledger'],baseline['ledger'],events,windows), costs=book['costs'])
            results[cost] = result
            print('DONE', cost, flush=True)
        publish(folder,digest,windows,results,events)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,results,events):
    scoring = {name:{window:min(r[name]['metrics'][window]['calmar']-r['v6']['metrics'][window]['calmar'] for r in results.values())
                    for window in ('full','train','holdout','native')} for name in results['main']}
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
        scenarios=results,comparison=scoring,drawdown_dates=events,windows=windows))
    lines = ['# V6 提前逃顶与恢复条件', '',
             '|方案|全期年化|全期最大收盘回撤|全期 Calmar|合约累计收益|合约回撤|压力合约收益|全期回撤日覆盖|合约回撤日覆盖|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name, row in results['main'].items():
        label = CASES[name].label if name in CASES else early.CASES[name][0]
        full, native = (row['metrics'][k] for k in ('full','native'))
        press = results['stress'][name]['metrics']['native']['return_in_window']
        coverage_cells = [f'{len(row["coverage"][k]["covered_drawdowns"])}/{row["coverage"][k]["drawdowns_in_window"]}' for k in ('full','native')]
        lines.append(f'|{label}|{full["cagr"]:.2%}|{full["drawdown"]:.2%}|{full["calmar"]:.2f}|'
                     f'{native["return_in_window"]:.2%}|{native["drawdown"]:.2%}|{press:.2%}|'
                     f'{"|".join(coverage_cells)}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
