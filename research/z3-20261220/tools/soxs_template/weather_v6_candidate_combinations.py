"""Ablate the recent V6 candidates and tune combinations using the frozen training window."""

from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import product
from pathlib import Path
from statistics import mean

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_bollinger_reversal as reversal, weather_v6_large_position_local as local
from . import weather_v6_independent_top as independent, weather_v6_bollinger_one_three as attack
from .weather_mix_study import measure
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_candidate_combinations'
RUNS = dict(z='weather_v6_zscore_tune_20261126T161709_095520Z',
            local='weather_v6_large_position_local_20261126T164501_730815Z',
            joint='weather_v6_independent_top_20261126T152310_003968Z',
            four='weather_v6_four_hour_top_20261126T150001_419302Z',
            reversal='weather_v6_bollinger_reversal_20261126T221647_633079Z',
            attack='weather_v6_bollinger_one_three_20261126T171800_494007Z')
v6, prior = attack.v6, attack.prior
volume = local.volume
RISK_CAP = v6.V5.PARAMETERS['opening_gross_cap']
Z_ID = local.bands.Z_ID
MODULES = dict(A='日线量价破位＋10日Z-score',B='半导体大仓局部减仓',
               C='四小时顶背离与日线放量破位',D='弱趋势低位反转',E='1σ突破加档')
TRAIN_FOLDS = ('fold_2017_19','fold_2020_21','fold_2022_23')
SCORING_WINDOWS = ('train','full','holdout','native',*TRAIN_FOLDS)
PARAM_GRID = {'z_cut': ((.75,5),(.75,3),(.90,5)), 'local_gate':(1.,.90),
              'four_cap':(.90,.95),'reversal_gear':(3.,2.,1.50),'attack_gear':(3.,1.50)}
OPTIONS = dict(zip(MODULES,PARAM_GRID,strict=True))
TUNING_STRUCTURES = 2


@dataclass(frozen=True)
class Config:
    factors: str
    z_cut: tuple = (.75,5)
    local_gate: float = 1.
    four_cap: float = .90
    reversal_gear: float = 3.
    attack_gear: float = 3.


def factorial():
    return [Config(''.join(letter for letter,used in zip(MODULES,flags,strict=True) if used))
            for flags in product((False,True),repeat=len(MODULES))]


def tune_options(factors):
    keys = [OPTIONS[factor] for factor in factors]
    return [Config(factors,**dict(zip(keys,args,strict=True))) for args in product(*(PARAM_GRID[key] for key in keys))]


def key(config):
    code = config.factors or 'V6'
    base = Config(config.factors)
    changes = [f'{name}={getattr(config,name)}' for name in PARAM_GRID
               if getattr(config,name)!=getattr(base,name)]
    return ' '.join([code,*changes])


def cap_days(dates,previous,flags,marker,cap,hold):
    empty = dict.fromkeys(previous.values(),1.)
    plan,_ = volume.sized_plans(dates,previous,empty,flags,marker,cap,hold)
    return {d for d in dates if plan[previous[d]]<1.}


def metrics(rows, windows):
    return {name:measure(rows,start,end) for name,(start,end) in windows.items()}


def frozen_controls(actual, expected):
    for w,out in actual.items():
        for name,x in out.items():
            assert x==expected[w][name], (w,name,x,expected[w][name])


def close_inputs(bundle,refs):
    dates,previous,history = bundle['sample'],bundle['previous'],bundle['days']
    bars = bundle['market']['SOXX']
    flags = local.bands.states(bars,history)
    raw_warnings = set(refs['four']['warning_dates']['sip_div'])
    for d in dates:
        flags[previous[d]]['four_pulse'] = d in raw_warnings
    risk_days = {par:cap_days(dates,previous,flags,'z10',*par) for par in PARAM_GRID['z_cut']}
    four = cap_days(dates,previous,flags,'four_pulse',.90,3)
    daily = cap_days(dates,previous,flags,'break_volume',.75,5)
    phases = local.phases(dates,previous,flags)
    ratios = local.atr_ratios(bars,history)
    low = {d for d,side in reversal.features(bars,history)['relaxed'].items() if side=='low'}
    points = attack.bollinger(bars,history)
    return dict(risk_days=risk_days,four=four,daily=daily,flags=flags,phases=phases,ratios=ratios,low=low,points=points)


