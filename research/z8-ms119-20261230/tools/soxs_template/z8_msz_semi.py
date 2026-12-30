"""MS69 research. Pure SV44-live direction and original V7 brake."""
import numpy as np


# A negative defensive state denotes its first cold close. Subsequent
# cold closes need no count. Zero denotes entry or a regime reset.
_LONG, _NORMAL_LONG, _ADD1, _TOP_LONG = range(1, 5)
_COLD, _NORMAL, _DEFENSE, _TOP, _ADD1_COLD = range(5, 10)
# TOP with SOXL and ADD1 without SOXL are accepted for warm-up handoffs.
_HELD_TAG = {'NORMAL': _NORMAL_LONG, 'ADD1': _ADD1, 'TOP': _TOP_LONG}
_COLD_TAG = {'NORMAL': _NORMAL, 'DEFENSE': _DEFENSE, 'WAIT': _DEFENSE,
             'TOP': _TOP, 'ADD1': _ADD1_COLD}


def _carry(previous, state, asset, flip):
    if asset == 'SOXL':
        return _HELD_TAG.get(state, _LONG)
    kind = _COLD_TAG.get(state, _COLD)
    return -kind if flip or abs(previous) < _COLD else kind


def _choose(row, prior):
    high, bull, draw = row['above200'], row['bull'], row['dd']
    kind = abs(prior)
    safe = ('SMH', .50) if high else (None, 0.)
    if row['top'] or (high and kind in (_TOP, _TOP_LONG)):
        return 'TOP', *safe
    deep = draw >= (.20 if bull else .40)
    ordinary = not high and not deep
    defense = .90 if bull else .50
    if not high:
        if draw < .15:
            return 'CASH', None, 0.
        if ordinary and not row['above20']:
            return 'DEFENSE', 'SMH', defense
    elif not bull and draw < .15:
        return 'NORMAL', 'SMH', .50
    # Relative weakness preempts waiting. Overheating alone does not.
    weak = bull and row['relative'] < 0
    if not weak and not deep and kind >= _COLD and (
            not row['rising20'] or (not bull and prior < 0)):
        return ('WAIT', 'SMH', defense) if kind == _DEFENSE else ('WAIT_CASH', None, 0.)
    if weak or row['bubble']:
        return 'FADE', *safe
    if ordinary:
        if kind in (_ADD1, _ADD1_COLD):
            return 'ADD2', 'SOXL', .66
        if not kind or (kind >= _COLD and kind != _NORMAL):
            return 'ADD1', 'SOXL', .33
    tag = 'DEEP' if not high and deep else 'ATTACK' if draw >= .15 else 'NORMAL'
    return tag, 'SOXL', .99


def direction(signals, warm, first):
    """Preserve the original warm-up decisions and the incoming state at first."""
    memory = 0
    out = {}
    for day, bars in signals.items():
        row = bars['SMH']
        flip = row['flip']
        if day < first:
            out[day] = warm[day]
            state, asset, _, _ = out[day]
        else:
            state, asset, amount = _choose(row, 0 if flip else memory)
            # The drift band uses yesterday's label even on a flip.
            tol = .20 if state == 'NORMAL' and abs(memory) in (_NORMAL_LONG, _NORMAL) else .05
            if asset == 'SMH':
                asset, amount, tol = 'SOXS', -amount / 3, tol / 3
            out[day] = state, asset, amount, tol
        memory = _carry(memory, state, asset, flip)
    return out


def _efficiency(window):
    return float(sum(window) / max(1.e-12, sum(abs(window))))


def brake(nav):
    """Keep the ramp alive through warm-up and through inactive volatility gates."""
    r = np.diff(np.log(nav))
    up = np.maximum(r, 0.) ** 2
    out = np.zeros(len(nav))
    memory = 0.
    for i in range(20, len(nav)):
        slow = max(0., _efficiency(r[i-20:i]))
        target = 0.
        if slow:
            recent = _efficiency(r[i-3:i])
            weakness = min(1., max(0., slow-recent)) * (1.-abs(recent))
            target = .25 * slow * weakness
        memory += float(np.clip(target-memory, -.125, .0625))
        if i >= 252 and memory:
            ratio = (up[i-10:i].mean() / max(1.e-14, up[i-252:i].mean())) ** .5
            out[i] = max(0., 1.-1/max(1., ratio)) * memory
    return out
