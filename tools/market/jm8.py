"""Freeze and reproduce the user-selected JM8 pure daily BTC allocation."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import jm7_btc as study
from . import jm7_btc_ratio as ratio


ID, VERSION, TITLE = 'jm8', '1.0.0', 'JM8 纯日线 BTC 高配轮换'
ROOT = study.jm7.ROOT
SOURCE = study.ROOT / 'btc_ratio_extended_20261129T112657_148975Z'
CORE_AUDIT = study.ROOT / 'primary_2022_reaudit_20261129T120956_209048Z'
BASELINE = ratio.allocation.SOURCE / 'candidate.json'
REGISTRATION = ROOT / 'research_champions' / 'JM8.json'
VALIDATION = REGISTRATION.with_name('JM8-validation.json')
EVIDENCE = ROOT / ID / f'v{VERSION}'
CASE, PRIMARY = 'bull-0.85', 'since2022'
BULL_SHARE, BEAR_CAP = .85, .75
VALIDATION_START = dt.datetime(2026, 11, 29, 20, tzinfo=UTC)
FROZEN_SOURCES = {
    SOURCE / 'protocol.json': '71a0f9429dc952cc701a55e1f0f181b23de4f17874436dbe13155232b8c1d2dd',
    SOURCE / 'results.json': '48537e72bc8b9a5e6f84e5e68e56aa8de0ad7e87581eb174c65e4f1e84a72c3b',
    CORE_AUDIT / 'protocol.json': '4068e9a49745ac14023b5024f0ec831e2546a21d9fc190c5208597464f50c1bb',
    CORE_AUDIT / 'results.json': '5a59962b3106717b94756a5d500566d2930c10d65ac695d40445af7760dabc7d',
    BASELINE: '1305f93888fa7c1ccd68d06b72a10a1897a9fc83f18d0a8be0c67544fafc6423',
}


def verify():
    for file, digest in FROZEN_SOURCES.items():
        if study.sha(file) != digest:
            raise ValueError(f'Frozen JM8 source changed: {file}')
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    result = json.loads((SOURCE / 'results.json').read_bytes())
    core = json.loads((CORE_AUDIT / 'results.json').read_bytes())
    baseline = json.loads(BASELINE.read_bytes())
    for folder, report in ((SOURCE, result), (CORE_AUDIT, core)):
        for name, digest in report['evidence_sha256'].items():
            if study.sha(folder / name) != digest:
                raise ValueError(f'Frozen source evidence changed: {name}')
    for name, digest in source['code_sha256'].items():
        if study.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen market implementation changed: {name}')
    for name, digest in source['source_sha256'].items():
        if study.sha(ROOT / name) != digest:
            raise ValueError(f'Frozen source input changed: {name}')
    if source['bull_at_075'][CASE] != [BULL_SHARE, BEAR_CAP]:
        raise ValueError('Source ratio does not match the user-selected JM8 parameters')
    earlier = json.loads((ratio.early.prior.SOURCE / 'candidate.json').read_bytes())
    bearer = ratio.bear.Rule(**earlier['parameters']['bear'])
    tail = ratio.tail.Rule(**json.loads((ratio.early.SOURCE / 'results.json').read_bytes())['parameters'])
    if bearer.cap != BEAR_CAP:
        raise ValueError('JM8 must keep the selected 0.75 bear cap')
    _, parent, states, prices, hourly, opts, _, anchors, market_inputs, btc = study.read_inputs()
    if btc != source['btc_input_sha256']:
        raise ValueError('Frozen BTC inputs changed')
    raw = json.loads((ratio.early.prior.SOURCE / 'targets.json').read_bytes())
    blocked, clearance = ratio.trend.top_protection()
    bars = ratio.early.daily_bars(prices)
    rsi_limits = ratio.allocation.features(bars, raw, states, ())[0]
    observations = ratio.early.prior.readings(raw, prices)
    windows, costs = source['windows'], source['slippage']
    if dt.datetime.fromisoformat(windows['full'][1] + '+00:00') >= VALIDATION_START:
        raise ValueError('Research inputs overlap the registered validation period')
    intervals = {w:tuple(map(study.jm7.jm6.bollinger.to_stamp, interval)) for w, interval in windows.items()}
    rows = {w:{s:[r for r in series if start <= r[0] < stop] for s, series in hourly.items()}
            for w,(start,stop) in intervals.items()}
    daily_opts = {**opts, **anchors, 'drop':None}
    engine = ratio.early.prior.make_daily_replay()

    def make(bull, bear_cap):
        return ratio.raw_plan(raw, parent, states, prices[ratio.BTC], blocked, bearer, bull, bear_cap)

    def play(w, c, plan):
        return ratio.replay(rows[w], parent, plan, raw, observations, tail, rsi_limits,
                            costs[c], daily_opts, *intervals[w], engine)

    plan = make(BULL_SHARE, BEAR_CAP)
    artifacts = {'raw_targets.json':plan}
    realized, metrics = {}, {}
    for w in intervals:
        realized[w], metrics[w] = {}, {}
        for c in costs:
            stats, book, trace, decisions = play(w, c, plan)
            if (book['status'] != 'complete' or stats != result['evaluation'][w][c][CASE]
                    or stats['rebalance']['count']['intraday_risk'] != 0):
                raise ValueError(f'JM8 ledger did not reproduce: {w}/{c}')
            if w == PRIMARY and canonical(dict(account=book,risk=trace)) != (CORE_AUDIT / f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'Primary JM8 replay differs from the prior independent audit: {c}')
            metrics[w][c], realized[w][c] = stats, decisions
            artifacts[f'{w}_{c}_selected.json'] = dict(account=book,risk=trace)
    print('JM8 matched the selected results in all eight runs', flush=True)
    cutoff = '2025-07-01'
    prefix = lambda series: {d:v for d,v in series.items() if d<cutoff}
    earlier_prices = {s:prefix(x) for s,x in prices.items()}
    prior_plan = ratio.raw_plan(prefix(raw),prefix(parent),states,earlier_prices[ratio.BTC],blocked,bearer,BULL_SHARE,BEAR_CAP)
    if prior_plan != prefix(plan):
        raise ValueError('Future candles changed JM8 allocations')
    cut = study.jm7.jm6.bollinger.to_stamp(cutoff + ' 20:00')
    clip = {s:[r for r in series if r[0]<cut] for s,series in rows[PRIMARY].items()}
    before_bars = {s:[r for r in series if r[0]<cutoff] for s,series in bars.items()}
    prior_rsi = ratio.allocation.features(before_bars,prefix(raw),states,())[0]
    prior_obs = ratio.early.prior.readings(prefix(raw),earlier_prices)
    for c in costs:
        _, book, _, decisions = ratio.replay(clip,prefix(parent),prior_plan,prefix(raw),prior_obs,tail,prior_rsi,
                                            costs[c],daily_opts,intervals[PRIMARY][0],cut,engine)
        full = artifacts[f'{PRIMARY}_{c}_selected.json']['account']
        if (decisions != prefix(realized[PRIMARY][c]) or book['ledger'] != [r for r in full['ledger'] if r['date']<=cutoff]
                or book['fills'] != [r for r in full['fills'] if r['timestamp']<cut]):
            raise ValueError(f'Future data changed the primary-window execution: {c}')

    proof = {}
    for ref_name, ref in ((ratio.BASE,raw),('bull-0.7',make(.70,BEAR_CAP))):
        key = f'{CASE} vs {ref_name}'
        proof[key] = {}
        for c in costs:
            stats, book, _, _ = play(PRIMARY,c,ref)
            if stats != core['evaluation'][ref_name][c]:
                raise ValueError(f'Primary comparison changed: {ref_name}/{c}')
            base_calmar = stats['metrics']['calmar']
            spans = study.episodes({d:{ratio.BTC:float(row!=ref[d])} for d,row in plan.items()},
                                    [r['date'] for r in book['ledger']])
            checks=[]
            for stage in spans:
                restored = {d:ref[d] if d in stage else row for d,row in plan.items()}
                outcome, restored_book, _, _ = play(PRIMARY,c,restored)
                if restored_book['status'] != 'complete':
                    raise ValueError(f'Primary stage restoration hit the margin limit: {stage}')
                calmar=outcome['metrics']['calmar']
                checks.append(dict(dates=stage,calmar=calmar,delta=calmar-base_calmar))
            if checks != core['stage_restorations'][key][c]:
                raise ValueError(f'Primary stage restoration did not reproduce: {ref_name}/{c}')
            proof[key][c]=checks

    gains = {w:{c:m['metrics']['calmar']-result['evaluation'][w][c][ratio.BASE]['metrics']['calmar']
                for c,m in group.items()} for w,group in metrics.items()}
    neighbor = {}
    for bull, bear_cap in ((.8,.75),(.825,.75),(.85,.6875),(.85,.8125)):
        trial=make(bull,bear_cap)
        neighbor[f'{bull:g}/{bear_cap:g}']={}
        for c in costs:
            m, b, _, _ = play(PRIMARY,c,trial)
            if b['status']!='complete':
                raise ValueError(f'Neighbor hit the margin limit: {bull:g}/{bear_cap:g}/{c}')
            neighbor[f'{bull:g}/{bear_cap:g}'][c]=m['metrics']['calmar']-core['evaluation'][ratio.BASE][c]['metrics']['calmar']
    early_restore={d:raw[d] if '2021-01-04'<=d<='2021-01-05' else row for d,row in plan.items()}
    older_episode={c:play('full',c,early_restore)[0] for c in costs}
    guard = dict(tail=tail._asdict(), tail_previous_five_day_rally=.10,
                 three_day_loss=.09, rsi=ratio.rsi.RULE._asdict(), rsi_rally_gate='none')
    parameters = dict(bull=dict(percentile=earlier['parameters']['percentile'], lookback_days=10,
                                minimum_absolute_return=.14, minimum_original_gross=1.4,
                                fallback_relative=.22, btc_share_of_original_gross=BULL_SHARE,
                                gross_share_after_rotation=.85), bear=bearer._asdict(), protection=guard,
                      execution=source['execution'])
    from_baseline = proof[f'{CASE} vs {ratio.BASE}']
    acceptance=dict(replay='pass', primary_calmar='pass' if min(gains[PRIMARY].values())>=.10 else 'fail',
        primary_episode_robustness='pass' if all(x and min(r['delta'] for r in x)>0. for x in from_baseline.values()) else 'fail',
        primary_neighbor_sensitivity='pass' if all(min(r.values())>0. for r in neighbor.values()) else 'fail',
        full_history_calmar_gate={c:gains['full'][c]>=.10 for c in costs}, independent_validation='pending')
    source_hashes={**market_inputs,**clearance,**source['source_sha256'],**{p.relative_to(ROOT).as_posix():h for p,h in FROZEN_SOURCES.items()}}
    record=dict(id=ID,name='JM8',title=TITLE,version=VERSION,research_only=True,status='USER_SELECTED_RESEARCH_CANDIDATE',
        selected_date=VALIDATION_START.date().isoformat(),source_case=CASE,source_run=SOURCE.relative_to(ROOT).as_posix(),
        entry_point='tools.market.jm8',primary_window=PRIMARY,baseline_id=baseline['id'],baseline_sha256=study.sha(BASELINE),
        parameters=parameters,parameter_sha256=hashlib.sha256(canonical(parameters)).hexdigest(),
        annual_rebalance_unit='actual unique execution timestamps per 365.25 days',
        metrics=metrics,calmar_gains=gains,acceptance=acceptance,windows=windows,slippage=costs,**opts,
        source_sha256=source_hashes,btc_input_sha256=btc,code_sha256={**source['code_sha256'],Path(__file__).name:study.sha(__file__)})
    artifacts['targets.json'] = realized
    artifacts['audit.json'] = dict(primary_stage_restorations=proof,neighbor_calmar_gains=neighbor,early_history_restoration=older_episode)
    return record, artifacts


def validation_protocol(record):
    return dict(status='PREREGISTERED', candidate_id=ID, candidate_version=VERSION,
                candidate_parameter_sha256=record['parameter_sha256'],baseline_id=record['baseline_id'],
                baseline_sha256=record['baseline_sha256'],start_utc=VALIDATION_START.isoformat(),
                minimum_calendar_days=90,earliest_end_utc=(VALIDATION_START+dt.timedelta(days=90)).isoformat(),
                minimum_completed_episodes=3,starting_positions='flat for both accounts',
                episode_rule='Consecutive bull rotation days with a BTC target change count as one episode only if the change produces a fill. Count stages begun at or after start and completed.',
                end_rule='first common daily close meeting both minimums',
                score_rule='Calmar strictly above the baseline at both costs with complete ledgers and no margin limit',
                evaluation_clock='20:00 UTC completed daily bars; hourly marks for evaluation; actual funding',
                entry_point='tools.market.jm8', **{k:record[k] for k in ('slippage','seed','fee','maintenance','drift')})


def register():
    record, artifacts = verify()
    payloads = {EVIDENCE/n:canonical(x) for n,x in artifacts.items()}
    validation = canonical(validation_protocol(record))
    payloads[VALIDATION] = validation
    record['validation_protocol'] = VALIDATION.relative_to(ROOT).as_posix()
    record['validation_protocol_sha256'] = hashlib.sha256(validation).hexdigest()
    record['evidence_sha256'] = {p.relative_to(ROOT).as_posix():hashlib.sha256(x).hexdigest() for p,x in payloads.items()}
    payloads[REGISTRATION] = canonical(record)
    with catalog_lock(REGISTRATION.parent):
        for p,x in payloads.items():
            if p.exists() and p.read_bytes()!=x:
                raise ValueError(f'{p} already has different frozen content')
        if not VALIDATION.exists() and dt.datetime.now(UTC)>=VALIDATION_START:
            raise ValueError('The validation protocol must be written before its start')
        for p,x in payloads.items():
            if not p.exists():
                atomic_write(p,x)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