def target_path(config, plans, dates, previous, state, permission, attack_dates):
    out = plans.copy()
    overlap = {'A':0,'C':0,'D':0,'E':0,'blocked_increase':0,'both_increase':0}
    for day in dates:
        close = previous[day]
        if close not in plans:
            continue
        want = plans[close]
        d_low = 'D' in config.factors and close in state['low'] and permission[close]
        e_high = 'E' in config.factors and close in attack_dates
        if d_low:
            want = max(want,config.reversal_gear)
            overlap['D'] += 1
        if e_high:
            want = max(want,config.attack_gear)
            overlap['E'] += 1
        if d_low and e_high:
            overlap['both_increase'] += 1
        limit = want
        if 'A' in config.factors and day in state['risk_days'][config.z_cut]:
            limit = min(limit,config.z_cut[0])
            overlap['A'] += 1
        if 'C' in config.factors and (day in state['four'] or day in state['daily']):
            if day in state['four']:
                limit = min(limit,config.four_cap)
            if day in state['daily']:
                limit = min(limit,.75)
            overlap['C'] += 1
        if (d_low or e_high) and limit<want:
            overlap['blocked_increase'] += 1
        out[close] = limit
    return out,overlap


class Replay:
    def __init__(self,bundle,windows,costs,refs,state):
        self.bundle = bundle
        self.dates = bundle['sample']
        self.previous = bundle['previous']
        self.windows = windows
        self.costs = costs
        self.refs = refs
        self.state = state
        self.inputs = {}
        self.results = {}
        for cost,terms in costs.items():
            baseline,_,market,orders,plans,short,_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
            permission = attack.protection(bundle,short,plans)
            original_attack = attack.switch(plans,state['points'],permission,attack.CASES['inner_protection_170'])
            attack_dates = {day for day,multiple in original_attack.items() if multiple>1.}
            frozen_controls(metrics(baseline['ledger'],windows),refs['z']['scenarios'][cost]['v6']['metrics'])
            frozen_controls(metrics(self.execute(market,original_attack,terms)['ledger'],windows),
                            refs['attack']['scenarios'][cost]['inner_protection_170']['metrics'])
            matched = local.matched_intraday(bundle,market,orders,short)
            self.inputs[cost] = (market,plans,permission,attack_dates,matched)
            print('READY',cost,flush=True)

    def execute(self,market,plan,terms):
        return v6.V5.capped_replay(self.dates,market,plan,gross_cap=RISK_CAP,
            trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])

    def evaluate(self,config):
        if config in self.results:
            return self.results[config]
        all_costs = {}
        for cost,terms in self.costs.items():
            market,plans,permission,attack_dates,matched = self.inputs[cost]
            targets,overlap = target_path(config,plans,self.dates,self.previous,self.state,permission,attack_dates)
            book = self.execute(market,targets,terms)
            if book['status']!='ok':
                raise ValueError(f'Replay failed {cost}/{key(config)} {book["failure"]}')
            actions = []
            rows = book['ledger']
            if 'B' in config.factors:
                rule = local.Rule('半导体大仓动态减仓',config.local_gate,.10,True)
                rows,actions = local.local_replay(self.bundle,rows,market,matched,self.previous,self.state['phases'],
                            self.state['flags'],self.state['ratios'],rule,terms['external_trade_fee'])
            m = metrics(rows,self.windows)
            for factor,base,which in (('A','z',Z_ID),('B','local','large_dynamic'),('C','joint','combined'),
                                      ('D','reversal','relaxed_v6_low')):
                if config==Config(factor):
                    frozen_controls(m,self.refs[base]['scenarios'][cost][which]['metrics'])
            native = self.windows['native']
            finance = [r['date'] for r in book['ledger'] if native[0]<=r['date']<=native[1] and r['capital_multiple_open']>1.+1e-10]
            all_costs[cost] = dict(metrics=m,days=overlap,native_borrow=finance,local_actions=len(actions),
                native_local=[a['day'] for a in actions if native[0]<=a['day']<=native[1]])
        self.results[config] = all_costs
        return all_costs


def minimax(gains, cfg):
    summary = gains.evaluate(cfg)
    baseline = gains.evaluate(Config(''))
    changes = {w:min(m['metrics'][w]['calmar']-baseline[c]['metrics'][w]['calmar'] for c,m in summary.items())
               for w in SCORING_WINDOWS}
    return dict(fit=changes['train'], weakest_subperiod=min(changes[w] for w in TRAIN_FOLDS),deltas=changes)


def choose(gains,configs):
    results = {cfg:minimax(gains,cfg) for cfg in configs}
    order = sorted(results,key=lambda c:(-results[c]['fit'],-results[c]['weakest_subperiod'],len(c.factors),key(c)))
    return order,results


def marginal(configs,gains):
    full = {c.factors:c for c in configs}
    report = {}
    for letter in MODULES:
        observations = []
        for c in configs:
            if letter in c.factors:
                a,b = gains.evaluate(c),gains.evaluate(full[c.factors.replace(letter,'')])
                observations.append({w:min(v['metrics'][w]['calmar']-b[cost]['metrics'][w]['calmar']
                                    for cost,v in a.items()) for w in SCORING_WINDOWS[:4]})
        report[letter] = {w:dict(mean=mean(x[w] for x in observations),positive=sum(x[w]>0. for x in observations),n=len(observations))
                          for w in SCORING_WINDOWS[:4]}
    return report


