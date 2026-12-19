"""Training-only Calmar ranks and subsequent validation for the 200% gross-cap V3 study."""
import math

from .weather_mix_study import measure


COSTS = ('main', 'zero_cash', 'stress', 'raw_main')
TRAIN_WINDOWS = {
    'train': ('2017-01-03', '2023-12-29'),
    'fold_2017_19': ('2017-01-03', '2019-12-31'),
    'fold_2020_21': ('2020-01-01', '2021-12-31'),
    'fold_2022_23': ('2022-01-01', '2023-12-29'),
}
FOLDS = tuple(name for name in TRAIN_WINDOWS if name != 'train')


def training_metrics(ledger):
    start, end = TRAIN_WINDOWS['train']
    history = [row for row in ledger if row['date'] <= end]
    if not history or history[0]['date'] != start or history[-1]['date'] != end:
        raise ValueError('Incomplete V3 training ledger')
    return {name: measure(history, *window) for name, window in TRAIN_WINDOWS.items()}


def validation_metrics(ledger, native_from='2026-07-29'):
    """Use the prior closing NAV for each window's seed, carrying positions across the split."""
    if not ledger or ledger[-1]['date'] < native_from:
        raise ValueError('Incomplete V3 native-contract validation ledger')
    end = ledger[-1]['date']
    return {name: measure(ledger, start, end)
            for name, start in (('holdout', '2024-01-01'), ('native', native_from))}


def select(training, eligible, baseline='base'):
    """Rank only cap-eligible training books; validation data never enters the interface."""
    if set(training) != set(COSTS) or any(baseline not in training[cost] for cost in COSTS):
        raise ValueError('All four cost scenarios and their V3 reference are required')
    if any(training[cost][baseline]['train']['calmar'] is None for cost in COSTS):
        raise ValueError('Undefined reference training Calmar')
    summaries = {}
    for name in sorted(set(eligible)):
        if any(name not in training[cost] for cost in COSTS):
            raise ValueError(f'Missing cost scenario for {name}')
        scores = {cost: training[cost][name]['train']['calmar'] for cost in COSTS}
        if any(value is None or not math.isfinite(value) for value in scores.values()):
            continue
        margins = [scores[cost] - training[cost][baseline]['train']['calmar'] for cost in COSTS]
        fold_margins = {}
        for fold in FOLDS:
            candidate = training['main'][name][fold]['calmar']
            reference = training['main'][baseline][fold]['calmar']
            fold_margins[fold] = candidate - reference if None not in (candidate, reference) else None
        wins = sum(delta is not None and delta > 1e-10 for delta in fold_margins.values())
        summaries[name] = dict(min_calmar=min(scores.values()), main_calmar=scores['main'],
                               min_vs_base=min(margins), fold_margins=fold_margins,
                               fold_wins=wins, robust=min(margins) > 1e-10 and wins >= 2)
    ranked = sorted(summaries, key=lambda name: (-summaries[name]['min_calmar'],
                                                  -summaries[name]['main_calmar'], name))
    qualified = [name for name in ranked if summaries[name]['robust']]
    raw = ranked[0] if ranked else None
    if qualified:
        best, reason = qualified[0], 'passes_costs_and_folds'
    elif baseline in summaries:
        best, reason = baseline, 'retain_eligible_baseline'
    else:
        best, reason = raw, 'baseline_ineligible' if raw else 'no_eligible_result'
    return dict(raw_best=raw, robust_best=best, robust_reason=reason, qualified=qualified,
                ranked=ranked, diagnostics=summaries)
