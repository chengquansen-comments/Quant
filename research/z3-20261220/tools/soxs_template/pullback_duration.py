"""Causal SOXX drawdown episodes and uniformly matured remaining-duration labels."""
import collections
import datetime as dt
import math

HORIZON = 20
RELATIVE_TOLERANCE = 1e-12


def _date(value):
    if not isinstance(value, str) or dt.date.fromisoformat(value).isoformat() != value:
        raise ValueError('INVALID_PULLBACK_DATE')
    return value


def _series(days, total_return):
    if not isinstance(days, (list, tuple)) or list(days) != sorted(set(days)):
        raise ValueError('UNSORTED_PULLBACK_DAYS')
    if not isinstance(total_return, dict):
        raise ValueError('INVALID_PULLBACK_SERIES')
    values = []
    for day in days:
        _date(day)
        value = total_return.get(day)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError('INVALID_PULLBACK_TOTAL_RETURN')
        values.append(value)
    return values


def build_episodes(days, total_return_by_day, threshold=.05, lookback=63):
    values = _series(days, total_return_by_day)
    if (type(lookback) is not int or lookback < 1 or isinstance(threshold, bool)
            or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or not RELATIVE_TOLERANCE < threshold < 1):
        raise ValueError('INVALID_PULLBACK_DEFINITION')
    states = {}; episodes = []; active = None; previous_below = None; low = None
    for i in range(lookback, len(days)):
        day = days[i]; value = values[i]
        peak_index = max(range(i-lookback, i), key=lambda j: (values[j], j))
        peak = values[peak_index]
        below = value <= peak*(1-threshold+RELATIVE_TOLERANCE)
        if active is not None and value >= active['barrier']*(1-RELATIVE_TOLERANCE):
            active.update(end=day, end_index=i, active_sessions=i-active['trigger_index'])
            active = None; low = None
        elif active is None and below and previous_below is not True:
            active = dict(id='PB_'+day, start=day, start_index=i, trigger_index=i,
                peak_date=days[peak_index], peak_index=peak_index, barrier=peak,
                end=None, end_index=None, left_truncated=previous_below is None,
                onset_known=previous_below is not None, active_sessions=None)
            episodes.append(active); low = value
        if active is not None:
            low = min(low, value)
            observed_age = i-active['trigger_index']+1
            states[day] = dict(episode_id=active['id'], trigger_index=active['trigger_index'],
                peak_index=active['peak_index'], peak_value=active['barrier'],
                age=None if active['left_truncated'] else observed_age, observed_age=observed_age,
                underwater_age=i-active['peak_index'], drawdown=value/active['barrier']-1,
                worst_drawdown=low/active['barrier']-1,
                recovery_fraction=(value-low)/(active['barrier']-low),
                left_truncated=active['left_truncated'])
        previous_below = below
    return dict(states=states, episodes=episodes, definition=dict(lookback=lookback, threshold=threshold,
        relative_numeric_tolerance=RELATIVE_TOLERANCE,
        peak_window='Prior completed sessions, excludes current; latest tied high',
        recovery='First close at or above frozen barrier; recovery day is not active'),
        audit=dict(episodes=len(episodes), closed_episodes=sum(e['end'] is not None for e in episodes),
                   left_truncated=sum(e['left_truncated'] for e in episodes), active_landmarks=len(states)))


def _episode_map(episodes):
    if isinstance(episodes, dict):
        episodes = episodes['episodes']
    if not isinstance(episodes, (list, tuple)):
        raise ValueError('INVALID_PULLBACK_EPISODES')
    result = {}
    for e in episodes:
        if not isinstance(e, dict) or not isinstance(e.get('id'), str) or not e['id'] or e['id'] in result:
            raise ValueError('DUPLICATE_OR_INVALID_PULLBACK_EPISODE')
        _date(e['start'])
        if type(e.get('left_truncated')) is not bool:
            raise ValueError('INVALID_PULLBACK_TRUNCATION_FLAG')
        if e.get('end') is not None and _date(e['end']) <= e['start']:
            raise ValueError('INVALID_PULLBACK_EPISODE_END')
        result[e['id']] = e
    return result


def build_labels(days, total_return, episode_bundle):
    values = _series(days, total_return); indices = {d:i for i,d in enumerate(days)}
    episodes = _episode_map(episode_bundle); rows = {}; censored = {}; excluded = {}
    for day, state in sorted(episode_bundle['states'].items()):
        if day not in indices or state['episode_id'] not in episodes:
            raise ValueError('PULLBACK_STATE_IDENTITY')
        i = indices[day]; episode = episodes[state['episode_id']]
        if episode['start'] > day or episode.get('end') is not None and episode['end'] <= day:
            raise ValueError('PULLBACK_LANDMARK_OUTSIDE_EPISODE')
        if episode['left_truncated']:
            excluded[day] = dict(episode_id=episode['id'], reason='LEFT_TRUNCATED_ONSET')
            continue
        end = episode.get('end')
        if end is not None and end not in indices:
            raise ValueError('PULLBACK_END_OUTSIDE_SERIES')
        remaining = indices[end]-i if end is not None else None
        if i+HORIZON >= len(days):
            censored[day] = dict(episode_id=episode['id'], reason='TWENTY_SESSION_WINDOW_NOT_MATURE',
                additional_sessions_needed=i+HORIZON-(len(days)-1), recovery_already_observed=remaining is not None)
            continue
        category = (0 if remaining <= 5 else 1 if remaining <= 10 else 2 if remaining <= 20 else 3) if remaining is not None else 3
        rows[day] = dict(episode_id=episode['id'], class_id=category, label_end=days[i+HORIZON],
            actual_remaining_if_observed=remaining,
            recovery_observed_by_label_end=remaining is not None and remaining <= HORIZON,
            additional_downside5=min(0., min(values[i+1:i+6])/values[i]-1))
    return dict(rows=rows, censored=censored, excluded_left_truncated=excluded,
        audit=dict(maturity_sessions=HORIZON, active_landmarks=len(episode_bundle['states']),
                   mature_rows=len(rows), censored_rows=len(censored), left_truncated_rows=len(excluded),
                   classes=dict(collections.Counter(r['class_id'] for r in rows.values())),
                   future_fields_are_labels_only=True))