def run():
    root = v6.V5.ROOT
    sources = {k:bound(root,name) for k,name in RUNS.items()}
    protocol = sources['z'][1]
    active,_,path = load_active(v6.ACTIVE,version=v6.VERSION)
    if any(item[1]['baseline_sha256']!=sha(path) for item in sources.values()):
        raise ValueError('Frozen comparisons use a different V6 version')
    evidence = {}
    for _,_,_,hashes in sources.values():
        for name,digest in hashes.items():
            if name in evidence and evidence[name]!=digest:
                raise ValueError(f'Conflicting evidence {name}')
            evidence[name] = digest
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    refs = {k:item[2] for k,item in sources.items()}
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_runs=RUNS,source_run=RUNS['z'],
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(modules=MODULES,defaults=asdict(Config('ABCDE')),param_grid=PARAM_GRID,
                        tuning_structures=TUNING_STRUCTURES,gross_cap=RISK_CAP),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            timing='同一批 SOXX 已完成收盘、冻结的四小时背离和原 V6 成交。资金档次开盘生效。'),
        execution='原 V6 为底账。E 仅叠加历史观察的1σ进攻段，其他日期采用原V6。'
                  'D与E合并取较高资金目标，A与C压低上限。B依据减仓后的实际前收库存再决定是否只调半导体。'
                  'B 延用当日开盘减量、收盘恢复并计双边费用的口径。所有外层开盘上限170%。',
        scoring='32种结构做完整配对。2017至2023年以四成本最差 Calmar 增量排序，并以三个训练子窗最差增量打破同分。'
                '前两项非空结构运行全部组合参数。选参完成后查2024起和真实合约窗。'
                '对入选组合逐项移除，其他参数按原值。并报告全部配对的边际效应。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        assert bundle['end']==active['through_date']
        gains = Replay(bundle,windows,costs,refs,close_inputs(bundle,refs))
        configs = factorial()
        structure_ranking,structure_scores = choose(gains,configs)
        selected_structures = [cfg for cfg in structure_ranking if cfg.factors][:TUNING_STRUCTURES]
        print('STRUCTURES',','.join(c.factors for c in selected_structures),flush=True)
        tuning = list(dict.fromkeys(cfg for base in selected_structures for cfg in tune_options(base.factors)))
        tuned,tuned_scores = choose(gains,tuning)
        champion = tuned[0]
        print('SELECTED',key(champion),flush=True)
        ablations = {}
        for factor in champion.factors:
            params = asdict(champion)
            params['factors'] = champion.factors.replace(factor,'')
            field = OPTIONS[factor]
            params[field] = getattr(Config(''),field)
            candidate = Config(**params)
            gains.evaluate(candidate)
            ablations[factor] = key(candidate)
        publish(folder,digest,windows,gains,configs,structure_ranking,structure_scores,tuned,tuned_scores,ablations)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,gains,configs,structures,structure_scores,tuned,tuned_scores,ablations):
    configurations = {key(c):asdict(c) for c in gains.results}
    evaluated = {key(c):rows for c,rows in gains.results.items()}
    champion = key(tuned[0])
    contributions = marginal(configs,gains)
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,windows=windows,
        configurations=configurations,results=evaluated,structure_ranking=[key(c) for c in structures],
        structure_scores={key(c):r for c,r in structure_scores.items()},tuned_ranking=[key(c) for c in tuned],
        tuned_scores={key(c):r for c,r in tuned_scores.items()},selected=champion,remove_one=ablations,marginal=contributions))
    lines = ['# V6 候选策略消融与组合调参','',
             '|方案|训练最差成本 Calmar 增量|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|合约收益／回撤|',
             '|---|---:|---:|---:|---:|---:|']
    listed = dict.fromkeys(['V6',*MODULES,key(structures[0]),champion,*ablations.values()])
    scores = {**{key(k):v for k,v in structure_scores.items()},**{key(k):v for k,v in tuned_scores.items()}}
    for case in listed:
        m,s = (evaluated[case][c]['metrics'] for c in ('main','stress'))
        gain = scores.get(case,{}).get('fit')
        fit = f'{gain:+.3f}' if gain is not None else '—'
        native = m['native']
        lines.append(f'|{case}|{fit}|{m["full"]["calmar"]:.3f}|{s["full"]["calmar"]:.3f}|'
                     f'{m["holdout"]["calmar"]:.3f}|{native["return_in_window"]:.2%}／{native["drawdown"]:.2%}|')
    lines.extend(['','|候选|完整配对训练增益为正|完整配对平均训练 Calmar 增量|',
                  '|---|---:|---:|'])
    for factor,title in MODULES.items():
        row = contributions[factor]['train']
        lines.append(f'|{factor} {title}|{row["positive"]}/{row["n"]}|{row["mean"]:+.3f}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