def _label_rows(labels):
    if not isinstance(labels, dict):
        raise ValueError('INVALID_PULLBACK_LABELS')
    rows = labels.get('rows', labels)
    if not isinstance(rows, dict):
        raise ValueError('INVALID_PULLBACK_LABEL_ROWS')
    return rows


def training_dates(labels, episodes, before, min_episodes=6, min_rows=80):
    _date(before)
    if type(min_episodes) is not int or min_episodes < 1 or type(min_rows) is not int or min_rows < 1:
        raise ValueError('INVALID_PULLBACK_TRAINING_MINIMUM')
    rows = _label_rows(labels); episode_map = _episode_map(episodes)
    eligible = []; immature = []; excluded_open = []; excluded_left = []
    for day, row in sorted(rows.items()):
        _date(day)
        if day >= before:
            continue
        if row['episode_id'] not in episode_map or _date(row['label_end']) <= day:
            raise ValueError('INVALID_PULLBACK_LABEL_IDENTITY')
        e = episode_map[row['episode_id']]
        if e['start'] > day or e.get('end') is not None and day >= e['end']:
            raise ValueError('PULLBACK_TRAINING_LANDMARK_OUTSIDE_EPISODE')
        if e['left_truncated']:
            excluded_left.append(day)
        elif row['label_end'] >= before:
            immature.append(day)
        elif e.get('end') is None or e['end'] >= before:
            excluded_open.append(day)
        else:
            if type(row['class_id']) is not int or row['class_id'] not in range(4):
                raise ValueError('INVALID_PULLBACK_CLASS')
            eligible.append(day)
    episode_ids = sorted({rows[d]['episode_id'] for d in eligible})
    ready = len(eligible) >= min_rows and len(episode_ids) >= min_episodes
    return dict(dates=eligible, ready=ready, audit=dict(fit_before=before, eligible_rows=len(eligible),
        independent_episodes=len(episode_ids), episode_ids=episode_ids,
        immature_rows_before_cutoff=len(immature), excluded_open_episode_rows=len(excluded_open),
        excluded_open_episode_ids=sorted({rows[d]['episode_id'] for d in excluded_open}),
        excluded_left_truncated_rows=len(excluded_left), minimum_rows=min_rows, minimum_episodes=min_episodes,
        latest_label_end=max((rows[d]['label_end'] for d in eligible), default=None),
        status='READY' if ready else 'INSUFFICIENT_COMPLETED_EPISODES_OR_LANDMARKS'))


def episode_weights(labels, dates):
    rows = _label_rows(labels)
    if len(dates) != len(set(dates)) or any(d not in rows for d in dates):
        raise ValueError('INVALID_PULLBACK_WEIGHT_DATES')
    if not dates:
        return []
    counts = collections.Counter(rows[d]['episode_id'] for d in dates)
    scale = len(dates)/len(counts)
    return [scale/counts[rows[d]['episode_id']] for d in dates]


def probability_cdf(probabilities):
    if len(probabilities) != 4 or any(isinstance(p, bool) or not isinstance(p, (float, int))
            or not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError('INVALID_PULLBACK_PROBABILITIES')
    if not math.isclose(sum(probabilities), 1., rel_tol=0., abs_tol=1e-8):
        raise ValueError('PULLBACK_PROBABILITIES_DO_NOT_SUM_TO_ONE')
    return dict(p5=probabilities[0], p10=sum(probabilities[:2]), p20=sum(probabilities[:3]),
                p_long=probabilities[3])


def probability_metrics(labels, predictions, dates=None):
    """Multiclass Brier sums four squared errors (range 0..2); horizon Briers are binary."""
    rows = _label_rows(labels)
    dates = sorted(set(rows).intersection(predictions)) if dates is None else list(dates)
    if len(dates) != len(set(dates)) or any(d not in rows or d not in predictions for d in dates):
        raise ValueError('INVALID_PULLBACK_METRIC_DATES')
    if not dates:
        return dict(status='NO_EVALUABLE_PREDICTIONS', rows=0, episodes=0)
    records = []
    for day in dates:
        p = predictions[day]; cdf = probability_cdf(p); category = rows[day]['class_id']
        if type(category) is not int or category not in range(4):
            raise ValueError('INVALID_PULLBACK_CLASS')
        records.append(dict(brier=sum((v-int(j == category))**2 for j,v in enumerate(p)),
            accuracy=float(max(range(4), key=lambda j:p[j]) == category),
            **{f'brier{h}':(cdf[f'p{h}']-int(category <= k))**2 for k,h in enumerate((5,10,20))}))
    def average(weights):
        total = sum(weights)
        return {key:sum(w*r[key] for w,r in zip(weights,records))/total for key in records[0]}
    return dict(status='PASS', rows=len(dates), episodes=len({rows[d]['episode_id'] for d in dates}),
        day_weighted=average([1.]*len(dates)), episode_weighted=average(episode_weights(rows, dates)))
